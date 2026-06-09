from playwright.sync_api import sync_playwright
import json

LOGIN_URL = "http://oa.wytsoft.com/#/login"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})

    def on_request(request):
        if request.resource_type in {"xhr", "fetch", "document", "script"}:
            print(f"REQUEST {request.method} {request.resource_type} {request.url}")
            if request.post_data:
                print(f"  POST_DATA {request.post_data[:500]}")

    def on_response(response):
        url = response.url
        if any(key in url.lower() for key in ["captcha", "login", "auth", "code", "verify", "oauth", "api"]):
            print(f"RESPONSE {response.status} {url}")
            try:
                body = response.text()
                print(f"  BODY {body[:1000]}")
            except Exception as exc:
                print(f"  BODY_READ_FAILED {exc}")

    page.on("request", on_request)
    page.on("response", on_response)

    page.goto(LOGIN_URL, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(2000)

    state = page.evaluate('''() => ({
        scripts: Array.from(document.scripts).map(s => s.src).filter(Boolean),
        images: Array.from(document.images).map(img => ({src: img.src.slice(0, 120), alt: img.alt, title: img.title})),
        localStorage: Object.fromEntries(Object.entries(localStorage)),
        sessionStorage: Object.fromEntries(Object.entries(sessionStorage)),
        cookies: document.cookie
    })''')
    print("=== PAGE_STATE ===")
    print(json.dumps(state, ensure_ascii=False, indent=2))

    browser.close()