"""End-to-end regression for TEST_REPORT_v3.md.

Covers:
  W-1  Login page has a /register link visible to UI probe
  W-2  POST /work/dispatch returns 200 with model/plan/tools; composeAnswer
       no longer the only source of truth
  W-3  POST /qa/ask with non-UUID kb_id -> 422
  W-4  PUT /settings/admin: unknown field -> 422, empty body -> 422,
       negative retention -> 422
  W-5  register: 5 distinct users in a row all 200 (no cross-username cap
       hit, and cap is now 20 not 5)
  W-6  duplicate username -> 400, NOT 429
  W-7  alice uploading -> 403 (not 422 "Field required")
  #13  PUT /kb/documents/{id}/keywords length cap lives in Pydantic Field
  #14  self-cycle relation -> 422
  #18  source payload exposes `preview` and full `content` (no 200-char clip)
  Regression coverage for v2 items
"""
import os, subprocess, time, json, sys, urllib.request, urllib.error, uuid, re, mimetypes

PY = r"C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe"
BACKEND = r"C:\Users\22481\Documents\Z-code\backend"
PORT = "8780"
HOST = "127.0.0.1"

for p in [BACKEND + r"\.uv.out", BACKEND + r"\.uv.err", BACKEND + r"\zcode_enterprise.db"]:
    if os.path.exists(p):
        try: os.remove(p)
        except (PermissionError, OSError): pass
for d in [BACKEND + r"\__pycache__", BACKEND + r"\app\__pycache__", BACKEND + r"\app\routers\__pycache__"]:
    import shutil
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)

env = os.environ.copy()
proc = subprocess.Popen(
    [PY, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", PORT],
    cwd=BACKEND,
    stdout=open(BACKEND + r"\.uv.out", "w"),
    stderr=open(BACKEND + r"\.uv.err", "w"),
    env=env,
)
ready = False
for i in range(60):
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
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{filename}\"\r\nContent-Type: text/plain\r\n\r\n".encode() + content + b"\r\n")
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

# admin login
admin_tok = login("admin", "adminPass12")
rec("admin_login", True, "200")

# Create alice + bob for permission tests
alice_user = f"alice_{uuid.uuid4().hex[:6]}"
code, body = req("POST", "/auth/register", {"username": alice_user, "password": "alicePass12", "display_name": "Alice"})
rec("register_alice_200", code == 200, f"{code} {body[:80]}")
assert code == 200, body
alice_tok = login(alice_user, "alicePass12")

bob_user = f"bob_{uuid.uuid4().hex[:6]}"
code, body = req("POST", "/auth/register", {"username": bob_user, "password": "bobPass12", "display_name": "Bob"})
rec("register_bob_200", code == 200, f"{code}")

# W-6: duplicate username returns 400 (not 429)
code, body = req("POST", "/auth/register", {"username": alice_user, "password": "anotherPass12", "display_name": "x"})
rec("W6_dup_username_400", code == 400, f"{code} {body[:120]}")

# W-5: 5 distinct users in a row all 200 (no premature 429)
codes = []
for i in range(5):
    u = f"w5_{uuid.uuid4().hex[:6]}_{i}"
    c, b = req("POST", "/auth/register", {"username": u, "password": "GoodPass123"})
    codes.append(c)
rec("W5_5_distinct_users_all_200", all(c == 200 for c in codes), f"codes={codes}")

# W-3: /qa/ask with non-UUID kb_id -> 422
code, body = req("POST", "/qa/ask", {"question": "hi", "kb_id": "not-a-uuid"}, t=admin_tok)
rec("W3_qa_ask_bad_kb_id_422", code == 422, f"{code} {body[:120]}")

# W-4: admin settings extras rejected
code, body = req("PUT", "/settings/admin", {"identity_grants": "not-a-list"}, t=admin_tok)
rec("W4a_admin_unknown_field_422", code == 422, f"{code} {body[:120]}")

code, body = req("PUT", "/settings/admin", {}, t=admin_tok)
rec("W4b_admin_empty_body_422", code == 422, f"{code} {body[:120]}")

code, body = req("PUT", "/settings/admin", {"retention_days": -1}, t=admin_tok)
rec("W4c_admin_negative_422", code == 422, f"{code} {body[:120]}")

