# -*- coding: utf-8 -*-
"""Harness v7: extra-depth probes — multi-viewport, motion, overflow, race, storage, print, lang."""
import os, sys, json, time, subprocess, urllib.request, socket, traceback, importlib.util, threading
sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Users\22481\Documents\Z-code"
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")
LOG = os.path.join(ROOT, ".harness_v7.log")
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

log("[harness-v7] starting backend 8000")
b = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=BACKEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 8000, t=45), "backend fail"
log("[harness-v7] backend up")

log("[harness-v7] starting vite 3000")
v = subprocess.Popen(["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1"],
    cwd=FRONTEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 3000, t=60), "vite fail"
log("[harness-v7] vite up")
time.sleep(2)

code, body = http("POST", "/api/v1/auth/login", {"username": "admin", "password": "adminPass12"})
if code != 200:
    log(f"FATAL login: {code} {body}"); sys.exit(2)
admin_token = json.loads(body)["access_token"]
log("[harness-v7] admin login ok")

# Set up some data
code, body = http("POST", "/api/v1/kb/", {"name": "v7-kb"}, admin_token)
if code == 200:
    kid = json.loads(body)["id"]
else:
    kid = None
code, body = http("POST", "/api/v1/workspace/goal", {"title": "v7 test goal", "summary": "x"*500}, admin_token)

ui = {}

try:
    from playwright.sync_api import sync_playwright
except Exception as e:
    log(f"playwright import error: {e!r}")
    sync_playwright = None

