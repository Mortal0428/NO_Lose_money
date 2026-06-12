"""No Lose Money - Entry point for PyInstaller packaging."""
import sys
import os


def _frozen_base() -> str | None:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return None


def _patch_config_path() -> None:
    """Ensure config.json is loaded from beside the exe, not inside _MEIPASS."""
    base = _frozen_base()
    if base is None:
        return
    cfg = os.path.join(base, "config.json")
    if not os.path.exists(cfg):
        example = os.path.join(base, "config.example.json")
        if os.path.exists(example):
            import shutil
            shutil.copy2(example, cfg)
        else:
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
            import json
            try:
                with open(cfg, "w", encoding="utf-8") as f:
                    json.dump(default_config, f, ensure_ascii=False, indent=2)
            except Exception:
                pass


def main() -> None:
    _patch_config_path()
    if "--legacy" in sys.argv or "--old" in sys.argv:
        from no_lose.gui import main as gui_main
    else:
        from no_lose.gui_v2 import main as gui_main
    gui_main()


if __name__ == "__main__":
    main()