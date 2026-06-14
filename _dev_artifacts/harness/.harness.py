# -*- coding: utf-8 -*-
"""Harness v4: start uvicorn + vite, run API+UI, focused v3 retest + new probes."""
import os, sys, json, time, subprocess, urllib.request, socket, traceback, importlib.util, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Users\22481\Documents\Z-code"
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")
LOG = os.path.join(ROOT, ".harness.log")
open(LOG, "w", encoding="utf-8").close()

def log(msg):
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")

def port_open(host, port, t=45):
    end = time.time() + t
    while time.time() < end:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.4)
    return False

def http(method, path, body=None, token=None, timeout=15):
    url = path if path.startswith("http") else "http://127.0.0.1:8000" + path
    headers = {"Content-Type": "application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, repr(e)

def run_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
        return True
    except SystemExit as e:
        log(f"  {name} SystemExit({e.code})")
        return e.code == 0
    except Exception as e:
        log(f"  {name} EXCEPTION {e!r}")
        traceback.print_exc()
        return False

# ---------- start backend ----------
log("[harness] starting backend 8000")
b = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=BACKEND,
    stdout=open(os.path.join(BACKEND, ".h.b.out"), "w"),
    stderr=open(os.path.join(BACKEND, ".h.b.err"), "w"),
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 8000, t=45), "backend fail"
log("[harness] backend up")

# ---------- start vite ----------
log("[harness] starting vite 3000")
v = subprocess.Popen(["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1"],
    cwd=FRONTEND,
    stdout=open(os.path.join(FRONTEND, ".h.f.out"), "w"),
    stderr=open(os.path.join(FRONTEND, ".h.f.err"), "w"),
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 3000, t=60), "vite fail"
log("[harness] vite up")
time.sleep(2)

# ---------- login as admin ----------
code, body = http("POST", "/api/v1/auth/login", {"username": "admin", "password": "adminPass12"})
if code != 200:
    log(f"FATAL login: {code} {body}"); sys.exit(2)
admin_token = json.loads(body)["access_token"]
log("[harness] admin login ok")

# =====================================================================
# A. REGRESSION: tests_api_regress.py
# =====================================================================
log("\n=== A. API regression (re-run) ===")
run_module(os.path.join(ROOT, "tests_api_regress.py"), "tests_api_regress")

# =====================================================================
# B. v3 RETEST: re-probe the 14 v3 findings (W-1..W-14)
# =====================================================================
log("\n=== B. v3 retest (W-1..W-14 reprobes) ===")

# W-3: kb_id UUID validation
code, body = http("POST", "/api/v1/qa/ask", {"question": "test", "kb_id": "not-a-uuid"}, admin_token)
log(f"  W-3 kb_id=not-a-uuid -> {code} | {body[:200]}")

# W-3': missing kb field
code, body = http("POST", "/api/v1/qa/ask", {"question": "test"}, admin_token)
log(f"  W-3' no kb_id -> {code} | {body[:120]}")

# W-4: admin JSON unknown fields
for payload in [{"garbage_field": True}, {"identity_grants": "not-a-list"}, {"retention_days": -1}, {}, {"models": None, "skills": None, "mcp": None, "plugins": None, "security": None, "kb": None}]:
    code, body = http("PUT", "/api/v1/settings/admin", payload, admin_token)
    log(f"  W-4 admin PUT {payload} -> {code} | {body[:120]}")

# W-5: rate limit
log("  W-5 register 6x (after fresh window):")
for i in range(6):
    code, body = http("POST", "/api/v1/auth/register", {"username": f"v4_{int(time.time())}_{i}", "password": "GoodPass123"})
    log(f"    reg{i} {code} | {body[:80]}")

# W-6: duplicate username (after window)
time.sleep(2)
code, body = http("POST", "/api/v1/auth/register", {"username": "admin", "password": "GoodPass123"})
log(f"  W-6 dup 'admin' (right after burst) -> {code} | {body[:120]}")

# =====================================================================
# C. NEW PROBES: deep surface (not in v3)
# =====================================================================
log("\n=== C. NEW PROBES (v4) ===")

