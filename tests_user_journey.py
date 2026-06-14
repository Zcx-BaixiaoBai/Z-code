# -*- coding: utf-8 -*-
"""Comprehensive user-journey Playwright test for Z-code Enterprise.
Puts screenshots in browser_screens/ and findings in browser_screens/findings.json.
"""
import os, sys, json, time
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

ROOT = r'C:\Users\22481\Documents\Z-code'
SCREEN_DIR = os.path.join(ROOT, 'browser_screens')
os.makedirs(SCREEN_DIR, exist_ok=True)

findings = []
def observe(category, severity, summary, detail=''):
    findings.append({"category": category, "severity": severity, "summary": summary, "detail": detail})
    icon = {"BLOCKER": "X", "P0": "!!", "P1": "!", "P2": "?", "OK": "OK"}.get(severity, "?")
    print(f"  [{icon}] [{category}] {summary}" + (f" - {detail}" if detail else ""))

def shot(page, name):
    path = os.path.join(SCREEN_DIR, name)
    page.screenshot(path=path, full_page=True)
    print(f"    shot -> browser_screens/{name}")

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.set_default_timeout(15000)

    console_errors = []
    page.on("console", lambda msg: console_errors.append(f"{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: console_errors.append(f"pageerror: {err}"))

    print("\n[1] LOGIN FLOW")
    page.goto("http://localhost:3000/login")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(800)
    shot(page, "01_login.png")

    has_register_link = page.evaluate("() => !!document.querySelector('a[href*=register], button') && Array.from(document.querySelectorAll('a, button')).some(el => /register/i.test(el.innerText||''))")
    observe("LOGIN", "OK" if has_register_link else "P1", "Login page has Register entry" if has_register_link else "Login page has no Register link/button")

    page.fill("input[type=text]", "admin")
    page.fill("input[type=password]", "adminPass12")
    page.click("button[type=submit]")
    try:
        page.wait_for_url("**/work**", timeout=10000)
        observe("LOGIN", "OK", "admin login successful", "redirected to /work")
    except Exception as e:
        observe("LOGIN", "BLOCKER", f"admin login failed: {e}")
        page.screenshot(path=os.path.join(SCREEN_DIR, "01b_login_failed.png"), full_page=True)
        sys.exit(1)

    shot(page, "02_work.png")

    print("\n[2] /work - Main entry point")
    page.wait_for_timeout(1500)
    pills_visible = page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('button'));
        const labels = buttons.map(b => (b.innerText || b.getAttribute('aria-label') || '').toLowerCase());
        return { total: buttons.length, hasGoal: labels.some(l => l.includes('goal')),
                 hasPlan: labels.some(l => l.includes('plan')),
                 hasCU: labels.some(l => l.includes('computer') || l.includes('use')) };
    }""")
    print(f"    pills: {pills_visible}")
    observe("WORK", "OK" if all(pills_visible[k] for k in ["hasGoal","hasPlan","hasCU"]) else "P1",
            f"top pills present: {pills_visible}")

    ta = page.query_selector_all("textarea")
    if ta:
        ta[0].fill("What can you do?")
        sent = False
        for b in page.query_selector_all("button"):
            t = ((b.get_attribute("title") or "") + (b.get_attribute("aria-label") or "")).lower()
            if "send" in t:
                b.click()
                sent = True
                break
        if not sent:
            ta[0].press("Control+Enter")
        page.wait_for_timeout(5000)
        shot(page, "03_work_after_send.png")
        bubbles = page.query_selector_all(".chat-bubble-assistant")
        if bubbles:
            ans = bubbles[-1].inner_text()
            is_mock = "take care" in ans.lower() and "engaged computer use" in ans.lower()
            if is_mock:
                observe("WORK", "P0", "/work assistant reply is composeAnswer mock (no backend call)", f"len={len(ans)}")
            else:
                observe("WORK", "OK", "/work assistant reply from real backend", f"len={len(ans)} preview={ans[:100]!r}")

    print("\n[3] /qa - Knowledge base Q and A")
    page.click("a[href=\"/qa\"]") if page.query_selector("a[href=\"/qa\"]") else page.goto("http://localhost:3000/qa")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)
    shot(page, "04_qa.png")

    ta = page.query_selector_all("textarea")
    if ta:
        ta[0].fill("Summarize the engineering stack")
        sent = False
        for b in page.query_selector_all("button"):
            t = ((b.get_attribute("title") or "") + (b.get_attribute("aria-label") or "")).lower()
            if "send" in t:
                b.click()
                sent = True
                break
        if not sent:
            ta[0].press("Control+Enter")
        page.wait_for_timeout(5000)
        shot(page, "05_qa_after_ask.png")
        bubbles = page.query_selector_all(".chat-bubble-assistant")
        if bubbles:
            ans = bubbles[-1].inner_text()
            if "Failed to fetch" in ans or "500" in ans or "relevant_chunks" in ans:
                observe("QA", "P0", "/qa returns 500 or Failed to fetch for any question (E1 NameError regression)", f"preview={ans[:160]!r}")
            elif "could not find" in ans.lower():
                observe("QA", "OK", "/qa gracefully reports no match (no chunks in this fresh DB)")
            else:
                has_term = any(t in ans.lower() for t in ["engineering","fastapi","react","typescript","stack","z-code"])
                observe("QA", "OK" if has_term else "P2", f"/qa answer preview: {ans[:120]!r}")

    print("\n[4] /kb - Knowledge base")
    page.goto("http://localhost:3000/kb")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)
    shot(page, "06_kb.png")

    has_tree = page.evaluate("() => !!document.querySelector('aside, [class*=sidebar], [class*=tree]')")
    observe("KB", "OK" if has_tree else "P2", f"KB tree panel rendered: {has_tree}")

    print("\n[5] /workspace - Goal/Plan/Computer-Use")
    page.goto("http://localhost:3000/workspace")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)
    shot(page, "07_workspace.png")

    body = page.inner_text("body") or ""
    has_goal = "goal" in body.lower()
    has_plan = "plan" in body.lower()
    has_cu = "computer" in body.lower() or "computer use" in body.lower()
    observe("WORKSPACE", "OK" if (has_goal and has_plan and has_cu) else "P1",
            f"workspace shows: goal={has_goal} plan={has_plan} computer-use={has_cu}")

    print("\n[6] /settings - 4 tabs")
    page.goto("http://localhost:3000/settings")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)
    shot(page, "08_settings_general.png")

    tabs = page.evaluate("""() => {
        return Array.from(document.querySelectorAll('button, [role=tab]'))
            .map(b => (b.innerText || '').trim()).filter(t => t && t.length < 30);
    }""")
    print(f"    tabs: {tabs}")
    expected = ["General", "Models", "Workspace", "Admin"]
    has_all = all(any(e.lower() in t.lower() for t in tabs) for e in expected)
    observe("SETTINGS", "OK" if has_all else "P2", f"settings tabs: {tabs[:8]}")

    for b in page.query_selector_all("button, [role=tab]"):
        if "workspace" in (b.inner_text() or "").lower():
            b.click(); break
    page.wait_for_timeout(800)
    shot(page, "09_settings_workspace_tab.png")

    for b in page.query_selector_all("button, [role=tab]"):
        if "models" in (b.inner_text() or "").lower():
            b.click(); break
    page.wait_for_timeout(800)
    shot(page, "10_settings_models_tab.png")

    for b in page.query_selector_all("button, [role=tab]"):
        if "admin" in (b.inner_text() or "").lower():
            b.click(); break
    page.wait_for_timeout(800)
    shot(page, "11_settings_admin_tab.png")

    admin_json_visible = page.evaluate("() => { const ta = document.querySelector('textarea'); return ta ? ta.value.length : 0; }")
    observe("SETTINGS", "OK" if admin_json_visible > 0 else "P1",
            f"admin tab shows JSON editor ({admin_json_visible} chars preloaded)")

    print("\n[7] /admin/users - Identity and user management")
    page.goto("http://localhost:3000/admin/users")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)
    shot(page, "12_admin_users.png")

    body = page.inner_text("body") or ""
    has_identities_panel = "identities" in body.lower() or "create identity" in body.lower()
    has_user_count = "1" in body and "admin" in body.lower()
    observe("ADMIN", "OK" if (has_identities_panel and has_user_count) else "P1",
            f"/admin/users: identities panel={has_identities_panel}, shows user_count={has_user_count}")

    print("\n[8] <html lang> + a11y")
    lang = page.evaluate("() => document.documentElement.lang")
    observe("A11Y", "OK" if lang in ("en", "zh-CN", "en-us", "zh") else "P1", f"<html lang>={lang!r}")

    svg_info = page.evaluate("""() => {
        const svgs = document.querySelectorAll('svg');
        return Array.from(svgs).slice(0, 5).map(s => ({
            role: s.getAttribute('role'),
            aria: s.getAttribute('aria-label'),
            hasTitle: !!s.querySelector('title'),
        }));
    }""")
    zcode_a11y = any(s.get("aria") and "zcode" in s["aria"].lower() for s in svg_info)
    observe("A11Y", "OK" if zcode_a11y else "P1",
            f"ZCodeLogo a11y attributes present={zcode_a11y}")

    print("\n[9] Computer-Use banner")
    import urllib.request
    b = urllib.request.urlopen(urllib.request.Request(
        "http://127.0.0.1:8000/api/v1/auth/login", method="POST",
        data=json.dumps({"username": "admin", "password": "adminPass12"}).encode(),
        headers={"Content-Type": "application/json"})).read()
    admin_token = json.loads(b)["access_token"]
    urllib.request.urlopen(urllib.request.Request(
        "http://127.0.0.1:8000/api/v1/workspace/computer-use", method="PUT",
        data=json.dumps({"status": "active", "active_tools": ["terminal", "browser"]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"})).read()

    page.goto("http://localhost:3000/qa")
    page.wait_for_timeout(7000)
    shot(page, "13_qa_with_cu_banner.png")

    banner = page.query_selector(".computer-use-banner")
    pe = page.evaluate("""() => {
        const b = document.querySelector('.computer-use-banner');
        return b ? getComputedStyle(b).pointerEvents : null;
    }""")
    if banner and pe == "none":
        observe("CU-BANNER", "OK", "CU banner appears and is pointer-events: none (will not block clicks)")
    elif banner:
        observe("CU-BANNER", "P1", f"CU banner appears but pointer-events={pe!r} (may block clicks)")
    else:
        observe("CU-BANNER", "P1", "CU banner did not appear after PUT active")

    urllib.request.urlopen(urllib.request.Request(
        "http://127.0.0.1:8000/api/v1/workspace/computer-use", method="PUT",
        data=json.dumps({"status": "idle"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"})).read()

    print("\n[10] Console / page errors")
    if console_errors:
        observe("CONSOLE", "P1", f"{len(console_errors)} console errors during the run")
        for e in console_errors[:10]:
            print(f"    ! {e}")
    else:
        observe("CONSOLE", "OK", "no console errors during the run")

    browser.close()

findings_path = os.path.join(SCREEN_DIR, "findings.json")
with open(findings_path, "w", encoding="utf-8") as f:
    json.dump(findings, f, ensure_ascii=False, indent=2)

print("\n========================================")
print("SUMMARY")
print("========================================")
by_sev = {}
for f in findings:
    by_sev.setdefault(f["severity"], 0)
    by_sev[f["severity"]] += 1
for s in ["BLOCKER", "P0", "P1", "P2", "OK"]:
    if s in by_sev:
        print(f"  {s}: {by_sev[s]}")
print(f"  total: {len(findings)} observations")
print(f"  findings: browser_screens/findings.json")
pngs = [x for x in os.listdir(SCREEN_DIR) if x.endswith(".png")]
print(f"  screenshots: browser_screens/{len(pngs)} PNGs")
