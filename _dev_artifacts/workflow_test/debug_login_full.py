# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    msgs = []
    page.on("console", lambda m: msgs.append(f"{m.type}: {m.text}"))
    page.on("pageerror", lambda e: msgs.append(f"ERR: {e}"))
    page.on("response", lambda r: msgs.append(f"HTTP {r.status} {r.url}") if r.status >= 400 else None)
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    page.locator("#login-username").click()
    page.keyboard.type("admin")
    page.locator("#login-password").click()
    page.keyboard.type("adminPass12")
    time.sleep(0.5)
    page.locator("button:has-text(\"Sign\")").first.click()
    time.sleep(3)
    print("URL:", page.url)
    err = page.evaluate("""() => {
      const el = document.querySelector('[style*="239,68,68"]');
      return el ? el.textContent : '(no error shown)';
    }""")
    print("Error:", err)
    print("--- Console ---")
    for m in msgs:
        print(" ", m)
    browser.close()
