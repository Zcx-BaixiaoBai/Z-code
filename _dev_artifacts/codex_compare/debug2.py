# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright
import json, urllib.request
# Get token
r = urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/v1/auth/login',
    data=json.dumps({"username":"admin","password":"adminPass12"}).encode(),
    headers={"Content-Type":"application/json"}, method="POST"))
login = json.loads(r.read())
token = login["access_token"]
user = login["user"]
print('user:', user)
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width":1440,"height":900})
    page = ctx.new_page()
    page.goto("http://127.0.0.1:3000/login", wait_until="networkidle")
    page.evaluate(f"localStorage.setItem('token', {json.dumps(token)})")
    page.evaluate(f"localStorage.setItem('user', {json.dumps(json.dumps(user))})")
    page.goto("http://127.0.0.1:3000/work", wait_until="networkidle")
    page.wait_for_timeout(800)
    print('URL:', page.url)
    print('html data-theme:', page.evaluate("document.documentElement.getAttribute('data-theme')"))
    print('localStorage theme:', page.evaluate("localStorage.getItem('zcode.theme')"))
    info = page.evaluate("""() => Array.from(document.querySelectorAll('button')).slice(0, 40).map((b,i) => ({
        i, text: (b.textContent||'').trim().slice(0,30),
        title: b.getAttribute('title'),
        aria: b.getAttribute('aria-label'),
        svg: Array.from(b.querySelectorAll('svg')).map(s => s.classList.toString()).slice(0,3).join('|').slice(0,120)
    }))""")
    for x in info: print(json.dumps(x, ensure_ascii=False))
    b.close()
