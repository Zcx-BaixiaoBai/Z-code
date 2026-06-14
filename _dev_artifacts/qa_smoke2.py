import urllib.request, json
hdrs = {"Content-Type":"application/json"}
req = urllib.request.Request("http://127.0.0.1:8000/api/v1/auth/login", data=json.dumps({"username":"admin","password":"adminPass12"}).encode(), headers=hdrs, method="POST")
tok = json.loads(urllib.request.urlopen(req).read().decode())["access_token"]
hdrs["Authorization"] = "Bearer " + tok
# Test get_user_history
r = urllib.request.Request("http://127.0.0.1:8000/api/v1/qa/history", headers=hdrs)
try:
    resp = urllib.request.urlopen(r, timeout=10)
    body = json.loads(resp.read().decode())
    print("get_user_history OK count=", len(body), "first_q=", body[0]["question"][:50] if body else None)
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read().decode()[:200])
# Test qa/ask still works
hdrs2 = dict(hdrs)
r = urllib.request.Request("http://127.0.0.1:8000/api/v1/qa/ask", data=json.dumps({"question":"engineering zorkon flibbertigibbet"}).encode(), headers=hdrs2, method="POST")
resp = urllib.request.urlopen(r, timeout=10)
b = json.loads(resp.read().decode())
print("qa/ask OK conf=", b["confidence"], "src=", len(b["sources"]))
