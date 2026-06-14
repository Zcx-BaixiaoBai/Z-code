"""Round 13 dual-theme per-button audit (v10, fixed).

For each of 8 pages, in BOTH dark and light themes:
  - Visit page
  - Enumerate clickable elements
  - For each element:
      1. Verify no modal is open (defensive); dismiss if needed
      2. BEFORE screenshot
      3. Click
      4. AFTER screenshot
      5. If a modal is now open, dismiss it (Cancel / Escape) before next iteration

The modal cleanup ensures that destructive actions (e.g. Sign out) don't
leave a confirmation modal overlaying every subsequent BEFORE shot.
"""
import os, json, time, base64, re
from playwright.sync_api import sync_playwright

ROOT = r"C:\Users\22481\Documents\Z-code"
AUDIT_DIR = os.path.join(ROOT, "_dev_artifacts", "audit_v10")
SHOT_DIR = os.path.join(AUDIT_DIR, "screens")
os.makedirs(SHOT_DIR, exist_ok=True)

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

THEMES = ["dark", "light"]

def switch_theme(page, theme):
    page.evaluate("""(t) => {
        try { localStorage.setItem('zcode.theme', t); } catch(e) {}
        document.documentElement.setAttribute('data-theme', t);
    }""", theme)
    page.wait_for_timeout(120)

def ensure_no_modal(page, max_wait_ms=2000):
    """If a modal is open, dismiss it via Cancel button or Escape."""
    try:
        if page.locator('.modal-overlay, [role=dialog]').count() == 0:
            return
        try:
            cancel = page.locator('.modal-actions .btn-secondary, [role=dialog] button:has-text("Cancel")').first
            if cancel.is_visible(timeout=500):
                cancel.click()
            else:
                raise RuntimeError('no cancel')
        except Exception:
            page.keyboard.press('Escape')
        try:
            page.wait_for_selector('.modal-overlay, [role=dialog]', state='detached', timeout=max_wait_ms)
        except Exception:
            pass
        page.wait_for_timeout(200)
    except Exception:
        try:
            page.keyboard.press('Escape')
            page.wait_for_timeout(300)
        except Exception:
            pass

def heuristic_role(tag, text, aria, href, has_icon, btn_type, aria_pressed, aria_expanded, aria_haspopup, disabled, is_in_form):
    text_l = (text or "").lower()
    aria_l = (aria or "").lower()
    full = text_l + " " + aria_l
    if disabled:
        return "disabled-state"
    if btn_type == "submit":
        return "form-submit"
    if aria_pressed in ("true", "false"):
        return "toggle"
    if aria_haspopup or aria_expanded:
        return "dropdown-trigger"
    if tag == "A" and href and href.startswith("/"):
        return "nav-link"
    if tag == "A" and href and (href.startswith("http") or href.startswith("#")):
        return "external-link"
    if "sign out" in full or "logout" in full:
        return "logout"
    if "delete" in full or "remove" in full or "trash" in full:
        return "destructive"
    if "refresh" in full or "reload" in full:
        return "refresh"
    if "save" in full or "submit" in full or "apply" in full:
        return "save"
    if "create" in full or "add" in full or "new" in full or "+" in (text or ""):
        return "create"
    if "switch" in aria_l or "tab" in aria_l:
        return "tab"
    if "send" in full or "ask" in full:
        return "send"
    if "theme" in full:
        return "theme-toggle"
    if has_icon and not text:
        return "icon-only"
    if tag == "BUTTON":
        return "action"
    return "other"

def score_button(btn):
    score = 0
    if not btn.get("click_error"):
        score += 2
    elif btn.get("click_error") and "force" in (btn.get("click_error", "").lower()):
        score += 1
    if btn.get("modal_opened") or btn.get("url_changed") or btn.get("toasts_after", 0) > 0:
        score += 2
    elif btn.get("disabled"):
        score += 1
    else:
        score += 0
    if btn.get("aria") or btn.get("text"):
        score += 2
    else:
        score += 0
    if btn.get("role") == "destructive" and btn.get("modal_opened"):
        score += 2
    elif btn.get("role") != "destructive":
        score += 2
    else:
        score += 0
    if btn.get("tag") in ("BUTTON", "A"):
        score += 2
    else:
        score += 1
    return score

