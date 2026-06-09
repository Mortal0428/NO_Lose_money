from __future__ import annotations

import time
import winsound
from dataclasses import dataclass

try:
    from plyer import notification
except Exception:  # pragma: no cover
    notification = None


@dataclass(frozen=True)
class Notice:
    title: str
    message: str


def notify_once(notice: Notice, sound: bool = True) -> None:
    if notification is not None:
        notification.notify(
            title=notice.title,
            message=notice.message,
            app_name="no_lose",
            timeout=10,
        )
    else:
        print(f"[{notice.title}] {notice.message}")

    if sound:
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)


def repeat_notify(notice: Notice, interval_seconds: int, max_repeat_count: int, sound: bool = True) -> None:
    for _ in range(max_repeat_count):
        notify_once(notice, sound=sound)
        time.sleep(interval_seconds)