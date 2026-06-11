from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from no_lose.config import PROJECT_ROOT


LOG_PATH = PROJECT_ROOT / "logs" / "runs.jsonl"
TEXT_LOG_PATH = PROJECT_ROOT / "logs" / "runs.txt"

STEP_LABELS = {
    "open_page": "打开系统",
    "login_fill_credentials": "填写账号密码",
    "captcha_read": "读取验证码图片",
    "captcha_ocr": "识别验证码",
    "login_submit": "点击登录",
    "login_verify": "确认登录结果",
    "open_worklog": "进入工作日志",
    "click_add_worklog": "点击新增日志",
    "fill_worklog": "填写工作日志",
    "submit_worklog": "提交工作日志",
    "verify_submitted": "演示-确认已提交",
    "verify_not_submitted": "演示-确认未提交",
    "start_local_demo_server": "启动本地演示",
    "open_demo_page": "演示-打开系统",
    "fill_username": "演示-填写账号",
    "fill_password": "演示-填写密码",
    "read_demo_captcha": "演示-读取验证码",
    "fill_captcha": "演示-填写验证码",
    "submit_login": "演示-点击登录",
    "verify_dashboard": "演示-确认登录结果",
}

STATUS_LABELS = {
    "started": "开始",
    "success": "成功",
    "failed": "失败",
    "recovering": "正在恢复",
    "recovered": "恢复完成",
    "recover_failed": "恢复失败",
    "exhausted": "重试耗尽",
    "already_done": "已完成",
    "manual_required": "需要人工确认",
    "login_required": "需要重新登录",
    "unknown": "未确认",
}


def write_event(event_type: str, payload: dict[str, Any] | None = None) -> None:
    payload = payload or {}
    timestamp = datetime.now().isoformat(timespec="seconds")
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": timestamp,
        "event_type": event_type,
        "payload": payload,
    }
    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")

    text_line = _format_text_event(timestamp, event_type, payload)
    if text_line is None:
        return
    with TEXT_LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(text_line + "\n")


def _format_text_event(timestamp: str, event_type: str, payload: dict[str, Any]) -> str | None:
    if event_type in {"automation_step", "demo_step"}:
        step = str(payload.get("step", ""))
        status = str(payload.get("status", ""))
        detail = str(payload.get("detail", ""))
        return _format_step_line(timestamp, step, status, detail)

    if event_type in {"run_started", "automation_run_started"}:
        return f"[{timestamp}] 开始执行：开始"

    if event_type == "demo_run_started":
        return f"[{timestamp}] 前台演示：开始"

    if event_type in {"run_finished", "automation_run_finished"}:
        return _format_result_line(timestamp, "最终结果", payload)

    if event_type == "demo_run_finished":
        return _format_result_line(timestamp, "前台演示结果", payload)

    if event_type == "run_failed":
        reason = str(payload.get("reason", ""))
        return f"[{timestamp}] 最终结果：失败 - {reason}" if reason else f"[{timestamp}] 最终结果：失败"

    if event_type == "automation_browser_kept_open":
        return f"[{timestamp}] 浏览器窗口：已保留，等待手动关闭"

    return None


def _format_step_line(timestamp: str, step: str, status: str, detail: str) -> str:
    step_label = STEP_LABELS.get(step, step or "未知步骤")
    status_label = STATUS_LABELS.get(status, status or "未知状态")
    if status in {"failed", "recover_failed", "exhausted"} and detail:
        return f"[{timestamp}] {step_label}：{status_label} - {detail}"
    return f"[{timestamp}] {step_label}：{status_label}"


def _format_result_line(timestamp: str, title: str, payload: dict[str, Any]) -> str:
    raw_status = str(payload.get("status", ""))
    status = STATUS_LABELS.get(raw_status, raw_status or "完成")
    detail = str(payload.get("detail", ""))
    return f"[{timestamp}] {title}：{status} - {detail}" if detail else f"[{timestamp}] {title}：{status}"
