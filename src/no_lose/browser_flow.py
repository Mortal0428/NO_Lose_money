from __future__ import annotations

import base64
import re
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TypeVar

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from no_lose.audit_log import write_event
from no_lose.config import AppConfig


class ClockStatus(StrEnum):
    SUCCESS = "success"
    ALREADY_DONE = "already_done"
    LOGIN_REQUIRED = "login_required"
    MANUAL_REQUIRED = "manual_required"
    UNKNOWN = "unknown"


class StepStatus(StrEnum):
    STARTED = "started"
    SUCCESS = "success"
    FAILED = "failed"
    RECOVERING = "recovering"
    RECOVERED = "recovered"
    RECOVER_FAILED = "recover_failed"
    EXHAUSTED = "exhausted"


@dataclass(frozen=True)
class StepRecord:
    name: str
    status: StepStatus
    detail: str
    attempt: int


@dataclass(frozen=True)
class ClockResult:
    status: ClockStatus
    detail: str
    steps: tuple[StepRecord, ...] = ()

    def step_summary(self) -> dict[str, int]:
        summary = {status.value: 0 for status in StepStatus}
        for step in self.steps:
            summary[step.status.value] += 1
        return summary


class StepFailed(RuntimeError):
    def __init__(self, step_name: str, detail: str) -> None:
        super().__init__(f"{step_name}: {detail}")
        self.step_name = step_name
        self.detail = detail


class StepCancelled(RuntimeError):
    """Raised when user cancels automation via stop button."""
    pass


_T = TypeVar("_T")


class StepRunner:
    def __init__(self, run_id: str, delay_ms: int = 0, cancel_event=None) -> None:
        self.run_id = run_id
        self.delay_ms = delay_ms
        self.cancel_event = cancel_event
        self.records: list[StepRecord] = []

    def _check_cancel(self) -> None:
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise StepCancelled("用户手动停止")

    def run(
        self,
        name: str,
        action: Callable[[], _T],
        *,
        recover: Callable[[], None] | None = None,
        retries: int = 1,
    ) -> _T:
        max_attempts = max(1, retries)
        last_detail = "未执行"

        for attempt in range(1, max_attempts + 1):
            self._check_cancel()
            if self.delay_ms > 0 and attempt == 1:
                import time
                time.sleep(self.delay_ms / 1000.0)
            self._record(name, StepStatus.STARTED, "开始执行", attempt)
            try:
                result = action()
            except Exception as exc:
                last_detail = _format_error(exc)
                self._record(name, StepStatus.FAILED, last_detail, attempt)

                if recover is not None:
                    self._recover(name, recover, attempt)

                if attempt >= max_attempts:
                    self._record(name, StepStatus.EXHAUSTED, "已达到最大重试次数", attempt)
                    break
                continue

            self._record(name, StepStatus.SUCCESS, "执行成功", attempt)
            return result

        raise StepFailed(name, last_detail)

    def _recover(self, name: str, recover: Callable[[], None], attempt: int) -> None:
        self._record(name, StepStatus.RECOVERING, "执行恢复动作，回到上一步后重试", attempt)
        try:
            recover()
        except Exception as exc:
            self._record(name, StepStatus.RECOVER_FAILED, _format_error(exc), attempt)
            return
        self._record(name, StepStatus.RECOVERED, "恢复完成", attempt)

    def _record(self, name: str, status: StepStatus, detail: str, attempt: int) -> None:
        record = StepRecord(name=name, status=status, detail=detail, attempt=attempt)
        self.records.append(record)
        write_event(
            "automation_step",
            {
                "run_id": self.run_id,
                "step": name,
                "status": status.value,
                "detail": detail,
                "attempt": attempt,
            },
        )


