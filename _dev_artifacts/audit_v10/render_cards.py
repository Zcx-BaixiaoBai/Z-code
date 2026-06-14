from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', headless=True)
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.goto('file:///C:/Users/22481/Documents/Z-code/BUTTON_AUDIT_REPORT_v10.html')
    page.wait_for_timeout(3000)
    # Scroll to first card section
    page.evaluate("window.scrollTo(0, 3000)")
    page.wait_for_timeout(800)
    page.screenshot(path=r'C:\Users\22481\Documents\Z-code\_dev_artifacts\audit_v10\html_preview_cards.png', full_page=False)
    print('OK')
    b.close()
