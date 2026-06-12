from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _get_project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = _get_project_root()
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"
EXAMPLE_CONFIG_PATH = PROJECT_ROOT / "config.example.json"


@dataclass(frozen=True)
class NotificationConfig:
    repeat_interval_seconds: int
    max_repeat_count: int
    sound: bool


@dataclass(frozen=True)
class Selectors:
    success_text: str
    already_done_text: str
    login_required_text: str
    manual_required_text: str
    clock_button_text: str


@dataclass(frozen=True)
class LoginConfig:
    enabled: bool
    username: str
    password: str
    username_selector: str
    password_selector: str
    captcha_image_selector: str
    captcha_input_selector: str
    submit_selector: str
    max_captcha_retries: int


@dataclass(frozen=True)
class WorklogConfig:
    enabled: bool
    module_text: str
    add_text: str
    textarea_selector: str
    submit_text: str
    submit_selector: str
    issue_description: str
    solved: str
    tomorrow_plan: str


@dataclass(frozen=True)
class GuiConfig:
    close_browser_on_finish: bool
    auto_submit_worklog: bool
    action_delay_ms: int
    auto_retry_on_failure: bool
    max_full_retries: int
    browser_channel: str
    icon_style: str
    minimize_to_tray: bool


@dataclass(frozen=True)
class SchedulerConfig:
    enabled: bool
    run_at: str
    time_source: str
    run_once_per_day: bool


@dataclass(frozen=True)
class PetConfig:
    enabled: bool
    minimize_to_pet: bool
    scale: int
    animation_interval_ms: int
    show_status_bubble: bool
    opacity: int


