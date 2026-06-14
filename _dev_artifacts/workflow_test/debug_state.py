# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.on("console", lambda m: print(f"{m.type}: {m.text}") if m.type in ("error","warning") else None)
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    # Clear and refill using page.fill which should be more reliable
    page.locator("#login-username").fill("admin")
    page.locator("#login-password").fill("adminPass12")
    time.sleep(0.5)
    print("username DOM:", page.locator("#login-username").input_value())
    print("password DOM:", page.locator("#login-password").input_value())
    print("button disabled:", page.locator("button:has-text(\"Sign\")").first.is_disabled())
    # Click the sign-in button via JS to bypass any click issues
    page.evaluate("""() => {
      const btn = document.querySelector('button[type="submit"]');
      btn.click();
    }""")
    time.sleep(3)
    print("URL:", page.url)
    browser.close()
