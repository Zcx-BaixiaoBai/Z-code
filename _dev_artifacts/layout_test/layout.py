"""Layout test: capture each page at 3 viewports, measure layout integrity."""
import os, json
from playwright.sync_api import sync_playwright

ROOT = r"C:\Users\22481\Documents\Z-code"
SCREEN_DIR = os.path.join(ROOT, "_dev_artifacts", "layout_test", "screens")
os.makedirs(SCREEN_DIR, exist_ok=True)

VIEWPORTS = [
    ("mobile",  375, 800),
    ("tablet",  768, 900),
    ("desktop", 1440, 900),
]
PAGES_AUTH = ["/work", "/qa", "/kb", "/workspace", "/settings", "/admin/users"]
PAGES_NOAUTH = ["/login", "/register"]

def login(page):
    page.goto("http://127.0.0.1:3000/login")
    page.wait_for_load_state("networkidle")
    page.fill('#login-username', "admin")
    page.fill('#login-password', "adminPass12")
    page.click('button[type="submit"]')
    try:
        page.wait_for_url("**/work", timeout=15000)
    except: page.wait_for_load_state("networkidle", timeout=10000)
    import time; time.sleep(1.5)

layout_report = {}

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for vp_name, w, h in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        page.set_default_timeout(10000)
        login(page)
        layout_report[vp_name] = {"width": w, "height": h, "pages": {}}

        # Test pages
        for path in PAGES_AUTH:
            try:
                page.goto(f"http://127.0.0.1:3000{path}")
                page.wait_for_load_state("networkidle", timeout=15000)
                import time; time.sleep(0.8)
                # Take screenshot
                fname = f"{vp_name}_{path.strip('/').replace('/', '_')}.png"
                page.screenshot(path=os.path.join(SCREEN_DIR, fname), full_page=True)
                # Measure: does body have horizontal overflow?
                metrics = page.evaluate("""() => {
                    const body = document.body;
                    const html = document.documentElement;
                    return {
                        bodyWidth: body.scrollWidth,
                        bodyHeight: body.scrollHeight,
                        htmlWidth: html.scrollWidth,
                        windowWidth: window.innerWidth,
                        hasHorizontalOverflow: body.scrollWidth > window.innerWidth + 5,
                        // Has sidebar?
                        hasSidebar: !!document.querySelector('aside, [data-layout="sidebar"]'),
                        // Has header?
                        hasHeader: !!document.querySelector('header, .header-bar, [data-layout="header"]'),
                        // Has main content?
                        hasMain: !!document.querySelector('main, [data-layout="main"]'),
                        // Is there a layout container?
                        hasContainer: !!document.querySelector('[class*="container"], [class*="page-gutter"]'),
                    };
                }""")
                # Count visible elements
                button_count = page.locator('button:visible').count()
                link_count = page.locator('a:visible').count()
                metrics['button_count'] = button_count
                metrics['link_count'] = link_count
                layout_report[vp_name]["pages"][path] = metrics
            except Exception as e:
                layout_report[vp_name]["pages"][path] = {"error": str(e)[:120]}

        # Login page (not authed)
        try:
            # Logout first
            page.goto("http://127.0.0.1:3000/login")
            page.wait_for_load_state("networkidle")
            fname = f"{vp_name}_login.png"
            page.screenshot(path=os.path.join(SCREEN_DIR, fname), full_page=True)
            metrics = page.evaluate("""() => {
                const body = document.body;
                return {
                    bodyWidth: body.scrollWidth,
                    windowWidth: window.innerWidth,
                    hasHorizontalOverflow: body.scrollWidth > window.innerWidth + 5,
                    hasMain: !!document.querySelector('main, [data-layout="main"]'),
                };
            }""")
            layout_report[vp_name]["pages"]["/login"] = metrics
        except Exception as e:
            layout_report[vp_name]["pages"]["/login"] = {"error": str(e)[:120]}

        ctx.close()
    browser.close()

# Save
with open(os.path.join(ROOT, "_dev_artifacts", "layout_test", "layout_report.json"), "w", encoding="utf-8") as f:
    json.dump(layout_report, f, ensure_ascii=False, indent=2)

# Print summary
print("\n=== Layout integrity summary ===")
for vp_name, data in layout_report.items():
    print(f"\n[{vp_name}] {data['width']}x{data['height']}")
    for path, m in data["pages"].items():
        if "error" in m:
            print(f"  {path}: ERROR {m['error'][:80]}")
            continue
        issues = []
        if m.get("hasHorizontalOverflow"):
            issues.append(f"horizontal overflow ({m['bodyWidth']}>{m['windowWidth']})")
        if vp_name == "desktop" and not m.get("hasMain"):
            issues.append("missing main element")
        print(f"  {path:14} btns={m.get('button_count','?'):>2} links={m.get('link_count','?'):>2}  {'OK' if not issues else ' | '.join(issues)}")