@dataclass(frozen=True)
class AppConfig:
    clock_url: str
    clock_out_time: str
    timeout_seconds: int
    browser_profile_dir: Path
    headless: bool
    selectors: Selectors
    notifications: NotificationConfig
    login: LoginConfig
    worklog: WorklogConfig
    gui: GuiConfig
    scheduler: SchedulerConfig
    pet: PetConfig


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_config(path: Path | None = None) -> AppConfig:
    config_path = path or DEFAULT_CONFIG_PATH
    if not config_path.exists():
        config_path = EXAMPLE_CONFIG_PATH

    try:
        raw = _load_json(config_path)
        if "clock_url" not in raw:
            raise KeyError("clock_url missing in config")
    except Exception:
        raw = {}
        if config_path == DEFAULT_CONFIG_PATH or config_path.name == "config.json":
            try:
                bak_path = config_path.with_name("config.json.bak")
                if config_path.exists():
                    config_path.replace(bak_path)
            except Exception:
                pass
            
            default_config = {
                "clock_url": "http://oa.wytsoft.com/#/login",
                "clock_out_time": "18:00",
                "timeout_seconds": 600,
                "browser_profile_dir": "runtime/browser-profile",
                "headless": False,
                "selectors": {
                    "success_text": "客户档案",
                    "already_done_text": "已打卡",
                    "login_required_text": "登录",
                    "manual_required_text": "验证码",
                    "clock_button_text": "下班打卡"
                },
                "login": {
                    "enabled": True,
                    "username": "10477",
                    "password": "1",
                    "username_selector": "input[placeholder*='工号'], input[type='text']",
                    "password_selector": "input[type='password']",
                    "captcha_image_selector": "img[alt*='验证码'], img[title*='更换'], img[src^='data:image']",
                    "captcha_input_selector": "input[placeholder*='验证码']",
                    "submit_selector": "button[type='submit']",
                    "max_captcha_retries": 8
                },
                "worklog": {
                    "enabled": True,
                    "module_text": "工作日志",
                    "add_text": "新增日志",
                    "textarea_selector": "textarea",
                    "submit_text": "提交",
                    "submit_selector": "button",
                    "issue_description": "余江区人民医院总院实施",
                    "solved": "是",
                    "tomorrow_plan": "余江"
                },
                "notifications": {
                    "repeat_interval_seconds": 30,
                    "max_repeat_count": 20,
                    "sound": True
                },
                "gui": {
                    "close_browser_on_finish": False,
                    "auto_submit_worklog": False,
                    "action_delay_ms": 800,
                    "auto_retry_on_failure": True,
                    "max_full_retries": 3,
                    "browser_channel": "msedge"
                },
                "scheduler": {
                    "enabled": True,
                    "run_at": "18:00",
                    "time_source": "system",
                    "run_once_per_day": True,
                    "exclude_dates": [],
                    "force_work_dates": [],
                    "leave_reasons": {},
                    "workdays": [1, 2, 3, 4, 5]
                },
                "pet": {
                    "enabled": True,
                    "minimize_to_pet": True,
                    "scale": 70,
                    "animation_interval_ms": 320,
                    "show_status_bubble": False,
                    "opacity": 90
                }
            }
            try:
                temp_path = config_path.with_suffix(".tmp")
                with temp_path.open("w", encoding="utf-8") as f:
                    json.dump(default_config, f, ensure_ascii=False, indent=2)
                    f.write("\n")
                temp_path.replace(config_path)
                raw = default_config
            except Exception:
                raw = default_config
        else:
            raw = {"clock_url": "http://oa.wytsoft.com/#/login"}
    selectors = raw.get("selectors", {})
    notifications = raw.get("notifications", {})
    login = raw.get("login", {})
    worklog = raw.get("worklog", {})
    gui = raw.get("gui", {})
    scheduler = raw.get("scheduler", {})
    pet = raw.get("pet", {})

    return AppConfig(
        clock_url=str(raw["clock_url"]),
        clock_out_time=str(raw.get("clock_out_time", "18:00")),
        timeout_seconds=int(raw.get("timeout_seconds", 600)),
        browser_profile_dir=(PROJECT_ROOT / str(raw.get("browser_profile_dir", "runtime/browser-profile"))).resolve(),
        headless=bool(raw.get("headless", False)),
        selectors=Selectors(
            success_text=str(selectors.get("success_text", "打卡成功")),
            already_done_text=str(selectors.get("already_done_text", "已打卡")),
            login_required_text=str(selectors.get("login_required_text", "登录")),
            manual_required_text=str(selectors.get("manual_required_text", "验证码")),
            clock_button_text=str(selectors.get("clock_button_text", "下班打卡")),
        ),
        notifications=NotificationConfig(
            repeat_interval_seconds=int(notifications.get("repeat_interval_seconds", 30)),
            max_repeat_count=int(notifications.get("max_repeat_count", 20)),
            sound=bool(notifications.get("sound", True)),
        ),
        login=LoginConfig(
            enabled=bool(login.get("enabled", False)),
            username=str(login.get("username", "")),
            password=str(login.get("password", "")),
            username_selector=str(login.get("username_selector", "input[placeholder*='工号'], input[type='text']")),
            password_selector=str(login.get("password_selector", "input[type='password']")),
            captcha_image_selector=str(login.get("captcha_image_selector", "img[alt*='验证码'], img[title*='更换'], img[src^='data:image']")),
            captcha_input_selector=str(login.get("captcha_input_selector", "input[placeholder*='验证码']")),
            submit_selector=str(login.get("submit_selector", "button[type='submit']")),
            max_captcha_retries=int(login.get("max_captcha_retries", 5)),
        ),
        worklog=WorklogConfig(
            enabled=bool(worklog.get("enabled", False)),
            module_text=str(worklog.get("module_text", "工作日志")),
            add_text=str(worklog.get("add_text", "新增日志")),
            textarea_selector=str(worklog.get("textarea_selector", "textarea")),
            submit_text=str(worklog.get("submit_text", "提交")),
            submit_selector=str(worklog.get("submit_selector", "button")),
            issue_description=str(worklog.get("issue_description", "")),
            solved=str(worklog.get("solved", "")),
            tomorrow_plan=str(worklog.get("tomorrow_plan", "")),
        ),
        gui=GuiConfig(
            close_browser_on_finish=bool(gui.get("close_browser_on_finish", True)),
            auto_submit_worklog=bool(gui.get("auto_submit_worklog", False)),
            action_delay_ms=int(gui.get("action_delay_ms", 1000)),
            auto_retry_on_failure=bool(gui.get("auto_retry_on_failure", True)),
            max_full_retries=int(gui.get("max_full_retries", 3)),
            browser_channel=str(gui.get("browser_channel", "chromium")),
            icon_style=str(gui.get("icon_style", "default")),
            minimize_to_tray=bool(gui.get("minimize_to_tray", False)),
        ),
        scheduler=SchedulerConfig(
            enabled=bool(scheduler.get("enabled", False)),
            run_at=str(scheduler.get("run_at", raw.get("clock_out_time", "18:00"))),
            time_source=str(scheduler.get("time_source", "system")),
            run_once_per_day=bool(scheduler.get("run_once_per_day", True)),
        ),
        pet=PetConfig(
            enabled=bool(pet.get("enabled", True)),
            minimize_to_pet=bool(pet.get("minimize_to_pet", False)),
            scale=int(pet.get("scale", 100)),
            animation_interval_ms=int(pet.get("animation_interval_ms", 180)),
            show_status_bubble=bool(pet.get("show_status_bubble", False)),
            opacity=int(pet.get("opacity", 100)),
        ),
    )