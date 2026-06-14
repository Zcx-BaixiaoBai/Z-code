"""End-to-end regression test for TEST_REPORT_v2.md fixes."""
import os, subprocess, time, json, sys, urllib.request, urllib.error, uuid, re, mimetypes

PY = r"C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe"
BACKEND = r"C:\Users\22481\Documents\Z-code\backend"
PORT = "8777"
HOST = "127.0.0.1"

for p in [BACKEND + r"\.uv.out", BACKEND + r"\.uv.err", BACKEND + r"\zcode_enterprise.db"]:
    if os.path.exists(p):
        os.remove(p)

env = os.environ.copy()
proc = subprocess.Popen(
    [PY, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", PORT],
    cwd=BACKEND,
    stdout=open(BACKEND + r"\.uv.out", "w"),
    stderr=open(BACKEND + r"\.uv.err", "w"),
    env=env,
)
ready = False
for i in range(40):
    try:
        urllib.request.urlopen(f"http://{HOST}:{PORT}/openapi.json", timeout=1).read()
        ready = True
        break
    except: time.sleep(0.5)
print("ready:", ready)
assert ready

B = f"http://{HOST}:{PORT}/api/v1"

results = []
def rec(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    results.append((name, status, detail))
    print(f"[{status}] {name} - {detail}")

def req(m, p, b=None, t=None, files=None):
    headers = {}
    body = None
    if files is not None:
        boundary = "----zcode" + uuid.uuid4().hex
        parts = []
        for k, v in (b or {}).items():
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        for entry in files:
            k, filename, content = entry
            mt = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{filename}\"\r\nContent-Type: {mt}\r\n\r\n".encode() + content + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif b is not None:
        body = json.dumps(b).encode()
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(B + p, data=body, method=m, headers=headers)
    if t: r.add_header("Authorization", f"Bearer {t}")
    try:
        resp = urllib.request.urlopen(r, timeout=10)
        return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def login(u, p):
    code, body = req("POST", "/auth/login", {"username": u, "password": p})
    assert code == 200, f"login failed for {u}: {code} {body}"
    return json.loads(body)["access_token"]

# Phase 1
admin_tok = login("admin", "adminPass12")
rec("B1_admin_login", True, "200")

# Phase 2
alice_user = f"alice_{uuid.uuid4().hex[:6]}"
code, body = req("POST", "/auth/register", {"username": alice_user, "password": "alicePass12", "display_name": "Alice"})
rec("B_alice_register", code == 200, f"{code} {body[:80]}")
assert code == 200, body

bob_user = f"bob_{uuid.uuid4().hex[:6]}"
code, body = req("POST", "/auth/register", {"username": bob_user, "password": "bobPass12", "display_name": "Bob"})
rec("B_bob_register", code == 200, f"{code}")

alice_tok = login(alice_user, "alicePass12")
bob_tok = login(bob_user, "bobPass12")

# Phase 3
for i, bad in enumerate(["a", "aaaaaaaa", "abcdefgh"]):
    code, _ = req("POST", "/auth/register", {"username": f"weak{i}_{uuid.uuid4().hex[:4]}", "password": bad, "display_name": "x"})
    rec(f"B6_weak_pw_{i}", code == 422, f"{code}")
code, _ = req("POST", "/auth/register", {"username": "u" + uuid.uuid4().hex[:6], "password": "validPass12", "display_name": "x"})
rec("E5_rate_limit_counts_422", code == 429, f"{code}")

# Phase 4
code, body = req("GET", "/auth/users", t=alice_tok)
data = json.loads(body)
rec("E11_alice_users_self_only", isinstance(data, list) and len(data) == 1, f"code={code} len={len(data) if isinstance(data, list) else 'N/A'}")

leak = any(isinstance(u, dict) and "user_count" in u for u in (data if isinstance(data, list) else []))
rec("E45_alice_no_user_count", not leak, f"leak={leak}")

code, body = req("GET", "/auth/users", t=admin_tok)
data = json.loads(body)
has_admin = any(isinstance(u, dict) and u.get("username") == "admin" for u in (data if isinstance(data, list) else []))
rec("C7_admin_sees_self", has_admin, f"code={code} has_admin={has_admin}")

code, body = req("POST", "/kb/", {"name": "test-kb-alice", "description": "x"}, t=alice_tok)
rec("C1_alice_create_kb_403", code == 403, f"{code}")

code, body = req("POST", "/kb/", {"name": "E2E-KB", "description": "test"}, t=admin_tok)
rec("C2_admin_create_kb", code == 200, f"{code} {body[:120]}")
kb_id = json.loads(body)["id"]

# upload regr doc with normal content
files = [("file", "regr test!.txt", b"Quick brown fox jumps over the lazy dog near the riverbank every morning.")]
code, body = req("POST", f"/kb/{kb_id}/upload", files=files, t=admin_tok)
rec("D2_upload_sanitized", code == 200, f"{code} {body[:200]}")
code, body = req("GET", f"/kb/{kb_id}/documents", t=admin_tok)
parsed = json.loads(body)
docs = parsed if isinstance(parsed, list) else parsed.get("documents", [])
titles = [d.get("title", "") for d in docs] if isinstance(docs, list) else []
sanitized = any(re.match(r"^regr[_-]?test[_.]+\.txt$", t or "") for t in titles)
rec("D3_filename_sanitized", sanitized, f"titles={titles}")

files2 = [("file", "engineering.md", b"# Engineering stack\nThe system uses Python 3.12, FastAPI, and SQLite for storage. ChromaDB is planned but not used yet.")]
code, body = req("POST", f"/kb/{kb_id}/upload", files=files2, t=admin_tok)
rec("D4_eng_doc_uploaded", code == 200, f"{code} {body[:200]}")

files3 = [("file", "payments.md", b"# Payments\nWe use Stripe for payments. Refunds are processed within 5 business days.")]
code, body = req("POST", f"/kb/{kb_id}/upload", files=files3, t=admin_tok)
rec("D5_payments_doc", code == 200, f"{code}")

# Phase 5
code, body = req("GET", f"/kb/{kb_id}/documents", t=admin_tok)
parsed = json.loads(body)
doc_list = parsed if isinstance(parsed, list) else parsed.get("documents", [])
target_doc_id = doc_list[0]["id"] if doc_list else None
assert target_doc_id

code, _ = req("PUT", f"/kb/documents/{target_doc_id}/keywords", {"keywords": ["a" * 70]}, t=admin_tok)
rec("E13b_kw_too_long", code == 422, f"{code}")
code, body = req("PUT", f"/kb/documents/{target_doc_id}/keywords", {"keywords": ["k" + str(i) for i in range(70)]}, t=admin_tok)
data = json.loads(body) if code == 200 else {}
stored = data.get("count", -1)
rec("E13c_kw_capped_at_64", code == 200 and stored == 64, f"code={code} stored={stored}")
code, body = req("PUT", f"/kb/documents/{target_doc_id}/keywords", {"keywords": ["  Foo  ", "foo", "FOO", "bar"]}, t=admin_tok)
data = json.loads(body) if code == 200 else {}
rec("E13d_dedup_strip", code == 200 and data.get("count") == 2, f"code={code} stored={data.get('count')}")

# Phase 6
code, body = req("POST", f"/kb/documents/{target_doc_id}/relations", {"target_doc_id": target_doc_id, "relation_type": "references"}, t=admin_tok)
rec("E14_self_cycle", code == 422, f"{code} {body[:120]}")

# Phase 7
time.sleep(1)
code, body = req("POST", "/qa/ask", {"question": "What is the engineering stack?", "kb_id": kb_id}, t=admin_tok)
rec("E1_qa_real", code == 200, f"{code} {body[:200]}")
if code == 200:
    qa = json.loads(body)
    ans = qa.get("answer", "").lower()
    has_eng = "engineering" in ans or "fastapi" in ans or "python" in ans
    rec("E1_qa_real_grounded", has_eng, f"answer_excerpt={qa.get('answer','')[:120]}")
    rec("E1_qa_confidence", qa.get("confidence", 0) > 0, f"confidence={qa.get('confidence')}")

# no-match: question with tokens that don't appear in any doc
# use rare/novel words
code, body = req("POST", "/qa/ask", {"question": "antidisestablishmentarianism pneumonoultramicroscopic supercalifragilistic", "kb_id": kb_id}, t=admin_tok)
rec("E1_qa_nomatch", code == 200, f"{code}")
if code == 200:
    qa = json.loads(body)
    rec("E1_qa_nomatch_conf0", qa.get("confidence") == 0, f"confidence={qa.get('confidence')}")

# Phase 8
code, body = req("PUT", "/settings/admin", {"model": {"default_model": "gpt-5.5"}}, t=alice_tok)
rec("C3_alice_admin_settings_403", code == 403, f"{code}")

code, body = req("PUT", "/settings/admin", {"model": {"default_model": "gpt-5.5"}}, t=admin_tok)
rec("C4_admin_settings_ok", code in (200, 400), f"{code} {body[:120]}")

# Phase 9
code, body = req("GET", "/workspace/files?path=.", t=admin_tok)
data = json.loads(body)
ws_files = [f["name"] for f in data.get("files", [])]
rec("E22_workspace_files", code == 200 and "README.md" in ws_files, f"code={code} files={ws_files}")

# Phase 10
code, body = req("POST", "/qa/ask", {"question": "engineering stack?", "kb_id": kb_id}, t=admin_tok)
hid = None
if code == 200:
    hid = json.loads(body).get("history_id")
if hid:
    code, _ = req("POST", f"/qa/history/{hid}/feedback", {"feedback": "garbage_value"}, t=admin_tok)
    rec("E19_feedback_enum", code == 422, f"{code}")
    code, _ = req("POST", f"/qa/history/{hid}/feedback", {"feedback": "positive"}, t=admin_tok)
    rec("E19b_feedback_ok", code == 200, f"{code}")

print()
print("=" * 70)
fails = [n for n, s, _ in results if s == "FAIL"]
print(f"TOTAL: {len(results)}, PASS: {len(results) - len(fails)}, FAIL: {len(fails)}")
if fails:
    print("FAILED:", fails)
    sys.exit(1)
print("ALL PASS")
proc.terminate()
try: proc.wait(timeout=5)
except: proc.kill()
