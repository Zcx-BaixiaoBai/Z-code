import os, sys, time, subprocess, socket, json
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\Users\22481\Documents\Z-code"
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")

def port_open(host, port, t=45):
    end = time.time() + t
    while time.time() < end:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.4)
    return False

# cleanup any stragglers
subprocess.run(["powershell","-Command","Get-Process python, node, esbuild -ErrorAction SilentlyContinue | Stop-Process -Force"], capture_output=True)
time.sleep(2)

print("starting backend")
b = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=BACKEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 8000, t=45), "backend fail"
print("backend up")

print("starting vite")
v = subprocess.Popen(["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1"],
    cwd=FRONTEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
assert port_open("127.0.0.1", 3000, t=60), "vite fail"
print("vite up")
time.sleep(2)

from playwright.sync_api import sync_playwright
results = {}
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context()
        page = ctx.new_page()
        # Login
        page.goto("http://127.0.0.1:3000/login"); time.sleep(0.5)
        page.fill("input[name=\"username\"]", "admin")
        page.fill("input[type=\"password\"]", "adminPass12")
        page.click("button[type=\"submit\"]")
        page.wait_for_url("**/work", timeout=10000)
        time.sleep(0.8)
        results["logged_in_url"] = page.url

        # Direct API call with valid token
        me_valid = page.evaluate("async () => { const t = localStorage.getItem('token'); const r = await fetch('/api/v1/auth/me', { headers: { Authorization: 'Bearer ' + t }}); return { status: r.status, body: (await r.text()).slice(0,200) }; }")
        results["me_with_valid"] = me_valid

        # Direct API call with tampered token
        me_tampered = page.evaluate("async () => { const t = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhbGljZSIsImV4cCI6OTk5OTk5OTk5OX0.bad_signature'; const r = await fetch('/api/v1/auth/me', { headers: { Authorization: 'Bearer ' + t }}); return { status: r.status, body: (await r.text()).slice(0,200) }; }")
        results["me_with_tampered_api"] = me_tampered

        # Now set tampered token in storage + reload
        page.evaluate("() => { localStorage.setItem('token', 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhbGljZSIsImV4cCI6OTk5OTk5OTk5OX0.bad_signature'); }")
        # Reload
        page.goto("http://127.0.0.1:3000/work")
        time.sleep(4.0)
        results["after_reload_url"] = page.url
        results["after_reload_token_present"] = bool(page.evaluate("() => localStorage.getItem('token')"))
        results["after_reload_user_present"] = bool(page.evaluate("() => localStorage.getItem('user')"))
        results["after_reload_body_snippet"] = page.evaluate("() => document.body.innerText.slice(0, 300)")

        # Also test 401 from existing valid session (server side)
        page.evaluate("() => { localStorage.setItem('token', '" + page.evaluate("() => localStorage.getItem('token')") + "'); }")
        # Make a request to nonexistent endpoint
        r404 = page.evaluate("async () => { const t = localStorage.getItem('token'); const r = await fetch('/api/v1/auth/me', { headers: { Authorization: 'Bearer ' + t }}); return { status: r.status, body: (await r.text()).slice(0,100) }; }")
        results["me_after_reload"] = r404

        browser.close()
except Exception as e:
    import traceback; traceback.print_exc()
    results["error"] = repr(e)

print("\n=== RESULTS ===")
print(json.dumps(results, ensure_ascii=False, indent=2))

# cleanup
for p_ in [b, v]:
    try: p_.terminate()
    except: pass
time.sleep(0.5)
for p_ in [b, v]:
    try:
        if p_.poll() is None: p_.kill()
    except: pass