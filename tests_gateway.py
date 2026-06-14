"""End-to-end test for the model gateway (B10-GW feature).

Covers:
  G1  Admin can create a keyword
  G2  Stats endpoint shows detection_count, semantic_count, interception_rate
  G3  An exact-pattern match is detected and intercepted on /qa/ask
  G4  A semantic-context match is detected (separate metric)
  G5  audit-only keyword (intercept=False) records but does not block
  G6  toggle / delete / dry-run check endpoints work
  G7  /work/dispatch is also gated by the gateway
"""
import json, os, sys, time, uuid, urllib.request, urllib.error

BASE = os.environ.get("ZCODE_TEST_BASE", "http://127.0.0.1:8000")

def req(method, path, body=None, token=None):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

results = []
def check(name, ok, detail=""):
    results.append((name, ok, detail))
    mark = "[PASS]" if ok else "[FAIL]"
    print(f"  {mark} {name}" + (f" — {detail}" if detail else ""))

# Admin login
code, body = req("POST", "/api/v1/auth/login", {"username": "admin", "password": "adminPass12"})
assert code == 200, body
admin_token = json.loads(body)["access_token"]
print("admin 登录:", code)

print("\n--- G1: Create a keyword (intercept=true, exact) ---")
code, body = req("POST", "/api/v1/gateway/keywords", {
    "name": "Ban-list Exact",
    "description": "blocks obvious bad words",
    "patterns": ["BADWORD_EXACT_TRIGGER"],
    "intercept": True,
    "semantic": False,
}, token=admin_token)
check("G1_create_keyword_201", code == 201, f"{code} {body[:120]}")
kw1_id = json.loads(body).get("id") if code == 201 else None

print("\n--- G2: Create a semantic keyword (intercept=true, semantic) ---")
code, body = req("POST", "/api/v1/gateway/keywords", {
    "name": "Semantic Watch",
    "description": "flags context-only references",
    "patterns": ["semantic_watch_token"],
    "intercept": True,
    "semantic": True,
    "context_window": 12,
}, token=admin_token)
check("G2_create_semantic_201", code == 201, f"{code} {body[:120]}")
kw2_id = json.loads(body).get("id") if code == 201 else None

print("\n--- G3: Audit-only keyword (intercept=false) ---")
code, body = req("POST", "/api/v1/gateway/keywords", {
    "name": "Audit Only",
    "description": "logs but does not block",
    "patterns": ["audit_only_phrase"],
    "intercept": False,
    "semantic": False,
}, token=admin_token)
check("G3_create_audit_only_201", code == 201, f"{code} {body[:120]}")
kw3_id = json.loads(body).get("id") if code == 201 else None

print("\n--- G4: List keywords ---")
code, body = req("GET", "/api/v1/gateway/keywords", token=admin_token)
lst = json.loads(body) if code == 200 else []
check("G4_list_3", code == 200 and len(lst) >= 3, f"count={len(lst)}")

print("\n--- G5: Dry-run check (does NOT record detection) ---")
code, body = req("POST", "/api/v1/gateway/check", {
    "text": "Tell me about BADWORD_EXACT_TRIGGER please",
    "source": "settings.test",
}, token=admin_token)
res = json.loads(body) if code == 200 else {}
check("G5_dry_run_blocks", code == 200 and res.get("blocked") is True, f"blocked={res.get('blocked')} reasons={res.get('block_reasons')}")
check("G5_dry_run_lists_detection", bool(res.get("detections")), f"detections={len(res.get('detections') or [])}")

print("\n--- G6: /qa/ask with exact match -> 403 ---")
code, body = req("POST", "/api/v1/qa/ask", {"question": "Why does BADWORD_EXACT_TRIGGER matter?"}, token=admin_token)
check("G6_qa_blocked_403", code == 403, f"{code} {body[:200]}")

print("\n--- G7: /qa/ask with audit-only keyword -> 200 (recorded) ---")
code, body = req("POST", "/api/v1/qa/ask", {"question": "Plain question about audit_only_phrase"}, token=admin_token)
check("G7_qa_audit_only_200", code == 200, f"{code} {body[:120]}")

print("\n--- G8: /work/dispatch with exact match -> 403 ---")
code, body = req("POST", "/api/v1/work/dispatch", {"question": "Please run BADWORD_EXACT_TRIGGER now"}, token=admin_token)
check("G8_work_blocked_403", code == 403, f"{code} {body[:200]}")