if sync_playwright:
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            ctx = browser.new_context(viewport={"width": 1366, "height": 850})
            page = ctx.new_page()
            page.set_default_timeout(15000)
            page.goto("http://127.0.0.1:3000/login")
            page.wait_for_load_state("domcontentloaded"); time.sleep(0.5)
            page.query_selector("input[type=text]").fill("admin")
            page.query_selector("input[type=password]").fill("adminPass12")
            page.click("button[type=submit]")
            page.wait_for_url("**/work**", timeout=10000); time.sleep(0.8)

            # ============================================================
            # D1: Multi-viewport layout probe
            # ============================================================
            log("\n=== D1 multi-viewport ===")
            viewports = [
                ("1920x1080", 1920, 1080),
                ("1440x900", 1440, 900),
                ("1024x768", 1024, 768),
                ("768x1024", 768, 1024),  # tablet
                ("375x700", 375, 700),    # mobile
                ("320x568", 320, 568),    # smallest mobile
            ]
            ui["D1_viewports"] = {}
            for name, w, h in viewports:
                page.set_viewport_size({"width": w, "height": h})
                page.goto("http://127.0.0.1:3000/work")
                time.sleep(0.8)
                d = page.evaluate("""() => {
                    const grab = sel => { const e=document.querySelector(sel); if(!e) return null; const r=e.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), visible: r.width > 0 && r.height > 0}; };
                    return {
                        viewport: {w: window.innerWidth, h: window.innerHeight},
                        aside: grab('aside'),
                        main: grab('main'),
                        composer: grab('.composer-shell'),
                        body: {scrollWidth: document.body.scrollWidth, scrollHeight: document.body.scrollHeight, hasHorizScroll: document.body.scrollWidth > window.innerWidth},
                    };
                }""")
                ui["D1_viewports"][name] = d
                log(f"  {name}: aside={d['aside']} main_w={d['main']['w']} composer_w={d['composer']['w'] if d['composer'] else 'N/A'} horizScroll={d['body']['hasHorizScroll']}")

            # back to default
            page.set_viewport_size({"width": 1366, "height": 850})

            # ============================================================
            # D2: prefers-reduced-motion + prefers-color-scheme
            # ============================================================
            log("\n=== D2 prefers-* ===")
            for media in ["reduced-motion", "no-preference"]:
                ctx2 = browser.new_context(viewport={"width": 1366, "height": 850}, reduced_motion="reduce" if media == "reduced-motion" else "no-preference")
                p2 = ctx2.new_page()
                p2.set_default_timeout(10000)
                p2.goto("http://127.0.0.1:3000/login")
                p2.wait_for_load_state("domcontentloaded"); time.sleep(0.5)
                p2.query_selector("input[type=text]").fill("admin")
                p2.query_selector("input[type=password]").fill("adminPass12")
                p2.click("button[type=submit]")
                p2.wait_for_url("**/work**", timeout=10000); time.sleep(0.8)
                d = p2.evaluate("""() => {
                    // check if any animation is running
                    const elems = document.querySelectorAll('*');
                    let animatedCount = 0;
                    for (const el of elems) {
                        const cs = getComputedStyle(el);
                        if (cs.animationName !== 'none' && cs.animationName !== '') animatedCount++;
                        if (cs.transitionDuration !== '0s') animatedCount++;
                    }
                    return {mediaMatchesReduced: window.matchMedia('(prefers-reduced-motion: reduce)').matches, animatedElems: animatedCount};
                }""")
                ui[f"D2_{media}"] = d
                log(f"  {media}: reduced={d['mediaMatchesReduced']} animatedElems={d['animatedElems']}")
                ctx2.close()

            # ============================================================
            # D3: prefers-color-scheme dark/light
            # ============================================================
            log("\n=== D3 color-scheme ===")
            for scheme in ["dark", "light"]:
                ctx3 = browser.new_context(viewport={"width": 1366, "height": 850}, color_scheme=scheme)
                p3 = ctx3.new_page()
                p3.set_default_timeout(10000)
                p3.goto("http://127.0.0.1:3000/login")
                p3.wait_for_load_state("domcontentloaded"); time.sleep(0.5)
                p3.query_selector("input[type=text]").fill("admin")
                p3.query_selector("input[type=password]").fill("adminPass12")
                p3.click("button[type=submit]")
                p3.wait_for_url("**/work**", timeout=10000); time.sleep(0.8)
                d = p3.evaluate("""() => {
                    const cs = getComputedStyle(document.documentElement);
                    return {
                        colorSchemePref: window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light',
                        bodyBg: getComputedStyle(document.body).backgroundColor,
                        textPrimary: cs.getPropertyValue('--text-primary').trim(),
                        bgPrimary: cs.getPropertyValue('--bg-primary').trim(),
                    };
                }""")
                ui[f"D3_{scheme}"] = d
                log(f"  {scheme}: {d}")
                ctx3.close()

            # ============================================================
            # D4: long-content overflow probe
            # ============================================================
            log("\n=== D4 long content overflow ===")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(0.8)
            # 50KB text in textarea
            long_text = "a" * 50000
            page.evaluate(f"() => {{ const t = document.querySelector('.composer-input'); if (t) {{ const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set; setter.call(t, '{long_text}'); t.dispatchEvent(new Event('input', {{bubbles:true}})); }} }}")
            time.sleep(0.5)
            d = page.evaluate("""() => {
                const t = document.querySelector('.composer-input');
                if (!t) return null;
                const cs = getComputedStyle(t);
                const r = t.getBoundingClientRect();
                return {h: r.height, scrollH: t.scrollHeight, maxH: cs.maxHeight, overflow: cs.overflow, overflowY: cs.overflowY};
            }""")
            ui["D4_long_textarea"] = d
            log(f"  D4 50KB text: {d}")

            # Long title
            if kid:
                page.goto(f"http://127.0.0.1:3000/kb"); time.sleep(0.8)
                page.click('text=v7-kb')
                time.sleep(0.5)
                # try to find a long title input
                long_title = "X" * 500
                d2 = page.evaluate(f"() => {{ const all = document.querySelectorAll('input'); for (const i of all) {{ if (i.value && (i.value.includes('v7-kb') || i.placeholder && i.placeholder.toLowerCase().includes('title'))) {{ const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set; setter.call(i, '{long_title}'); i.dispatchEvent(new Event('input', {{bubbles:true}})); return i.value.length; }} }} return 0; }}")
                ui["D4_long_title_set_len"] = d2

            # ============================================================
            # D5: rapid clicks / race conditions
            # ============================================================
            log("\n=== D5 rapid clicks ===")
            # Reload
            page.goto("http://127.0.0.1:3000/work"); time.sleep(0.5)
            # send 10 messages quickly
            ids = []
            for i in range(10):
                page.evaluate(f"() => {{ const t = document.querySelector('.composer-input'); if (t) {{ const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set; setter.call(t, 'rapid test {i}'); t.dispatchEvent(new Event('input', {{bubbles:true}})); }} }}")
                time.sleep(0.05)
                page.evaluate("() => { const b = document.querySelector('.composer-send-btn'); if (b && !b.disabled) b.click(); }")
                time.sleep(0.05)
            time.sleep(5)
            d = page.evaluate("""() => {
                const bubbles = document.querySelectorAll('.chat-bubble');
                const userBubbles = document.querySelectorAll('.chat-bubble-user');
                const assistantBubbles = document.querySelectorAll('.chat-bubble-assistant');
                return {
                    total: bubbles.length,
                    user: userBubbles.length,
                    assistant: assistantBubbles.length,
                    assistantTexts: Array.from(assistantBubbles).map(b => (b.innerText || '').slice(0, 30)),
                };
            }""")
            ui["D5_rapid_clicks"] = d
            log(f"  D5 after 10 rapid: total={d['total']} user={d['user']} assistant={d['assistant']}")

            # ============================================================
            # D6: localStorage sharing between tabs
            # ============================================================
            log("\n=== D6 multi-tab localStorage ===")
            page2 = ctx.new_page()
            page2.goto("http://127.0.0.1:3000/login"); time.sleep(0.5)
            # In page2 we're not logged in (no token); check redirect
            d = page2.evaluate("() => ({url: window.location.href, hasToken: !!localStorage.getItem('token')})")
            ui["D6_tab2_unauth"] = d
            log(f"  D6 tab2 unauth: {d}")
            page2.close()

            # ============================================================
            # D7: print preview simulation
            # ============================================================
            log("\n=== D7 print preview ===")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(0.5)
            # emulate print media
            page.emulate_media(media="print")
            time.sleep(0.5)
            d = page.evaluate("""() => {
                const probes = ['body', 'main', '.composer-shell', '.composer-input'];
                const out = {};
                for (const sel of probes) {
                    const e = document.querySelector(sel);
                    if (!e) { out[sel] = null; continue; }
                    const cs = getComputedStyle(e);
                    out[sel] = {bg: cs.backgroundColor, color: cs.color, display: cs.display, visibility: cs.visibility};
                }
                return out;
            }""")
            ui["D7_print"] = d
            log(f"  D7 print: {d}")
            page.emulate_media(media="screen")

            # ============================================================
            # D8: zh language switch
            # ============================================================
            log("\n=== D8 zh language ===")
            page.goto("http://127.0.0.1:3000/settings"); time.sleep(0.8)
            # try to switch to zh
            changed = page.evaluate("""() => {
                const sels = document.querySelectorAll('select');
                for (const s of sels) {
                    const opts = Array.from(s.options);
                    const zh = opts.find(o => o.value === 'zh' || o.text === 'Chinese');
                    if (zh) {
                        const setter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
                        setter.call(s, zh.value);
                        s.dispatchEvent(new Event('change', {bubbles:true}));
                        return {found: true, value: zh.value, text: zh.text};
                    }
                }
                return {found: false};
            }""")
            ui["D8_zh_lang_change"] = changed
            log(f"  D8 zh change: {changed}")
            time.sleep(1.5)
            html_lang = page.evaluate("() => document.documentElement.lang")
            ui["D8_html_lang"] = html_lang
            log(f"  D8 html.lang: {html_lang}")

            # ============================================================
            # D9: localStorage pollution / XSS-ish
            # ============================================================
            log("\n=== D9 localStorage keys ===")
            keys = page.evaluate("() => Object.keys(localStorage).map(k => ({k, v: localStorage.getItem(k).slice(0, 100)}))")
            ui["D9_localstorage"] = keys
            log(f"  D9 localStorage keys: {len(keys)}")
            for k in keys:
                log(f"    {k['k']}: {k['v'][:80]}")

            # ============================================================
            # D10: overflow / scroll inside container
            # ============================================================
            log("\n=== D10 overflow ===")
            for path in ["/work", "/qa", "/kb", "/admin/users", "/settings", "/workspace"]:
                page.goto(f"http://127.0.0.1:3000{path}"); time.sleep(0.5)
                d = page.evaluate("""() => {
                    const out = {path: window.location.pathname, scrollEls: []};
                    const all = document.querySelectorAll('*');
                    for (const el of all) {
                        if (el.scrollHeight > el.clientHeight + 5) {
                            const cs = getComputedStyle(el);
                            if (cs.overflowY === 'auto' || cs.overflowY === 'scroll' || el === document.body || el === document.documentElement) {
                                out.scrollEls.push({
                                    tag: el.tagName,
                                    cls: (el.className || '').slice(0, 40),
                                    scrollH: el.scrollHeight,
                                    clientH: el.clientHeight,
                                    overflow: cs.overflowY,
                                });
                            }
                        }
                    }
                    return out;
                }""")
                ui.setdefault("D10_overflow", {})[path] = d
                log(f"  {path}: {len(d['scrollEls'])} scrollable")

            # ============================================================
            # D11: animation count
            # ============================================================
            log("\n=== D11 animation duration ===")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(0.5)
            d = page.evaluate("""() => {
                const all = document.querySelectorAll('*');
                const counts = {total: 0, withAnim: 0, withTransition: 0, animNames: {}, durations: {}};
                for (const el of all) {
                    const cs = getComputedStyle(el);
                    counts.total++;
                    if (cs.animationName !== 'none' && cs.animationName !== '') {
                        counts.withAnim++;
                        counts.animNames[cs.animationName] = (counts.animNames[cs.animationName] || 0) + 1;
                        const d = cs.animationDuration;
                        counts.durations[d] = (counts.durations[d] || 0) + 1;
                    }
                    if (cs.transitionDuration !== '0s' && cs.transitionProperty !== 'none') {
                        counts.withTransition++;
                    }
                }
                return counts;
            }""")
            ui["D11_animation"] = d
            log(f"  D11 anim: {d['withAnim']}/{d['total']} elem, names: {d['animNames']}")

            # ============================================================
            # D12: hover / focus state capture
            # ============================================================
            log("\n=== D12 hover/focus ===")
            for sel in [".composer-pill", ".btn-primary", ".btn-secondary", ".input-field", ".nav-item"]:
                page.goto("http://127.0.0.1:3000/work"); time.sleep(0.4)
                # click to focus
                d = page.evaluate(f"""() => {{
                    const el = document.querySelector('{sel}');
                    if (!el) return null;
                    el.focus();
                    const cs = getComputedStyle(el);
                    return {{bg: cs.backgroundColor, color: cs.color, outline: cs.outline, boxShadow: cs.boxShadow, transform: cs.transform}};
                }}""")
                ui.setdefault("D12_focus_state", {})[sel] = d

            # ============================================================
            # D13: 401 handling on 30-min idle (token timeout)
            # ============================================================
            log("\n=== D13 token expiry simulation ===")
            # Set a tampered token, refresh, see what happens
            page.evaluate("() => { localStorage.setItem('token', 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhbGljZSIsImV4cCI6OTk5OTk5OTk5OX0.bad_signature'); }")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(2)
            cur_url = page.url
            ui["D13_tampered_token_url"] = cur_url
            log(f"  D13 tampered token → {cur_url}")
            # back to valid
            page.evaluate(f"() => {{ localStorage.setItem('token', '{admin_token}'); }}")

            # ============================================================
            # D14: keyboard hotkeys
            # ============================================================
            log("\n=== D14 hotkeys ===")
            for combo in [("Control+K", "Cmd+K"), ("Control+/", "Cmd+/"), ("?", "? (shift+/)"), ("Escape", "Esc")]:
                page.goto("http://127.0.0.1:3000/work"); time.sleep(0.5)
                if combo[0] == "Escape":
                    page.keyboard.press("Escape")
                else:
                    page.keyboard.press(combo[0])
                time.sleep(0.3)
                d = page.evaluate("""() => {
                    // check for any opened modal / command palette
                    const modal = document.querySelector('.modal-overlay');
                    const dialog = document.querySelector('[role=dialog]');
                    const palette = document.querySelector('[class*=palette], [class*=command]');
                    return {modal: !!modal, dialog: !!dialog, palette: !!palette, focusedTag: document.activeElement?.tagName};
                }""")
                ui.setdefault("D14_hotkeys", {})[combo[1]] = d
                log(f"  D14 {combo[1]}: {d}")

            # ============================================================
            # D15: long text in display
            # ============================================================
            log("\n=== D15 long names / titles ===")
            # 200-char display name
            long_name = "用户" * 50 + " X"
            code, body = http("POST", "/api/v1/auth/users", {"username": "v7longtest", "password": "longPass12"}, admin_token)
            if code == 200:
                uid = json.loads(body)["id"]
            else:
                uid = None
            if uid:
                # set display name via API not directly possible, but check users table

                # WorkPage sidebar user display
                page.goto("http://127.0.0.1:3000/work"); time.sleep(0.5)
                d = page.evaluate("""() => {
                    const userArea = document.querySelector('aside .flex.items-center.gap-3, aside [class*=user]');
                    if (!userArea) return {found: false};
                    const r = userArea.getBoundingClientRect();
                    return {found: true, w: r.width, h: r.height, text: (userArea.innerText || '').slice(0, 100)};
                }""")
                ui["D15_user_area"] = d

            browser.close()
    except Exception as e:
        log(f"  playwright error: {e!r}")
        traceback.print_exc()
        ui["playwright_error"] = repr(e)

log("\n=== Z. stopping ===")
for p_ in [b, v]:
    try: p_.terminate()
    except: pass
time.sleep(0.5)
for p_ in [b, v]:
    try:
        if p_.poll() is None: p_.kill()
    except: pass

with open(os.path.join(ROOT, ".ui_findings_v7.json"), "w", encoding="utf-8") as f:
    json.dump(ui, f, ensure_ascii=False, indent=2)
log(f"saved .ui_findings_v7.json with {len(ui)} top-level keys")
log("DONE")