# -*- coding: utf-8 -*-
"""Harness v6: deep pixel/field/modal/font/color/a11y audit.

Reuses v4's start-server pattern. Adds comprehensive Playwright probes for:
  - getComputedStyle on every text element (font/spacing/colors)
  - WCAG contrast ratio for every text/background pair
  - Form field audit (every input/select/textarea)
  - Modal audit (trigger every modal, capture z-index/focus/aria)
  - Layout rect audit (header, sidebar, main, composer)
  - Toast / ComputerUseBanner / InlineApprovalBar probing
  - Per-route a11y (labels, aria-*, focus order, alt text)
"""
import os, sys, json, time, subprocess, urllib.request, socket, traceback, importlib.util, re

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Users\22481\Documents\Z-code"
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")
LOG = os.path.join(ROOT, ".harness_v6.log")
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

log("[harness-v6] starting backend 8000")
b = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=BACKEND,
    stdout=open(os.path.join(BACKEND, ".h.b6.out"), "w"),
    stderr=open(os.path.join(BACKEND, ".h.b6.err"), "w"),
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 8000, t=45), "backend fail"
log("[harness-v6] backend up")

log("[harness-v6] starting vite 3000")
v = subprocess.Popen(["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1"],
    cwd=FRONTEND,
    stdout=open(os.path.join(FRONTEND, ".h.f6.out"), "w"),
    stderr=open(os.path.join(FRONTEND, ".h.f6.err"), "w"),
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 3000, t=60), "vite fail"
log("[harness-v6] vite up")
time.sleep(2)

code, body = http("POST", "/api/v1/auth/login", {"username": "admin", "password": "adminPass12"})
if code != 200:
    log(f"FATAL login: {code} {body}"); sys.exit(2)
admin_token = json.loads(body)["access_token"]
log("[harness-v6] admin login ok")

log("\n=== B. API regression (60-case v3+v5) ===")
spec = importlib.util.spec_from_file_location("tests_regress_v3", os.path.join(ROOT, "tests_regress_v3.py"))
m = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(m)
except SystemExit as e:
    log(f"  tests_regress_v3 SystemExit({e.code})")
except Exception as e:
    log(f"  tests_regress_v3 EXCEPTION {e!r}")
    traceback.print_exc()
# =====================================================================
# C. Playwright deep UI probes
# =====================================================================
log("\n=== C. Playwright deep UI ===")
try:
    from playwright.sync_api import sync_playwright
except Exception as e:
    log(f"  playwright import error: {e!r}")
    sync_playwright = None

