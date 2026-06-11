from __future__ import annotations

import json
import threading
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Iterator

from playwright.sync_api import sync_playwright

from no_lose.audit_log import write_event
from no_lose.browser_flow import ClockResult, ClockStatus
from no_lose.config import AppConfig


DEMO_CAPTCHA = "1234"


class DemoServer(ThreadingHTTPServer):
    allow_reuse_address = True


class DemoRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/favicon.ico"):
            self.send_response(404)
            self.end_headers()
            return
        self._send_html(_demo_html())

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_html(self, content: str) -> None:
        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@contextmanager
def _demo_server() -> Iterator[str]:
    server = DemoServer(("127.0.0.1", 0), DemoRequestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f"http://{host}:{port}/"
    finally:
        server.shutdown()
        server.server_close()


def run_frontend_demo_flow(config: AppConfig, *, keep_open_seconds: int = 10) -> ClockResult:
    run_id = uuid.uuid4().hex
    write_event("demo_run_started", {"run_id": run_id})

    try:
        with _demo_server() as url:
            write_event("demo_step", {"run_id": run_id, "step": "start_local_demo_server", "status": "success", "detail": url})
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=False, slow_mo=450)
                page = browser.new_page(viewport={"width": 1280, "height": 820})
                try:
                    _demo_step(run_id, "open_demo_page", lambda: page.goto(url, wait_until="domcontentloaded"))
                    _demo_step(run_id, "fill_username", lambda: page.locator("#username").fill(config.login.username or "10479"))
                    _demo_step(run_id, "fill_password", lambda: page.locator("#password").fill(config.login.password or "1"))
                    _demo_step(run_id, "read_demo_captcha", lambda: page.locator("#captcha-image").inner_text())
                    _demo_step(run_id, "fill_captcha", lambda: page.locator("#captcha").fill(DEMO_CAPTCHA))
                    _demo_step(run_id, "submit_login", lambda: page.locator("#login-button").click())
                    _demo_step(run_id, "verify_dashboard", lambda: page.locator("#dashboard-title").wait_for(timeout=5000))
                    _demo_step(run_id, "open_worklog", lambda: page.locator("#worklog-link").click())
                    _demo_step(run_id, "click_add_worklog", lambda: page.locator("#add-log").click())
                    _demo_step(run_id, "fill_worklog", lambda: page.locator("#worklog-content").fill(_worklog_content(config)))
                    if config.gui.auto_submit_worklog:
                        _demo_step(run_id, "submit_worklog", lambda: page.locator("#submit-log").click())
                        _demo_step(run_id, "verify_submitted", lambda: page.get_by_text("演示结果：已自动提交").wait_for(timeout=5000))
                    else:
                        _demo_step(run_id, "verify_not_submitted", lambda: page.get_by_text("演示停留：已填写，未提交").wait_for(timeout=5000))
                    page.wait_for_timeout(max(1, keep_open_seconds) * 1000)
                finally:
                    browser.close()

        result_detail = "前台演示完成：已自动提交工作日志" if config.gui.auto_submit_worklog else "前台演示完成：已填写新增工作日志，未提交"
        result = ClockResult(ClockStatus.SUCCESS, result_detail)
        write_event("demo_run_finished", {"run_id": run_id, "status": result.status.value, "detail": result.detail})
        return result
    except Exception as exc:
        detail = f"前台演示失败：{type(exc).__name__}: {exc}"
        write_event("demo_run_finished", {"run_id": run_id, "status": ClockStatus.UNKNOWN.value, "detail": detail})
        return ClockResult(ClockStatus.UNKNOWN, detail)


def _demo_step(run_id: str, name: str, action) -> None:
    write_event("demo_step", {"run_id": run_id, "step": name, "status": "started", "detail": "开始执行"})
    try:
        action()
    except Exception as exc:
        write_event(
            "demo_step",
            {"run_id": run_id, "step": name, "status": "failed", "detail": f"{type(exc).__name__}: {exc}"},
        )
        raise
    write_event("demo_step", {"run_id": run_id, "step": name, "status": "success", "detail": "执行成功"})


def _worklog_content(config: AppConfig) -> str:
    worklog = config.worklog
    return "\n".join(
        [
            f"问题描述：{worklog.issue_description}",
            f"是否解决：{worklog.solved}",
            f"明日安排：{worklog.tomorrow_plan}",
        ]
    )


