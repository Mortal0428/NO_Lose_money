from __future__ import annotations

import json
import os
import queue
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from no_lose.audit_log import LOG_PATH, TEXT_LOG_PATH
from no_lose.browser_flow import run_browser_flow
from no_lose.config import DEFAULT_CONFIG_PATH, EXAMPLE_CONFIG_PATH, load_config
from no_lose.demo_flow import run_frontend_demo_flow
from no_lose.pet_window import PetWindow, PetWindowOptions
from no_lose.time_source import format_countdown, get_current_time, seconds_until_run, should_run_now, today_key


LOG_TEMPLATE = "问题描述：{issue}\n是否解决：{solved}\n明日安排：{tomorrow}"
CLOSE_MODE_MANUAL = "manual"
CLOSE_MODE_AUTO = "auto"
LOG_MODE_PROGRAMMER = "programmer"
LOG_MODE_TEXT = "text"


class AppGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("No Lose Money")
        self.geometry("1180x680")
        self.minsize(980, 600)

        self.config_path = DEFAULT_CONFIG_PATH
        self.status_queue: queue.Queue[str] = queue.Queue()
        self.is_running = False
        self.audit_log_position = 0
        self.auto_close_job: str | None = None
        self.status_poll_job: str | None = None
        self.scheduler_poll_job: str | None = None
        self.pet_window: PetWindow | None = None
        self.last_auto_run_date = ""
        self.raw_config = self._load_raw_config()

        self._configure_style()
        self._build_vars()
        self._build_ui()
        self._load_vars_from_config()
        self._apply_icon()
        self._tray_icon = None
        self.protocol("WM_DELETE_WINDOW", self._on_close_request)
        self.bind("<Unmap>", self._on_window_unmap)
        self.status_poll_job = self.after(200, self._poll_status)
        self.scheduler_poll_job = self.after(1000, self._poll_scheduler)

    def _load_raw_config(self) -> dict[str, Any]:
        path = self.config_path if self.config_path.exists() else EXAMPLE_CONFIG_PATH
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _configure_style(self) -> None:
        self.configure(bg="#ffffff")
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TCheckbutton", background="#ffffff", foreground="#1d1d1f")
        style.configure("TRadiobutton", background="#ffffff", foreground="#1d1d1f")
        style.configure("TButton", padding=(12, 6), font=("SF Pro Display", 9))
        style.configure("Accent.TButton", padding=(16, 8), font=("SF Pro Display", 10, "bold"))

    def _build_vars(self) -> None:
        login = self.raw_config.get("login", {})
        worklog = self.raw_config.get("worklog", {})
        gui = self.raw_config.get("gui", {})
        scheduler = self.raw_config.get("scheduler", {})
        pet = self.raw_config.get("pet", {})
        self.clock_url_var = tk.StringVar(value=str(self.raw_config.get("clock_url", "")))
        self.username_var = tk.StringVar(value=str(login.get("username", "")))
        self.password_var = tk.StringVar(value=str(login.get("password", "")))
        self.issue_var = tk.StringVar(value=str(worklog.get("issue_description", "")))
        self.solved_var = tk.StringVar(value=str(worklog.get("solved", "是")))
        self.tomorrow_var = tk.StringVar(value=str(worklog.get("tomorrow_plan", "")))
        self.headless_var = tk.BooleanVar(value=bool(self.raw_config.get("headless", False)))
        close_browser_default = bool(gui.get("close_browser_on_finish", gui.get("close_mode", CLOSE_MODE_AUTO) == CLOSE_MODE_AUTO))
        self.close_browser_on_finish_var = tk.BooleanVar(value=close_browser_default)
        self.auto_submit_worklog_var = tk.BooleanVar(value=bool(gui.get("auto_submit_worklog", False)))
        self.action_delay_var = tk.IntVar(value=int(gui.get("action_delay_ms", 1000)))
        self.auto_retry_var = tk.BooleanVar(value=bool(gui.get("auto_retry_on_failure", True)))
        self.max_retries_var = tk.IntVar(value=int(gui.get("max_full_retries", 3)))
        self.use_system_browser_var = tk.StringVar(value=str(gui.get("browser_channel", "chromium")))
        self.icon_style_var = tk.StringVar(value=str(gui.get("icon_style", "default")))
        self.minimize_to_tray_var = tk.BooleanVar(value=bool(gui.get("minimize_to_tray", False)))
        self._cancel_event = threading.Event()
        self.scheduler_enabled_var = tk.BooleanVar(value=bool(scheduler.get("enabled", False)))
        self.scheduler_run_at_var = tk.StringVar(value=str(scheduler.get("run_at", self.raw_config.get("clock_out_time", "18:00"))))
        self.scheduler_time_source_var = tk.StringVar(value=str(scheduler.get("time_source", "system")))
        self.scheduler_once_var = tk.BooleanVar(value=bool(scheduler.get("run_once_per_day", True)))
        self.pet_enabled_var = tk.BooleanVar(value=bool(pet.get("enabled", True)))
        self.minimize_to_pet_var = tk.BooleanVar(value=bool(pet.get("minimize_to_pet", False)))
        self.pet_scale_var = tk.IntVar(value=int(pet.get("scale", 100)))
        self.pet_animation_interval_var = tk.IntVar(value=int(pet.get("animation_interval_ms", 180)))
        self.pet_status_bubble_var = tk.BooleanVar(value=bool(pet.get("show_status_bubble", False)))
        self.pet_opacity_var = tk.IntVar(value=int(pet.get("opacity", 100)))
        self.log_mode_var = tk.StringVar(value=LOG_MODE_TEXT)
        self.status_var = tk.StringVar(value="待运行")
        self.scheduler_status_var = tk.StringVar(value="自动执行未启用")

    def _build_ui(self) -> None:
        """Apple-like dashboard: sidebar | content (horizontal PanedWindow: form | log)."""
        BG = "#f5f5f7"
        CARD = "#ffffff"
        BORDER = "#d2d2d7"
        TEXT = "#1d1d1f"
        TEXT2 = "#86868b"
        ACCENT = "#0071e3"
        self.configure(bg=BG)

        root = tk.Frame(self, bg=BG)
        root.pack(fill=tk.BOTH, expand=True)

        # ── Sidebar ──────────────────────────────────
        sb = tk.Frame(root, bg="#1d1d1f", width=220)
        sb.pack(side=tk.LEFT, fill=tk.Y)
        sb.pack_propagate(False)

        tk.Label(sb, text="No Lose Money", bg="#1d1d1f", fg="#f5f5f7",
                 font=("SF Pro Display", 16, "bold")).pack(anchor=tk.W, padx=20, pady=(28, 2))
        tk.Label(sb, text="自动日志助手", bg="#1d1d1f", fg="#86868b",
                 font=("SF Pro Text", 9)).pack(anchor=tk.W, padx=20)
        tk.Frame(sb, bg="#333336", height=1).pack(fill=tk.X, padx=16, pady=(20, 12))

        tk.Label(sb, text="导航", bg="#1d1d1f", fg="#6e6e73",
                 font=("SF Pro Text", 9)).pack(anchor=tk.W, padx=20, pady=(0, 6))
        for t in ("仪表盘", "设置"):
            tk.Label(sb, text=f"   {t}", bg="#1d1d1f", fg="#a1a1a6",
                     font=("SF Pro Text", 11)).pack(fill=tk.X, padx=12, pady=3)

        tk.Frame(sb, bg="#333336", height=1).pack(fill=tk.X, padx=16, pady=(16, 8))
        tk.Label(sb, text="状态", bg="#1d1d1f", fg="#6e6e73",
                 font=("SF Pro Text", 9)).pack(anchor=tk.W, padx=20, pady=(0, 4))
        self._sidebar_status_label = tk.Label(sb, text="待运行", bg="#1d1d1f", fg="#a1a1a6",
                                              font=("SF Pro Text", 10), wraplength=185, justify=tk.LEFT)
        self._sidebar_status_label.pack(fill=tk.X, padx=20, pady=(0, 20))

        # ── Content area ─────────────────────────────
        content = tk.Frame(root, bg=BG)
        content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Header (fixed) with log toggle button
        hdr = tk.Frame(content, bg=BG)
        hdr.pack(fill=tk.X, padx=28, pady=(20, 8))
        tk.Label(hdr, text="Dashboard", bg=BG, fg=TEXT,
                 font=("SF Pro Display", 22, "bold")).pack(side=tk.LEFT)
        self._log_toggle_btn = tk.Button(
            hdr, text="日志 \u25b6", bg=BG, fg=TEXT2,
            font=("SF Pro Text", 10), relief=tk.FLAT, bd=0, cursor="hand2",
            command=self._toggle_log_panel)
        self._log_toggle_btn.pack(side=tk.RIGHT, padx=(8, 0))
        tk.Label(hdr, text="管理自动日志助手", bg=BG, fg=TEXT2,
                 font=("SF Pro Text", 11)).pack(side=tk.LEFT, padx=(16, 0))
        self._log_visible = True

        # Horizontal PanedWindow: left=form, right=log
        self._hpaned = ttk.PanedWindow(content, orient=tk.HORIZONTAL)
        self._hpaned.pack(fill=tk.BOTH, expand=True)

        # ── Left pane: scrollable form ───────────────
        left = tk.Frame(self._hpaned, bg=BG)
        self._hpaned.add(left, weight=3)

        canvas = tk.Canvas(left, bg=BG, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(left, orient=tk.VERTICAL, command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor=tk.NW, tags="inner")
        canvas.configure(yscrollcommand=vsb.set)

        def _sync_width(e):
            canvas.itemconfig("inner", width=e.width)
        canvas.bind("<Configure>", _sync_width)

        def _on_wheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        P = 24  # consistent padding

        # ── Status cards (uniform height) ────────────
        cards = tk.Frame(inner, bg=BG)
        cards.pack(fill=tk.X, padx=P, pady=(0, 12))
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)

        for ci, (accent, title, var) in enumerate([
            ("#0071e3", "运行状态", self.status_var),
            ("#ff9500", "自动执行", self.scheduler_status_var),
        ]):
            fc = tk.Frame(cards, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
            fc.grid(row=0, column=ci, sticky=tk.NSEW, padx=(0, 5) if ci == 0 else (5, 0))
            tk.Frame(fc, bg=accent, height=3).pack(fill=tk.X)
            ic = tk.Frame(fc, bg=CARD)
            ic.pack(fill=tk.BOTH, expand=True, padx=14, pady=(10, 12))
            tk.Label(ic, text=title, bg=CARD, fg=TEXT2,
                     font=("SF Pro Text", 10)).pack(anchor=tk.W)
            tk.Label(ic, textvariable=var, bg=CARD, fg=TEXT,
                     font=("SF Pro Text", 10), wraplength=260, justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        # ── Form card ────────────────────────────────
        form = tk.Frame(inner, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        form.pack(fill=tk.X, padx=P, pady=(0, 12))
        tk.Label(form, text="日志配置", bg=CARD, fg=TEXT,
                 font=("SF Pro Display", 13, "bold")).pack(anchor=tk.W, padx=18, pady=(14, 0))

        grid = tk.Frame(form, bg=CARD)
        grid.pack(fill=tk.X, padx=18, pady=(10, 14))
        grid.columnconfigure(1, weight=1)

        for ri, (lbl, var, show) in enumerate([
            ("系统地址", self.clock_url_var, None),
            ("工号", self.username_var, None),
            ("密码", self.password_var, "*"),
            ("问题描述", self.issue_var, None),
            ("是否解决", self.solved_var, None),
            ("明日安排", self.tomorrow_var, None),
        ]):
            tk.Label(grid, text=lbl, bg=CARD, fg=TEXT2,
                     font=("SF Pro Text", 10), width=9, anchor=tk.W).grid(row=ri, column=0, sticky=tk.W, pady=6, padx=(0, 12))
            ttk.Entry(grid, textvariable=var, show=show or "").grid(row=ri, column=1, sticky=tk.EW, pady=6, ipady=3)

        tk.Frame(form, bg=BORDER, height=1).pack(fill=tk.X, padx=18, pady=(0, 10))
        opts = tk.Frame(form, bg=CARD)
        opts.pack(fill=tk.X, padx=18, pady=(0, 14))
        for ov, ov_var in [
            ("无头模式", self.headless_var),
            ("自动提交", self.auto_submit_worklog_var),
            ("完成后关闭浏览器", self.close_browser_on_finish_var),
        ]:
            ttk.Checkbutton(opts, text=ov, variable=ov_var).pack(side=tk.LEFT, padx=(0, 18))

        # ── Preview card ─────────────────────────────
        pv = tk.Frame(inner, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        pv.pack(fill=tk.X, padx=P, pady=(0, 12))
        tk.Label(pv, text="日志预览", bg=CARD, fg=TEXT,
                 font=("SF Pro Display", 13, "bold")).pack(anchor=tk.W, padx=18, pady=(12, 0))
        self.preview = tk.Text(pv, height=3, wrap=tk.WORD, bg="#f5f5f7",
                               font=("SF Mono", 10), relief=tk.FLAT, padx=10, pady=8, bd=0,
                               highlightbackground="#e8e8ed", highlightthickness=1)
        self.preview.pack(fill=tk.X, padx=18, pady=(6, 12))
        self.preview.configure(state=tk.DISABLED)
        for v in [self.issue_var, self.solved_var, self.tomorrow_var]:
            v.trace_add("write", lambda *_: self._refresh_preview())
        self._refresh_preview()

        # ── Action bar (uniform button height) ───────
        bar = tk.Frame(inner, bg=BG)
        bar.pack(fill=tk.X, padx=P, pady=(0, 12))

        def _btn(parent, text, cmd, bg_c, fg_c, bold=False):
            f = ("SF Pro Text", 10, "bold" if bold else "normal")
            return tk.Button(parent, text=text, command=cmd, bg=bg_c, fg=fg_c,
                             activebackground=bg_c, activeforeground=fg_c,
                             font=f, relief=tk.FLAT, padx=16, pady=7,
                             cursor="hand2", highlightbackground=bg_c, highlightthickness=0, borderwidth=0)

        self.run_button = _btn(bar, "\u25b6  保存并自动填写", self._save_and_run, ACCENT, "#fff", bold=True)
        self.run_button.pack(side=tk.LEFT)
        self.demo_button = _btn(bar, "前台演示", self._save_and_run_demo, CARD, TEXT)
        self.demo_button.pack(side=tk.LEFT, padx=(8, 0))
        self.save_button = _btn(bar, "保存配置", self._save_config, CARD, TEXT)
        self.save_button.pack(side=tk.LEFT, padx=(8, 0))
        self.settings_button = _btn(bar, "设置", self._open_settings, CARD, TEXT)
        self.settings_button.pack(side=tk.LEFT, padx=(8, 0))
        self.close_button = _btn(bar, "关闭", self._on_close_request, CARD, "#ff3b30")
        self.close_button.pack(side=tk.LEFT, padx=(8, 0))
        self.stop_button = _btn(bar, "停止", self._stop_automation, "#ff3b30", "#ffffff", bold=True)
        self.stop_button.pack(side=tk.LEFT, padx=(8, 0))
        self.stop_button.configure(state=tk.DISABLED)

        # ── Right pane: log (draggable, hideable) ────
        self._log_pane = tk.Frame(self._hpaned, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        self._hpaned.add(self._log_pane, weight=2)

        lhdr = tk.Frame(self._log_pane, bg=CARD)
        lhdr.pack(fill=tk.X, padx=18, pady=(10, 0))
        tk.Label(lhdr, text="执行日志", bg=CARD, fg=TEXT,
                 font=("SF Pro Display", 13, "bold")).pack(side=tk.LEFT)
        mf = tk.Frame(lhdr, bg=CARD)
        mf.pack(side=tk.RIGHT)
        ttk.Radiobutton(mf, text="纯文本", variable=self.log_mode_var,
                         value=LOG_MODE_TEXT, command=self._on_log_mode_changed).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Radiobutton(mf, text="开发者", variable=self.log_mode_var,
                         value=LOG_MODE_PROGRAMMER, command=self._on_log_mode_changed).pack(side=tk.LEFT, padx=(6, 0))

        lf = tk.Frame(self._log_pane, bg=CARD)
        lf.pack(fill=tk.BOTH, expand=True, padx=18, pady=(6, 0))
        self.log_text = tk.Text(lf, wrap=tk.WORD, state=tk.DISABLED, bg="#f5f5f7",
                                font=("SF Mono", 10), relief=tk.FLAT, padx=10, pady=8, bd=0,
                                highlightbackground="#e8e8ed", highlightthickness=1)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        lsb = ttk.Scrollbar(lf, orient=tk.VERTICAL, command=self.log_text.yview)
        lsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=lsb.set)

        lbf = tk.Frame(self._log_pane, bg=CARD)
        lbf.pack(fill=tk.X, padx=18, pady=(4, 10))
        ttk.Button(lbf, text="清空", command=self._clear_log_view).pack(side=tk.LEFT)
        ttk.Button(lbf, text="重新加载", command=self._reload_log_view).pack(side=tk.LEFT, padx=(6, 0))

    def _toggle_log_panel(self) -> None:
        if self._log_visible:
            self._hpaned.forget(self._log_pane)
            self._log_toggle_btn.configure(text="日志 \u25b6")
            self._log_visible = False
        else:
            self._hpaned.add(self._log_pane, weight=2)
            self._log_toggle_btn.configure(text="日志 \u25bc")
            self._log_visible = True

    def _load_vars_from_config(self) -> None:
        self._refresh_preview()
        self._reload_log_view()

    def _open_settings(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("设置")
        dialog.geometry("480x520")
        dialog.minsize(420, 400)
        dialog.transient(self)
        dialog.grab_set()

        # Canvas + scrollbar for scrollable content
        canvas = tk.Canvas(dialog, bg="#ffffff", highlightthickness=0)
        vsb = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=canvas.yview)
        inner = tk.Frame(canvas, bg="#ffffff")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor=tk.NW, tags="inner")
        canvas.configure(yscrollcommand=vsb.set)

        def _sync_width(e):
            canvas.itemconfig("inner", width=e.width)
        canvas.bind("<Configure>", _sync_width)

        def _on_wheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        root = tk.Frame(inner, bg="#ffffff")
        root.pack(fill=tk.BOTH, expand=True, padx=20, pady=16)

        def _section(title):
            ttk.Label(root, text=title, font=("Microsoft YaHei UI", 11, "bold")).pack(anchor=tk.W, pady=(16, 4))

        def _radio(var, text, val):
            ttk.Radiobutton(root, text=text, variable=var, value=val).pack(anchor=tk.W, pady=3)

        def _check(text, var):
            ttk.Checkbutton(root, text=text, variable=var).pack(anchor=tk.W, pady=3)

        def _spinrow(label, var, lo, hi, inc, unit):
            row = ttk.Frame(root)
            row.pack(fill=tk.X, pady=3)
            ttk.Label(row, text=label).pack(side=tk.LEFT)
            ttk.Spinbox(row, from_=lo, to=hi, increment=inc, textvariable=var, width=8).pack(side=tk.LEFT, padx=(10, 4))
            ttk.Label(row, text=unit).pack(side=tk.LEFT)

        def _entryrow(label, var, **kw):
            row = ttk.Frame(root)
            row.pack(fill=tk.X, pady=3)
            ttk.Label(row, text=label).pack(side=tk.LEFT)
            ttk.Entry(row, textvariable=var, width=10, **kw).pack(side=tk.LEFT, padx=(10, 0))

        # ── 浏览器行为 ──
        _section("浏览器行为")
        _radio(self.close_browser_on_finish_var, "操作完成后自动关闭浏览器", True)
        _radio(self.close_browser_on_finish_var, "操作完成后保留浏览器窗口", False)
        browser_row = ttk.Frame(root)
        browser_row.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(browser_row, text="浏览器引擎").pack(side=tk.LEFT)
        ttk.Combobox(browser_row, textvariable=self.use_system_browser_var,
                      values=["chromium", "chrome", "msedge"],
                      state="readonly", width=12).pack(side=tk.LEFT, padx=(10, 4))
        ttk.Label(browser_row, text="chromium=内置, chrome/edge=系统已安装").pack(side=tk.LEFT)

        # ── 图标与托盘 ──
        _section("外观与托盘")
        icon_row = ttk.Frame(root)
        icon_row.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(icon_row, text="窗口图标").pack(side=tk.LEFT)
        ttk.Combobox(icon_row, textvariable=self.icon_style_var,
                      values=["default", "nolosemoney"],
                      state="readonly", width=14).pack(side=tk.LEFT, padx=(10, 4))
        ttk.Label(icon_row, text="default=经典, nolosemoney=黑白极简").pack(side=tk.LEFT)
        _check("关闭时最小化到系统托盘（后台运行）", self.minimize_to_tray_var)

        # ── 工作日志提交 ──
        _section("工作日志提交")
        _radio(self.auto_submit_worklog_var, "填写完成后自动提交工作日志", True)
        _radio(self.auto_submit_worklog_var, "只填写工作日志，不点击提交", False)

        # ── 自动执行 ──
        _section("自动执行")
        _check("启用到点自动执行", self.scheduler_enabled_var)
        _entryrow("执行时间 HH:MM", self.scheduler_run_at_var)
        _check("每天只自动执行一次", self.scheduler_once_var)
        _radio(self.scheduler_time_source_var, "使用系统时间", "system")
        _radio(self.scheduler_time_source_var, "优先使用联网时间，失败则回退系统时间", "network")

        # ── 桌宠 ──
        _section("桌宠")
        _check("启用桌宠功能", self.pet_enabled_var)
        _check("关闭窗口时最小化为桌宠", self.minimize_to_pet_var)
        _check("显示状态气泡", self.pet_status_bubble_var)
        _spinrow("桌宠大小", self.pet_scale_var, 30, 300, 5, "%")
        _spinrow("动画速度", self.pet_animation_interval_var, 30, 2000, 50, "毫秒/帧")
        _spinrow("透明度", self.pet_opacity_var, 20, 100, 5, "%")

        # ── 自动化速度与重试 ──
        _section("自动化速度与重试")
        _spinrow("操作间隔", self.action_delay_var, 200, 5000, 100, "毫秒")
        _check("失败后自动重试整个流程", self.auto_retry_var)
        _spinrow("最大重试次数", self.max_retries_var, 1, 10, 1, "")

        # ── 底部按钮（固定在底部） ──
        btn_frame = tk.Frame(dialog, bg="#ffffff")
        btn_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=20, pady=(0, 12))
        ttk.Button(btn_frame, text="保存", command=lambda: self._save_settings_dialog(dialog)).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT, padx=(10, 0))

        # 居中显示
        dialog.update_idletasks()
        w, h = dialog.winfo_width(), dialog.winfo_height()
        sx = self.winfo_x() + (self.winfo_width() - w) // 2
        sy = self.winfo_y() + (self.winfo_height() - h) // 2
        dialog.geometry(f"{w}x{h}+{max(0, sx)}+{max(0, sy)}")

    def _save_settings_dialog(self, dialog: tk.Toplevel) -> None:
        if self._save_config():
            if not self.pet_enabled_var.get() and self.pet_window is not None and self.pet_window.winfo_exists():
                self.pet_window.destroy()
                self.pet_window = None
            elif self.pet_window is not None and self.pet_window.winfo_exists():
                self.pet_window.update_options(self._pet_window_options())
            self._append_log("设置已保存。")
            dialog.destroy()

    def _refresh_preview(self) -> None:
        content = LOG_TEMPLATE.format(
            issue=self.issue_var.get().strip(),
            solved=self.solved_var.get().strip(),
            tomorrow=self.tomorrow_var.get().strip(),
        )
        self.preview.configure(state=tk.NORMAL)
        self.preview.delete("1.0", tk.END)
        self.preview.insert("1.0", content)
        self.preview.configure(state=tk.DISABLED)

    def _append_log(self, message: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message.rstrip() + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log_view(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _reload_log_view(self) -> None:
        self._clear_log_view()
        log_path = self._current_log_path()
        if not log_path.exists():
            self.audit_log_position = 0
            self._append_log("暂无运行日志。")
            return

        content = log_path.read_text(encoding="utf-8")
        lines = content.splitlines()[-120:]
        for line in lines:
            self._append_log(self._format_current_log_line(line))
        self.audit_log_position = log_path.stat().st_size

    def _on_log_mode_changed(self) -> None:
        self.audit_log_position = 0
        self._reload_log_view()

    def _current_log_path(self):
        return LOG_PATH if self.log_mode_var.get() == LOG_MODE_PROGRAMMER else TEXT_LOG_PATH

    def _format_current_log_line(self, line: str) -> str:
        if self.log_mode_var.get() == LOG_MODE_PROGRAMMER:
            return self._format_audit_line(line)
        return line

    def _mark_current_log_position(self) -> None:
        log_path = self._current_log_path()
        self.audit_log_position = log_path.stat().st_size if log_path.exists() else 0

    def _format_audit_line(self, line: str) -> str:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return line

        timestamp = event.get("timestamp", "")
        event_type = event.get("event_type", "")
        payload = event.get("payload", {})
        if event_type in {"automation_step", "demo_step"}:
            step = payload.get("step", "")
            status = payload.get("status", "")
            attempt = payload.get("attempt", "")
            detail = payload.get("detail", "")
            attempt_text = f" / 第 {attempt} 次" if attempt else ""
            return f"[{timestamp}] {step} / {status}{attempt_text} / {detail}"
        if event_type in {
            "automation_run_started",
            "automation_run_finished",
            "demo_run_started",
            "demo_run_finished",
            "run_started",
            "run_finished",
            "run_failed",
        }:
            detail = payload.get("detail") or payload.get("reason") or payload.get("clock_url") or ""
            status = payload.get("status", "")
            return f"[{timestamp}] {event_type} / {status} / {detail}"
        return f"[{timestamp}] {event_type} / {payload}"

    def _poll_audit_log(self) -> None:
        log_path = self._current_log_path()
        if not log_path.exists():
            return

        size = log_path.stat().st_size
        if size < self.audit_log_position:
            self.audit_log_position = 0
        if size == self.audit_log_position:
            return

        with log_path.open("r", encoding="utf-8") as file:
            file.seek(self.audit_log_position)
            lines = file.readlines()
            self.audit_log_position = file.tell()

        for line in lines:
            if line.strip():
                self._append_log(self._format_current_log_line(line))

    def _validated(self) -> bool:
        required = [
            ("系统地址", self.clock_url_var.get()),
            ("工号", self.username_var.get()),
            ("密码", self.password_var.get()),
            ("问题描述", self.issue_var.get()),
            ("是否解决", self.solved_var.get()),
            ("明日安排", self.tomorrow_var.get()),
        ]
        missing = [name for name, value in required if not value.strip()]
        if missing:
            messagebox.showwarning("信息不完整", "请填写：" + "、".join(missing))
            return False

        try:
            self._parse_schedule_time(self.scheduler_run_at_var.get())
        except ValueError as exc:
            messagebox.showwarning("自动执行时间无效", str(exc))
            return False

        return True

    def _parse_schedule_time(self, value: str) -> tuple[int, int]:
        parts = value.strip().split(":")
        if len(parts) != 2:
            raise ValueError("自动执行时间必须是 HH:MM，例如 18:00。")
        try:
            hour = int(parts[0])
            minute = int(parts[1])
        except ValueError as exc:
            raise ValueError("自动执行时间必须是数字格式，例如 18:00。") from exc
        if hour < 0 or hour > 23 or minute < 0 or minute > 59:
            raise ValueError("自动执行时间必须在 00:00 到 23:59 之间。")
        return hour, minute

    def _save_config(self) -> bool:
        if not self._validated():
            return False

        data = self._load_raw_config()
        data["clock_url"] = self.clock_url_var.get().strip()
        data["headless"] = bool(self.headless_var.get())

        login = data.setdefault("login", {})
        login["enabled"] = True
        login["username"] = self.username_var.get().strip()
        login["password"] = self.password_var.get()
        login.setdefault("username_selector", "input[placeholder*='工号'], input[type='text']")
        login.setdefault("password_selector", "input[type='password']")
        login.setdefault("captcha_image_selector", "img[alt*='验证码'], img[title*='更换'], img[src^='data:image']")
        login.setdefault("captcha_input_selector", "input[placeholder*='验证码']")
        login.setdefault("submit_selector", "button[type='submit']")
        login.setdefault("max_captcha_retries", 8)

        worklog = data.setdefault("worklog", {})
        worklog["enabled"] = True
        worklog.setdefault("module_text", "工作日志")
        worklog.setdefault("add_text", "新增日志")
        worklog.setdefault("textarea_selector", "textarea")
        worklog.setdefault("submit_text", "提交")
        worklog.setdefault("submit_selector", "button")
        worklog["issue_description"] = self.issue_var.get().strip()
        worklog["solved"] = self.solved_var.get().strip()
        worklog["tomorrow_plan"] = self.tomorrow_var.get().strip()

        gui = data.setdefault("gui", {})
        gui["close_browser_on_finish"] = bool(self.close_browser_on_finish_var.get())
        gui["auto_submit_worklog"] = bool(self.auto_submit_worklog_var.get())
        gui["action_delay_ms"] = min(5000, max(200, int(self.action_delay_var.get())))
        gui["auto_retry_on_failure"] = bool(self.auto_retry_var.get())
        gui["max_full_retries"] = min(10, max(1, int(self.max_retries_var.get())))
        gui["browser_channel"] = str(self.use_system_browser_var.get())
        gui["icon_style"] = str(self.icon_style_var.get())
        gui["minimize_to_tray"] = bool(self.minimize_to_tray_var.get())

        scheduler = data.setdefault("scheduler", {})
        scheduler["enabled"] = bool(self.scheduler_enabled_var.get())
        scheduler["run_at"] = self.scheduler_run_at_var.get().strip()
        scheduler["time_source"] = self.scheduler_time_source_var.get()
        scheduler["run_once_per_day"] = bool(self.scheduler_once_var.get())

        pet = data.setdefault("pet", {})
        pet["enabled"] = bool(self.pet_enabled_var.get())
        pet["minimize_to_pet"] = bool(self.minimize_to_pet_var.get())
        pet["scale"] = min(300, max(30, int(self.pet_scale_var.get())))
        pet["animation_interval_ms"] = min(2000, max(30, int(self.pet_animation_interval_var.get())))
        pet["show_status_bubble"] = bool(self.pet_status_bubble_var.get())
        pet["opacity"] = min(100, max(20, int(self.pet_opacity_var.get())))

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with self.config_path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")

        self.raw_config = data
        self.status_var.set(f"配置已保存：{self.config_path}")
        self._append_log(f"配置已保存：{self.config_path}")
        return True

    def _save_and_run(self) -> None:
        if self.is_running:
            messagebox.showinfo("正在运行", "自动化正在执行中，请等待完成。")
            return
        if not self._save_config():
            return

        if self.auto_close_job is not None:
            self.after_cancel(self.auto_close_job)
            self.auto_close_job = None

        self.is_running = True
        self._cancel_event.clear()
        self.run_button.configure(state=tk.DISABLED)
        self.demo_button.configure(state=tk.DISABLED)
        self.settings_button.configure(state=tk.DISABLED)
        self.save_button.configure(state=tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL)
        self.status_var.set("正在启动浏览器并执行自动填写...")
        self._append_log("开始执行自动填写。运行过程中可点击「停止」中断。")
        self._mark_current_log_position()
        threading.Thread(target=self._run_automation, daemon=True).start()

    def _save_and_run_demo(self) -> None:
        if self.is_running:
            messagebox.showinfo("正在运行", "自动化正在执行中，请等待完成。")
            return
        if not self._save_config():
            return

        if self.auto_close_job is not None:
            self.after_cancel(self.auto_close_job)
            self.auto_close_job = None

        self.is_running = True
        self._cancel_event.clear()
        self.run_button.configure(state=tk.DISABLED)
        self.demo_button.configure(state=tk.DISABLED)
        self.settings_button.configure(state=tk.DISABLED)
        self.save_button.configure(state=tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL)
        self.status_var.set("正在启动本地前台演示...")
        self._append_log("开始本地前台演示。会打开一个模拟 OA 页面，不会访问真实系统。")
        self._mark_current_log_position()
        threading.Thread(target=self._run_demo_automation, daemon=True).start()

    def _run_demo_automation(self) -> None:
        try:
            result = run_frontend_demo_flow(load_config(self.config_path))
            self.status_queue.put(f"前台演示完成：{result.status.value} / {result.detail}")
        except Exception as exc:
            self.status_queue.put(f"前台演示失败：{exc}")
        finally:
            self.status_queue.put("__DONE__")

    def _run_automation(self) -> None:
        try:
            max_retries = 1 if not self.auto_retry_var.get() else max(1, self.max_retries_var.get())
            for attempt in range(1, max_retries + 1):
                if self._cancel_event.is_set():
                    self.status_queue.put("已手动停止自动化。")
                    return
                if attempt > 1:
                    self.status_queue.put(f"第 {attempt}/{max_retries} 次重试...")
                result = run_browser_flow(load_config(self.config_path), cancel_event=self._cancel_event)
                summary = result.step_summary()
                failed = summary.get("failed", 0) + summary.get("exhausted", 0)
                if result.status.value in ("success", "already_done"):
                    self.status_queue.put(
                        f"执行完成：{result.status.value} / {result.detail} / 步骤 {len(result.steps)}，失败 {failed}"
                    )
                    return
                if attempt < max_retries:
                    self.status_queue.put(f"本次未成功（{result.detail}），3秒后自动重试...")
                    import time
                    for _ in range(6):
                        if self._cancel_event.is_set():
                            self.status_queue.put("已手动停止自动化。")
                            return
                        time.sleep(0.5)
            self.status_queue.put(f"执行完成：{result.status.value} / {result.detail} / 已重试 {max_retries} 次")
        except Exception as exc:
            self.status_queue.put(f"执行失败：{exc}")
        finally:
            self.status_queue.put("__DONE__")

    def _poll_status(self) -> None:
        self._poll_audit_log()
        try:
            while True:
                message = self.status_queue.get_nowait()
                if message == "__DONE__":
                    self.is_running = False
                    self.run_button.configure(state=tk.NORMAL)
                    self.demo_button.configure(state=tk.NORMAL)
                    self.settings_button.configure(state=tk.NORMAL)
                    self.save_button.configure(state=tk.NORMAL)
                    self.stop_button.configure(state=tk.DISABLED)
                    self._handle_run_done()
                else:
                    self.status_var.set(message)
                    self._set_pet_status(message)
                    self._append_log(message)
        except queue.Empty:
            pass
        self.status_poll_job = self.after(200, self._poll_status)

    def _poll_scheduler(self) -> None:
        try:
            self._refresh_scheduler_status()
        finally:
            self.scheduler_poll_job = self.after(5000, self._poll_scheduler)

    def _refresh_scheduler_status(self) -> None:
        if not self.scheduler_enabled_var.get():
            self.scheduler_status_var.set("自动执行未启用")
            self._set_pet_status("待机中")
            return

        current = get_current_time(self.scheduler_time_source_var.get())
        now = current.value
        try:
            countdown = format_countdown(seconds_until_run(now, self.scheduler_run_at_var.get()))
        except ValueError:
            self.scheduler_status_var.set("自动执行时间格式无效，请在设置中使用 HH:MM。")
            self._set_pet_status("时间设置无效")
            return
        status = f"自动执行已启用：{self.scheduler_run_at_var.get()} / {current.detail} / 距离下次执行 {countdown}"
        self.scheduler_status_var.set(status)
        self._set_pet_status(f"待机：{countdown}")

        if self.is_running or not should_run_now(now, self.scheduler_run_at_var.get()):
            return

        run_date = today_key(now)
        if self.scheduler_once_var.get() and self.last_auto_run_date == run_date:
            return

        self.last_auto_run_date = run_date
        self._append_log(f"到达自动执行时间：{self.scheduler_run_at_var.get()}，开始自动填写。")
        self._set_pet_status("到点执行中")
        self._save_and_run()

    def _stop_automation(self) -> None:
        self._cancel_event.set()
        self.status_queue.put("正在停止自动化...")

    def _handle_run_done(self) -> None:
        self._append_log("执行完成，界面保持打开。")
        self._set_pet_status("执行完成")

    def _set_pet_status(self, message: str) -> None:
        short = message[:24] if len(message) > 24 else message
        if self.pet_window is not None and self.pet_window.winfo_exists():
            self.pet_window.set_status(short)
        if hasattr(self, "_sidebar_status_label"):
            self._sidebar_status_label.configure(text=short or "待运行")

    def _show_pet(self) -> None:
        if not self.pet_enabled_var.get():
            return
        if self.pet_window is not None and self.pet_window.winfo_exists():
            self.pet_window.destroy()
        self.pet_window = PetWindow(
            self,
            on_restore=self._restore_from_pet,
            on_run_now=self._save_and_run,
            on_exit=self._exit_from_pet,
            options=self._pet_window_options(),
        )
        self.pet_window.deiconify()
        self._set_pet_status(self.scheduler_status_var.get() if self.scheduler_enabled_var.get() else "待机中")
        self.withdraw()

    def _pet_window_options(self) -> PetWindowOptions:
        return PetWindowOptions(
            scale=min(300, max(30, int(self.pet_scale_var.get()))),
            animation_interval_ms=min(2000, max(30, int(self.pet_animation_interval_var.get()))),
            show_status_bubble=bool(self.pet_status_bubble_var.get()),
            opacity=min(100, max(20, int(self.pet_opacity_var.get()))),
        )

    def _restore_from_pet(self) -> None:
        self.deiconify()
        self.lift()
        if self.pet_window is not None and self.pet_window.winfo_exists():
            self.pet_window.withdraw()

    def _exit_from_pet(self) -> None:
        if self.is_running:
            messagebox.showinfo("正在运行", "自动化执行过程中不会退出，请等待执行完成。")
            return
        self._destroy_safely()

    def _destroy_safely(self) -> None:
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        for job_name in ("auto_close_job", "status_poll_job", "scheduler_poll_job"):
            job = getattr(self, job_name)
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, job_name, None)
        self.destroy()

    def _apply_icon(self) -> None:
        style = str(self.raw_config.get("gui", {}).get("icon_style", "default"))
        assets_dir = Path(__file__).resolve().parent / "assets"
        if not assets_dir.is_dir():
            assets_dir = Path(os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]) / "assets"
        if style == "nolosemoney":
            ico = assets_dir / "NoLoseMoney_alt.ico"
        else:
            ico = assets_dir / "NoLoseMoney.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except tk.TclError:
                pass
        self._icon_ico_path = ico

    def _on_close_request(self) -> None:
        if self.minimize_to_tray_var.get():
            self._minimize_to_tray()
            return
        if self.pet_enabled_var.get() and self.minimize_to_pet_var.get():
            self._show_pet()
            return
        if self.is_running:
            messagebox.showinfo("正在运行", "自动化执行过程中窗口不会关闭，请等待执行完成。")
            return
        if self.auto_close_job is not None:
            self.after_cancel(self.auto_close_job)
            self.auto_close_job = None
        self._destroy_safely()

    def _minimize_to_tray(self) -> None:
        """Hide window and show system tray icon."""
        try:
            import pystray
            from PIL import Image as PilImage
        except ImportError:
            messagebox.showwarning("缺少依赖", "系统托盘功能需要 pystray 和 Pillow。\n请执行: pip install pystray")
            return

        self.withdraw()

        ico_path = getattr(self, "_icon_ico_path", None)
        if ico_path and ico_path.exists():
            tray_image = PilImage.open(str(ico_path))
        else:
            tray_image = PilImage.new("RGB", (64, 64), (30, 30, 30))

        def on_restore(icon, item):
            icon.stop()
            self._tray_icon = None
            self.after(0, self._restore_from_tray)

        def on_exit(icon, item):
            icon.stop()
            self._tray_icon = None
            self.after(0, self._destroy_safely)

        menu = pystray.Menu(
            pystray.MenuItem("打开主窗口", on_restore, default=True),
            pystray.MenuItem("退出", on_exit),
        )

        self._tray_icon = pystray.Icon(
            "NoLoseMoney",
            tray_image,
            "No Lose Money",
            menu,
        )
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def _restore_from_tray(self) -> None:
        self.deiconify()
        self.lift()

    def _on_window_unmap(self, event: tk.Event) -> None:
        if event.widget is self and self.state() == "iconic" and self.pet_enabled_var.get() and self.minimize_to_pet_var.get():
            self.after(50, self._show_pet)


def main() -> None:
    app = AppGui()
    app.mainloop()


if __name__ == "__main__":
    main()