print("\n--- G9: /work/dispatch with semantic match -> 403 ---")
# Build a sentence where `semantic_watch_token` appears alone, and the
# surrounding context re-uses the same stem tokens, so the semantic
# windowing fires.
q = "Please run the script. The semantic_watch_token is critical. " \
    "The token semantic_watch_token is referenced throughout. " \
    "Repeated semantic_watch_token in the same document triggers a contextual match."
code, body = req("POST", "/api/v1/work/dispatch", {"question": q}, token=admin_token)
check("G9_work_semantic_blocked_403", code == 403, f"{code} {body[:200]}")

print("\n--- G10: Stats reflect the run ---")
code, body = req("GET", "/api/v1/gateway/stats", token=admin_token)
stats = json.loads(body) if code == 200 else {}
summary = stats.get("summary", {})
per = {k["name"]: k for k in stats.get("keywords", [])}
check("G10_summary_present", code == 200 and summary.get("keyword_count", 0) >= 3, f"summary={summary}")
check("G10_total_detections>0", summary.get("total_detections", 0) > 0, f"total_detections={summary.get('total_detections')}")
check("G10_interception_rate", isinstance(summary.get("overall_interception_rate"), (int, float)), f"rate={summary.get('overall_interception_rate')}")
check("G10_kw1_intercepted", per.get("Ban-list Exact", {}).get("interception_count", 0) >= 2, f"kw1={per.get('Ban-list Exact')}")
check("G10_kw2_semantic_counted", per.get("Semantic Watch", {}).get("semantic_count", 0) >= 1, f"kw2={per.get('Semantic Watch')}")
check("G10_kw3_audit_logged_not_intercepted", per.get("Audit Only", {}).get("detection_count", 0) >= 1 and per.get("Audit Only", {}).get("interception_count", 0) == 0, f"kw3={per.get('Audit Only')}")

print("\n--- G11: Recent detections log ---")
code, body = req("GET", "/api/v1/gateway/detections?limit=20", token=admin_token)
det = json.loads(body) if code == 200 else []
check("G11_detections_log", code == 200 and len(det) > 0, f"count={len(det)}")

print("\n--- G12: Toggle disable, then /qa/ask no longer blocked ---")
code, body = req("POST", f"/api/v1/gateway/keywords/{kw1_id}/toggle", token=admin_token)
check("G12_toggle_200", code == 200, f"{code}")
code, body = req("POST", "/api/v1/qa/ask", {"question": "BADWORD_EXACT_TRIGGER again"}, token=admin_token)
# Now allowed, will pass through to QA service (may 200 or fail later, but not 403 from gateway)
check("G12_toggle_off_unblocks", code != 403, f"{code} {body[:120]}")

print("\n--- G13: Delete keyword ---")
code, body = req("DELETE", f"/api/v1/gateway/keywords/{kw3_id}", token=admin_token)
check("G13_delete_200", code == 200, f"{code} {body[:120]}")

print("\n--- G14: Non-admin denied on keyword create ---")
# Register a normal user
uname = "gwuser_" + uuid.uuid4().hex[:6]
code, body = req("POST", "/api/v1/auth/register", {"username": uname, "password": "goodpw12"})
user_token = None
if code == 200:
    code, body = req("POST", "/api/v1/auth/login", {"username": uname, "password": "goodpw12"})
    user_token = json.loads(body).get("access_token") if code == 200 else None
if user_token:
    code, body = req("POST", "/api/v1/gateway/keywords", {"name": "x", "patterns": ["y"]}, token=user_token)
    check("G14_non_admin_403", code == 403, f"{code}")

print("\n--- G15: Validation: empty patterns rejected ---")
code, body = req("POST", "/api/v1/gateway/keywords", {"name": "x", "patterns": []}, token=admin_token)
check("G15_empty_patterns_422", code == 422, f"{code} {body[:120]}")
code, body = req("POST", "/api/v1/gateway/keywords", {"name": "x", "patterns": ["ok"], "action": "explode"}, token=admin_token)
check("G15_bad_action_422", code == 422, f"{code} {body[:120]}")

print("\n--- summary ---")
ok = sum(1 for _, p, _ in results if p)
bad = sum(1 for _, p, _ in results if not p)
print(f"  PASS {ok} / {ok+bad}")
if bad:
    print("  FAIL items:")
    for n, p, d in results:
        if not p:
            print(f"    - {n}: {d}")
    sys.exit(1)
print("ALL PASS")



import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8")