def _format_error(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


def _finish_result(run_id: str, runner: StepRunner, result: ClockResult) -> ClockResult:
    final = ClockResult(result.status, result.detail, tuple(runner.records))
    write_event(
        "automation_run_finished",
        {
            "run_id": run_id,
            "status": final.status.value,
            "detail": final.detail,
            "step_count": len(final.steps),
            "step_summary": final.step_summary(),
        },
    )
    return final


def _text_visible(page: Page, text: str, timeout_ms: int = 1200) -> bool:
    if not text:
        return False
    try:
        page.get_by_text(text, exact=False).first.wait_for(timeout=timeout_ms)
        return True
    except PlaywrightTimeoutError:
        return False


def _detect_status(page: Page, config: AppConfig) -> ClockResult:
    selectors = config.selectors

    if _text_visible(page, selectors.success_text):
        return ClockResult(ClockStatus.SUCCESS, selectors.success_text)
    if _text_visible(page, selectors.already_done_text):
        return ClockResult(ClockStatus.ALREADY_DONE, selectors.already_done_text)
    if _text_visible(page, selectors.manual_required_text):
        return ClockResult(ClockStatus.MANUAL_REQUIRED, selectors.manual_required_text)
    if _text_visible(page, selectors.login_required_text):
        return ClockResult(ClockStatus.LOGIN_REQUIRED, selectors.login_required_text)

    return ClockResult(ClockStatus.UNKNOWN, "未识别到明确页面状态")


def _try_focus_clock_button(page: Page, button_text: str) -> bool:
    if not button_text:
        return False
    try:
        button = page.get_by_text(button_text, exact=False).first
        button.scroll_into_view_if_needed(timeout=2000)
        button.highlight()
        return True
    except PlaywrightTimeoutError:
        return False


def _extract_base64_image(src: str) -> bytes:
    _, data = src.split(",", 1)
    return base64.b64decode(data)


def _read_captcha_image(page: Page, captcha_image_selector: str) -> bytes:
    image = page.locator(captcha_image_selector).first
    image.wait_for(timeout=5000)
    src = image.get_attribute("src") or ""
    if src.startswith("data:image"):
        return _extract_base64_image(src)
    if src.startswith("blob:"):
        raise RuntimeError("验证码是 blob URL，需要截图识别")
    if src.startswith("http") or src.startswith("/"):
        raise RuntimeError(f"验证码是远程 URL：{src}")
    raise RuntimeError(f"当前验证码图片不是页面内嵌 base64 图片，src={src[:80]}")


def _read_captcha_via_screenshot(page: Page, captcha_image_selector: str) -> bytes:
    """Fallback: screenshot the captcha element and return PNG bytes for OCR."""
    image = page.locator(captcha_image_selector).first
    image.wait_for(timeout=5000)
    return image.screenshot(timeout=5000)


_ocr_instance = None


def _get_ocr():
    global _ocr_instance
    if _ocr_instance is None:
        try:
            import ddddocr
        except ImportError as exc:
            raise RuntimeError(
                "导入验证码识别模块 ddddocr 失败。\n"
                "这通常是因为当前 Windows 系统缺少 Microsoft Visual C++ Redistributable 运行库。\n"
                "请下载并安装 VC++ 运行库：https://aka.ms/vs/17/release/vc_redist.x64.exe\n"
                f"错误详情：{exc}"
            ) from exc
        _ocr_instance = ddddocr.DdddOcr(show_ad=False)
    return _ocr_instance


def _recognize_captcha(image_bytes: bytes) -> str:
    ocr = _get_ocr()
    text = ocr.classification(image_bytes)
    captcha_text = re.sub(r"\W", "", text)
    if not captcha_text or len(captcha_text) < 3 or len(captcha_text) > 6:
        raise RuntimeError(f"验证码识别结果异常（{len(captcha_text)}位）：{text}")
    return captcha_text


def _refresh_captcha(page: Page, config: AppConfig) -> None:
    page.locator(config.login.captcha_image_selector).first.click(timeout=3000)
    page.wait_for_timeout(800)


def _fill_login_credentials(page: Page, config: AppConfig) -> None:
    login = config.login
    page.locator(login.username_selector).first.fill(login.username, timeout=5000)
    page.locator(login.password_selector).first.fill(login.password, timeout=5000)


def _submit_login(page: Page, config: AppConfig, captcha_text: str) -> None:
    login = config.login
    page.locator(login.captcha_input_selector).first.fill(captcha_text, timeout=5000)
    page.locator(login.submit_selector).first.click(timeout=5000)
    page.wait_for_timeout(2500)


def _verify_login(page: Page, config: AppConfig) -> ClockResult:
    status = _detect_status(page, config)
    if status.status == ClockStatus.LOGIN_REQUIRED:
        raise RuntimeError("登录后仍停留登录页，可能是验证码错误")
    if status.status == ClockStatus.UNKNOWN and _text_visible(page, config.selectors.login_required_text, timeout_ms=300):
        raise RuntimeError("登录状态无法确认，页面仍显示登录入口")
    if status.status == ClockStatus.UNKNOWN:
        return ClockResult(ClockStatus.UNKNOWN, "已提交登录表单，请确认页面是否进入目标系统")
    return status


def _reset_login_page(page: Page, config: AppConfig) -> None:
    page.goto(config.clock_url, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(1000)
    _fill_login_credentials(page, config)


def _try_login(page: Page, config: AppConfig, runner: StepRunner) -> ClockResult | None:
    login = config.login
    if not login.enabled:
        return None

    runner.run(
        "login_fill_credentials",
        lambda: _fill_login_credentials(page, config),
        recover=lambda: page.goto(config.clock_url, wait_until="domcontentloaded", timeout=60_000),
        retries=2,
    )

    for _ in range(login.max_captcha_retries):
        try:
            # Try base64 first, fall back to screenshot
            try:
                image_bytes = runner.run(
                    "captcha_read",
                    lambda: _read_captcha_image(page, login.captcha_image_selector),
                    recover=lambda: _refresh_captcha(page, config),
                    retries=2,
                )
            except StepFailed:
                image_bytes = runner.run(
                    "captcha_screenshot",
                    lambda: _read_captcha_via_screenshot(page, login.captcha_image_selector),
                    recover=lambda: _refresh_captcha(page, config),
                    retries=2,
                )
            captcha_text = runner.run(
                "captcha_ocr",
                lambda: _recognize_captcha(image_bytes),
                recover=lambda: _refresh_captcha(page, config),
                retries=1,
            )
            runner.run(
                "login_submit",
                lambda captcha_text=captcha_text: _submit_login(page, config, captcha_text),
                recover=lambda: _reset_login_page(page, config),
                retries=1,
            )
            return runner.run(
                "login_verify",
                lambda: _verify_login(page, config),
                recover=lambda: _reset_login_page(page, config),
                retries=1,
            )
        except StepFailed:
            _refresh_captcha(page, config)
            continue

    return ClockResult(ClockStatus.LOGIN_REQUIRED, "自动识别验证码登录失败，需要人工处理")


def _worklog_content(config: AppConfig) -> str:
    worklog = config.worklog
    return "\n".join(
        [
            f"问题描述：{worklog.issue_description}",
            f"是否解决：{worklog.solved}",
            f"明日安排：{worklog.tomorrow_plan}",
        ]
    )


def _open_worklog_module(page: Page, config: AppConfig) -> None:
    module = page.get_by_text(config.worklog.module_text, exact=False).first
    module.wait_for(timeout=8000)
    module.click(timeout=5000)
    page.wait_for_timeout(2000)


def _click_add_worklog(page: Page, config: AppConfig) -> None:
    add_button = page.get_by_text(config.worklog.add_text, exact=False).first
    add_button.wait_for(timeout=8000)
    add_button.click(timeout=5000)
    page.wait_for_timeout(1200)


def _fill_worklog_content(page: Page, config: AppConfig) -> None:
    textarea = page.locator(config.worklog.textarea_selector).first
    textarea.wait_for(timeout=8000)
    textarea.fill(_worklog_content(config), timeout=5000)


def _submit_worklog(page: Page, config: AppConfig) -> None:
    submit = page.locator(config.worklog.submit_selector).filter(has_text=config.worklog.submit_text).first
    submit.wait_for(timeout=8000)
    submit.click(timeout=5000)
    page.wait_for_timeout(1500)


def _recover_to_previous_page(page: Page) -> None:
    page.go_back(wait_until="domcontentloaded", timeout=10_000)
    page.wait_for_timeout(1000)


def _recover_worklog_module(page: Page) -> None:
    try:
        _recover_to_previous_page(page)
    except Exception:
        page.reload(wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_timeout(1000)


def _recover_add_worklog(page: Page, config: AppConfig) -> None:
    _recover_worklog_module(page)
    _open_worklog_module(page, config)


def _recover_fill_worklog(page: Page, config: AppConfig) -> None:
    _recover_add_worklog(page, config)
    _click_add_worklog(page, config)


def _fill_worklog(page: Page, config: AppConfig, runner: StepRunner) -> ClockResult | None:
    worklog = config.worklog
    if not worklog.enabled:
        return None

    runner.run(
        "open_worklog",
        lambda: _open_worklog_module(page, config),
        recover=lambda: _recover_worklog_module(page),
        retries=2,
    )
    runner.run(
        "click_add_worklog",
        lambda: _click_add_worklog(page, config),
        recover=lambda: _recover_add_worklog(page, config),
        retries=2,
    )
    runner.run(
        "fill_worklog",
        lambda: _fill_worklog_content(page, config),
        recover=lambda: _recover_fill_worklog(page, config),
        retries=2,
    )
    if not config.gui.auto_submit_worklog:
        return ClockResult(ClockStatus.SUCCESS, "已填写新增工作日志，未提交")

    runner.run(
        "submit_worklog",
        lambda: _submit_worklog(page, config),
        recover=lambda: _recover_fill_worklog(page, config),
        retries=2,
    )
    return ClockResult(ClockStatus.SUCCESS, "已自动提交工作日志")


def _detect_system_browser():
    """Try to find Edge or Chrome on the system, return channel name or None."""
    import os
    edge_paths = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
    ]
    for p in edge_paths:
        if os.path.isfile(p):
            return "msedge"
    chrome_paths = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ]
    for p in chrome_paths:
        if os.path.isfile(p):
            return "chrome"
    return None


def _ensure_chromium():
    """Check if Playwright chromium browser is installed, install if missing."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    # Check common Playwright browser locations
    locations = [
        Path.home() / ".cache" / "ms-playwright",
        Path(os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright")),
        Path(os.path.expandvars(r"%USERPROFILE%\.cache\ms-playwright")),
    ]
    for loc in locations:
        if loc.is_dir() and any(loc.glob("chromium-*")):
            return

    # Also check the bundled driver path (for frozen builds)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "playwright" / "driver" / "package" / ".local-browsers"
        if bundled.is_dir() and any(bundled.glob("chromium-*")):
            return

    # Not found — install
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            timeout=300,
            check=True,
        )
    except Exception as exc:
        raise RuntimeError(
            f"Playwright Chromium 浏览器未安装且自动安装失败：{exc}\n"
            f"请手动执行：python -m playwright install chromium"
        )


def _new_browser_context(playwright, config: AppConfig):
    channel = config.gui.browser_channel
    
    # Safe fallback for unsupported browser channels
    if channel not in ("chrome", "msedge", "chromium"):
        channel = "msedge"

    # In frozen (exe) builds, check if the configured browser exists on the system.
    # If it is not found, fallback to automated detection.
    if getattr(sys, "frozen", False):
        import os
        configured_exists = False
        if channel == "msedge":
            configured_exists = any(os.path.isfile(os.path.expandvars(p)) for p in [
                r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
            ])
        elif channel == "chrome":
            configured_exists = any(os.path.isfile(os.path.expandvars(p)) for p in [
                r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
            ])
        elif channel == "chromium":
            configured_exists = True

        if not configured_exists:
            system_browser = _detect_system_browser()
            if system_browser is not None:
                channel = system_browser
            else:
                raise RuntimeError(
                    "打包版未检测到系统安装的 Edge 或 Chrome 浏览器。\n"
                    "请在系统中安装 Microsoft Edge 或 Google Chrome。"
                )
    elif channel == "chromium":
        pass  # dev environment, use bundled chromium directly

    channel_value = None if channel == "chromium" else channel

    # Clean up SingletonLock to avoid Edge launch hang in frozen builds
    lock_file = config.browser_profile_dir / "SingletonLock"
    if lock_file.exists():
        try:
            lock_file.unlink()
        except Exception:
            pass

    stable_args = [
        "--no-sandbox",
        "--disable-extensions",
        "--disable-gpu",
        "--disable-dev-shm-usage",
    ]

    try:
        return playwright.chromium.launch_persistent_context(
            user_data_dir=str(config.browser_profile_dir),
            headless=config.headless,
            viewport={"width": 1366, "height": 900},
            channel=channel_value,
            args=stable_args,
            timeout=30000,
        )
    except Exception:
        browser = playwright.chromium.launch(
            headless=config.headless,
            channel=channel_value,
            args=stable_args,
            timeout=30000,
        )
        return browser.new_context(viewport={"width": 1366, "height": 900})


def _wait_until_browser_closed(context) -> None:
    while True:
        try:
            pages = context.pages
            if not pages:
                return
            pages[0].wait_for_timeout(1000)
        except Exception:
            return


def _complete_browser_context(context, config: AppConfig) -> None:
    if config.gui.close_browser_on_finish or config.headless:
        context.close()
        return
    write_event("automation_browser_kept_open", {"reason": "close_browser_on_finish_disabled"})
    _wait_until_browser_closed(context)


def run_browser_flow(config: AppConfig, cancel_event=None) -> ClockResult:
    config.browser_profile_dir.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex
    runner = StepRunner(run_id, delay_ms=config.gui.action_delay_ms, cancel_event=cancel_event)
    write_event("automation_run_started", {"run_id": run_id, "clock_url": config.clock_url})

    try:
        with sync_playwright() as playwright:
            context = _new_browser_context(playwright, config)
            try:
                page = context.new_page()
                runner.run(
                    "open_page",
                    lambda: page.goto(config.clock_url, wait_until="domcontentloaded", timeout=60_000),
                    recover=lambda: page.reload(wait_until="domcontentloaded", timeout=30_000),
                    retries=2,
                )
                runner.run("bring_to_front", page.bring_to_front, retries=1)

                initial = runner.run("detect_initial_status", lambda: _detect_status(page, config), retries=2)
                if initial.status in {ClockStatus.SUCCESS, ClockStatus.ALREADY_DONE}:
                    worklog_result = _fill_worklog(page, config, runner)
                    return _finish_result(run_id, runner, worklog_result or initial)

                if config.login.enabled and initial.status in {
                    ClockStatus.LOGIN_REQUIRED,
                    ClockStatus.MANUAL_REQUIRED,
                    ClockStatus.UNKNOWN,
                }:
                    login_result = _try_login(page, config, runner)
                    if login_result is not None and login_result.status != ClockStatus.LOGIN_REQUIRED:
                        worklog_result = _fill_worklog(page, config, runner)
                        return _finish_result(run_id, runner, worklog_result or login_result)
                    if login_result is not None:
                        return _finish_result(run_id, runner, login_result)

                if initial.status == ClockStatus.MANUAL_REQUIRED:
                    return _finish_result(run_id, runner, initial)

                button_found = runner.run(
                    "focus_clock_button",
                    lambda: _try_focus_clock_button(page, config.selectors.clock_button_text),
                    recover=lambda: page.reload(wait_until="domcontentloaded", timeout=30_000),
                    retries=2,
                )
                after_focus = runner.run("detect_after_focus_status", lambda: _detect_status(page, config), retries=2)
                if after_focus.status != ClockStatus.UNKNOWN:
                    return _finish_result(run_id, runner, after_focus)

                if button_found:
                    return _finish_result(
                        run_id,
                        runner,
                        ClockResult(ClockStatus.MANUAL_REQUIRED, "已定位到打卡入口，请人工确认验证码和提交"),
                    )

                return _finish_result(
                    run_id,
                    runner,
                    ClockResult(ClockStatus.UNKNOWN, "页面已打开，但未定位到打卡入口或明确状态"),
                )
            finally:
                _complete_browser_context(context, config)
    except StepFailed as exc:
        return _finish_result(run_id, runner, ClockResult(ClockStatus.UNKNOWN, f"步骤失败：{exc.step_name} / {exc.detail}"))
    except Exception as exc:
        return _finish_result(run_id, runner, ClockResult(ClockStatus.UNKNOWN, f"执行异常：{_format_error(exc)}"))