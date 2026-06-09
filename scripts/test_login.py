from playwright.sync_api import sync_playwright
import base64
import ddddocr
import time

LOGIN_URL = "http://oa.wytsoft.com/#/login"
USERNAME = "10479"
PASSWORD = "1"

ocr = ddddocr.DdddOcr(show_ad=False)

def extract_captcha_base64(page):
    """从页面获取验证码图片的 base64 数据"""
    captcha_src = page.evaluate('''() => {
        const imgs = document.querySelectorAll('img');
        for (const img of imgs) {
            if (img.src && img.src.startsWith('data:image')) {
                return img.src;
            }
        }
        return null;
    }''')
    if not captcha_src:
        return None
    # 去掉 data:image/jpg;base64, 前缀
    header, data = captcha_src.split(',', 1)
    return data

def recognize_captcha(img_base64):
    """用 ddddocr 识别验证码"""
    img_bytes = base64.b64decode(img_base64)
    result = ocr.classification(img_bytes)
    return result

def click_refresh_captcha(page):
    """点击验证码图片刷新"""
    page.evaluate('''() => {
        const imgs = document.querySelectorAll('img');
        for (const img of imgs) {
            if (img.src && img.src.startsWith('data:image')) {
                img.click();
                return true;
            }
        }
        return false;
    }''')
    time.sleep(1)

def login(page, max_retries=5):
    """尝试登录，最多重试 max_retries 次验证码"""
    page.goto(LOGIN_URL, wait_until="networkidle", timeout=30000)
    time.sleep(2)

    # 填写用户名和密码
    inputs = page.query_selector_all('input')
    # 第一个 input 是用户名
    inputs[0].fill(USERNAME)
    time.sleep(0.3)
    # 第二个 input 是密码
    inputs[1].fill(PASSWORD)
    time.sleep(0.3)

    for attempt in range(1, max_retries + 1):
        print(f"\n--- 第 {attempt} 次尝试 ---")

        # 获取并识别验证码
        captcha_b64 = extract_captcha_base64(page)
        if not captcha_b64:
            print("未找到验证码图片")
            return False

        captcha_text = recognize_captcha(captcha_b64)
        print(f"识别结果: {captcha_text}")

        # 填写验证码（第三个 input）
        inputs = page.query_selector_all('input')
        # 清空验证码输入框
        inputs[2].fill("")
        time.sleep(0.2)
        inputs[2].fill(captcha_text)
        time.sleep(0.3)

        # 截图记录
        page.screenshot(path=f"E:/no_lose/scripts/before_click_{attempt}.png")

        # 点击登录按钮
        page.click('button[type="submit"]')
        time.sleep(3)

        # 截图记录登录结果
        page.screenshot(path=f"E:/no_lose/scripts/after_click_{attempt}.png")

        # 检查当前 URL 是否变化（登录成功会跳转）
        current_url = page.url
        print(f"当前 URL: {current_url}")

        if "#/login" not in current_url:
            print("登录成功！页面已跳转")
            return True

        # 检查页面是否有错误提示
        error_text = page.evaluate('''() => {
            const el = document.querySelector('.t-message, .t-notification, [class*=error], [class*=toast]');
            return el ? el.textContent : null;
        }''')
        if error_text:
            print(f"页面提示: {error_text}")

        print("登录失败，刷新验证码重试...")
        # 刷新验证码
        click_refresh_captcha(page)
        time.sleep(1)

    print(f"已达最大重试次数 {max_retries}")
    return False

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})

    success = login(page)
    print(f"\n{'='*40}")
    print(f"最终结果: {'登录成功' if success else '登录失败'}")

    # 登录后截图
    page.screenshot(path="E:/no_lose/scripts/final_result.png")

    browser.close()