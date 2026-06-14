from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    btns = page.locator("button").all()
    for b in btns:
        try:
            txt = (b.text_content() or "").strip()[:30]
            disabled = b.is_disabled()
            tp = b.get_attribute("type") or ""
            print(f"  button: text=\"{txt}\" type={tp} disabled={disabled}")
        except: pass
    signin = page.locator("button:has-text(\"Sign\")").first
    print("signin disabled:", signin.is_disabled())
    browser.close()
