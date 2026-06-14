import requests, os, sys, re

BASE = 'http://127.0.0.1:8000'
FRONT = 'http://127.0.0.1:3100'

def section(name): print(f"\n=== {name} ===")
results = []
def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  [{'OK  ' if ok else 'FAIL'}] {name:50} {detail}")

# 1) Auth
section("Auth bootstrap")
r = requests.post(f"{BASE}/api/v1/auth/login", json={"username":"admin","password":"admin123"}, timeout=5)
if r.status_code != 200:
    requests.post(f"{BASE}/api/v1/auth/register", json={"username":"admin","password":"admin123","display_name":"Admin"}, timeout=5)
    r = requests.post(f"{BASE}/api/v1/auth/login", json={"username":"admin","password":"admin123"}, timeout=5)
H = {"Authorization": f"Bearer {r.json()['access_token']}"}

# 2) Layout: 2 nav groups only (no Workspace shortcut pills)
section("Layout: 1-level nav simplification")
layout = open("C:/Users/22481/Documents/Z-code/frontend/src/components/Layout.tsx", encoding="utf-8").read()
check("Layout has mainNav", "mainNav" in layout, "ok")
check("Layout has systemNav", "systemNav" in layout, "ok")
check("Layout removed workspaceShortcuts", "workspaceShortcuts" not in layout, "no tab shortcuts")
check("Layout uses Target for Workspace", "Target" in layout, "icon")
check("Layout removed old Operator group", "'Operator'" not in layout, "consolidated")
# Count rendered groups
import re
group_labels = re.findall(r"section-label[^>]*>([^<]+)<", layout)
check("Layout has 2 section labels", len(group_labels)==2, f"labels={group_labels}")

# 3) WorkspacePage: NO tabs, all inline
section("Workspace: inline Goal/Plan/Computer")
ws = open("C:/Users/22481/Documents/Z-code/frontend/src/pages/WorkspacePage.tsx", encoding="utf-8").read()
check("Workspace: no useSearchParams", "useSearchParams" not in ws, "URL view param removed")
check("Workspace: no activeTab state", "activeTab" not in ws, "tab state removed")
check("Workspace: no tabs.map", "tabs.map" not in ws, "tab list removed")
check("Workspace: no pill-active for tabs", "activeTab ===" not in ws, "no active tab pill")
check("Workspace: Goal card present", "Current goal" in ws, "pinned card")
check("Workspace: Plan card present", "Plan" in ws, "inline plan")
check("Workspace: Computer Use card present", "Computer Use" in ws, "inline CU")
check("Workspace: Goal inline edit (Pencil)", "Pencil" in ws, "inline edit")
check("Workspace: Computer tools chip management", "removeTool" in ws and "addTool" in ws, "tool chips")
check("Workspace: Turn on / Turn off buttons", "Turn on" in ws and "Turn off" in ws, "on/off toggle")
check("Workspace: ConfirmModal for disable CU", "confirmDisableCU" in ws, "confirm disable")

# 4) SettingsPage: Tabs
section("Settings: 4 tabs (General/Models/Workspace/Admin)")
setpg = open("C:/Users\22481/Documents/Z-code/frontend/src/pages/SettingsPage.tsx", encoding="utf-8").read()
check("Settings: uses Tabs component", "Tabs" in setpg and "import { Tabs }" in setpg, "tab bar")
check("Settings: tab 'general'", "'general'" in setpg, "tab 1")
check("Settings: tab 'models'", "'models'" in setpg, "tab 2")
check("Settings: tab 'workspace'", "'workspace'" in setpg, "tab 3")
check("Settings: tab 'admin'", "'admin'" in setpg, "tab 4")
check("Settings: removed inline Models card", "Models</div>" not in setpg, "consolidated")
check("Settings: removed inline Skills card", "Skills</div>" not in setpg, "consolidated")
check("Settings: removed inline MCP/Plugins card", "MCP / Plugins" not in setpg, "consolidated")

# 5) Functional: workspace state still works
section("Functional: workspace + computer-use state machine")
for st, expected_visible in [("idle", False), ("active", True), ("blocked", True), ("active", True), ("idle", False)]:
    requests.put(f"{BASE}/api/v1/workspace/computer-use", headers=H, json={"status":st,"active_tools":["terminal"]}, timeout=5)
    s = requests.get(f"{BASE}/api/v1/workspace/status", headers=H, timeout=5).json()
    cu = s.get("computerUse", {})
    visible = cu.get("status") in ("active","blocked")
    check(f"status={st:7} banner-visible={visible}", visible==expected_visible, f"api.status={cu.get('status')}")

# 6) Frontend pages
section("Frontend pages still serve")
for path in ["/login","/qa","/workspace","/kb","/admin/users","/settings"]:
    r = requests.get(f"{FRONT}{path}", timeout=5)
    has_root = '<div id="root"></div>' in r.text
    check(f"GET {path:14}", r.status_code==200 and has_root, f"http {r.status_code} shell={has_root}")

# 7) Source modules transpile
section("Source modules transpile via Vite")
for p in ["/src/main.tsx","/src/components/Layout.tsx","/src/pages/WorkspacePage.tsx","/src/pages/SettingsPage.tsx","/src/pages/LoginPage.tsx","/src/pages/QAPage.tsx","/src/pages/KBPage.tsx","/src/pages/UserManagementPage.tsx","/src/components/ComputerUseBanner.tsx","/src/components/Modal.tsx","/src/components/Toast.tsx"]:
    r = requests.get(f"{FRONT}{p}", timeout=5)
    check(f"GET {p[4:]}", r.status_code==200, f"http {r.status_code}")

# 8) Production build smoke
section("Production build")
dist = "C:/Users/22481/Documents/Z-code/frontend/dist"
for f in ["index.html","favicon.svg"]:
    full = os.path.join(dist, f)
    if os.path.exists(full):
        check(f"dist/{f}", True, f"{os.path.getsize(full)} bytes")
    else:
        check(f"dist/{f}", False, "missing")
if os.path.exists(f"{dist}/assets"):
    files = os.listdir(f"{dist}/assets")
    css = sum(os.path.getsize(f"{dist}/assets/{f}") for f in files if f.endswith(".css"))
    js = sum(os.path.getsize(f"{dist}/assets/{f}") for f in files if f.endswith(".js"))
    check("dist bundle size", css+js < 1024*1024, f"{(css+js)/1024:.1f} KB")

# 9) No mocks, no TODOs
section("Static codex-style audit")
tsx_root = "C:/Users\22481/Documents/Z-code/frontend/src"
mocks = todos = 0
src_files = 0
for root, dirs, files in os.walk(tsx_root):
    for f in files:
        if f.endswith((".tsx",".ts",".css")):
            src_files += 1
            content = open(os.path.join(root,f), encoding="utf-8").read()
            if re.search(r"\bTODO\b|\bFIXME\b|\bMOCK\b", content):
                todos += 1
            if "window.confirm(" in content or re.search(r"^\s*confirm\(", content, re.M):
                mocks += 1
check(f"{src_files} source files scanned", src_files>=20, f"{src_files}")
check("no TODO/FIXME/MOCK", todos==0, f"{todos}")
check("no native confirm()", mocks==0, f"{mocks}")

# Summary
ok = sum(1 for _,o,_ in results if o)
fail = sum(1 for _,o,_ in results if not o)
print(f"\n===== SUMMARY =====")
print(f"  PASS: {ok}")
print(f"  FAIL: {fail}")
print(f"  TOTAL: {len(results)}")
sys.exit(0 if fail==0 else 1)