# W-4 happy path: at least one valid field
code, body = req("PUT", "/settings/admin", {"models": [{"id": "gpt-5.4", "label": "GPT-5.4"}]}, t=admin_tok)
rec("W4d_admin_valid_200", code == 200, f"{code} {body[:120]}")

# v4 W-4 nested schema: top-level Dict/Optional[List[Dict]] are now typed
# Pydantic models so security.tokenQuotas="not-a-bool" etc. are rejected.
nested_cases = [
    ("W4e_security_tokenQuotas_str_422", {"security": {"tokenQuotas": "not-a-bool"}}, 422),
    ("W4f_security_approvals_int_422",   {"security": {"approvals": 42}}, 422),
    ("W4g_kb_allowedUploadTypes_int_422",{"kb": {"allowedUploadTypes": 42}}, 422),
    ("W4h_kb_maxFileSize_neg_422",       {"kb": {"maxFileSize": -1}}, 422),
    ("W4i_models_missing_id_422",        {"models": [{"label": "No ID"}]}, 422),
    ("W4j_models_missing_label_422",     {"models": [{"id": "gpt-x"}]}, 422),
    ("W4k_skills_needs_int_422",         {"skills": [{"suggestion": "X", "needs": 42}]}, 422),
    ("W4l_security_perm_no_id_422",      {"security": {"permissions": [{"label": "No ID"}]}}, 422),
    ("W4m_mcp_missing_id_422",           {"mcp": [{"label": "No ID"}]}, 422),
    ("W4n_plugins_missing_label_422",    {"plugins": [{"id": "p1"}]}, 422),
    ("W4o_security_valid_200",           {"security": {"tokenQuotas": True, "approvals": True, "permissions": [{"id": "read", "label": "Read"}]}}, 200),
    ("W4p_kb_valid_200",                 {"kb": {"allowedUploadTypes": ["pdf", "txt"], "maxFileSize": 1000}}, 200),
    ("W4q_models_valid_200",             {"models": [{"id": "gpt-x", "label": "GPT-X", "hint": "ok"}]}, 200),
    ("W4r_skills_valid_200",             {"skills": [{"suggestion": "Do X", "summary": "X", "needs": ["read"]}]}, 200),
    ("W4s_mcp_valid_200",                {"mcp": [{"id": "m1", "label": "M1", "command": "echo"}]}, 200),
    ("W4t_plugins_valid_200",            {"plugins": [{"id": "p1", "label": "P1", "enabled": True}]}, 200),
]
for label, body, expected in nested_cases:
    code, body = req("PUT", "/settings/admin", body, t=admin_tok)
    rec(label, code == expected, f"got {code}, expected {expected}")

# KB setup for upload / QA / work / keywords tests
code, body = req("POST", "/kb/", {"name": "V3-KB"}, t=admin_tok)
assert code == 200, body
kb_id = json.loads(body)["id"]

# W-7: alice tries to upload -> 403 (not 422)
code, body = req("POST", f"/kb/{kb_id}/upload", files=[("file", "x.txt", b"hello")], t=alice_tok)
rec("W7_alice_upload_403", code == 403, f"{code} {body[:120]}")

# admin upload 3 docs (engineering + payments + 200-char docs)
files = [("file", "engineering.md", b"# Engineering stack\nThe system uses Python 3.12, FastAPI, and SQLite for storage. ChromaDB is planned but not used yet.")]
code, body = req("POST", f"/kb/{kb_id}/upload", files=files, t=admin_tok)
rec("upload_eng", code == 200, f"{code}")

# 200-char chunky doc to verify preview vs content
long_content = ("engineering zorkon flibbertigibbet " * 30).encode()
files = [("file", "long.txt", long_content)]
code, body = req("POST", f"/kb/{kb_id}/upload", files=files, t=admin_tok)
rec("upload_long", code == 200, f"{code}")

code, body = req("GET", f"/kb/{kb_id}/documents", t=admin_tok)
parsed = json.loads(body)
docs = parsed if isinstance(parsed, list) else parsed.get("documents", [])
doc_a = docs[0]["id"]
doc_long = None
for d in docs:
    if d.get("title") == "long.txt":
        doc_long = d["id"]
        break
assert doc_long

