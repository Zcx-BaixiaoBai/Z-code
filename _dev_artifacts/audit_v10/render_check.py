from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', headless=True)
    page = b.new_page(viewport={'width': 1400, 'height': 1000})
    page.goto('file:///C:/Users/22481/Documents/Z-code/BUTTON_AUDIT_REPORT_v10.html')
    page.wait_for_timeout(4000)
    title = page.title()
    cards = page.evaluate("document.querySelectorAll('.card').length")
    images = page.evaluate("document.querySelectorAll('.shot-cell img').length")
    page.screenshot(path=r'C:\Users\22481\Documents\Z-code\_dev_artifacts\audit_v10\html_preview_top.png', full_page=False)
    print('title:', title)
    print('cards rendered:', cards)
    print('images rendered:', images)
    b.close()
