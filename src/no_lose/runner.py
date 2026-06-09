from __future__ import annotations

import sys
from pathlib import Path

from no_lose.audit_log import write_event
from no_lose.browser_flow import ClockStatus, run_browser_flow
from no_lose.config import load_config
from no_lose.notifier import Notice, notify_once, repeat_notify


def main() -> int:
    config_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    config = load_config(config_path)

    write_event("run_started", {"clock_url": config.clock_url, "clock_out_time": config.clock_out_time})
    notify_once(
        Notice("no_lose 已启动", "正在打开下班打卡页面，请留意浏览器窗口。"),
        sound=config.notifications.sound,
    )

    try:
        result = run_browser_flow(config)
    except Exception as exc:
        write_event("run_failed", {"reason": str(exc)})
        repeat_notify(
            Notice("no_lose 执行失败", f"打卡助手遇到异常：{exc}"),
            interval_seconds=config.notifications.repeat_interval_seconds,
            max_repeat_count=config.notifications.max_repeat_count,
            sound=config.notifications.sound,
        )
        return 1

    write_event(
        "run_finished",
        {
            "status": result.status.value,
            "detail": result.detail,
            "step_count": len(result.steps),
            "step_summary": result.step_summary(),
        },
    )

    if result.status in {ClockStatus.SUCCESS, ClockStatus.ALREADY_DONE}:
        notify_once(Notice("no_lose 打卡状态正常", result.detail), sound=config.notifications.sound)
        return 0

    if result.status == ClockStatus.LOGIN_REQUIRED:
        repeat_notify(
            Notice("no_lose 需要登录", "打卡页面需要登录，请立即处理，避免漏打卡。"),
            interval_seconds=config.notifications.repeat_interval_seconds,
            max_repeat_count=config.notifications.max_repeat_count,
            sound=config.notifications.sound,
        )
        return 2

    repeat_notify(
        Notice("no_lose 需要人工确认", f"{result.detail}。请完成验证码/确认按钮/最终提交。"),
        interval_seconds=config.notifications.repeat_interval_seconds,
        max_repeat_count=config.notifications.max_repeat_count,
        sound=config.notifications.sound,
    )
    return 3


if __name__ == "__main__":
    raise SystemExit(main())