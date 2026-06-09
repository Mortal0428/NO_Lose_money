import base64
import json
import re

import ddddocr
from playwright.sync_api import sync_playwright

LOGIN_URL = "http://oa.wytsoft.com/#/login"
USERNAME = "10479"
PASSWORD = "1"

ocr = ddddocr.DdddOcr(show_ad=False)


def recognize_current_captcha(page):
    src = page.locator("img[alt*='验证码'], img[title*='更换'], img[src^='data:image']").first.get_attribute("src") or ""
    if not src.startswith("data:image"):
        return ""
    image = base64.b64decode(src.split(",", 1)[1])
    return re.sub(r"\D", "", ocr.classification(image))


def login(page):
    page.goto(LOGIN_URL, wait_until="networkidle", timeout=30000)
    page.locator("input[placeholder*='工号'], input[type='text']").first.fill(USERNAME)
    page.locator("input[type='password']").first.fill(PASSWORD)

    for _ in range(8):
        captcha = recognize_current_captcha(page)
        if len(captcha) != 4:
            page.locator("img[alt*='验证码'], img[title*='更换'], img[src^='data:image']").first.click()
            page.wait_for_timeout(800)
            continue
        page.locator("input[placeholder*='验证码']").first.fill(captcha)
        page.locator("button[type='submit']").first.click()
        page.wait_for_timeout(2500)
        if "#/login" not in page.url:
            return True
        page.locator("img[alt*='验证码'], img[title*='更换'], img[src^='data:image']").first.click()
        page.wait_for_timeout(800)
    return False


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    if not login(page):
        print("LOGIN_FAILED")
        browser.close()
        raise SystemExit(1)

    print("LOGIN_URL", page.url)
    print("HOME_TEXT", page.locator("body").inner_text(timeout=5000)[:500])

    page.get_by_text("工作日志", exact=False).first.click()
    page.wait_for_timeout(2500)
    print("WORKLOG_URL", page.url)
    print("WORKLOG_TEXT", page.locator("body").inner_text(timeout=5000)[:800])

    page.get_by_text("新增日志", exact=False).first.click()
    page.wait_for_timeout(2000)
    print("ADD_URL", page.url)

    state = page.evaluate('''() => ({
        text: document.body.innerText,
        inputs: Array.from(document.querySelectorAll('input, textarea, select')).map((el, index) => ({
            index,
            tag: el.tagName,
            type: el.type || '',
            placeholder: el.placeholder || '',
            value: el.value || '',
            text: el.innerText || '',
            className: el.className || '',
            rect: (() => {
                const r = el.getBoundingClientRect();
                return {x: r.x, y: r.y, width: r.width, height: r.height};
            })()
        })),
        buttons: Array.from(document.querySelectorAll('button')).map((el, index) => ({
            index,
            text: el.innerText.trim(),
            type: el.type || '',
            className: el.className || ''
        })),
        editable: Array.from(document.querySelectorAll('[contenteditable=true]')).map((el, index) => ({
            index,
            text: el.innerText,
            className: el.className,
            rect: (() => {
                const r = el.getBoundingClientRect();
                return {x: r.x, y: r.y, width: r.width, height: r.height};
            })()
        }))
    })''')
    print(json.dumps(state, ensure_ascii=False, indent=2))
    page.screenshot(path="E:/no_lose/scripts/worklog_add_inspect.png", full_page=True)
    browser.close()