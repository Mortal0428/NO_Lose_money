from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from no_lose.config import PROJECT_ROOT


LOG_PATH = PROJECT_ROOT / "logs" / "runs.jsonl"


def write_event(event_type: str, payload: dict[str, Any] | None = None) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "event_type": event_type,
        "payload": payload or {},
    }
    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")