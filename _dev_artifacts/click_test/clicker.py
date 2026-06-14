"""Click every interactive element on every page; capture screenshots + state."""
import os, json, time
from playwright.sync_api import sync_playwright

ROOT = r"C:\Users\22481\Documents\Z-code"
SCREEN_DIR = os.path.join(ROOT, "_dev_artifacts", "click_test", "screens")
os.makedirs(SCREEN_DIR, exist_ok=True)
results = []

PAGES = [
    ("login",       "/login",       False),
    ("register",    "/register",    False),
    ("work",        "/work",        True),
    ("qa",          "/qa",          True),
    ("kb",          "/kb",          True),
    ("workspace",   "/workspace",   True),
    ("settings",    "/settings",    True),
    ("admin_users", "/admin/users", True),
]

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(10000)
    console_errors = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: console_errors.append(f"PAGEERROR: {err}"))

    # Login
    page.goto("http://127.0.0.1:3000/login")
    page.wait_for_load_state("networkidle")
    page.fill('#login-username', "admin")
    page.fill('#login-password', "adminPass12")
    page.click('button[type="submit"]')
    # Wait for redirect to /work
    try:
        page.wait_for_url("**/work", timeout=15000)
    except:
        page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1.5)
    print(f"After login URL: {page.url}")

    for page_name, url, needs_auth in PAGES:
        print(f"\n=== Page: {page_name} ({url}) ===")
        try:
            page.goto(f"http://127.0.0.1:3000{url}")
            page.wait_for_load_state("networkidle", timeout=15000)
            time.sleep(1.0)
        except Exception as e:
            results.append({"page": page_name, "error": f"navigation: {e}"})
            continue

        page.screenshot(path=os.path.join(SCREEN_DIR, f"{page_name}_00_baseline.png"))

        selectors = ['button:visible', '[role="button"]:visible', 'a[href]:visible']
        all_elements = []
        for sel in selectors:
            try:
                els = page.locator(sel).all()
                for el in els:
                    try:
                        if el.is_visible() and el.is_enabled():
                            all_elements.append((sel, el))
                    except: pass
            except: pass

        seen = set()
        unique = []
        for sel, el in all_elements:
            try:
                h = el.element_handle()
                if h and id(h) not in seen:
                    seen.add(id(h))
                    unique.append((sel, el))
            except: pass

        print(f"  Found {len(unique)} clickable elements")
        for i, (sel, el) in enumerate(unique[:35]):
            try:
                txt = (el.text_content() or "").strip()[:50]
                href = el.get_attribute("href") or ""
                tag = el.evaluate("e => e.tagName")
                aria = el.get_attribute("aria-label") or ""
                pre_url = page.url
                pre_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                click_err = None
                try:
                    el.click(timeout=3000, force=False)
                except Exception as e:
                    click_err = str(e)[:80]
                    try:
                        el.click(timeout=2000, force=True)
                        click_err = None
                    except: pass
                time.sleep(0.4)
                post_url = page.url
                post_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                fname = f"{page_name}_{i+1:02d}.png"
                try:
                    page.screenshot(path=os.path.join(SCREEN_DIR, fname))
                except: pass
                toasts = page.locator('.toast, [role="status"], [role="alert"]').count()

                results.append({
                    "page": page_name, "index": i + 1, "tag": tag, "text": txt,
                    "href": href, "aria": aria, "click_error": click_err,
                    "url_changed": pre_url != post_url,
                    "modal_opened": post_modal > pre_modal,
                    "modal_count_after": post_modal, "toasts_after": toasts,
                    "screenshot": fname,
                })

                if post_modal > pre_modal:
                    try:
                        page.keyboard.press("Escape")
                        time.sleep(0.3)
                        for label in ["Cancel", "Close", "×", "X"]:
                            try:
                                page.locator(f'button:has-text("{label}")').first.click(timeout=800)
                                time.sleep(0.2)
                                break
                            except: pass
                    except: pass

                if pre_url != post_url and not post_url.startswith("http://127.0.0.1:3000" + url):
                    try:
                        page.goto(f"http://127.0.0.1:3000{url}")
                        page.wait_for_load_state("networkidle", timeout=10000)
                        time.sleep(0.5)
                    except: pass
            except Exception as e:
                results.append({"page": page_name, "index": i + 1, "error": str(e)[:80]})

    browser.close()

with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "click_log.json"), "w", encoding="utf-8") as f:
    json.dump({"results": results, "console_errors": console_errors[:50]}, f, ensure_ascii=False, indent=2)

print(f"\n=== DONE ===")
print(f"Total clicks: {len(results)}")
print(f"Console errors: {len(console_errors)}")
