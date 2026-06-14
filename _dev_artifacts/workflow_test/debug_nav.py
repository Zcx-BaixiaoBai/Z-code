# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    page.locator("#login-username").fill("admin")
    page.locator("#login-password").fill("adminPass12")
    time.sleep(0.5)
    page.evaluate("""() => document.querySelector('form').requestSubmit()""")
    # Wait for URL change with timeout
    try:
        page.wait_for_url("**/work", timeout=30000)
        print("URL changed to:", page.url)
    except:
        print("URL never changed. Current:", page.url)
        # Force navigate
        page.goto("http://127.0.0.1:3000/work")
        time.sleep(2)
        print("After goto /work:", page.url)
    browser.close()
