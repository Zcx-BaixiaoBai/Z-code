"""Re-scan the page DOM via Playwright to count buttons with/without aria-label."""
from playwright.sync_api import sync_playwright
import json

PAGES = ["/work", "/qa", "/kb", "/workspace", "/settings", "/admin/users"]

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(10000)

    # Login
    page.goto("http://127.0.0.1:3000/login")
    page.wait_for_load_state("networkidle")
    page.fill('#login-username', "admin")
    page.fill('#login-password', "adminPass12")
    page.click('button[type="submit"]')
    try:
        page.wait_for_url("**/work", timeout=15000)
    except: page.wait_for_load_state("networkidle", timeout=10000)
    import time; time.sleep(1.5)

    report = {}
    for path in PAGES:
        page.goto(f"http://127.0.0.1:3000{path}")
        page.wait_for_load_state("networkidle", timeout=15000)
        time.sleep(0.8)
        buttons = page.locator('button:visible').all()
        data = []
        for b in buttons:
            try:
                text = (b.text_content() or "").strip()
                aria = b.get_attribute("aria-label") or ""
                title = b.get_attribute("title") or ""
                pressed = b.get_attribute("aria-pressed")
                tag = b.evaluate("e => e.tagName")
                # Detect icon-only: text is empty AND has <svg> child
                has_icon = b.locator("svg").count() > 0
                is_icon_only = (len(text) == 0) and has_icon
                data.append({
                    "text": text[:40],
                    "aria_label": aria,
                    "title": title[:40],
                    "is_icon_only": is_icon_only,
                    "aria_pressed": pressed,
                })
            except: pass
        total = len(data)
        with_aria = sum(1 for d in data if d["aria_label"])
        icon_only_no_aria = sum(1 for d in data if d["is_icon_only"] and not d["aria_label"])
        title_only = sum(1 for d in data if not d["aria_label"] and d["title"] and d["is_icon_only"])
        report[path] = {
            "total_buttons": total,
            "with_aria_label": with_aria,
            "icon_only_no_aria": icon_only_no_aria,
            "icon_only_title_only": title_only,
            "buttons": data,
        }
        print(f"{path}: total={total} aria={with_aria} icon-only-no-aria={icon_only_no_aria} title-only={title_only}")

    browser.close()

with open(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\click_test\aria_report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
print("Saved aria_report.json")
