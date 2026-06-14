# -*- coding: utf-8 -*-
# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright
import json

with sync_playwright() as pw:
    b = pw.chromium.launch(channel='msedge', headless=True)
    page = b.new_page(viewport={'width': 1440, 'height': 900})
    page.goto('http://127.0.0.1:3000/login', wait_until='networkidle')
    page.wait_for_timeout(600)
    page.fill('#login-username', 'admin')
    page.fill('#login-password', 'adminPass12')
    page.wait_for_timeout(300)
    page.click('button[type=submit]')
    page.wait_for_timeout(2500)
    print('URL after login:', page.url)
    theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
    print('theme:', theme)
    btns = page.evaluate("""Array.from(document.querySelectorAll('button')).map((b,i)=>({
        idx: i, text: (b.textContent||'').trim().slice(0,40),
        title: b.getAttribute('title'), aria: b.getAttribute('aria-label'),
        cls: (b.className||'').slice(0,60)
    }))""")
    print('--- BUTTONS ---')
    for x in btns[:30]: print(json.dumps(x, ensure_ascii=False))
    print('total:', len(btns))
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(800)
    palette_count = page.locator('[role=dialog]').count()
    print('dialog count after Ctrl+K:', palette_count)
    # All dialog-like elements
    dialogs = page.evaluate("""Array.from(document.querySelectorAll('[role=dialog], .modal, .palette, .command-palette')).length""")
    print('dialog-like elements:', dialogs)
    b.close()
