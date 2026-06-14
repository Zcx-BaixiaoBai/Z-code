# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.on("request", lambda r: print(f"REQ {r.method} {r.url}") if "/auth/login" in r.url else None)
    page.on("response", lambda r: print(f"RES {r.status} {r.url}") if "/auth/login" in r.url else None)
    page.on("console", lambda m: print(f"console.{m.type}: {m.text[:200]}") if m.type in ("error","warning") else None)
    page.on("pageerror", lambda e: print(f"PAGEERROR: {e}"))
    page.goto("http://127.0.0.1:3000/login", timeout=10000)
    page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1)
    page.locator("#login-username").fill("admin")
    page.locator("#login-password").fill("adminPass12")
    time.sleep(0.5)
    print("--- submit ---")
    page.evaluate("""() => document.querySelector('form').requestSubmit()""")
    time.sleep(8)
    print("URL after 8s:", page.url)
    # Check localStorage
    ls = page.evaluate("() => localStorage.getItem('token')")
    print("localStorage token:", (ls[:50] + "...") if ls else "(empty)")
    browser.close()