# #13: keyword length cap via Pydantic Field
code, _ = req("PUT", f"/kb/documents/{doc_a}/keywords", {"keywords": ["a" * 70]}, t=admin_tok)
rec("E13b_kw_too_long_422", code == 422, f"{code}")
# type check
code, _ = req("PUT", f"/kb/documents/{doc_a}/keywords", {"keywords": [1, 2, 3]}, t=admin_tok)
rec("E13e_kw_type_422", code == 422, f"{code}")
# cap (v3 Pydantic Field max_length=64 hard-rejects, 200 still works at boundary)
code, body = req("PUT", f"/kb/documents/{doc_a}/keywords", {"keywords": ["k" + str(i) for i in range(64)]}, t=admin_tok)
rec("E13c_kw_at_64_200", code == 200, f"{code} {body[:80]}")
code, _ = req("PUT", f"/kb/documents/{doc_a}/keywords", {"keywords": ["k" + str(i) for i in range(70)]}, t=admin_tok)
rec("E13c_kw_over_64_422", code == 422, f"{code}")
# dedup
code, body = req("PUT", f"/kb/documents/{doc_a}/keywords", {"keywords": ["  Foo  ", "foo", "FOO", "bar"]}, t=admin_tok)
data = json.loads(body) if code == 200 else {}
rec("E13d_dedup_strip_2", code == 200 and data.get("count") == 2, f"{code} stored={data.get('count')}")

# #14: self-cycle
code, body = req("POST", f"/kb/documents/{doc_a}/relations", {"target_doc_id": doc_a, "relation_type": "references"}, t=admin_tok)
rec("E14_self_cycle_422", code == 422, f"{code} {body[:80]}")

# E1: real QA
time.sleep(0.5)
code, body = req("POST", "/qa/ask", {"question": "What is the engineering stack?", "kb_id": kb_id}, t=admin_tok)
rec("E1_qa_real_200", code == 200, f"{code}")
qa = json.loads(body) if code == 200 else {}
ans = qa.get("answer", "").lower()
rec("E1_qa_grounded", "engineering" in ans or "fastapi" in ans, f"ans_excerpt={qa.get('answer','')[:120]}")
rec("E1_qa_confidence", qa.get("confidence", 0) > 0, f"conf={qa.get('confidence')}")
# no match
code, body = req("POST", "/qa/ask", {"question": "antidisestablishmentarianism pneumonoultramicroscopic supercalifragilistic", "kb_id": kb_id}, t=admin_tok)
qa = json.loads(body) if code == 200 else {}
rec("E1_qa_nomatch_conf0", qa.get("confidence") == 0, f"conf={qa.get('confidence')}")

# #18: source preview + full content
code, body = req("POST", "/qa/ask", {"question": "engineering zorkon flibbertigibbet", "kb_id": kb_id}, t=admin_tok)
qa = json.loads(body) if code == 200 else {}
sources = qa.get("sources", [])
has_preview = any("preview" in s for s in sources)
has_content = any(len(s.get("content", "")) > 200 for s in sources)
rec("E18_sources_preview", has_preview, f"sample={sources[0] if sources else None}")
rec("E18_sources_content_no_clip", has_content, f"longest={max((len(s.get('content','')) for s in sources), default=0)}")

# W-2: work dispatch (with toggles)
code, body = req("POST", "/work/dispatch", {
    "question": "engineering zorkon flibbertigibbet",
    "goal": True,
    "plan": True,
    "computer_use": True,
    "model": "gpt-5.4",
    "permissions": ["read", "edit", "web"],
    "goal_title": "Find engineering content",
}, t=admin_tok)
rec("W2_work_dispatch_200", code == 200, f"{code} {body[:200]}")
work = json.loads(body) if code == 200 else {}
rec("W2_work_has_model", work.get("model") == "gpt-5.4", f"model={work.get('model')}")
rec("W2_work_has_plan", isinstance(work.get("plan_steps"), list) and len(work.get("plan_steps", [])) > 0, f"plan_steps={work.get('plan_steps')}")
rec("W2_work_has_tools", isinstance(work.get("tools"), list) and len(work.get("tools", [])) > 0, f"tools={work.get('tools')}")

# W-2: work dispatch with empty question -> 422
code, body = req("POST", "/work/dispatch", {"question": ""}, t=admin_tok)
rec("W2_work_empty_q_422", code == 422, f"{code} {body[:120]}")