results = []
console_errors = []

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: console_errors.append(f"PAGEERROR: {err}"))

    # Login
    page.goto("http://127.0.0.1:3000/login")
    page.wait_for_load_state("networkidle")
    switch_theme(page, "dark")
    page.fill("#login-username", "admin")
    page.fill("#login-password", "adminPass12")
    page.click('button[type="submit"]')
    try:
        page.wait_for_url("**/work", timeout=15000)
    except:
        page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1.5)

    # Initial: page overview screenshot for each page in both themes
    overview = []
    for page_name, url, _ in PAGES:
        try:
            page.goto(f"http://127.0.0.1:3000{url}")
            page.wait_for_load_state("networkidle", timeout=15000)
            time.sleep(0.8)
            for theme in THEMES:
                switch_theme(page, theme)
                fn = f"v10_{page_name}_overview_{theme}.png"
                page.screenshot(path=os.path.join(SHOT_DIR, fn))
                overview.append({"page": page_name, "theme": theme, "screenshot": fn})
        except Exception as e:
            overview.append({"page": page_name, "error": str(e)})

    # Per-button audit, both themes
    for page_name, url, needs_auth in PAGES:
        print(f"\n=== Page: {page_name} ({url}) ===")
        try:
            page.goto(f"http://127.0.0.1:3000{url}")
            page.wait_for_load_state("networkidle", timeout=15000)
            time.sleep(1.0)
        except Exception as e:
            results.append({"page": page_name, "error": f"navigation: {e}"})
            continue

        for theme in THEMES:
            switch_theme(page, theme)
            time.sleep(0.5)
            elements = page.evaluate(r"""() => {
              const out = [];
              const seen = new Set();
              document.querySelectorAll('button, [role="button"], a[href]').forEach((el) => {
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return;
                const style = window.getComputedStyle(el);
                if (style.visibility === 'hidden' || style.display === 'none') return;
                if (style.opacity === '0') return;
                const key = el.outerHTML.substring(0, 200);
                if (seen.has(key)) return;
                seen.add(key);
                const path = [];
                let cur = el;
                while (cur && cur !== document.body && path.length < 5) {
                  let sel = cur.tagName.toLowerCase();
                  if (cur.id) sel += '#' + cur.id;
                  else if (cur.className && typeof cur.className === 'string') {
                    sel += '.' + cur.className.split(/\s+/).filter(Boolean).slice(0,2).join('.');
                  }
                  path.unshift(sel);
                  cur = cur.parentElement;
                }
                out.push({
                  tag: el.tagName,
                  text: (el.textContent || '').trim().substring(0, 100),
                  aria: el.getAttribute('aria-label') || '',
                  href: el.getAttribute('href') || '',
                  type: el.getAttribute('type') || '',
                  disabled: el.disabled || el.getAttribute('disabled') !== null,
                  aria_pressed: el.getAttribute('aria-pressed'),
                  aria_expanded: el.getAttribute('aria-expanded'),
                  aria_haspopup: el.getAttribute('aria-haspopup'),
                  has_svg: !!el.querySelector('svg'),
                  in_form: !!el.closest('form'),
                  path: path.join(' > '),
                  rect: { x: rect.x, y: rect.y, w: rect.width, h: rect.height },
                });
              });
              return out;
            }""")
            print(f"  [{theme}] found {len(elements)} elements")
            for i, el_info in enumerate(elements):
                # Defensive: dismiss any leftover modal from a previous iteration
                ensure_no_modal(page)

                if not page.url.startswith(f"http://127.0.0.1:3000{url}"):
                    try:
                        page.goto(f"http://127.0.0.1:3000{url}")
                        page.wait_for_load_state("networkidle", timeout=10000)
                        switch_theme(page, theme)
                        time.sleep(0.5)
                        ensure_no_modal(page)
                    except: pass

                # Find element
                el = None
                if el_info["text"] and len(el_info["text"]) < 60:
                    txt = el_info["text"].replace('"', '\\"').replace("\\", "\\\\")
                    try:
                        el = page.locator("button:has-text(\"" + txt[:30] + "\")").first
                        if not el.is_visible(): el = None
                    except: el = None
                if el is None and el_info["aria"]:
                    try:
                        el = page.locator("[aria-label=\"" + el_info["aria"][:60] + "\"]").first
                        if not el.is_visible(): el = None
                    except: el = None
                if el is None and el_info["href"]:
                    try:
                        el = page.locator("a[href=\"" + el_info["href"] + "\"]").first
                        if not el.is_visible(): el = None
                    except: el = None
                if el is None:
                    continue

                # BEFORE
                before_fn = f"v10_{page_name}_btn{i+1:02d}_{theme}_before.png"
                try:
                    page.screenshot(path=os.path.join(SHOT_DIR, before_fn))
                except: pass
                pre_url = page.url
                pre_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                pre_pressed = el_info.get("aria_pressed")
                pre_expanded = el_info.get("aria_expanded")
                click_err = None
                try:
                    el.click(timeout=2500, force=False)
                except Exception as e:
                    click_err = str(e)[:80]
                time.sleep(0.5)
                post_url = page.url
                post_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                try:
                    post_pressed = el.get_attribute("aria-pressed")
                except: post_pressed = None
                try:
                    post_expanded = el.get_attribute("aria-expanded")
                except: post_expanded = None
                toasts = page.locator('.toast, [role="status"], [role="alert"]').count()
                after_fn = f"v10_{page_name}_btn{i+1:02d}_{theme}_after.png"
                try:
                    page.screenshot(path=os.path.join(SHOT_DIR, after_fn))
                except: pass

                role = heuristic_role(
                    el_info["tag"], el_info["text"], el_info["aria"],
                    el_info["href"], el_info["has_svg"], el_info["type"],
                    pre_pressed, pre_expanded, el_info["aria_haspopup"],
                    el_info["disabled"], el_info["in_form"]
                )
                btn = {
                    "page": page_name,
                    "url": url,
                    "theme": theme,
                    "index": i + 1,
                    "tag": el_info["tag"],
                    "text": el_info["text"][:80],
                    "aria": el_info["aria"],
                    "href": el_info["href"],
                    "type": el_info["type"],
                    "disabled": el_info["disabled"],
                    "has_icon": el_info["has_svg"],
                    "in_form": el_info["in_form"],
                    "role": role,
                    "aria_pressed_before": pre_pressed,
                    "aria_pressed_after": post_pressed,
                    "aria_expanded_before": pre_expanded,
                    "aria_expanded_after": post_expanded,
                    "click_error": click_err,
                    "url_changed": pre_url != post_url,
                    "url_before": pre_url,
                    "url_after": post_url,
                    "modal_opened": post_modal > pre_modal,
                    "toasts_after": toasts,
                    "screenshot_before": before_fn,
                    "screenshot_after": after_fn,
                }
                btn["score"] = score_button(btn)
                results.append(btn)

                # CLEANUP: dismiss any modal the click just opened
                # (e.g. Sign out confirmation) so the NEXT iteration starts clean
                ensure_no_modal(page)

    browser.close()

with open(os.path.join(AUDIT_DIR, "audit_v10_results.json"), "w", encoding="utf-8") as f:
    json.dump({"results": results, "console_errors": console_errors, "overview": overview}, f, ensure_ascii=False, indent=2)
print("\nSaved", len(results), "button records,", len(overview), "overviews,", len(console_errors), "console errors")
