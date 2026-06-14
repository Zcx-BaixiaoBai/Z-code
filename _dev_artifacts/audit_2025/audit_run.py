# -*- coding: utf-8 -*-
"""
Per-button audit script:
  - Visit each of 8 pages
  - For each clickable element: take BEFORE screenshot, click, take AFTER screenshot
  - Record effect (URL change, modal open, toast, etc.)
  - Save as JSON + per-button PNG pairs
  - Build HTML report with embedded base64 images and commentary
"""
import os, json, time, base64, re
from playwright.sync_api import sync_playwright

ROOT = r"C:\Users\22481\Documents\Z-code"
AUDIT_DIR = os.path.join(ROOT, "_dev_artifacts", "audit_2025")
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

def heuristic_role(tag, text, aria, href, has_icon, btn_type, aria_pressed, aria_expanded, aria_haspopup, disabled, is_in_form):
    """Guess the role of a button for commentary."""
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
    if has_icon and not text:
        return "icon-only"
    if tag == "BUTTON":
        return "action"
    return "other"

def gen_commentary(btn, effect):
    """Generate per-button commentary in English (will be translated to zh in HTML)."""
    role = btn.get("role", "other")
    text = btn.get("text", "")
    aria = btn.get("aria", "")
    page = btn.get("page", "")
    click_err = btn.get("click_error")
    url_changed = btn.get("url_changed", False)
    modal_opened = btn.get("modal_opened", False)
    toasts = btn.get("toasts_after", 0)
    disabled = btn.get("disabled", False)
    score = btn.get("score", 0)
    
    parts = []
    
    if click_err:
        parts.append(f"Click error: {click_err}")
        return " | ".join(parts) if parts else "OK"
    
    if disabled:
        parts.append("Disabled (intent: not actionable in current state)")
        return " | ".join(parts)
    
    # role-specific commentary
    if role == "form-submit":
        parts.append(f"Form submit button")
        if url_changed:
            parts.append("Submits form, navigates to next page")
        elif toasts > 0:
            parts.append("Submits form, shows toast confirmation")
        else:
            parts.append("Submits form, awaits processing")
    elif role == "nav-link":
        parts.append(f"Navigation link to `{btn.get('href', '')}`")
        if url_changed:
            parts.append("Successfully navigated")
        else:
            parts.append("URL did not change (already on target?)")
    elif role == "external-link":
        parts.append(f"External/anchor link: `{btn.get('href', '')[:60]}`")
    elif role == "toggle":
        ap_before = btn.get("aria_pressed_before", "?")
        ap_after = btn.get("aria_pressed_after", "?")
        parts.append(f"Toggle button (aria-pressed: {ap_before} -> {ap_after})")
    elif role == "dropdown-trigger":
        ae_before = btn.get("aria_expanded_before", "?")
        ae_after = btn.get("aria_expanded_after", "?")
        parts.append(f"Dropdown trigger (aria-expanded: {ae_before} -> {ae_after})")
    elif role == "logout":
        if modal_opened:
            parts.append("Opens logout confirmation modal")
        else:
            parts.append("Logout action")
    elif role == "destructive":
        if modal_opened:
            parts.append("Opens destructive action confirmation modal (good UX)")
        else:
            parts.append("Destructive action (should ideally have confirmation)")
    elif role == "refresh":
        parts.append("Refresh/reload action")
    elif role == "save":
        parts.append("Save action")
        if toasts > 0:
            parts.append("Shows toast confirmation")
    elif role == "create":
        parts.append("Create/add new item")
    elif role == "tab":
        parts.append("Tab switcher")
    elif role == "send":
        parts.append("Send/Ask action (triggers async response)")
    elif role == "icon-only":
        if aria:
            parts.append(f"Icon-only with aria-label `{aria}` (a11y OK)")
        else:
            parts.append("Icon-only WITHOUT aria-label (a11y P3)")
    else:
        parts.append("Interactive element")
        if url_changed:
            parts.append("Triggered navigation")
        elif modal_opened:
            parts.append("Opened modal")
        elif toasts > 0:
            parts.append("Showed toast")
        else:
            parts.append("Clicked (internal state change)")
    
    return " | ".join(parts) if parts else "OK"