# W-2: alice (no perm) still can use work dispatch (no permission gate, just LLM/QA)
code, body = req("POST", "/work/dispatch", {"question": "hello world"}, t=alice_tok)
rec("W2_work_alice_ok", code == 200, f"{code}")

# W-1: Login page has register link (UI smoke)
# This needs a different approach - check the source
src_login = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\LoginPage.tsx", "r", encoding="utf-8").read()
rec("W1_login_has_register_link", 'to="/register"' in src_login, f"link found={ 'to=\"/register\"' in src_login}")
src_reg = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\RegisterPage.tsx", "r", encoding="utf-8").read()
rec("W1_register_page_exists", "RegisterPage" in src_reg, "file exists and exports RegisterPage")
rec("W1_register_route_wired", "/register" in open(r"C:\Users\22481\Documents\Z-code\frontend\src\main.tsx", "r", encoding="utf-8").read(), "main.tsx routes /register")

# WORKSPACE_ROOT
code, body = req("GET", "/workspace/files?path=.", t=admin_tok)
data = json.loads(body)
rec("E22_workspace_files", "README.md" in [f["name"] for f in data.get("files", [])], f"files={[f['name'] for f in data.get('files',[])]}")

# KB cascade
code, body = req("DELETE", f"/kb/{kb_id}", t=admin_tok)
rec("H1_delete_kb_200", code == 200, f"{code}")
code, body = req("GET", f"/kb/documents/{doc_a}", t=admin_tok)
rec("H2_orphan_doc_404", code == 404, f"{code}")

# Operator settings: language=zh is accepted
code, body = req("PUT", "/settings/operator", {"language": "zh"}, t=admin_tok)
rec("F1_operator_lang_zh_200", code == 200, f"{code}")
code, body = req("PUT", "/settings/operator", {"language": "en"}, t=admin_tok)
rec("F1b_operator_lang_en_200", code == 200, f"{code}")
# bad language enum
code, body = req("PUT", "/settings/operator", {"language": "fr"}, t=admin_tok)
rec("F1c_operator_lang_bad_422", code == 422, f"{code}")

# CU PUT
code, body = req("PUT", "/workspace/computer-use", {"status": "active", "active_tools": ["terminal", "browser"]}, t=admin_tok)
rec("G3_cu_active_200", code == 200, f"{code}")
code, body = req("PUT", "/workspace/computer-use", {"status": "idle"}, t=admin_tok)
rec("G3b_cu_idle_200", code == 200, f"{code}")

# Feedback
code, body = req("POST", "/qa/ask", {"question": "engineering zorkon", "kb_id": kb_id}, t=admin_tok)
hid = json.loads(body).get("history_id") if code == 200 else None
if hid:
    code, _ = req("POST", f"/qa/history/{hid}/feedback", {"feedback": "garbage"}, t=admin_tok)
    rec("E19_feedback_enum_422", code == 422, f"{code}")
    code, _ = req("POST", f"/qa/history/{hid}/feedback", {"feedback": "positive"}, t=admin_tok)
    rec("E19b_feedback_ok_200", code == 200, f"{code}")


# v7: user CRUD endpoints
uc_user = f"uc_{uuid.uuid4().hex[:6]}"
code, body = req("POST", "/auth/register", {"username": uc_user, "password": "ucPass12345", "display_name": "UC"})
assert code == 200, body
uc_tok = login(uc_user, "ucPass12345")
code, body = req("GET", "/auth/me", t=uc_tok)
uc_id = json.loads(body)["id"]

# U1: admin toggles is_active off
code, body = req("PATCH", f"/auth/users/{uc_id}", {"is_active": False}, t=admin_tok)
rec("U1_patch_is_active_false_200", code == 200 and json.loads(body).get("is_active") == "0", f"{code} {body[:120]}")
# U2: admin sets token_limit
code, body = req("PATCH", f"/auth/users/{uc_id}", {"token_limit": 5000}, t=admin_tok)
rec("U2_patch_token_limit_5000_200", code == 200 and json.loads(body).get("token_limit") == 5000, f"{code} {body[:120]}")
# U3: unknown field -> 422
code, body = req("PATCH", f"/auth/users/{uc_id}", {"banana": True}, t=admin_tok)
rec("U3_patch_unknown_field_422", code == 422, f"{code} {body[:120]}")
# U4: alice (no manage perm) cannot patch
code, body = req("PATCH", f"/auth/users/{uc_id}", {"is_active": True}, t=alice_tok)
rec("U4_patch_no_perm_403", code == 403, f"{code} {body[:120]}")

