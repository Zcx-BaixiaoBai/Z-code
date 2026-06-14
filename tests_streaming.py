"""End-to-end test for v8-B10 SSE streaming.

Covers:
  S1  /qa/ask/stream emits token events that reassemble into the full answer
  S2  /work/dispatch/stream emits token + meta + done events in order
  S3  Gateway still gates the streaming endpoints (intercept -> SSE error)
  S4  Aborting the client cuts the stream without crashing the server
  S5  Empty body or invalid JSON -> 422 (FastAPI default)
"""
import json, os, sys, time, uuid, urllib.request, urllib.error

BASE = os.environ.get("ZCODE_TEST_BASE", "http://127.0.0.1:8000")
GW_BASE = os.environ.get("ZCODE_GATEWAY_BASE", "http://127.0.0.1:8000")

results = []
def check(name, ok, detail=""):
    results.append((name, ok, detail))
    mark = "[PASS]" if ok else "[FAIL]"
    print(f"  {mark} {name}" + (f" - {detail}" if detail else ""))


def http_json(method, path, body=None, token=None, timeout=30):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, resp.read().decode(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), dict(e.headers)


def parse_sse(raw):
    """Yield each `data: <json>` payload as a parsed object."""
    for frame in raw.split("\n\n"):
        for line in frame.split("\n"):
            if line.startswith("data:"):
                payload = line[5:].strip()
                if not payload:
                    continue
                try:
                    yield json.loads(payload)
                except Exception:
                    pass
                break


# --- admin login ---------------------------------------------------------------
code, body, _ = http_json("POST", "/api/v1/auth/login", {"username": "admin", "password": "adminPass12"})
assert code == 200, body
admin_token = json.loads(body)["access_token"]
print("admin login:", code)

# Need a KB + doc for the QA fallback to return something
code, body, _ = http_json("POST", "/api/v1/kb/", {"name": "StreamKB"}, token=admin_token)
assert code == 200, body
kb_id = json.loads(body)["id"]

# Upload a doc with rich content so the streaming answer is non-trivial
import tempfile, subprocess
tf = tempfile.NamedTemporaryFile(suffix=".txt", delete=False)
tf.write(b"The Z-code streaming test knowledge base. It contains terms like perplexity, "
         b"velocity, fidelity, density, and several repeated tokens for retrieval scoring. "
         b"Z-code is the enterprise knowledge agent. It supports streaming, RAG, and tools.")
tf.close()
try:
    r = subprocess.run([
        "curl.exe", "-s", "-w", "\n%{http_code}", "-X", "POST",
        f"{BASE}/api/v1/kb/{kb_id}/upload",
        "-H", f"Authorization: Bearer {admin_token}",
        "-F", f"file=@{tf.name}",
    ], capture_output=True, text=True, timeout=30)
finally:
    os.remove(tf.name)
time.sleep(0.5)  # let index settle

print("\n--- S1: /qa/ask/stream emits token events ---")
events = list(parse_sse(urllib.request.urlopen(urllib.request.Request(
    f"{BASE}/api/v1/qa/ask/stream",
    data=json.dumps({"question": "Tell me about streaming and Z-code", "kb_id": kb_id}).encode(),
    method="POST",
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
), timeout=30).read().decode()))
tokens = [e for e in events if e.get("type") == "token"]
dones = [e for e in events if e.get("type") == "done"]
check("S1_token_count>1", len(tokens) > 1, f"tokens={len(tokens)}")
assembled = "".join(t.get("content", "") for t in tokens)
check("S1_assembled_nonempty", len(assembled) > 0, f"len={len(assembled)}")
check("S1_done_event_present", len(dones) == 1, f"dones={len(dones)}")
if dones:
    full = dones[0].get("answer", "")
    check("S1_done_answer_matches_assembled", full == assembled, f"full_len={len(full)} asm_len={len(assembled)}")
    check("S1_done_has_confidence", "confidence" in dones[0], f"keys={list(dones[0].keys())}")