ui_findings = {}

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

            # --- C0: login ---
            page.goto("http://127.0.0.1:3000/login")
            page.wait_for_load_state("domcontentloaded"); time.sleep(0.5)
            page.query_selector("input[type=text]").fill("admin")
            page.query_selector("input[type=password]").fill("adminPass12")
            page.click("button[type=submit]")
            page.wait_for_url("**/work**", timeout=10000)
            time.sleep(0.8)

            # ---------- C1: GLOBAL CSS variables ----------
            log("  C1 css-vars ...")
            css_vars = page.evaluate("""() => {
                const cs = getComputedStyle(document.documentElement);
                const wanted = ['--bg-primary','--bg-secondary','--bg-tertiary','--bg-elevated',
                                '--border-subtle','--border-default','--text-primary','--text-secondary',
                                '--text-tertiary','--accent','--accent-hover','--accent-muted',
                                '--success','--warning','--error'];
                const out = {};
                for (const k of wanted) out[k] = cs.getPropertyValue(k).trim();
                return out;
            }""")
            ui_findings["C1_css_vars"] = css_vars

            # ---------- C2: WCAG contrast for every text role ----------
            log("  C2 contrast ...")
            contrast = page.evaluate("""() => {
                function srgbToLin(c){c/=255;return c<=0.03928?c/12.92:Math.pow((c+0.055)/1.055,2.4);}
                function lum(rgb){const m=rgb.match(/\\d+/g).map(Number);return 0.2126*srgbToLin(m[0])+0.7152*srgbToLin(m[1])+0.0722*srgbToLin(m[2]);}
                function ratio(a,b){const la=lum(a),lb=lum(b);return (Math.max(la,lb)+0.05)/(Math.min(la,lb)+0.05);}
                const cs = getComputedStyle(document.documentElement);
                const bodyBg = getComputedStyle(document.body).backgroundColor;
                const pairs = [
                    ['--text-primary', cs.getPropertyValue('--text-primary').trim()],
                    ['--text-secondary', cs.getPropertyValue('--text-secondary').trim()],
                    ['--text-tertiary', cs.getPropertyValue('--text-tertiary').trim()],
                ];
                const out = [];
                for (const [role, hex] of pairs) {
                    const fg = (() => {
                        // convert hex #aabbcc to rgb(r,g,b)
                        if (hex.startsWith('#') && hex.length===7) {
                            const r=parseInt(hex.slice(1,3),16),g=parseInt(hex.slice(3,5),16),b=parseInt(hex.slice(5,7),16);
                            return `rgb(${r}, ${g}, ${b})`;
                        }
                        return hex;
                    })();
                    out.push({role, fg, bg: bodyBg, ratio: +ratio(fg, bodyBg).toFixed(2)});
                }
                return out;
            }""")
            ui_findings["C2_contrast"] = contrast

            # ---------- C3: body font / line-height / smoothing ----------
            log("  C3 body font ...")
            body_font = page.evaluate("""() => {
                const cs = getComputedStyle(document.body);
                return {
                    fontFamily: cs.fontFamily,
                    fontSize: cs.fontSize,
                    fontWeight: cs.fontWeight,
                    lineHeight: cs.lineHeight,
                    letterSpacing: cs.letterSpacing,
                    textRendering: cs.textRendering,
                    webkitFontSmoothing: cs.webkitFontSmoothing,
                    mozOsxFontSmoothing: cs.mozOsxFontSmoothing,
                };
            }""")
            ui_findings["C3_body_font"] = body_font

            # ---------- C4: full font-family / font-size histogram ----------
            log("  C4 font histogram ...")
            hist = page.evaluate("""() => {
                const map = new Map();
                const els = document.querySelectorAll('*');
                for (const el of els) {
                    if (el.children.length > 0 && !el.matches('h1,h2,h3,h4,h5,h6,p,span,a,button,li,td,th,label,div,nav,header,main,footer,aside,section')) continue;
                    const cs = getComputedStyle(el);
                    const t = (el.innerText || '').trim();
                    if (!t) continue;
                    const key = `${cs.fontSize}|${cs.fontWeight}|${cs.fontFamily.slice(0,30)}`;
                    map.set(key, (map.get(key) || 0) + 1);
                }
                return Array.from(map.entries()).sort((a,b) => b[1]-a[1]).slice(0, 25);
            }""")
            ui_findings["C4_font_histogram"] = hist

            # ---------- C5: layout rects on /work ----------
            log("  C5 layout rects /work ...")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(1.0)
            layout = page.evaluate("""() => {
                const grab = sel => { const e=document.querySelector(sel); if(!e) return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {sel, w: r.width, h: r.height, x: r.x, y: r.y, display: cs.display, position: cs.position}; };
                return {
                    body: grab('body'),
                    aside: grab('aside'),
                    main: grab('main'),
                    header: grab('header'),
                    composer: grab('.composer-shell'),
                    input: grab('.composer-input'),
                };
            }""")
            ui_findings["C5_layout_work"] = layout

            # ---------- C6: every form field on /work composer ----------
            log("  C6 composer fields /work ...")
            composer_fields = page.evaluate("""() => {
                const all = Array.from(document.querySelectorAll('.composer-shell input, .composer-shell select, .composer-shell textarea, .composer-shell button'));
                return all.map(el => {
                    const cs = getComputedStyle(el);
                    const r = el.getBoundingClientRect();
                    return {
                        tag: el.tagName.toLowerCase(),
                        type: el.type || null,
                        name: el.name || null,
                        id: el.id || null,
                        placeholder: el.placeholder || null,
                        maxLength: el.maxLength > 0 ? el.maxLength : null,
                        required: el.required || null,
                        disabled: el.disabled || null,
                        readOnly: el.readOnly || null,
                        ariaLabel: el.getAttribute('aria-label'),
                        text: (el.innerText || el.value || '').slice(0, 40),
                        visible: r.width > 0 && r.height > 0,
                        x: r.x, y: r.y, w: r.width, h: r.height,
                    };
                });
            }""")
            ui_findings["C6_composer_fields"] = composer_fields

            # ---------- C7: every form field on /qa ----------
            log("  C7 qa page fields ...")
            page.goto("http://127.0.0.1:3000/qa"); time.sleep(1.0)
            qa_fields = page.evaluate("""() => {
                const all = Array.from(document.querySelectorAll('input, select, textarea, button'));
                return all.map(el => {
                    const cs = getComputedStyle(el);
                    const r = el.getBoundingClientRect();
                    return {
                        tag: el.tagName.toLowerCase(),
                        type: el.type || null,
                        name: el.name || null,
                        id: el.id || null,
                        placeholder: el.placeholder || null,
                        maxLength: el.maxLength > 0 ? el.maxLength : null,
                        text: (el.innerText || el.value || '').slice(0, 40),
                        visible: r.width > 0 && r.height > 0,
                    };
                });
            }""")
            ui_findings["C7_qa_fields"] = qa_fields

            # ---------- C8: every form field on /settings × 4 tabs ----------
            log("  C8 settings fields ...")
            settings_all = {}
            for tab in ["general", "models", "workspace", "admin"]:
                page.goto(f"http://127.0.0.1:3000/settings"); time.sleep(0.5)
                # click tab
                clicked = page.evaluate(f"""() => {{
                    const tabs = document.querySelectorAll('button');
                    for (const t of tabs) {{
                        if ((t.innerText || '').toLowerCase().includes('{tab}')) {{ t.click(); return true; }}
                    }}
                    return false;
                }}""")
                time.sleep(0.5)
                flds = page.evaluate("""() => {
                    const all = Array.from(document.querySelectorAll('input, select, textarea, button'));
                    return all.map(el => {
                        const r = el.getBoundingClientRect();
                        return {
                            tag: el.tagName.toLowerCase(),
                            type: el.type || null,
                            placeholder: el.placeholder || null,
                            text: (el.innerText || el.value || '').slice(0, 40),
                            visible: r.width > 0 && r.height > 0,
                        };
                    });
                }""")
                settings_all[tab] = flds
            ui_findings["C8_settings_fields"] = settings_all

            # ---------- C9: every form field on /admin/users ----------
            log("  C9 admin users fields ...")
            page.goto("http://127.0.0.1:3000/admin/users"); time.sleep(1.0)
            user_fields = page.evaluate("""() => {
                const all = Array.from(document.querySelectorAll('input, select, textarea, button'));
                return all.map(el => {
                    const r = el.getBoundingClientRect();
                    return {
                        tag: el.tagName.toLowerCase(),
                        type: el.type || null,
                        placeholder: el.placeholder || null,
                        maxLength: el.maxLength > 0 ? el.maxLength : null,
                        text: (el.innerText || el.value || '').slice(0, 40),
                        visible: r.width > 0 && r.height > 0,
                    };
                });
            }""")
            ui_findings["C9_admin_users_fields"] = user_fields

            # ---------- C10: every form field on /kb ----------
            log("  C10 kb page fields ...")
            page.goto("http://127.0.0.1:3000/kb"); time.sleep(1.0)
            kb_fields = page.evaluate("""() => {
                const all = Array.from(document.querySelectorAll('input, select, textarea, button'));
                return all.map(el => {
                    const r = el.getBoundingClientRect();
                    return {
                        tag: el.tagName.toLowerCase(),
                        type: el.type || null,
                        placeholder: el.placeholder || null,
                        text: (el.innerText || el.value || '').slice(0, 40),
                        visible: r.width > 0 && r.height > 0,
                    };
                });
            }""")
            ui_findings["C10_kb_fields"] = kb_fields

            # ---------- C11: a11y audit on every page ----------
            log("  C11 a11y audit ...")
            a11y = {}
            for path in ["/login", "/work", "/qa", "/workspace", "/kb", "/admin/users", "/settings"]:
                if path != "/login":
                    page.goto(f"http://127.0.0.1:3000{path}"); time.sleep(1.0)
                else:
                    # logout first
                    page.evaluate("() => { localStorage.clear(); }")
                    page.goto(f"http://127.0.0.1:3000{path}"); time.sleep(1.0)
                    page.query_selector("input[type=text]").fill("admin")
                    page.query_selector("input[type=password]").fill("adminPass12")
                    page.click("button[type=submit]")
                    page.wait_for_url("**/work**", timeout=10000); time.sleep(0.5)
                    continue
                a = page.evaluate("""() => {
                    const labels = document.querySelectorAll('label').length;
                    const labelledInputs = Array.from(document.querySelectorAll('input, select, textarea')).filter(el => {
                        if (el.type === 'hidden') return false;
                        if (el.getAttribute('aria-label')) return true;
                        if (el.id && document.querySelector(`label[for="${el.id}"]`)) return true;
                        if (el.closest('label')) return true;
                        if (el.getAttribute('aria-labelledby')) return true;
                        return false;
                    }).length;
                    const totalInputs = Array.from(document.querySelectorAll('input, select, textarea')).filter(el => el.type !== 'hidden').length;
                    const headings = document.querySelectorAll('h1, h2, h3, h4, h5, h6').length;
                    const buttonsNoLabel = Array.from(document.querySelectorAll('button')).filter(b => {
                        const t = (b.innerText || '').trim();
                        return !t && !b.getAttribute('aria-label');
                    }).length;
                    const imgs = document.querySelectorAll('img').length;
                    const imgsNoAlt = Array.from(document.querySelectorAll('img')).filter(i => !i.alt && !i.getAttribute('aria-label')).length;
                    const landmarks = ['header','nav','main','aside','footer'].filter(t => document.querySelector(t)).length;
                    return {labels, labelledInputs, totalInputs, headings, buttonsNoLabel, imgs, imgsNoAlt, landmarks};
                }""")
                a11y[path] = a
            ui_findings["C11_a11y"] = a11y

            # ---------- C12: modal audit ----------
            log("  C12 modal audit ...")
            modals = []

            # M1: Logout modal
            page.evaluate("() => { localStorage.clear(); }")
            page.goto("http://127.0.0.1:3000/login"); time.sleep(0.5)
            page.query_selector("input[type=text]").fill("admin")
            page.query_selector("input[type=password]").fill("adminPass12")
            page.click("button[type=submit]")
            page.wait_for_url("**/work**", timeout=10000); time.sleep(0.5)
            # click logout icon
            clicked_logout = page.evaluate("() => { const b = document.querySelector('button[title=\"Sign out\"]'); if (b) { b.click(); return true; } return false; }")
            time.sleep(0.4)
            logout_modal = page.evaluate("""() => {
                const ov = document.querySelector('.modal-overlay');
                if (!ov) return null;
                const r = ov.getBoundingClientRect();
                const cs = getComputedStyle(ov);
                const inner = ov.querySelector('.modal-content, [class*=modal-content]');
                const ir = inner ? inner.getBoundingClientRect() : null;
                const ics = inner ? getComputedStyle(inner) : null;
                return {
                    overlay: {w: r.width, h: r.height, bg: cs.backgroundColor, position: cs.position, zIndex: cs.zIndex},
                    inner: ir ? {w: ir.width, h: ir.height, maxW: ics.maxWidth, padding: ics.padding, borderRadius: ics.borderRadius, bg: ics.backgroundColor} : null,
                    role: ov.getAttribute('role'),
                    ariaModal: ov.getAttribute('aria-modal'),
                    ariaLabel: ov.getAttribute('aria-label'),
                    title: ov.querySelector('.modal-title, h3, [class*=title]')?.innerText || null,
                };
            }""")
            modals.append({"name": "logout", "clicked": clicked_logout, "state": logout_modal})
            # try ESC
            page.keyboard.press("Escape"); time.sleep(0.3)
            esc_closed = page.evaluate("() => !document.querySelector('.modal-overlay')")
            modals[-1]["esc_closes"] = esc_closed
            # try click overlay
            page.evaluate("() => { const b = document.querySelector('button[title=\"Sign out\"]'); if (b) b.click(); }")
            time.sleep(0.3)
            ov = page.query_selector(".modal-overlay")
            if ov:
                ov.click(position={"x": 5, "y": 5})  # click outside
                time.sleep(0.3)
            overlay_closed = page.evaluate("() => !document.querySelector('.modal-overlay')")
            modals[-1]["overlay_click_closes"] = overlay_closed

            # M2: KB delete confirm
            page.goto("http://127.0.0.1:3000/kb"); time.sleep(1.0)
            # create a temp KB to delete
            http_post = urllib.request.Request("http://127.0.0.1:8000/api/v1/kb/",
                method="POST",
                data=json.dumps({"name": "v6-tmp-kb"}).encode(),
                headers={"Content-Type": "application/json", "Authorization": "Bearer " + admin_token})
            with urllib.request.urlopen(http_post) as r:
                kid = json.loads(r.read())["id"]
            page.reload(); time.sleep(1.0)
            # hover over the node
            deleted_via_modal = page.evaluate(f"""() => {{
                const items = Array.from(document.querySelectorAll('div'));
                for (const d of items) {{
                    if ((d.innerText || '').trim() === 'v6-tmp-kb') {{
                        d.dispatchEvent(new MouseEvent('mouseover', {{bubbles:true}}));
                        d.dispatchEvent(new MouseEvent('mouseenter', {{bubbles:true}}));
                        return d.outerHTML.slice(0, 200);
                    }}
                }}
                return null;
            }}""")
            modals.append({"name": "kb_delete", "node_found": bool(deleted_via_modal), "snippet": deleted_via_modal})
            time.sleep(0.3)
            # try clicking the trash icon if visible
            trash_clicked = page.evaluate("() => { const t = document.querySelector('button[title=\"Delete\"]'); if (t) { t.click(); return true; } return false; }")
            time.sleep(0.4)
            kb_modal = page.evaluate("""() => {
                const ov = document.querySelector('.modal-overlay');
                if (!ov) return null;
                return {
                    present: true,
                    title: ov.querySelector('.modal-title, h3')?.innerText || null,
                    zIndex: getComputedStyle(ov).zIndex,
                    buttons: Array.from(ov.querySelectorAll('button')).map(b => (b.innerText || '').trim()).filter(t => t),
                };
            }""")
            modals[-1]["trash_clicked"] = trash_clicked
            modals[-1]["modal"] = kb_modal
            # close it
            page.keyboard.press("Escape"); time.sleep(0.3)

            # M3: Test approval (WorkPage)
            page.goto("http://127.0.0.1:3000/work"); time.sleep(1.0)
            test_approval = page.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).find(x => /test approval/i.test(x.innerText||'')); if (b) { b.click(); return true; } return false; }")
            time.sleep(0.5)
            appr_state = page.evaluate("""() => {
                const bar = document.querySelector('.inline-approval');
                const ov = document.querySelector('.modal-overlay');
                return {
                    inlineBar: bar ? {present: true, text: bar.innerText, zIndex: getComputedStyle(bar).zIndex} : null,
                    modal: ov ? {present: true, title: ov.querySelector('.modal-title, h3')?.innerText, zIndex: getComputedStyle(ov).zIndex} : null,
                };
            }""")
            modals.append({"name": "test_approval", "triggered": test_approval, "state": appr_state})
            page.keyboard.press("Escape"); time.sleep(0.3)

            ui_findings["C12_modals"] = modals

            # ---------- C13: z-index of fixed/sticky elements ----------
            log("  C13 z-index of overlays ...")
            zmap = page.evaluate("""() => {
                const els = document.querySelectorAll('*');
                const map = new Map();
                for (const el of els) {
                    const cs = getComputedStyle(el);
                    if (cs.position === 'fixed' || cs.position === 'sticky') {
                        const z = cs.zIndex;
                        if (z !== 'auto') {
                            const key = z + '|' + el.tagName + '|' + (el.className || '').slice(0, 30);
                            if (!map.has(key)) map.set(key, {zIndex: z, tag: el.tagName, cls: (el.className || '').slice(0, 50), position: cs.position});
                        }
                    }
                }
                return Array.from(map.values());
            }""")
            ui_findings["C13_zindex"] = zmap

            # ---------- C14: focus order / tabbable elements ----------
            log("  C14 focus order /work ...")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(1.0)
            page.evaluate("() => { document.body.tabIndex = -1; document.body.focus(); }")
            order = []
            for i in range(20):
                page.keyboard.press("Tab")
                time.sleep(0.05)
                focused = page.evaluate("""() => {
                    const a = document.activeElement;
                    if (!a) return null;
                    return {
                        tag: a.tagName.toLowerCase(),
                        type: a.type || null,
                        text: (a.innerText || a.value || a.placeholder || '').slice(0, 30),
                        id: a.id || null,
                        cls: (a.className || '').slice(0, 50),
                    };
                }""")
                order.append(focused)
            ui_findings["C14_focus_order"] = order

            # ---------- C15: toast trigger / dismiss ----------
            log("  C15 toast ...")
            # try to trigger a toast via failed save
            # Visit settings → admin → try invalid JSON
            page.goto("http://127.0.0.1:3000/settings"); time.sleep(0.5)
            clicked_admin_tab = page.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).find(x => /^admin$/i.test((x.innerText||'').trim())); if (b) { b.click(); return true; } return false; }")
            time.sleep(0.4)
            # type invalid JSON
            invalid_typed = page.evaluate("() => { const t = document.querySelector('textarea'); if (t) { const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set; setter.call(t, '{bad json}'); t.dispatchEvent(new Event('input', {bubbles:true})); return true; } return false; }")
            time.sleep(0.3)
            # click Save
            save_clicked = page.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).find(x => /save admin config/i.test(x.innerText||'')); if (b && !b.disabled) { b.click(); return true; } return false; }")
            time.sleep(0.6)
            toast_info = page.evaluate("""() => {
                const c = document.querySelector('.toast-container');
                if (!c) return null;
                const items = Array.from(c.querySelectorAll('.toast-item'));
                return items.map(t => ({
                    type: t.className,
                    text: t.innerText,
                    bg: getComputedStyle(t).backgroundColor,
                    border: getComputedStyle(t).borderColor,
                    zIndex: getComputedStyle(c).zIndex,
                    position: getComputedStyle(c).position,
                }));
            }""")
            ui_findings["C15_toast"] = {"admin_clicked": clicked_admin_tab, "invalid_typed": invalid_typed, "save_clicked": save_clicked, "toasts": toast_info}

            # ---------- C16: page-by-page text density (lines per surface) ----------
            log("  C16 text density per page ...")
            density = {}
            for path in ["/work", "/qa", "/kb", "/workspace", "/admin/users", "/settings"]:
                page.goto(f"http://127.0.0.1:3000{path}"); time.sleep(0.8)
                d = page.evaluate("""() => {
                    const total = (document.body.innerText || '').length;
                    const lines = (document.body.innerText || '').split(/\\n/).filter(l => l.trim()).length;
                    const visibleElems = Array.from(document.querySelectorAll('*')).filter(e => {
                        const r = e.getBoundingClientRect();
                        const cs = getComputedStyle(e);
                        return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && e.children.length === 0 && (e.innerText || '').trim().length > 0;
                    }).length;
                    return {totalChars: total, nonEmptyLines: lines, visibleLeafElems: visibleElems};
                }""")
                density[path] = d
            ui_findings["C16_density"] = density

            # ---------- C17: console errors full collection ----------
            log("  C17 console errors ...")
            ui_findings["C17_console_errors"] = errors

            # ---------- C18: SPA bundle / asset count ----------
            log("  C18 bundle ...")
            page.goto("http://127.0.0.1:3000/login"); time.sleep(1.0)
            bundle = page.evaluate("""() => {
                const links = Array.from(document.querySelectorAll('link[rel=stylesheet]')).map(l => l.href);
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src);
                const imgs = Array.from(document.querySelectorAll('img')).map(i => i.src);
                return {css: links, scripts, imgs};
            }""")
            ui_findings["C18_bundle"] = bundle

            # ---------- C19: ComputerUseBanner detail ----------
            log("  C19 banner detail ...")
            def set_cu(status):
                urllib.request.urlopen(urllib.request.Request(
                    "http://127.0.0.1:8000/api/v1/workspace/computer-use", method="PUT",
                    data=json.dumps({"status": status, "active_tools": ["terminal", "browser"]}).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + admin_token}))
            set_cu("active"); time.sleep(6)
            banner = page.evaluate("""() => {
                const b = document.querySelector('.computer-use-banner');
                if (!b) return null;
                const cs = getComputedStyle(b);
                const r = b.getBoundingClientRect();
                return {
                    text: b.innerText,
                    zIndex: cs.zIndex,
                    position: cs.position,
                    top: cs.top, left: cs.left, right: cs.right,
                    width: r.width, height: r.height,
                    bgImage: cs.backgroundImage,
                    color: cs.color,
                    fontSize: cs.fontSize, fontWeight: cs.fontWeight,
                };
            }""")
            ui_findings["C19_cu_banner"] = banner
            set_cu("idle")

            # ---------- C20: focus rings on key interactive elements ----------
            log("  C20 focus rings ...")
            page.goto("http://127.0.0.1:3000/work"); time.sleep(1.0)
            focus_styles = page.evaluate("""() => {
                const probes = [
                    {sel: 'input[type=text]', name: 'text input'},
                    {sel: 'textarea', name: 'textarea'},
                    {sel: 'button.btn-primary', name: 'btn-primary'},
                    {sel: 'button.btn-secondary', name: 'btn-secondary'},
                    {sel: 'button.btn-ghost', name: 'btn-ghost'},
                    {sel: 'a.nav-item', name: 'nav-item'},
                    {sel: '.composer-pill', name: 'composer-pill'},
                ];
                const out = [];
                for (const p of probes) {
                    const e = document.querySelector(p.sel);
                    if (!e) { out.push({...p, found: false}); continue; }
                    e.focus();
                    const cs = getComputedStyle(e);
                    out.push({...p, outline: cs.outline, outlineColor: cs.outlineColor, outlineWidth: cs.outlineWidth, boxShadow: cs.boxShadow});
                }
                return out;
            }""")
            ui_findings["C20_focus_styles"] = focus_styles

            browser.close()
    except Exception as e:
        log(f"  playwright error: {e!r}")
        traceback.print_exc()
        ui_findings["playwright_error"] = repr(e)

# stop services
log("\n=== Z. stopping ===")
for p_ in [b, v]:
    try: p_.terminate()
    except: pass
time.sleep(0.5)
for p_ in [b, v]:
    try:
        if p_.poll() is None: p_.kill()
    except: pass

with open(os.path.join(ROOT, ".ui_findings_v6.json"), "w", encoding="utf-8") as f:
    json.dump(ui_findings, f, ensure_ascii=False, indent=2)
log(f"saved .ui_findings_v6.json with {len(ui_findings)} top-level keys")
log("DONE")