# C1: workspace full state machine
code, body = http("PUT", "/api/v1/workspace/goal", {"title": "v4 test goal", "status": "in_progress", "summary": "auto"}, admin_token)
log(f"  C1.1 PUT goal -> {code} | {body[:200]}")
code, body = http("GET", "/api/v1/workspace/status", admin_token)
log(f"  C1.2 GET status -> {code} | {body[:300]}")

# C2: plan with empty / very long
for payload in [{"steps": []}, {"steps": ["x"*2000]}, {"current_step": ""}]:
    code, body = http("PUT", "/api/v1/workspace/plan", payload, admin_token)
    log(f"  C2 PUT plan {payload} -> {code} | {body[:120]}")

# C3: computer-use state machine (active / idle / blocked)
for st, tools in [("active", ["terminal"]), ("blocked", ["terminal", "browser"]), ("idle", []), ("weird_status_value", [])]:
    code, body = http("PUT", "/api/v1/workspace/computer-use", {"status": st, "active_tools": tools}, admin_token)
    log(f"  C3 CU PUT status={st!r} -> {code} | {body[:120]}")

# C4: invalid operator preferences
for lang, theme in [("klingon", "dark"), ("en", "neon"), ("zh", "dark")]:
    code, body = http("PUT", "/api/v1/settings/operator", {"language": lang, "theme": theme, "notifications": False, "default_kb": None}, admin_token)
    log(f"  C4 operator lang={lang!r} theme={theme!r} -> {code} | {body[:150]}")

# C5: default_kb with non-existent UUID
code, body = http("PUT", "/api/v1/settings/operator", {"language": "en", "theme": "dark", "notifications": True, "default_kb": "00000000-0000-0000-0000-000000000000"}, admin_token)
log(f"  C5 operator default_kb=nonexistent -> {code} | {body[:150]}")

# C6: KB PUT keywords with various invalid inputs
code, body = http("PUT", "/api/v1/settings/operator", {"language": "en", "theme": "dark", "notifications": True, "default_kb": None}, admin_token)
log(f"  C6 reset operator -> {code}")

# need a doc id
# create KB
code, body = http("POST", "/api/v1/kb/", {"name": "v4KB"}, admin_token)
log(f"  C6.1 create KB -> {code} | {body}")
kb_id = json.loads(body)["id"] if code == 200 else None
# upload a small txt
import io
def http_upload(path, file_bytes, filename, content_type="text/plain", token=None):
    url = "http://127.0.0.1:8000" + path
    boundary = "----v4bound"
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += f"Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n".encode()
    body += f"Content-Type: {content_type}\r\n\r\n".encode()
    body += file_bytes + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, method="POST", data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")

code, body = http_upload(f"/api/v1/kb/{kb_id}/upload", b"QwenPaw is the foundation model powering Z-code. FastAPI backend, React frontend, TypeScript, Vite, Tailwind.", "v4.txt", token=admin_token)
log(f"  C6.2 upload -> {code} | {body[:200]}")
doc_id = json.loads(body)["id"] if code == 200 else None

# C6.3: invalid keywords
for payload in [{"keywords": [1, 2, 3]}, {"keywords": ["x" * 200]}, {"keywords": ["", "  ", "ok"]}, {"keywords": ["a"]*100}, {"keywords": ["a", "a", "A"]}]:
    if doc_id:
        code, body = http("PUT", f"/api/v1/kb/documents/{doc_id}/keywords", payload, admin_token)
        log(f"  C6.3 keywords {payload} -> {code} | {body[:120]}")

# C6.4: bad relation (self + missing target)
if doc_id:
    code, body = http("POST", f"/api/v1/kb/documents/{doc_id}/relations", {"target_doc_id": doc_id, "relation_type": "self"}, admin_token)
    log(f"  C6.4 self-relation -> {code} | {body[:120]}")
    code, body = http("POST", f"/api/v1/kb/documents/{doc_id}/relations", {"target_doc_id": "deadbeef-0000-0000-0000-000000000000", "relation_type": "refers"}, admin_token)
    log(f"  C6.4' relation to nonexistent -> {code} | {body[:120]}")
    code, body = http("POST", f"/api/v1/kb/documents/{doc_id}/relations", {"target_doc_id": doc_id, "relation_type": "x"*200}, admin_token)
    log(f"  C6.4'' relation_type too long -> {code} | {body[:120]}")