# U5: admin resets password (generated)
code, body = req("POST", f"/auth/users/{uc_id}/reset-password", {"generated": True}, t=admin_tok)
rec("U5_reset_pw_generated_200", code == 200 and bool(json.loads(body).get("new_password")), f"{code} {body[:120]}")
# U6: too-short new_password -> 422
code, body = req("POST", f"/auth/users/{uc_id}/reset-password", {"new_password": "short"}, t=admin_tok)
rec("U6_reset_pw_short_422", code == 422, f"{code} {body[:120]}")

# U7: disabled user cannot login. First ensure password is known (U5 reset
# it to a generated one), then disable, then try login -> 403.
code, body = req("POST", f"/auth/users/{uc_id}/reset-password", {"new_password": "ucPass12345"}, t=admin_tok)
assert code == 200
code, body = req("PATCH", f"/auth/users/{uc_id}", {"is_active": False}, t=admin_tok)
assert code == 200
code, body = req("POST", "/auth/login", {"username": uc_user, "password": "ucPass12345"})
rec("U7_disabled_login_403", code == 403, f"{code} {body[:120]}")
# U8: re-enabled user can login
code, body = req("PATCH", f"/auth/users/{uc_id}", {"is_active": True}, t=admin_tok)
assert code == 200
code, body = req("POST", "/auth/login", {"username": uc_user, "password": "ucPass12345"})
rec("U8_re_enabled_login_200", code == 200, f"{code} {body[:120]}")

# U9: self-delete blocked
code, body = req("DELETE", f"/auth/users/{json.loads(req('GET', '/auth/me', t=admin_tok)[1])['id']}", t=admin_tok)
rec("U9_self_delete_400", code == 400, f"{code} {body[:120]}")
# U10: bogus user id -> 404
code, body = req("DELETE", "/auth/users/00000000-0000-0000-0000-000000000000", t=admin_tok)
rec("U10_delete_bogus_404", code == 404, f"{code} {body[:120]}")
# U11: force-delete the user (raw urllib so we can pass query string).
import urllib.request as _ur
import urllib.error as _ue
_r = _ur.Request(f"{B}/auth/users/{uc_id}?force=true", method="DELETE")
_r.add_header("Authorization", f"Bearer {admin_tok}")
try:
    _resp = _ur.urlopen(_r, timeout=10)
    code = _resp.status
    body = _resp.read().decode()
except Exception as _e:
    code = getattr(_e, "code", 500)
    body = getattr(_e, "read", lambda: b"")().decode() if hasattr(_e, "read") else str(_e)
rec("U11_force_delete_200", code == 200, f"{code} {body[:120]}")

# U12: api.ts surface
api_src = open(r"C:\Users\22481\Documents\Z-code\frontend\src\services\api.ts", "r", encoding="utf-8").read()
rec("U12_api_updateUser_exposed", "updateUser:" in api_src, "authApi.updateUser")
rec("U12_api_resetPassword_exposed", "resetPassword:" in api_src, "authApi.resetPassword")
rec("U12_api_deleteUser_exposed", "deleteUser:" in api_src, "authApi.deleteUser")

# U13: UserManagementPage wires the new UI
ump = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\UserManagementPage.tsx", "r", encoding="utf-8").read()
rec("U13_user_ui_edit_btn", "openUserEdit" in ump and "saveUserEdit" in ump, "edit + save")
rec("U13_user_ui_reset_pw", "openResetPw" in ump and "submitResetPw" in ump, "reset pw")
rec("U13_user_ui_delete", "openDeleteUser" in ump and "submitDeleteUser" in ump, "delete + transfer")

