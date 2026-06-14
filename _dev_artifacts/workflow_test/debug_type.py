from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    # Try typing instead of fill
    page.locator("#login-username").click()
    page.keyboard.type("admin")
    page.locator("#login-password").click()
    page.keyboard.type("adminPass12")
    time.sleep(0.5)
    signin = page.locator("button:has-text(\"Sign\")").first
    print("After typing - signin disabled:", signin.is_disabled())
    if not signin.is_disabled():
        signin.click()
        time.sleep(2)
        print("URL after click:", page.url)
    browser.close()