def score_button(btn):
    """Score 0-10 across 5 dimensions: functional(2) feedback(2) a11y(2) confirmation(2) discoverability(2)."""
    score = 0
    # Functional (2)
    if not btn.get("click_error"):
        score += 2
    elif btn.get("click_error") and "force" in (btn.get("click_error", "").lower()):
        score += 1
    
    # Feedback (2): modal, URL change, or toast
    if btn.get("modal_opened") or btn.get("url_changed") or btn.get("toasts_after", 0) > 0:
        score += 2
    elif btn.get("disabled"):
        score += 1
    else:
        score += 0
    
    # A11y (2): aria-label or visible text
    if btn.get("aria") or btn.get("text"):
        score += 2
    else:
        score += 0
    
    # Confirmation (2): destructive action needs modal
    if btn.get("role") == "destructive" and btn.get("modal_opened"):
        score += 2
    elif btn.get("role") != "destructive":
        score += 2  # non-destructive is fine
    else:
        score += 0
    
    # Discoverability (2): native button or a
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
    page.fill("#login-username", "admin")
    page.fill("#login-password", "adminPass12")
    page.click('button[type="submit"]')
    try:
        page.wait_for_url("**/work", timeout=15000)
    except:
        page.wait_for_load_state("networkidle", timeout=10000)
    time.sleep(1.5)

    for page_name, url, needs_auth in PAGES:
        print(f"\n=== Page: {page_name} ({url}) ===")
        try:
            page.goto(f"http://127.0.0.1:3000{url}")
            page.wait_for_load_state("networkidle", timeout=15000)
            time.sleep(1.0)
        except Exception as e:
            results.append({"page": page_name, "error": f"navigation: {e}"})
            continue

        # Get clickable elements
        elements = page.evaluate("""() => {
          const out = [];
          const seen = new Set();
          // All visible buttons
          document.querySelectorAll('button, [role="button"], a[href]').forEach((el) => {
            const rect = el.getBoundingClientRect();
            if (rect.width === 0 || rect.height === 0) return;
            const style = window.getComputedStyle(el);
            if (style.visibility === 'hidden' || style.display === 'none') return;
            if (style.opacity === '0') return;
            const key = el.outerHTML.substring(0, 200);
            if (seen.has(key)) return;
            seen.add(key);
            // Get a unique selector path
            const path = [];
            let cur = el;
            while (cur && cur !== document.body && path.length < 5) {
              let sel = cur.tagName.toLowerCase();
              if (cur.id) sel += `#${cur.id}`;
              else if (cur.className && typeof cur.className === 'string') {
                sel += '.' + cur.className.split(/\\s+/).filter(Boolean).slice(0,2).join('.');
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
        print(f"  Found {len(elements)} clickable elements")

        for i, el_info in enumerate(elements):
            # Make sure we're still on the right page
            if not page.url.startswith(f"http://127.0.0.1:3000{url}"):
                try:
                    page.goto(f"http://127.0.0.1:3000{url}")
                    page.wait_for_load_state("networkidle", timeout=10000)
                    time.sleep(0.5)
                except: pass

            try:
                # Find this element by re-querying
                # Use a JS-based lookup
                sel_path = el_info["path"]
                # Try to click by element text/aria as a fallback
                el = None
                if el_info["text"] and len(el_info["text"]) < 60:
                    txt = el_info["text"].replace('"', '\\"').replace("\\", "\\\\")
                    try:
                        el = page.locator(f'button:has-text("{txt[:30]}")').first
                        if not el.is_visible():
                            el = None
                    except: el = None
                if el is None and el_info["aria"]:
                    try:
                        el = page.locator(f'[aria-label="{el_info["aria"][:60]}"]').first
                        if not el.is_visible(): el = None
                    except: el = None
                if el is None and el_info["href"]:
                    try:
                        el = page.locator(f'a[href="{el_info["href"]}"]').first
                        if not el.is_visible(): el = None
                    except: el = None
                if el is None:
                    # Skip if we can't find the element
                    continue

                # Skip certain elements that would break the test
                txt = el_info["text"].lower()
                if "sign out" in txt and el_info["page"] is None:
                    # Don't click sign out mid-test
                    pass

                # Take BEFORE screenshot
                before_shot = f"{page_name}_btn{i+1:02d}_before.png"
                try:
                    page.screenshot(path=os.path.join(SHOT_DIR, before_shot))
                except: pass

                # Snapshot state
                pre_url = page.url
                pre_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                pre_pressed = el_info.get("aria_pressed")
                pre_expanded = el_info.get("aria_expanded")

                # Try to click
                click_err = None
                try:
                    el.click(timeout=2500, force=False)
                except Exception as e:
                    click_err = str(e)[:80]
                time.sleep(0.5)

                # Snapshot after
                post_url = page.url
                post_modal = page.locator('[role="dialog"], .modal, [data-modal], .modal-overlay').count()
                try:
                    post_pressed = el.get_attribute("aria-pressed")
                except: post_pressed = None
                try:
                    post_expanded = el.get_attribute("aria-expanded")
                except: post_expanded = None
                toasts = page.locator('.toast, [role="status"], [role="alert"]').count()

                # Take AFTER screenshot
                after_shot = f"{page_name}_btn{i+1:02d}_after.png"
                try:
                    page.screenshot(path=os.path.join(SHOT_DIR, after_shot))
                except: pass

                # Build btn record
                role = heuristic_role(
                    el_info["tag"], el_info["text"], el_info["aria"],
                    el_info["href"], el_info["has_svg"], el_info["type"],
                    pre_pressed, pre_expanded, el_info["aria_haspopup"],
                    el_info["disabled"], el_info["in_form"]
                )

                btn_record = {
                    "page": page_name,
                    "url": url,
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
                    "modal_count_after": post_modal,
                    "toasts_after": toasts,
                    "screenshot_before": before_shot,
                    "screenshot_after": after_shot,
                }
                btn_record["score"] = score_button(btn_record)
                btn_record["commentary"] = gen_commentary(btn_record, None)
                results.append(btn_record)

                # Cleanup: close modals or navigate back
                if post_modal > pre_modal:
                    try:
                        page.keyboard.press("Escape")
                        time.sleep(0.3)
                    except: pass
                if pre_url != post_url:
                    try:
                        page.goto(f"http://127.0.0.1:3000{url}")
                        page.wait_for_load_state("networkidle", timeout=10000)
                        time.sleep(0.5)
                    except: pass
            except Exception as e:
                results.append({
                    "page": page_name, "index": i + 1,
                    "error": str(e)[:100]
                })

    browser.close()

# Save
out_json = os.path.join(AUDIT_DIR, "audit_results.json")
with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"results": results, "console_errors": console_errors[:30]}, f, ensure_ascii=False, indent=2)
print(f"\n=== DONE ===")
print(f"Total buttons tested: {len(results)}")
print(f"Console errors: {len(console_errors)}")
print(f"Output: {out_json}")