# U14: SettingsPage Models & Skills tab is a real editor
sp = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\SettingsPage.tsx", "r", encoding="utf-8").read()
rec("U14_models_editor_component", "ModelsSkillsEditor" in sp, "ModelsSkillsEditor defined")
rec("U14_models_editor_used", "<ModelsSkillsEditor" in sp, "ModelsSkillsEditor rendered in tab")
# v15-i18n: the literal English is in the i18n dict now, the source uses t().
_i18n = open(r"C:\Users\22481\Documents\Z-code\frontend\src\i18n\index.tsx", "r", encoding="utf-8").read()
rec("U14_models_editor_add_model", "settings.models.addBtn" in sp and "Add model" in _i18n, "Add model button (i18n)")
rec("U14_models_editor_add_skill", "settings.skills.addBtn" in sp and "Add skill" in _i18n, "Add skill button (i18n)")
rec("U14_models_editor_add_mcp", "settings.mcp.addBtn" in sp and "Add MCP" in _i18n, "Add MCP button (i18n)")
rec("U14_models_editor_add_plugin", "settings.plugins.addBtn" in sp and "Add plugin" in _i18n, "Add plugin button (i18n)")

# U15: QAPage assistant bubble has markdown + copy + source jump
qa = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\QAPage.tsx", "r", encoding="utf-8").read()
rec("U15_qa_markdown_renderer", "renderMarkdown" in qa and "dangerouslySetInnerHTML" in qa, "renderMarkdown used")
rec("U15_qa_copy_button", "onCopy" in qa and ("qa.copy" in qa or "Copy answer" in qa), "copy button (i18n)")
rec("U15_qa_source_jump", "jumpToSource" in qa and "/kb?doc=" in qa, "source chip -> /kb?doc=... jump")

# U16: KBPage has drag-drop upload
kb = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\KBPage.tsx", "r", encoding="utf-8").read()
rec("U16_kb_drag_drop", "onDrop={" in kb and "dragOver" in kb, "drag/drop handlers wired")
rec("U16_kb_drop_overlay", ("Drop to upload into" in kb) or ("kb.drag.dropHere" in kb) or ("kb.drop.hint" in kb), "drop overlay text (i18n)")

# U17: Cmd+K palette
cp = open(r"C:\Users\22481\Documents\Z-code\frontend\src\components\CommandPalette.tsx", "r", encoding="utf-8").read()
rec("U17_cmd_palette_exists", "useCommandPaletteHotkey" in cp and "CommandPalette" in cp, "palette component")
lo = open(r"C:\Users\22481\Documents\Z-code\frontend\src\components\Layout.tsx", "r", encoding="utf-8").read()
rec("U17_cmd_palette_in_layout", "useCommandPaletteHotkey" in lo and "<CommandPalette" in lo, "palette mounted in layout")

# U18: aria-label on composer textarea in WorkPage
wp = open(r"C:\Users\22481\Documents\Z-code\frontend\src\pages\WorkPage.tsx", "r", encoding="utf-8").read()
rec("U18_work_textarea_aria", ("aria-label=\"Your request to Z-code\"" in wp) or ("work.inputAria" in wp) or ("work.inputPh" in wp), "aria-label on Work composer (i18n)")

# U19: aria-label on SettingsPage admin JSON textarea
rec("U19_settings_admin_aria", ("aria-label=\"Admin JSON configuration\"" in sp) or ("settings.admin.jsonAria" in sp), "aria-label on admin textarea (i18n)")

# U20: auth_router has the new CRUD endpoints
ar = open(r"C:\Users\22481\Documents\Z-code\backend\app\routers\auth_router.py", "r", encoding="utf-8").read()
rec("U20_router_patch_users", "@router.patch(\"/users/{user_id}\")" in ar, "PATCH /users")
rec("U20_router_reset_pw", "reset_user_password" in ar, "POST /users/{id}/reset-password")
rec("U20_router_delete_user", "delete_user" in ar, "DELETE /users/{id}")
rec("U20_router_login_blocks_inactive", "Account is disabled" in ar, "is_active enforced on login")



