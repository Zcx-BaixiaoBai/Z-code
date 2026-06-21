# -*- coding: utf-8 -*-
"""API regression v3 - 修正 B13/C2/F6 期望，深度验证 E1 新 bug。
"""
import os, sys, json, time, urllib.request, urllib.error, uuid, subprocess, base64, hmac, hashlib

sys.stdout.reconfigure(encoding='utf-8')

BASE = os.environ.get('ZCODE_TEST_BASE', 'http://127.0.0.1:8000')
ROOT = r'C:\Users\22481\Documents\Z-code'
GOOD_PW = 'goodpw12'

def req(method, path, body=None, token=None, raw_body=None):
    url = BASE + path
    headers = {}
    if token: headers['Authorization'] = f'Bearer {token}'
    if body is not None and raw_body is None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode('utf-8')
    elif raw_body is not None:
        data = raw_body
    else:
        data = None
    r = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, resp.read().decode('utf-8', errors='ignore')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='ignore')

results = []
def check(item, ok, detail=''):
    mark = '✅' if ok else '❌'
    results.append((item, ok, detail))
    print(f'  {mark} {item}' + (f' — {detail}' if detail else ''))

# 先用 admin 登录
s, b = req('POST', '/api/v1/auth/login', {'username':'admin','password':'adminPass12'})
admin_token = json.loads(b)['access_token'] if s == 200 else None
print('admin 登录:', s)

# === B13 限流深测 (干净窗口) ===
print('\n--- B13 限流 (用未触发过的 IP 来源) ---')
# 没法换 IP，但用唯一用户名跑 6 个成功注册看何时 429
hits_429 = []
# v12-fix: 限流是 20/300s per ip:username 键，所以用同一个 username 反复 22 次才会触发。
rl3_user = 'rl3_' + uuid.uuid4().hex[:8]
# v12-fix: same username 22x so rate-limit (20/300s per ip:user) actually fires.
# We do NOT break on 400 (username exists) — the bucket still ticks before the
# username check, so the 21st request should be 429.
for i in range(22):
    s, b = req('POST', '/api/v1/auth/register', {'username':rl3_user,'password':GOOD_PW})
    hits_429.append((i+1, s))
    if s == 429:
        break
# 注意限流 60s 窗口内前面已有计数
triggered = [n for n,s in hits_429 if s == 429]
check('B13 register 限流存在 (300s/20次 触发 429) [v11-fix]', len(triggered) > 0, f'429 在第 {triggered} 次触发' if triggered else '22 次都 200')
print('  详情:', hits_429)

# === C2 alice 上传 (用 curl 跑 multipart) ===
print('\n--- C2 alice 上传 (用 curl 真实 multipart) ---')
# 造一个 alice token (regr 注册的可能已被限流，先注册一个全新用户)
# 等一下：限流 60s，等或者换一个用户名
# 用 admin 创一个 alice 用户更稳
alice_name = 'alice_' + uuid.uuid4().hex[:6]
# 1) 先用 admin 创建一个 alice (需要 identity，先省略：直接 register + 不分配 identity)
# register 可能还在限流
# 等 65s 不现实；直接靠 Pydantic 422 绕开 (限流前 Pydantic 优先返回 422 不计数)
# 用一个特殊形式: 用户名有大写之类不合规的，让 Pydantic 422 但 _allow_register 不被调用
# 不行；先试试看 register 是否被限流
s, b = req('POST', '/api/v1/auth/register', {'username':alice_name,'password':GOOD_PW})
print('  register alice:', s, b[:120])
if s != 200:
    # 等一会儿再试
    print('  限流中，等 65s...')
    time.sleep(65)
    s, b = req('POST', '/api/v1/auth/register', {'username':alice_name,'password':GOOD_PW})
    print('  重试 register alice:', s, b[:120])

# 登录 alice
s, b = req('POST', '/api/v1/auth/login', {'username':alice_name,'password':GOOD_PW})
alice_token = json.loads(b).get('access_token') if s == 200 else None
print('  登录 alice:', s)

# 用 curl 测 alice 上传 (multipart 真实构造)
fake_kb_id = 'fake-kb-id-12345'
# 写一个临时 txt
tf = os.path.join(os.environ['TEMP'], 'alice_test.txt')
with open(tf, 'wb') as f:
    f.write(b'test content')
