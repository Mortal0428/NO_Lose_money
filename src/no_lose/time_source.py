from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen


NETWORK_TIME_URL = "https://www.baidu.com"


@dataclass(frozen=True)
class CurrentTime:
    value: datetime
    source: str
    detail: str


def get_current_time(source: str) -> CurrentTime:
    if source == "network":
        network_time = _try_network_time()
        if network_time is not None:
            return network_time
        local = datetime.now()
        return CurrentTime(local, "system", "联网时间获取失败，已使用系统时间")

    local = datetime.now()
    return CurrentTime(local, "system", "使用系统时间")


def should_run_now(now: datetime, run_at: str, *, window_seconds: int = 60) -> bool:
    target = _parse_run_time(run_at)
    target_at = now.replace(hour=target.hour, minute=target.minute, second=0, microsecond=0)
    delta = abs((now - target_at).total_seconds())
    return delta <= window_seconds


def today_key(now: datetime) -> str:
    return now.strftime("%Y-%m-%d")


def seconds_until_run(now: datetime, run_at: str) -> int:
    target = _parse_run_time(run_at)
    target_at = now.replace(hour=target.hour, minute=target.minute, second=0, microsecond=0)
    if target_at < now:
        target_at = target_at + timedelta(days=1)
    return max(0, int((target_at - now).total_seconds()))


def format_countdown(seconds: int) -> str:
    hours, remainder = divmod(max(0, seconds), 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}小时{minutes}分钟"
    if minutes:
        return f"{minutes}分钟{secs}秒"
    return f"{secs}秒"


def _try_network_time() -> CurrentTime | None:
    try:
        request = Request(NETWORK_TIME_URL, method="HEAD", headers={"User-Agent": "no_lose-time-check"})
        with urlopen(request, timeout=3) as response:
            raw_date = response.headers.get("Date")
        if not raw_date:
            return None
        parsed = parsedate_to_datetime(raw_date)
        local_time = parsed.astimezone().replace(tzinfo=None)
        return CurrentTime(local_time, "network", "使用联网时间")
    except Exception:
        return None


def _parse_run_time(value: str) -> time:
    hour_text, minute_text = value.strip().split(":", 1)
    hour = int(hour_text)
    minute = int(minute_text)
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        raise ValueError("时间必须是 00:00 到 23:59")
    return time(hour=hour, minute=minute)