def _demo_html() -> str:
    payload = json.dumps({"captcha": DEMO_CAPTCHA}, ensure_ascii=False)
    return f"""
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>no_lose 本地前台演示</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: "Microsoft YaHei", Arial, sans-serif; background: #f5f7fb; color: #1f2937; }}
    .page {{ min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 32px; }}
    .card {{ width: 520px; background: white; border-radius: 18px; box-shadow: 0 18px 45px rgba(15, 23, 42, .12); padding: 32px; }}
    h1 {{ margin: 0 0 8px; font-size: 26px; }}
    p {{ color: #64748b; }}
    label {{ display: block; margin-top: 16px; font-weight: 600; }}
    input, textarea {{ width: 100%; margin-top: 8px; padding: 12px 14px; border: 1px solid #cbd5e1; border-radius: 10px; font-size: 15px; }}
    textarea {{ min-height: 180px; line-height: 1.7; }}
    button {{ margin-top: 18px; border: 0; background: #2563eb; color: white; border-radius: 10px; padding: 12px 18px; font-size: 15px; cursor: pointer; }}
    .captcha {{ display: flex; gap: 12px; align-items: end; }}
    #captcha-image {{ margin-top: 8px; width: 120px; height: 45px; display: grid; place-items: center; border-radius: 10px; background: repeating-linear-gradient(135deg, #dbeafe, #dbeafe 8px, #eff6ff 8px, #eff6ff 16px); font-size: 24px; font-weight: 800; letter-spacing: 5px; color: #1d4ed8; }}
    .shell {{ width: min(1100px, 100%); background: white; border-radius: 18px; box-shadow: 0 18px 45px rgba(15, 23, 42, .12); overflow: hidden; }}
    .topbar {{ display: flex; gap: 16px; padding: 18px 24px; background: #0f172a; color: white; }}
    .topbar button {{ margin: 0; background: #334155; }}
    .content {{ padding: 28px; }}
    .modules {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 24px; }}
    .module {{ border: 1px solid #e2e8f0; border-radius: 16px; padding: 24px; background: #f8fafc; }}
    .module strong {{ font-size: 20px; }}
    .success {{ margin-top: 14px; padding: 12px; border-radius: 10px; background: #ecfdf5; color: #047857; font-weight: 700; }}
    .ghost {{ background: #e2e8f0; color: #334155; }}
  </style>
</head>
<body>
  <div id="app"></div>
  <script>
    const demo = {payload};
    const app = document.querySelector('#app');

    function loginPage() {{
      app.innerHTML = `
        <main class="page">
          <section class="card">
            <h1>本地 OA 登录演示</h1>
            <p>这是本地模拟页面，用来展示 Playwright 前台自动化调度。</p>
            <label>工号<input id="username" placeholder="工号" /></label>
            <label>密码<input id="password" type="password" placeholder="密码" /></label>
            <div class="captcha">
              <label style="flex:1">验证码<input id="captcha" placeholder="验证码" /></label>
              <div><div id="captcha-image" title="更换验证码">${{demo.captcha}}</div></div>
            </div>
            <button id="login-button">登录</button>
          </section>
        </main>`;
      document.querySelector('#login-button').addEventListener('click', () => {{
        const captcha = document.querySelector('#captcha').value.trim();
        if (captcha !== demo.captcha) {{ alert('验证码错误'); return; }}
        dashboardPage();
      }});
    }}

    function dashboardPage() {{
      app.innerHTML = `
        <main class="page">
          <section class="shell">
            <nav class="topbar"><button>客户档案</button><button id="worklog-link">工作日志</button><button>系统设置</button></nav>
            <div class="content"><h1 id="dashboard-title">客户档案</h1><p>登录成功，当前在模拟主页。</p><div class="modules"><div class="module"><strong>客户档案</strong><p>主页识别锚点</p></div><div class="module"><strong>工作日志</strong><p>点击进入日志列表</p></div><div class="module"><strong>报表中心</strong><p>演示模块</p></div></div></div>
          </section>
        </main>`;
      document.querySelector('#worklog-link').addEventListener('click', worklogListPage);
    }}

    function worklogListPage() {{
      app.innerHTML = `
        <main class="page">
          <section class="shell">
            <nav class="topbar"><button class="ghost">客户档案</button><button>工作日志</button></nav>
            <div class="content"><h1>工作日志</h1><p>这里是模拟日志列表。</p><button id="add-log">新增日志</button></div>
          </section>
        </main>`;
      document.querySelector('#add-log').addEventListener('click', addWorklogPage);
    }}

    function addWorklogPage() {{
      app.innerHTML = `
        <main class="page">
          <section class="shell">
            <nav class="topbar"><button class="ghost">工作日志</button><button class="ghost">新增日志</button></nav>
            <div class="content"><h1>新增工作日志</h1><p>默认只填写内容，不点击提交；打开自动提交后会点击提交按钮。</p><textarea id="worklog-content"></textarea><div id="worklog-result" class="success">演示停留：已填写，未提交</div><button id="submit-log">提交日志</button></div>
          </section>
        </main>`;
      document.querySelector('#submit-log').addEventListener('click', () => {{
        document.querySelector('#worklog-result').innerText = '演示结果：已自动提交';
      }});
    }}

    loginPage();
  </script>
</body>
</html>
"""