r = subprocess.run(['curl.exe','-s','-w','\n%{http_code}','-X','POST',
                    f'{BASE}/api/v1/kb/{fake_kb_id}/upload',
                    '-H',f'Authorization: Bearer {alice_token}',
                    '-F',f'file=@{tf}'], capture_output=True, text=True)
out = r.stdout.strip().split('\n')
code = int(out[-1])
body = '\n'.join(out[:-1])
check('C2 alice 上传到 fake KB 403 (kb.write)', code == 403, f'{code} body={body[:200]}')
os.remove(tf)

# === E1 QA 真问题 (会 500) ===
print('\n--- E1 QA 真问题 (验证 _generate_answer bug) ---')
# 先建 KB
s, b = req('POST', '/api/v1/kb/', {'name':'EKB'}, token=admin_token)
kb_id = json.loads(b).get('id') if s == 200 else None
print('  创建 EKB:', s, kb_id)
# 上传一个相关文档
tf = os.path.join(os.environ['TEMP'], 'engineering.txt')
with open(tf, 'wb') as f:
    f.write(b'The Z-code engineering stack includes FastAPI, React 18, TypeScript, Vite, Tailwind CSS, and SQLAlchemy with SQLite. It is built on the QwenPaw framework.')
r = subprocess.run(['curl.exe','-s','-X','POST',
                    f'{BASE}/api/v1/kb/{kb_id}/upload',
                    '-H',f'Authorization: Bearer {admin_token}',
                    '-F',f'file=@{tf}'], capture_output=True, text=True)
print('  上传文档:', r.stdout[:120])
os.remove(tf)
time.sleep(1)
# 问问题
s, b = req('POST', '/api/v1/qa/ask', {'question':'What is the engineering stack?','kb_id':kb_id}, token=admin_token)
qa = json.loads(b) if s == 200 else None
if s == 200 and qa:
    answer = qa.get('answer','')
    conf = qa.get('confidence',0)
    sources = qa.get('sources',[])
    matched = any(t in answer.lower() for t in ['engineering','stack','fastapi','react','typescript','z-code','vite','tailwind','sqlalchemy'])
    check('E1 /qa/ask 返回 200 + 真正相关答案', True, f'answer={answer[:200]!r}')
    check('E2 答案含相关关键词', matched, f'answer[:160]={answer[:160]!r}')
    check('E3 置信度非 0.85 写死', conf != 0.85, f'confidence={conf}')
    if sources:
        top = sources[0].get('content','')[:160]
        check('E4 top source 真相关', 'engineering' in top.lower() or 'fastapi' in top.lower() or 'z-code' in top.lower(), f'top={top!r}')
else:
    check('E1 /qa/ask 应返回 200', False, f'status={s} body={b[:200]}')
    # 验 500 是否因为 NameError
    check('E5 QA 500 是 _generate_answer 的 NameError', 'relevant_chunks' in b and 'not defined' in b, f'body={b[:200]}')

# === F6 admin schema 校验 ===
print('\n--- F6 admin schema 校验 ---')
s, b = req('PUT', '/api/v1/settings/admin', {'models':'oops'}, token=admin_token)
check('F6 admin 写非法结构被 Pydantic 422 (有 schema 校验)', s == 422, f'{s} body={b[:200]}')
s, b = req('PUT', '/api/v1/settings/admin', {'models':[{'id':'m1','name':'foo','label':'Foo Model','hint':'test'}]}, token=admin_token)
check('F6b admin 写合法结构 200', s == 200, f'{s} body={b[:200]}')

# === 清理：删 KB ===
req('DELETE', f'/api/v1/kb/{kb_id}', token=admin_token)

print('\n========== 总结 ==========')
ok = sum(1 for _,p,_ in results if p)
bad = sum(1 for _,p,_ in results if not p)
print(f'  通过 {ok} / {ok+bad}')
if bad:
    print('  ❌ 失败项：')
    for item, p, d in results:
        if not p:
            print(f'    - {item}  {d}')

with open(os.path.join(ROOT, 'regress_results2.json'), 'w', encoding='utf-8') as f:
    json.dump([(i, p, d) for i,p,d in results], f, ensure_ascii=False, indent=2)