# v8 fix (B3): wrap cookie/responsive block so a single 401 doesn't kill the suite
try:
    # v7-字段-1: JWT httpOnly cookie dual-mode auth
    # C1: login with set_cookie=true returns Set-Cookie header
    import http.cookiejar as _cj
    jar = _cj.CookieJar()
    opener = _ur.build_opener(_ur.HTTPCookieProcessor(jar))
    r = _ur.Request(f"{B}/auth/login?set_cookie=true",
                    data=json.dumps({"username": "admin", "password": "adminPass12"}).encode(),
                    method="POST", headers={"Content-Type": "application/json"})
    resp = opener.open(r, timeout=10)
    cookies = [c.name for c in jar]
    rec("C1_cookie_set_on_login", "zcode_session" in cookies, f"cookies={cookies}")
    # C2: cookie has HttpOnly flag
    for c in jar:
        if c.name == "zcode_session":
            rec("C2_cookie_httponly", ("HttpOnly" in c._rest) or bool(getattr(c, "_httponly", None)) or bool(getattr(c, "httponly", None)), f"HttpOnly_in_rest={("'HttpOnly'" in repr(c._rest))} rest_keys={list(c._rest.keys())}")
            break
    # C3: GET /me with only the cookie (no Authorization header) -> 200
    cj_token = next((c.value for c in jar if c.name == "zcode_session"), None)
    r = _ur.Request(f"{B}/auth/me", method="GET")
    # Explicitly do NOT add Authorization header; rely on cookie jar.
    resp = opener.open(r, timeout=10)
    code, body = resp.status, resp.read().decode()
    rec("C3_me_with_cookie_only_200", code == 200 and json.loads(body).get("username") == "admin", f"{code} {body[:80]}")

    # C4: invalid cookie still 401
    r = _ur.Request(f"{B}/auth/me", method="GET",
                    headers={"Cookie": "zcode_session=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhbGljZSJ9.bad"})
    try:
        resp = _ur.urlopen(r, timeout=10)
        code = resp.status
    except _ue.HTTPError as e:
        code = e.code
    rec("C4_invalid_cookie_401", code == 401, f"{code}")

    # C5: POST /logout clears the cookie
    r = _ur.Request(f"{B}/auth/logout", method="POST")
    resp = opener.open(r, timeout=10)
    set_cookie_header = resp.headers.get("Set-Cookie", "")
    rec("C5_logout_clears_cookie",
        "zcode_session=" in set_cookie_header and ("Max-Age=0" in set_cookie_header or "expires=" in set_cookie_header.lower()),
        f"set_cookie={set_cookie_header[:120]}")

    # C6: backend has the cookie endpoint + dual-mode get_current_user
    ar_src = open(r"C:\Users\22481\Documents\Z-code\backend\app\routers\auth_router.py", "r", encoding="utf-8").read()
    rec("C6_router_set_cookie", "set_cookie" in ar_src and "_SESSION_COOKIE" in ar_src, "cookie helpers present")
    rec("C6_router_logout", "/logout" in ar_src, "POST /auth/logout")
    rec("C6_router_get_user_uses_cookie", "_SESSION_COOKIE" in ar_src and "request.cookies.get" in ar_src, "get_current_user reads cookie")

    # C7: api.ts uses credentials: 'include'
    api_src = open(r"C:\Users\22481\Documents\Z-code\frontend\src\services\api.ts", "r", encoding="utf-8").read()
    rec("C7_api_credentials_include", "credentials: 'include'" in api_src, "credentials: include")
    rec("C7_api_logout", "logout: () => client.post" in api_src, "authApi.logout")

    # C8: Layout calls authApi.logout
    lo_src = open(r"C:\Users\22481\Documents\Z-code\frontend\src\components\Layout.tsx", "r", encoding="utf-8").read()
    rec("C8_layout_uses_api_logout", "await authApi.logout()" in lo_src, "Layout awaits logout")

    # v5-响应式-1: mobile responsive
    rec("R1_layout_isNarrow", "isNarrow" in lo_src and "drawerOpen" in lo_src, "drawer + isNarrow state")
    rec("R1_layout_hamburger", "Menu" in lo_src and "Open navigation" in lo_src, "hamburger button")
    rec("R1_layout_backdrop", "Close navigation" in lo_src, "drawer backdrop")
    rec("R1_layout_resize_listener", "addEventListener('resize'" in lo_src, "resize listener")

    css_src = open(r"C:\Users\22481\Documents\Z-code\frontend\src\index.css", "r", encoding="utf-8").read()
    rec("R2_css_max_width_768", "@media (max-width: 768px)" in css_src, "@media (max-width: 768px)")
    rec("R2_css_modal_responsive", "modal-content" in css_src and "calc(100vw - 24px)" in css_src, "modal responsive")

except Exception as _exc:
    import traceback as _tb
    rec('cookie_responsive_block_crash', False, f'{type(_exc).__name__}: {str(_exc)[:120]}')
    _tb.print_exc()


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





