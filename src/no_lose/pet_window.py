from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageTk


ASSET_DIR = Path(__file__).resolve().parent / "assets" / "aemeath-mini"
SPRITESHEET_PATH = ASSET_DIR / "spritesheet.webp"
TRANSPARENT_COLOR = "#00ff7f"
FRAME_WIDTH = 192
FRAME_HEIGHT = 208
FRAME_COLUMNS = 8
DEFAULT_ANIMATION_INTERVAL_MS = 180


@dataclass(frozen=True)
class AnimationSpec:
    row: int
    frames: int = FRAME_COLUMNS


@dataclass(frozen=True)
class PetWindowOptions:
    scale: int = 100
    animation_interval_ms: int = DEFAULT_ANIMATION_INTERVAL_MS
    show_status_bubble: bool = False
    opacity: int = 100


ANIMATIONS: dict[str, AnimationSpec] = {
    "idle": AnimationSpec(0),
    "running-right": AnimationSpec(1),
    "running-left": AnimationSpec(2),
    "waving": AnimationSpec(3),
    "jumping": AnimationSpec(4),
    "failed": AnimationSpec(5),
    "waiting": AnimationSpec(6),
    "running": AnimationSpec(7),
    "review": AnimationSpec(8),
}


class PetWindow(tk.Toplevel):
    def __init__(
        self,
        master: tk.Tk,
        *,
        on_restore: Callable[[], None],
        on_run_now: Callable[[], None],
        on_exit: Callable[[], None],
        options: PetWindowOptions | None = None,
    ) -> None:
        super().__init__(master)
        self.options = options or PetWindowOptions()
        self.on_restore = on_restore
        self.on_run_now = on_run_now
        self.on_exit = on_exit
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.animation_name = ""
        self.frame_index = 0
        self.animation_job: str | None = None
        self.status_message = "待机中"
        self.pet_width = max(96, int(FRAME_WIDTH * self.options.scale / 100))
        self.pet_height = max(104, int(FRAME_HEIGHT * self.options.scale / 100))
        self.frames = self._load_frames()

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.attributes("-alpha", max(0.35, min(1.0, self.options.opacity / 100)))
        self.configure(bg=TRANSPARENT_COLOR)
        self._apply_geometry()

        self.container = tk.Frame(self, bd=0, highlightthickness=0, bg=TRANSPARENT_COLOR)
        self.container.pack(fill=tk.BOTH, expand=True)
        self.avatar = tk.Label(self.container, bd=0, highlightthickness=0, bg=TRANSPARENT_COLOR)
        self.avatar.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)
        self.status_label = tk.Label(
            self.container,
            text=self.status_message,
            anchor=tk.CENTER,
            justify=tk.CENTER,
            wraplength=180,
            bg="#eef3f8",
            fg="#1f2937",
            font=("Microsoft YaHei UI", 9),
            padx=14,
            pady=10,
        )
        if self.options.show_status_bubble:
            self.status_label.pack(side=tk.LEFT, padx=(8, 0))

        self.menu = tk.Menu(self, tearoff=False)
        self.menu.add_command(label="打开主界面", command=self._restore)
        self.menu.add_command(label="立即执行", command=self._run_now)
        self.menu.add_separator()
        self.menu.add_command(label="退出", command=self._exit)

        for widget in (self, self.container, self.avatar, self.status_label):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag)
            widget.bind("<ButtonRelease-1>", self._stop_drag)
            widget.bind("<Double-Button-1>", lambda _event: self._restore())
            widget.bind("<Button-3>", self._show_menu)

        self._play("idle")
        self._tick()

    def update_options(self, options: PetWindowOptions) -> None:
        old_scale = (self.pet_width, self.pet_height)
        self.options = options
        new_width = max(96, int(FRAME_WIDTH * options.scale / 100))
        new_height = max(104, int(FRAME_HEIGHT * options.scale / 100))
        scale_changed = (new_width, new_height) != old_scale
        self.pet_width = new_width
        self.pet_height = new_height
        self.attributes("-alpha", max(0.35, min(1.0, options.opacity / 100)))
        if scale_changed:
            self.frames = self._load_frames()
            self.animation_name = ""
        if options.show_status_bubble and not self.status_label.winfo_ismapped():
            self.status_label.pack(side=tk.LEFT, padx=(8, 0))
        elif not options.show_status_bubble and self.status_label.winfo_ismapped():
            self.status_label.pack_forget()
        self._apply_geometry()
        self._restart_tick()

    def set_status(self, message: str) -> None:
        self.status_message = message
        self.status_label.configure(text=message)
        text = message.lower()
        if any(keyword in message for keyword in ["执行中", "开始", "启动", "正在"]):
            self._play("running")
            return
        if any(keyword in message for keyword in ["完成", "成功"]):
            self._play("review")
            return
        if any(keyword in message for keyword in ["失败", "无效", "错误"]):
            self._play("failed")
            return
        if any(keyword in message for keyword in ["待机", "距离", "自动执行已启用"]) or "waiting" in text:
            self._play("waiting")
            return
        self._play("idle")

    def destroy(self) -> None:
        if self.animation_job is not None:
            try:
                self.after_cancel(self.animation_job)
            except tk.TclError:
                pass
            self.animation_job = None
        super().destroy()

    def _apply_geometry(self) -> None:
        bubble_width = 220 if self.options.show_status_bubble else 0
        width = self.pet_width + bubble_width
        height = max(self.pet_height, 88 if self.options.show_status_bubble else self.pet_height)
        self.geometry(f"{width}x{height}+1180+620")

    def _load_frames(self) -> dict[str, list[ImageTk.PhotoImage]]:
        spritesheet = Image.open(SPRITESHEET_PATH).convert("RGBA")
        frames: dict[str, list[ImageTk.PhotoImage]] = {}
        for name, spec in ANIMATIONS.items():
            row_frames: list[ImageTk.PhotoImage] = []
            top = spec.row * FRAME_HEIGHT
            for column in range(spec.frames):
                left = column * FRAME_WIDTH
                frame = spritesheet.crop((left, top, left + FRAME_WIDTH, top + FRAME_HEIGHT))
                if frame.getbbox() is None:
                    continue
                if self.pet_width != FRAME_WIDTH or self.pet_height != FRAME_HEIGHT:
                    frame = frame.resize((self.pet_width, self.pet_height), Image.Resampling.NEAREST)
                row_frames.append(ImageTk.PhotoImage(frame))
            frames[name] = row_frames or frames.get("idle", [])
        return frames

    def _play(self, animation_name: str) -> None:
        if animation_name == self.animation_name:
            return
        if animation_name not in self.frames or not self.frames[animation_name]:
            animation_name = "idle"
        self.animation_name = animation_name
        self.frame_index = 0

    def _tick(self) -> None:
        try:
            if not self.winfo_exists():
                return
            current_frames = self.frames[self.animation_name]
            self.avatar.configure(image=current_frames[self.frame_index])
            self.frame_index = (self.frame_index + 1) % len(current_frames)
            self.animation_job = self.after(self.options.animation_interval_ms, self._tick)
        except Exception:
            pass

    def _restart_tick(self) -> None:
        if self.animation_job is not None:
            try:
                self.after_cancel(self.animation_job)
            except Exception:
                pass
            self.animation_job = None
        self._tick()

    def _start_drag(self, event: tk.Event) -> None:
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        self._play("running-right")

    def _drag(self, event: tk.Event) -> None:
        delta_x = event.x - self.drag_start_x
        animation = "running-right" if delta_x >= 0 else "running-left"
        self._play(animation)
        x = self.winfo_x() + delta_x
        y = self.winfo_y() + event.y - self.drag_start_y
        self.geometry(f"+{x}+{y}")

    def _stop_drag(self, _event: tk.Event) -> None:
        self._play("idle")

    def _restore(self) -> None:
        self._play("waving")
        self.on_restore()

    def _run_now(self) -> None:
        self._play("jumping")
        self.on_run_now()

    def _exit(self) -> None:
        self._play("failed")
        self.on_exit()

    def _show_menu(self, event: tk.Event) -> None:
        try:
            if self.winfo_exists() and self.menu.winfo_exists():
                self.menu.tk_popup(event.x_root, event.y_root)
        except Exception:
            pass