# C7: register with weak password edge cases
for pw in ["", " ", "a"*200, "\u0000secret", "密码12345", "12345密码"]:
    code, body = http("POST", "/api/v1/auth/register", {"username": f"v4weak_{int(time.time()*1000)%100000}", "password": pw})
    log(f"  C7 register pw={pw!r} -> {code} | {body[:80]}")

# C8: register with weird username
for un in ["ab", "x" * 100, "spaces in name", "中文名", "user@admin", "admin'OR'1"]:
    code, body = http("POST", "/api/v1/auth/register", {"username": un, "password": "GoodPass123"})
    log(f"  C8 register un={un!r} -> {code} | {body[:80]}")

# C9: login with case sensitivity
code, body = http("POST", "/api/v1/auth/login", {"username": "ADMIN", "password": "adminPass12"})
log(f"  C9 login ADMIN -> {code} | {body[:80]}")

# C10: /me when token has been tampered
code, body = http("GET", "/api/v1/auth/me", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhZG1pbiJ9.tampered")
log(f"  C10 tampered token -> {code} | {body[:80]}")

# C11: workspace files — empty path, weird chars
for p in ["", ".", "/", "//", ".\\..\\..", "C:/Windows", "%2e%2e"]:
    code, body = http("GET", f"/api/v1/workspace/files?path={urllib.parse.quote(p)}", admin_token)
    log(f"  C11 ws files path={p!r} -> {code} | {body[:120]}")

# C12: feedback with valid value
if doc_id:
    # need a history id; create one via /qa/ask
    code, body = http("POST", "/api/v1/qa/ask", {"question": "what is zcode", "kb_id": kb_id}, admin_token)
    log(f"  C12.1 ask -> {code} | {body[:200]}")
    if code == 200:
        hist_id = json.loads(body).get("history_id")
        if hist_id:
            for fb in ["positive", "negative", "neutral", "Positive", ""]:
                code, body = http("POST", f"/api/v1/qa/history/{hist_id}/feedback", {"feedback": fb}, admin_token)
                log(f"  C12.2 feedback={fb!r} -> {code} | {body[:80]}")

# C13: settings admin with deep nested
code, body = http("PUT", "/api/v1/settings/admin", {"security": {"tokenQuotas": "not-bool"}}, admin_token)
log(f"  C13 admin security bad-type -> {code} | {body[:120]}")

# C14: identity rename edge cases
code, body = http("POST", "/api/v1/auth/identities", {"name": "v4 id-test"}, admin_token)
log(f"  C14.1 create identity -> {code} | {body[:120]}")
if code == 200:
    new_id = json.loads(body)["id"]
    for nm in ["", "x"*200, "  "]:
        code, body = http("POST", f"/api/v1/auth/identities/{new_id}/permissions", {"resource_type": nm, "actions": ["read"]}, admin_token)
        log(f"  C14.2 perm type={nm!r} -> {code} | {body[:120]}")

# =====================================================================
# D. PLAYWRIGHT deep UI tests
# =====================================================================
log("\n=== D. Playwright deep UI ===")
try:
    from playwright.sync_api import sync_playwright
except Exception as e:
    log(f"  playwright import error: {e!r}")
    sync_playwright = None

ui_findings = []
if sync_playwright:
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            ctx = browser.new_context(viewport={"width": 1366, "height": 850})
            page = ctx.new_page()
            page.set_default_timeout(12000)
            errors = []
            page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

            # D1: login + check register link
            page.goto("http://127.0.0.1:3000/login")
            page.wait_for_load_state("domcontentloaded"); time.sleep(0.5)
            has_register = page.evaluate("() => !!document.querySelector('a[href*=register]') || /register|sign up|create account/i.test(document.body.innerText)")
            ui_findings.append(("D1_register_link", has_register))
            log(f"  D1 has register link? {has_register}")
            inputs = page.query_selector_all("input")
            ti = page.query_selector("input[type=text]")
            pi = page.query_selector("input[type=password]")
            ti.fill("admin"); pi.fill("adminPass12")
            page.click("button[type=submit]")
            page.wait_for_url("**/work**", timeout=10000)
            time.sleep(0.8)

            # D2: nav structure
            nav = page.evaluate("() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href')).filter(h => h && h.startsWith('/')).filter((v,i,a) => a.indexOf(v) === i)")
            ui_findings.append(("D2_routes", nav))
            log(f"  D2 routes: {nav}")

            # D3: side bar sections
            sec_labels = page.evaluate("() => Array.from(document.querySelectorAll('.section-label')).map(e => e.innerText.trim())")
            ui_findings.append(("D3_section_labels", sec_labels))
            log(f"  D3 section labels: {sec_labels}")

            # D4: theme attribute
            theme_dark = page.evaluate("() => ({htmlClass: document.documentElement.className, bodyBg: getComputedStyle(document.body).backgroundColor, colorScheme: getComputedStyle(document.documentElement).colorScheme})")
            ui_findings.append(("D4_theme", theme_dark))
            log(f"  D4 theme: {theme_dark}")

            # D5: Computer Use banner cycle
            def set_cu(status):
                urllib.request.urlopen(urllib.request.Request(
                    "http://127.0.0.1:8000/api/v1/workspace/computer-use", method="PUT",
                    data=json.dumps({"status": status, "active_tools": ["terminal"]}).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + admin_token}))
            for st, expect_visible in [("idle", False), ("active", True), ("blocked", True), ("idle", False)]:
                set_cu(st)
                time.sleep(6)  # banner polls every 5s
                present = page.query_selector(".computer-use-banner") is not None
                if present:
                    txt = page.query_selector(".computer-use-banner").inner_text()[:200]
                else:
                    txt = ""
                ui_findings.append((f"D5_cu_{st}", {"present": present, "text": txt, "expected": expect_visible}))
                log(f"  D5 cu={st} present={present} expected={expect_visible} text={txt!r}")

            # D6: /workspace page interactions
            page.goto("http://127.0.0.1:3000/workspace")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(FRONTEND, ".h_workspace.png"))
            ws_text = (page.inner_text("body") or "")[:300]
            log(f"  D6 /workspace body: {ws_text!r}")
            ui_findings.append(("D6_workspace_body", ws_text))

            # D7: /kb page — create folder flow
            page.goto("http://127.0.0.1:3000/kb")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(FRONTEND, ".h_kb.png"))
            kb_text = (page.inner_text("body") or "")[:300]
            log(f"  D7 /kb body: {kb_text!r}")
            ui_findings.append(("D7_kb_body", kb_text))

            # D8: /settings tabs click-through
            page.goto("http://127.0.0.1:3000/settings")
            time.sleep(1.5)
            tabs = page.evaluate("() => Array.from(document.querySelectorAll('[role=tab], button')).map(b => b.innerText.trim()).filter(t => t && t.length < 40)")
            log(f"  D8 settings clickable text: {tabs}")
            ui_findings.append(("D8_settings_tabs", tabs))

            # D9: lang switch
            page.goto("http://127.0.0.1:3000/settings")
            time.sleep(1.5)
            # try to set lang to zh
            try:
                # find lang select
                lang_sel = page.query_selector("select")
                if lang_sel:
                    options = page.evaluate("() => Array.from(document.querySelectorAll('select option')).map(o => o.value)")
                    log(f"  D9 select options: {options}")
                    ui_findings.append(("D9_lang_options", options))
            except Exception as e:
                log(f"  D9 lang: {e!r}")

            # D10: /admin/users — create user with weird input
            page.goto("http://127.0.0.1:3000/admin/users")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(FRONTEND, ".h_admin_users.png"))
            admin_text = (page.inner_text("body") or "")[:300]
            log(f"  D10 /admin/users body: {admin_text!r}")
            ui_findings.append(("D10_admin_users_body", admin_text))

            # D11: 401 → auto-redirect to /login?
            page.goto("http://127.0.0.1:3000/qa")
            time.sleep(0.5)
            # delete token from localStorage
            page.evaluate("() => localStorage.removeItem('token')")
            page.goto("http://127.0.0.1:3000/work")
            time.sleep(2)
            cur_url = page.url
            log(f"  D11 after token-removed goto /work -> url={cur_url!r}")
            ui_findings.append(("D11_401_redirect", cur_url))

            # D12: invalid URL
            page.goto("http://127.0.0.1:3000/this-route-does-not-exist")
            time.sleep(1.5)
            txt = (page.inner_text("body") or "")[:300]
            log(f"  D12 /nonexistent body: {txt!r}")
            ui_findings.append(("D12_404_body", txt))
            page.screenshot(path=os.path.join(FRONTEND, ".h_404.png"))

            # D13: mobile viewport
            page.set_viewport_size({"width": 375, "height": 700})
            page.goto("http://127.0.0.1:3000/work")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(FRONTEND, ".h_mobile_work.png"), full_page=True)
            # check sidebar behavior
            sidebar_visible = page.evaluate("() => { const s = document.querySelector('aside'); if (!s) return null; const r = s.getBoundingClientRect(); return {width: r.width, x: r.x, visible: r.width > 0}; }")
            log(f"  D13 mobile sidebar: {sidebar_visible}")
            ui_findings.append(("D13_mobile_sidebar", sidebar_visible))

            # D14: open history drawer
            page.set_viewport_size({"width": 1366, "height": 850})
            page.goto("http://127.0.0.1:3000/qa")
            time.sleep(1.5)
            # find history button
            for b in page.query_selector_all("button"):
                lab = (b.inner_text() or "").strip().lower()
                if "history" in lab:
                    b.click(); time.sleep(0.5); break
            page.screenshot(path=os.path.join(FRONTEND, ".h_qa_history.png"))
            hist_present = page.query_selector("aside") is not None
            log(f"  D14 history drawer present: {hist_present}")
            ui_findings.append(("D14_history_drawer", hist_present))

            # D15: ESC closes modal?
            # trigger logout confirm
            for b in page.query_selector_all("button"):
                if (b.get_attribute("title") or "").lower() == "sign out":
                    b.click(); time.sleep(0.5); break
            modal_present = page.evaluate("() => !!document.querySelector('[role=dialog]') || Array.from(document.querySelectorAll('*')).some(e => /are you sure|sign out|confirm/i.test(e.innerText || '') && e.tagName !== 'BUTTON')")
            log(f"  D15 logout modal: {modal_present}")
            ui_findings.append(("D15_logout_modal", modal_present))
            page.keyboard.press("Escape")
            time.sleep(0.5)
            modal_after_esc = page.evaluate("() => !!document.querySelector('[role=dialog]')")
            log(f"  D15 modal after ESC: {modal_after_esc}")
            ui_findings.append(("D15_modal_after_esc", modal_after_esc))

            # D16: error boundary
            # try /api/v1/qa/ask with malformed request via direct API to see if frontend handles
            # already covered above

            # D17: console errors
            log(f"  D17 console errors: {len(errors)}")
            for e in errors[:10]: log(f"    {e}")
            ui_findings.append(("D17_console_errors", errors))

            # D18: click suggestion card on /work
            page.goto("http://127.0.0.1:3000/work")
            time.sleep(1.5)
            # find cards
            cards = page.query_selector_all("button")
            clicked = False
            for c in cards:
                txt = (c.inner_text() or "")
                if "Onboard me to the codebase" in txt:
                    c.click()
                    clicked = True
                    break
            if clicked:
                time.sleep(4)
                bubbles = page.query_selector_all(".chat-bubble-assistant, [class*=chat-bubble-assistant]")
                last = bubbles[-1].inner_text() if bubbles else ""
                log(f"  D18 suggestion click, last bubble ({len(bubbles)}): {last[:200]!r}")
                ui_findings.append(("D18_suggestion_bubble", last))
                page.screenshot(path=os.path.join(FRONTEND, ".h_work_suggestion.png"))
            else:
                log("  D18 no suggestion card found")
                ui_findings.append(("D18_suggestion_bubble", "no-card"))

            browser.close()
    except Exception as e:
        log(f"  playwright error: {e!r}")
        traceback.print_exc()
        ui_findings.append(("playwright_error", repr(e)))

# stop
log("\n=== Z. stopping ===")
for p_ in [b, v]:
    try: p_.terminate()
    except: pass
time.sleep(0.5)
for p_ in [b, v]:
    try:
        if p_.poll() is None: p_.kill()
    except: pass

with open(os.path.join(ROOT, ".ui_findings.json"), "w", encoding="utf-8") as f:
    json.dump(ui_findings, f, ensure_ascii=False, indent=2)
log(f"saved .ui_findings.json with {len(ui_findings)} entries")
log("DONE")