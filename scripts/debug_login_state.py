from playwright.sync_api import sync_playwright
import json

LOGIN_URL = "http://oa.wytsoft.com/#/login"
USERNAME = "10479"
PASSWORD = "1"
CAPTCHA = "7542"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    page.goto(LOGIN_URL, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(1500)

    inputs = page.query_selector_all("input")
    inputs[0].fill(USERNAME)
    inputs[1].fill(PASSWORD)
    inputs[2].fill(CAPTCHA)
    page.click('button[type="submit"]')
    page.wait_for_timeout(2500)

    state = page.evaluate('''() => ({
        url: location.href,
        bodyText: document.body.innerText,
        images: Array.from(document.querySelectorAll('img')).map((img, index) => ({
            index,
            srcPrefix: img.src.slice(0, 80),
            srcLength: img.src.length,
            alt: img.alt,
            title: img.title,
            rect: (() => {
                const r = img.getBoundingClientRect();
                return { x: r.x, y: r.y, width: r.width, height: r.height };
            })()
        })),
        inputs: Array.from(document.querySelectorAll('input')).map((input, index) => ({
            index,
            type: input.type,
            value: input.value,
            placeholder: input.placeholder,
            visible: !!(input.offsetWidth || input.offsetHeight || input.getClientRects().length)
        })),
        messages: Array.from(document.querySelectorAll('.t-message, .t-notification, [class*=message], [class*=toast], [class*=error]')).map(el => ({
            tag: el.tagName,
            className: el.className,
            text: el.textContent.trim()
        }))
    })''')
    print(json.dumps(state, ensure_ascii=False, indent=2))
    page.screenshot(path="E:/no_lose/scripts/debug_after_wrong.png", full_page=True)
    browser.close()