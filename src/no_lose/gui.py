from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from no_lose.audit_log import LOG_PATH
from no_lose.browser_flow import run_browser_flow
from no_lose.config import DEFAULT_CONFIG_PATH, EXAMPLE_CONFIG_PATH, load_config


LOG_TEMPLATE = "问题描述：{issue}\n是否解决：{solved}\n明日安排：{tomorrow}"
CLOSE_MODE_MANUAL = "manual"
CLOSE_MODE_AUTO = "auto"


class AppGui(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("no_lose 自动日志助手")
        self.geometry("1180x680")
        self.minsize(980, 600)

        self.config_path = DEFAULT_CONFIG_PATH
        self.status_queue: queue.Queue[str] = queue.Queue()
        self.is_running = False
        self.audit_log_position = 0
        self.auto_close_job: str | None = None
        self.raw_config = self._load_raw_config()

        self._build_vars()
        self._build_ui()
        self._load_vars_from_config()
        self.protocol("WM_DELETE_WINDOW", self._on_close_request)
        self.after(200, self._poll_status)

    def _load_raw_config(self) -> dict[str, Any]:
        path = self.config_path if self.config_path.exists() else EXAMPLE_CONFIG_PATH
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _build_vars(self) -> None:
        login = self.raw_config.get("login", {})
        worklog = self.raw_config.get("worklog", {})
        gui = self.raw_config.get("gui", {})
        self.clock_url_var = tk.StringVar(value=str(self.raw_config.get("clock_url", "")))
        self.username_var = tk.StringVar(value=str(login.get("username", "")))
        self.password_var = tk.StringVar(value=str(login.get("password", "")))
        self.issue_var = tk.StringVar(value=str(worklog.get("issue_description", "")))
        self.solved_var = tk.StringVar(value=str(worklog.get("solved", "是")))
        self.tomorrow_var = tk.StringVar(value=str(worklog.get("tomorrow_plan", "")))
        self.headless_var = tk.BooleanVar(value=bool(self.raw_config.get("headless", False)))
        self.close_mode_var = tk.StringVar(value=str(gui.get("close_mode", CLOSE_MODE_MANUAL)))
        self.auto_close_seconds_var = tk.StringVar(value=str(gui.get("auto_close_seconds", 8)))
        self.status_var = tk.StringVar(value="待运行")

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=20)
        root.pack(fill=tk.BOTH, expand=True)

        layout = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        layout.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(layout)
        right = ttk.Frame(layout)
        layout.add(left, weight=3)
        layout.add(right, weight=2)

        title = ttk.Label(left, text="no_lose 自动日志助手", font=("Microsoft YaHei UI", 18, "bold"))
        title.pack(anchor=tk.W)
        subtitle = ttk.Label(left, text="填写账号、密码和日志内容后启动自动化。流程只填写日志，不会点击提交。")
        subtitle.pack(anchor=tk.W, pady=(6, 18))

        form = ttk.Frame(left)
        form.pack(fill=tk.X)
        form.columnconfigure(1, weight=1)

        self._add_entry(form, 0, "系统地址", self.clock_url_var)
        self._add_entry(form, 1, "工号", self.username_var)
        self._add_entry(form, 2, "密码", self.password_var, show="*")
        self._add_entry(form, 3, "问题描述", self.issue_var)
        self._add_entry(form, 4, "是否解决", self.solved_var)
        self._add_entry(form, 5, "明日安排", self.tomorrow_var)

        options = ttk.LabelFrame(left, text="运行选项", padding=12)
        options.pack(fill=tk.X, pady=(12, 8))
        ttk.Checkbutton(options, text="无头模式（后台运行，不显示浏览器）", variable=self.headless_var).grid(
            row=0,
            column=0,
            columnspan=3,
            sticky=tk.W,
        )
        ttk.Radiobutton(
            options,
            text="执行完成后手动关闭窗口",
            variable=self.close_mode_var,
            value=CLOSE_MODE_MANUAL,
        ).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(8, 0))
        ttk.Radiobutton(
            options,
            text="执行完成后自动关闭窗口",
            variable=self.close_mode_var,
            value=CLOSE_MODE_AUTO,
        ).grid(row=2, column=0, sticky=tk.W, pady=(6, 0))
        ttk.Label(options, text="延迟秒数").grid(row=2, column=1, sticky=tk.W, padx=(12, 6), pady=(6, 0))
        ttk.Entry(options, textvariable=self.auto_close_seconds_var, width=8).grid(row=2, column=2, sticky=tk.W, pady=(6, 0))

        preview_frame = ttk.LabelFrame(left, text="日志预览", padding=12)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 12))
        self.preview = tk.Text(preview_frame, height=7, wrap=tk.WORD)
        self.preview.pack(fill=tk.BOTH, expand=True)
        self.preview.configure(state=tk.DISABLED)

        for var in [self.issue_var, self.solved_var, self.tomorrow_var]:
            var.trace_add("write", lambda *_: self._refresh_preview())
        self._refresh_preview()

        actions = ttk.Frame(left)
        actions.pack(fill=tk.X)
        self.save_button = ttk.Button(actions, text="保存配置", command=self._save_config)
        self.save_button.pack(side=tk.LEFT)
        self.run_button = ttk.Button(actions, text="保存并开始自动填写", command=self._save_and_run)
        self.run_button.pack(side=tk.LEFT, padx=(10, 0))
        self.close_button = ttk.Button(actions, text="关闭窗口", command=self._on_close_request)
        self.close_button.pack(side=tk.LEFT, padx=(10, 0))

        status_box = ttk.LabelFrame(left, text="状态", padding=12)
        status_box.pack(fill=tk.X, pady=(14, 0))
        ttk.Label(status_box, textvariable=self.status_var, wraplength=640).pack(anchor=tk.W)

        log_frame = ttk.LabelFrame(right, text="执行日志", padding=12)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=(18, 0))
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, wrap=tk.WORD, height=24, state=tk.DISABLED)
        self.log_text.grid(row=0, column=0, sticky=tk.NSEW)
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky=tk.NS)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        log_actions = ttk.Frame(log_frame)
        log_actions.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=(10, 0))
        ttk.Button(log_actions, text="清空显示", command=self._clear_log_view).pack(side=tk.LEFT)
        ttk.Button(log_actions, text="重新读取日志", command=self._reload_log_view).pack(side=tk.LEFT, padx=(8, 0))

    def _add_entry(self, parent: ttk.Frame, row: int, label: str, variable: tk.StringVar, show: str | None = None) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=7, padx=(0, 12))
        entry = ttk.Entry(parent, textvariable=variable, show=show or "")
        entry.grid(row=row, column=1, sticky=tk.EW, pady=7)

    def _load_vars_from_config(self) -> None:
        self._refresh_preview()
        self._reload_log_view()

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
        if not LOG_PATH.exists():
            self.audit_log_position = 0
            self._append_log("暂无运行日志。")
            return

        content = LOG_PATH.read_text(encoding="utf-8")
        lines = content.splitlines()[-120:]
        for line in lines:
            self._append_log(self._format_audit_line(line))
        self.audit_log_position = LOG_PATH.stat().st_size

    def _format_audit_line(self, line: str) -> str:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return line

        timestamp = event.get("timestamp", "")
        event_type = event.get("event_type", "")
        payload = event.get("payload", {})
        if event_type == "automation_step":
            step = payload.get("step", "")
            status = payload.get("status", "")
            attempt = payload.get("attempt", "")
            detail = payload.get("detail", "")
            return f"[{timestamp}] {step} / {status} / 第 {attempt} 次 / {detail}"
        if event_type in {"automation_run_started", "automation_run_finished", "run_started", "run_finished", "run_failed"}:
            detail = payload.get("detail") or payload.get("reason") or payload.get("clock_url") or ""
            status = payload.get("status", "")
            return f"[{timestamp}] {event_type} / {status} / {detail}"
        return f"[{timestamp}] {event_type} / {payload}"

    def _poll_audit_log(self) -> None:
        if not LOG_PATH.exists():
            return

        size = LOG_PATH.stat().st_size
        if size < self.audit_log_position:
            self.audit_log_position = 0
        if size == self.audit_log_position:
            return

        with LOG_PATH.open("r", encoding="utf-8") as file:
            file.seek(self.audit_log_position)
            lines = file.readlines()
            self.audit_log_position = file.tell()

        for line in lines:
            if line.strip():
                self._append_log(self._format_audit_line(line))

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

        if self.close_mode_var.get() == CLOSE_MODE_AUTO:
            try:
                seconds = self._auto_close_seconds()
            except ValueError:
                messagebox.showwarning("关闭设置无效", "自动关闭延迟秒数必须是整数。")
                return False
            if seconds < 1:
                messagebox.showwarning("关闭设置无效", "自动关闭延迟秒数不能小于 1。")
                return False

        return True

    def _auto_close_seconds(self) -> int:
        raw_seconds = self.auto_close_seconds_var.get().strip()
        return int(raw_seconds) if raw_seconds else 8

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
        worklog["issue_description"] = self.issue_var.get().strip()
        worklog["solved"] = self.solved_var.get().strip()
        worklog["tomorrow_plan"] = self.tomorrow_var.get().strip()

        gui = data.setdefault("gui", {})
        gui["close_mode"] = self.close_mode_var.get()
        gui["auto_close_seconds"] = self._auto_close_seconds()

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
        self.run_button.configure(state=tk.DISABLED)
        self.save_button.configure(state=tk.DISABLED)
        self.status_var.set("正在启动浏览器并执行自动填写...")
        self._append_log("开始执行自动填写。运行过程中窗口不会关闭。")
        if LOG_PATH.exists():
            self.audit_log_position = LOG_PATH.stat().st_size
        threading.Thread(target=self._run_automation, daemon=True).start()

    def _run_automation(self) -> None:
        try:
            result = run_browser_flow(load_config(self.config_path))
            summary = result.step_summary()
            failed = summary.get("failed", 0) + summary.get("exhausted", 0)
            recovered = summary.get("recovered", 0)
            self.status_queue.put(
                f"执行完成：{result.status.value} / {result.detail} / 步骤 {len(result.steps)}，恢复 {recovered}，失败 {failed}"
            )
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
                    self.save_button.configure(state=tk.NORMAL)
                    self._handle_run_done()
                else:
                    self.status_var.set(message)
                    self._append_log(message)
        except queue.Empty:
            pass
        self.after(200, self._poll_status)

    def _handle_run_done(self) -> None:
        if self.close_mode_var.get() != CLOSE_MODE_AUTO:
            self._append_log("执行完成，当前设置为手动关闭窗口。")
            return

        seconds = max(1, self._auto_close_seconds())
        self._append_log(f"执行完成，窗口将在 {seconds} 秒后自动关闭。")
        self.auto_close_job = self.after(seconds * 1000, self.destroy)

    def _on_close_request(self) -> None:
        if self.is_running:
            messagebox.showinfo("正在运行", "自动化执行过程中窗口不会关闭，请等待执行完成。")
            return
        if self.auto_close_job is not None:
            self.after_cancel(self.auto_close_job)
            self.auto_close_job = None
        self.destroy()


def main() -> None:
    app = AppGui()
    app.mainloop()


if __name__ == "__main__":
    main()