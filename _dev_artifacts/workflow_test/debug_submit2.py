# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    requests = []
    page.on("request", lambda r: requests.append(("REQ", r.method, r.url)) if "/auth/login" in r.url else None)
    page.on("response", lambda r: requests.append(("RES", r.status, r.url)) if "/auth/login" in r.url else None)
    page.on("console", lambda m: requests.append((f"console.{m.type}", "", m.text)) if m.type in ("error","warning") and "React Router" not in m.text else None)
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    page.locator("#login-username").fill("admin")
    page.locator("#login-password").fill("adminPass12")
    time.sleep(0.5)
    page.evaluate("""() => document.querySelector('form').requestSubmit()""")
    time.sleep(5)
    print("URL:", page.url)
    print("--- Events ---")
    for r in requests:
        print(r)
    browser.close()
