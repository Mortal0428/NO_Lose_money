from playwright.sync_api import sync_playwright
import json

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto('http://oa.wytsoft.com/#/login', wait_until='networkidle', timeout=30000)

    # 获取页面所有输入框
    inputs = page.query_selector_all('input')
    print('=== INPUTS ===')
    for inp in inputs:
        attrs = page.evaluate('(el) => { const a = {}; for (const attr of el.attributes) a[attr.name] = attr.value; return a; }', inp)
        print(json.dumps(attrs, ensure_ascii=False))

    # 获取页面所有图片
    imgs = page.query_selector_all('img')
    print('\n=== IMAGES ===')
    for img in imgs:
        attrs = page.evaluate('(el) => { const a = {}; for (const attr of el.attributes) a[attr.name] = attr.value; return a; }', img)
        print(json.dumps(attrs, ensure_ascii=False))

    # 获取页面所有按钮
    buttons = page.query_selector_all('button')
    print('\n=== BUTTONS ===')
    for btn in buttons:
        text = page.evaluate('(el) => el.textContent.trim()', btn)
        attrs = page.evaluate('(el) => { const a = {}; for (const attr of el.attributes) a[attr.name] = attr.value; return a; }', btn)
        print(f'{text} -> {json.dumps(attrs, ensure_ascii=False)}')

    # 获取整个页面 HTML 结构
    html = page.evaluate('() => document.querySelector(".login-container, .login-box, .login-form, form, [class*=login]")?.outerHTML?.substring(0, 3000) || document.body.innerHTML.substring(0, 5000)')
    print('\n=== LOGIN AREA HTML ===')
    print(html)

    # 截图
    page.screenshot(path='E:/no_lose/scripts/login_page.png', full_page=True)
    print('\n=== Screenshot saved to scripts/login_page.png ===')

    browser.close()