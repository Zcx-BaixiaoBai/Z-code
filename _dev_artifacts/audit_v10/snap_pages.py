"""Fresh UI snapshot for TEST_REPORT_v10."""
from playwright.sync_api import sync_playwright
import json, time, pathlib

OUT = pathlib.Path(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\audit_v10")
OUT.mkdir(parents=True, exist_ok=True)
SCR = OUT / "screens"
SCR.mkdir(exist_ok=True)

PAGES = [
    ("login",       "http://127.0.0.1:3000/login"),
    ("register",    "http://127.0.0.1:3000/register"),
    ("work",        "http://127.0.0.1:3000/work"),
    ("qa",          "http://127.0.0.1:3000/qa"),
    ("kb",          "http://127.0.0.1:3000/kb"),
    ("workspace",   "http://127.0.0.1:3000/workspace"),
    ("settings",    "http://127.0.0.1:3000/settings"),
    ("admin_users", "http://127.0.0.1:3000/admin/users"),
]

results = []

def probe_page(page, name, url):
    info = {"page": name, "url": url, "console_errors": [], "console_warnings": []}
    page.on("console", lambda msg: (
        info["console_errors"].append(msg.text) if msg.type == "error"
        else info["console_warnings"].append(msg.text) if msg.type == "warning"
        else None
    ))
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=15000)
        info["http_status"] = resp.status if resp else None
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception as e:
        info["goto_error"] = str(e)
    time.sleep(0.5)
    try:
        info["title"] = page.title()
        info["h1"] = page.evaluate("Array.from(document.querySelectorAll('h1,h2')).slice(0,3).map(function(e){return e.textContent.trim();}).filter(Boolean)")
        info["buttons"] = page.evaluate("""() => {
          const els = Array.from(document.querySelectorAll('button, a[href], [role=button], input[type=submit]'));
          const vis = els.filter(function(e){const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0 && r.height>0 && s.display!=='none' && s.visibility!=='hidden'});
          return { total: els.length, visible: vis.length,
                   with_text: vis.filter(function(e){return (e.innerText||e.value||e.getAttribute('aria-label')||'').trim().length>0}).length,
                   with_aria: vis.filter(function(e){return !!e.getAttribute('aria-label')}).length };
        }""")
        info["focusables"] = page.evaluate("document.querySelectorAll('button, a, input, textarea, select, [tabindex]:not([tabindex=\"-1\"])').length")
        info["viewport"] = page.evaluate("JSON.stringify({w:window.innerWidth,h:window.innerHeight})")
        info["modals"] = page.evaluate("document.querySelectorAll('[role=dialog], [class*=Modal]').length")
        info["toasts"] = page.evaluate("document.querySelectorAll('[class*=Toast], [class*=toast], [role=status]').length")
    except Exception as e:
        info["probe_error"] = str(e)
    shot = SCR / ("v10_" + name + ".png")
    try:
        page.screenshot(path=str(shot), full_page=False)
        info["screenshot"] = str(shot.relative_to(OUT.parent))
    except Exception as e:
        info["screenshot_error"] = str(e)
    return info

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    try:
        page.goto("http://127.0.0.1:3000/login", wait_until="domcontentloaded", timeout=15000)
        page.wait_for_selector("input", timeout=8000)
        inputs = page.query_selector_all("input")
        if len(inputs) >= 2:
            inputs[0].fill("admin")
            inputs[1].fill("adminPass12")
            btn = page.query_selector("button[type=submit]") or page.query_selector("button")
            if btn:
                btn.click()
                page.wait_for_load_state("networkidle", timeout=8000)
                time.sleep(0.6)
        results.append(probe_page(page, "login_after_submit", page.url))
    except Exception as e:
        results.append({"page": "login_submit", "error": str(e)})
    for name, url in PAGES:
        results.append(probe_page(page, name, url))
    browser.close()

import json as _j; data = _j.dumps(results, ensure_ascii=False, indent=2); (OUT / 'snap_results.json').write_text(data, encoding='utf-8'); print('saved', len(results), 'entries')
