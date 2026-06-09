from playwright.sync_api import sync_playwright
import base64
import ddddocr
import json
import re

LOGIN_URL = "http://oa.wytsoft.com/#/login"
CAPTCHA_API = "http://oa.wytsoft.com/api/Login/captchCode"
USERNAME = "10479"
PASSWORD = "1"

ocr = ddddocr.DdddOcr(show_ad=False)


def get_captcha_from_same_session(page):
    response = page.request.get(CAPTCHA_API)
    data = response.json()
    image_bytes = base64.b64decode(data["data"])
    text = ocr.classification(image_bytes)
    return re.sub(r"\D", "", text), image_bytes


def page_state(page):
    return page.evaluate('''() => ({
        url: location.href,
        text: document.body.innerText,
        inputs: Array.from(document.querySelectorAll('input')).map((input, index) => ({
            index,
            type: input.type,
            value: input.value,
            placeholder: input.placeholder
        })),
        messages: Array.from(document.querySelectorAll('.t-message, .t-notification, [class*=message], [class*=toast], [class*=error]'))
            .map(el => el.textContent.trim())
            .filter(Boolean)
    })''')


def is_success(page):
    return "#/login" not in page.url


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    page.goto(LOGIN_URL, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(1500)

    inputs = page.query_selector_all("input")
    inputs[0].fill(USERNAME)
    inputs[1].fill(PASSWORD)

    for attempt in range(1, 11):
        captcha_text, image_bytes = get_captcha_from_same_session(page)
        captcha_path = f"E:/no_lose/scripts/request_captcha_{attempt}.png"
        with open(captcha_path, "wb") as file:
            file.write(image_bytes)

        print(f"\n--- 第 {attempt} 次尝试 ---")
        print("验证码识别:", captcha_text)
        print("验证码图片:", captcha_path)

        if len(captcha_text) != 4:
            print("识别长度不是 4 位，跳过提交")
            continue

        inputs = page.query_selector_all("input")
        inputs[2].fill("")
        inputs[2].fill(captcha_text)

        page.screenshot(path=f"E:/no_lose/scripts/request_before_{attempt}.png", full_page=True)
        page.click('button[type="submit"]')
        page.wait_for_timeout(2500)
        page.screenshot(path=f"E:/no_lose/scripts/request_after_{attempt}.png", full_page=True)

        state = page_state(page)
        print(json.dumps(state, ensure_ascii=False, indent=2))

        if is_success(page):
            print("登录成功")
            break

    page.screenshot(path="E:/no_lose/scripts/request_final.png", full_page=True)
    browser.close()