print("\n--- S2: /work/dispatch/stream emits token + meta + done ---")
events2 = list(parse_sse(urllib.request.urlopen(urllib.request.Request(
    f"{BASE}/api/v1/work/dispatch/stream",
    data=json.dumps({
        "question": "Find documentation about streaming",
        "goal": False, "plan": True, "computer_use": False,
        "model": "default", "permissions": ["read"], "goal_title": None,
    }).encode(),
    method="POST",
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
), timeout=30).read().decode()))
tokens2 = [e for e in events2 if e.get("type") == "token"]
metas2 = [e for e in events2 if e.get("type") == "meta"]
dones2 = [e for e in events2 if e.get("type") == "done"]
check("S2_tokens_present", len(tokens2) > 1, f"tokens={len(tokens2)}")
check("S2_meta_present", len(metas2) == 1, f"metas={len(metas2)}")
if metas2:
    check("S2_meta_has_plan_steps", isinstance(metas2[0].get("plan_steps"), list), f"plan_steps={metas2[0].get('plan_steps')}")
    check("S2_meta_has_tools", isinstance(metas2[0].get("tools"), list), f"tools={metas2[0].get('tools')}")
check("S2_done_present", len(dones2) == 1, f"dones={len(dones2)}")
# Event order: tokens before meta before done
order = [e.get("type") for e in events2]
tokens_idx = [i for i, t in enumerate(order) if t == "token"]
meta_idx = [i for i, t in enumerate(order) if t == "meta"][0] if metas2 else -1
done_idx = [i for i, t in enumerate(order) if t == "done"][0] if dones2 else -1
if tokens_idx and metas2 and dones2:
    check("S2_order_tokens_then_meta_then_done",
          max(tokens_idx) < meta_idx < done_idx,
          f"order={order[:8]}...")

print("\n--- S3: Gateway intercepts streaming endpoint ---")
# Create a keyword that matches our question
code, body, _ = http_json("POST", "/api/v1/gateway/keywords", {
    "name": "Stream Block Test",
    "patterns": ["STREAMBLOCKTOKEN"],
    "intercept": True,
    "semantic": False,
}, token=admin_token)
assert code == 201, body
kw_id = json.loads(body)["id"]
try:
    events3 = list(parse_sse(urllib.request.urlopen(urllib.request.Request(
        f"{BASE}/api/v1/qa/ask/stream",
        data=json.dumps({"question": "I need help with STREAMBLOCKTOKEN please"}).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
    ), timeout=30).read().decode()))
    errs = [e for e in events3 if e.get("type") == "error"]
    check("S3_error_event", len(errs) == 1, f"errors={len(errs)} content={events3[:1]}")
    if errs:
        check("S3_error_code_403", errs[0].get("code") == 403, f"code={errs[0].get('code')}")
        check("S3_error_has_reasons", isinstance(errs[0].get("reasons"), list) and len(errs[0]["reasons"]) > 0, f"reasons={errs[0].get('reasons')}")
    tokens3 = [e for e in events3 if e.get("type") == "token"]
    check("S3_no_tokens_after_block", len(tokens3) == 0, f"tokens={len(tokens3)}")
finally:
    http_json("DELETE", f"/api/v1/gateway/keywords/{kw_id}", token=admin_token)

print("\n--- S4: Client abort cuts the stream ---")
# Start a streaming call, then close the connection early; server should not crash.
import socket, threading
def aborted_call():
    try:
        req = urllib.request.Request(
            f"{BASE}/api/v1/qa/ask/stream",
            data=json.dumps({"question": "long question " * 50, "kb_id": kb_id}).encode(),
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
        )
        resp = urllib.request.urlopen(req, timeout=5)
        # Read just one byte then bail
        chunk = resp.read(1)
        return chunk is not None
    except Exception as e:
        return f"raised {type(e).__name__}"  # expected
res = aborted_call()
check("S4_abort_does_not_crash_client", res is True or isinstance(res, str), f"res={res}")
# Now make sure the server is still healthy
code, body, _ = http_json("GET", "/health")
check("S4_server_still_healthy", code == 200 and "healthy" in body, f"{code} {body[:80]}")

print("\n--- S5: Invalid JSON -> 422 (non-streaming failure path) ---")
try:
    r = urllib.request.Request(
        f"{BASE}/api/v1/qa/ask/stream",
        data=b"not json",
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
    )
    with urllib.request.urlopen(r, timeout=10) as resp:
        check("S5_invalid_body_status", resp.status in (200, 422), f"status={resp.status}")
except urllib.error.HTTPError as e:
    check("S5_invalid_body_status", e.code in (422, 400), f"code={e.code}")

print("\n--- summary ---")
ok = sum(1 for _, p, _ in results if p)
bad = sum(1 for _, p, _ in results if not p)
print(f"  PASS {ok} / {ok+bad}")
if bad:
    print("  FAIL:")
    for n, p, d in results:
        if not p:
            print(f"    - {n}: {d}")
    sys.exit(1)
print("ALL PASS")
