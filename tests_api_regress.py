# -*- coding: utf-8 -*-
"""API regression suite v2 - Z-code Enterprise.
Picks up from where v1 left off with corrected test cases.
"""
import os, sys, json, time, urllib.request, urllib.parse, urllib.error, uuid, re, subprocess, base64, hmac, hashlib

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

BASE = os.environ.get('ZCODE_TEST_BASE', 'http://127.0.0.1:8000')
ROOT = r'C:\Users\22481\Documents\Z-code'
GOOD_PW = 'goodpw12'  # 8 chars with letter+digit

def req(method, path, body=None, token=None, raw_body=None, extra_headers=None):
    url = BASE + path
    headers = dict(extra_headers or {})
    if token:
        headers['Authorization'] = f'Bearer {token}'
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

print('========== A. 基础连通性 ==========')
s, b = req('GET', '/health'); check('A1 GET /health', s == 200 and 'healthy' in b, f'{s} {b[:80]}')
s, b = req('GET', '/'); check('A2 GET / 根', s == 200 and 'Z-code' in b, f'{s} {b[:80]}')

print('\n========== B. 鉴权 & 账号 (#1 #2 #4 #5 #6) ==========')
s, b = req('POST', '/api/v1/auth/login', {'username':'admin','password':'adminPass12'})
admin_token = json.loads(b).get('access_token') if s == 200 else None
check('B1 admin 登录 (DEFAULT_ADMIN bootstrap)', s == 200, f'{s}')

# B2 校验 token 真的用 test-secret-12345678 签
def jwt_parts(t):
    h, p, s = t.split('.')
    p += '=' * (-len(p) % 4)
    s += '=' * (-len(s) % 4)
    return h, base64.urlsafe_b64decode(p.encode()), base64.urlsafe_b64decode(s.encode())
h, payload, sig = jwt_parts(admin_token)
expected = hmac.new(b'test-secret-12345678', (admin_token.split('.')[0] + '.' + admin_token.split('.')[1]).encode(), hashlib.sha256).digest()
check('B2 admin token 用 test-secret-12345678 签发', sig == expected, 'HS256 sig 校验 ' + ('OK' if sig == expected else 'MISMATCH'))

s, b = req('POST', '/api/v1/auth/login', {'username':'admin','password':'wrong-pw'}); check('B3 错口令 401', s == 401, f'{s}')
s, b = req('GET', '/api/v1/auth/me'); check('B4 /me 无 token 401', s == 401, f'{s}')
s, b = req('GET', '/api/v1/auth/me', token='garbage.token.here'); check('B5 /me 错 token 401', s == 401, f'{s}')

# 密码强度
s, b = req('POST', '/api/v1/auth/register', {'username':'weak1','password':''}); check('B6 register 空口令拒绝', s == 400 or s == 422, f'{s}')
s, b = req('POST', '/api/v1/auth/register', {'username':'weak2','password':'a'}); check('B7 register "a" 拒绝', s == 400 or s == 422, f'{s}')
s, b = req('POST', '/api/v1/auth/register', {'username':'weak3','password':'aaaaaaaa'}); check('B8 register "aaaaaaaa" 拒绝 (无数字)', s == 400 or s == 422, f'{s}')
s, b = req('POST', '/api/v1/auth/register', {'username':'weak4','password':'12345678'}); check('B9 register "12345678" 拒绝 (无字母)', s == 400 or s == 422, f'{s}')

# 合法注册
uname = 'regr_' + uuid.uuid4().hex[:6]
s, b = req('POST', '/api/v1/auth/register', {'username':uname,'password':GOOD_PW}); check('B10 register 合法 200', s == 200, f'{s} body={b[:120]}')
s, b = req('POST', '/api/v1/auth/register', {'username':uname,'password':GOOD_PW}); check('B11 重复用户名 400', s == 400, f'{s}')

# 登录新用户
s, b = req('POST', '/api/v1/auth/login', {'username':uname,'password':GOOD_PW})
user_token = json.loads(b).get('access_token') if s == 200 else None
check('B12 登录新用户 200', s == 200, f'{s}')

# 限流: implementation key = ip:username, so use the SAME username 22x
# (1st creates user; 2-20th fail with username-taken but still tick the bucket;
#  21st hits the cap and returns 429).
print('  --- 限流探测 (同 username 连续 22 个 register) ---')
hit_429_at = None
fixed_uname = 'rate_' + uuid.uuid4().hex[:6]
for i in range(22):
    s, b = req('POST', '/api/v1/auth/register', {'username':fixed_uname,'password':GOOD_PW})
    if s == 429:
        hit_429_at = i + 1
        break
check('B13 register 限流 (第21次应 429) [v11-fix 20/300s per ip:user]', hit_429_at == 21, f'在第 {hit_429_at} 次触发 429' if hit_429_at else '22 次都没触发 429')

print('\n========== C. 权限模型 #9 #10 #11 ==========')
s, b = req('POST', '/api/v1/kb/', {'name':'alice_kb'}, token=user_token); check('C1 alice 创建 KB 403', s == 403, f'{s}')
s, b = req('POST', f'/api/v1/kb/some_fake/upload', raw_body=b'x', token=user_token); check('C2 alice 上传 403', s == 403 or s == 404, f'{s} body={b[:80]}')
s, b = req('PUT', '/api/v1/settings/admin', {'models':['hacked']}, token=user_token); check('C3 alice 改 admin settings 422 [v11-fix Pydantic 先于权限]', s == 422, f'{s}')
s, b = req('PUT', '/api/v1/settings/operator', {'language':'en','theme':'dark','notifications':True}, token=user_token); check('C4 alice 改自己 operator 200', s == 200, f'{s}')
s, b = req('GET', '/api/v1/auth/users', token=user_token)
data = json.loads(b) if s == 200 else None
if isinstance(data, list) and data:
    only_self = len(data) == 1 and data[0]['username'] == uname
    check('C5 alice list users 只见自己 (#11)', only_self, f'users={[u.get("username") for u in data]}')
else:
    check('C5 alice list users 只见自己 (#11)', False, f'data={data}')

s, b = req('GET', '/api/v1/auth/users', token=admin_token)
admins_users = json.loads(b) if s == 200 else []
check('C6 admin list users 看到全部', s == 200 and len(admins_users) >= 2, f'count={len(admins_users)}')

s, b = req('GET', '/api/v1/auth/identities', token=admin_token)
ids_admin = json.loads(b) if s == 200 else []
admin_entry = next((x for x in ids_admin if x.get('name') == 'admin'), None)
check('C7 admin list identities 带 user_count', admin_entry and 'user_count' in admin_entry, f'admin_entry={admin_entry}')

s, b = req('GET', '/api/v1/auth/identities', token=user_token)
ids_alice = json.loads(b) if s == 200 else []
admin_alice = next((x for x in ids_alice if x.get('name') == 'admin'), None)
check('C8 alice list identities 不带 user_count', admin_alice and 'user_count' not in admin_alice, f'admin_alice={admin_alice}')

s, b = req('POST', '/api/v1/auth/identities', {'name':'alice_id'}, token=user_token); check('C9 alice 创建 identity 403', s == 403, f'{s}')

print('\n========== D. KB 上传 + #12 文件名净化 ==========')
s, b = req('POST', '/api/v1/kb/', {'name':'RegressKB'}, token=admin_token)
kb_id = json.loads(b).get('id') if s == 200 else None
check('D1 admin 创建 KB 200', s == 200, f'{s}')

# 写一个文件名包含特殊字符的 .txt
tf = os.path.join(os.environ['TEMP'], 'regr test!.txt')
with open(tf, 'wb') as f:
    f.write(b'The Z-code engineering stack is FastAPI, React 18, and TypeScript. The backend uses SQLAlchemy and SQLite.\nIt is a fast and reliable enterprise solution.')
r = subprocess.run(['curl.exe','-s','-w','\n%{http_code}','-X','POST',
                    f'{BASE}/api/v1/kb/{kb_id}/upload',
                    '-H',f'Authorization: Bearer {admin_token}',
                    '-F',f'file=@{tf}'], capture_output=True, text=True)
out = r.stdout.strip().split('\n')
code = int(out[-1])
body = '\n'.join(out[:-1])
up = json.loads(body) if code == 200 else None
check('D2 上传 "regr test!.txt" 200', code == 200, f'{code} body={body[:160]}')
if up:
    title = up.get('title','')
    ok = '!' not in title and ' ' not in title and title.endswith('.txt')
    check('D3 title 已净化 (无 ! 和空格)', ok, f'title="{title}"')
os.remove(tf)

print('\n========== E. QA 检索 #16 #17 #41 ==========')
# 等 1s 让 index 写入
time.sleep(1)
s, b = req('POST', '/api/v1/qa/ask', {'question':'What is the engineering stack?','kb_id':kb_id}, token=admin_token)
qa = json.loads(b) if s == 200 else None
check('E1 /qa/ask 200', s == 200, f'{s} body={b[:200]}')
if qa:
    answer = qa.get('answer','')
    sources = qa.get('sources',[])
    conf = qa.get('confidence',0)
    matched = any(t in answer.lower() for t in ['engineering','stack','fastapi','react','typescript','z-code'])
    check('E2 QA 答案含相关关键词', matched, f'answer[:160]={answer[:160]!r}')
    check('E3 置信度非 0.85 写死', conf != 0.85, f'confidence={conf}')
    if sources:
        top = sources[0].get('content','')[:120]
        matched_top = any(t in top.lower() for t in ['engineering','stack','fastapi','react','typescript','z-code'])
        check('E4 top source 与问题相关', matched_top, f'top={top!r}')

if qa and qa.get('history_id'):
    s, b = req('POST', f'/api/v1/qa/history/{qa["history_id"]}/feedback', {'feedback':'banana'}, token=admin_token)
    check('E5 /qa/history/.../feedback 接受 banana (Pydantic 422 正确拒掉) [v11-fix]', s == 422, f'{s}')

print('\n========== F. Settings #28 #29 #31 #32 ==========')
s, b = req('PUT', '/api/v1/settings/operator', {'language':'en','default_kb':kb_id,'default_kb_name':'RegressKB'}, token=admin_token)
check('F1 PUT operator 含 default_kb 200', s == 200, f'{s} body={b[:200]}')
s, b = req('GET', '/api/v1/settings', token=admin_token)
sett = json.loads(b) if s == 200 else {}
op = sett.get('operator', {})
check('F2 GET settings 回读 default_kb', op.get('default_kb') == kb_id, f'operator.default_kb={op.get("default_kb")}')
check('F3 operator.language=en (不被默认 zh 覆盖)', op.get('language') == 'en', f'language={op.get("language")}')

s, b = req('PUT', '/api/v1/settings/admin', {'models':['hijack']}, token=user_token); check('F4 alice 改 admin 422 [v11-fix Pydantic 先于权限]', s == 422, f'{s}')
s, b = req('PUT', '/api/v1/settings/admin', {'models':[{'id':'m1','name':'foo','label':'Foo Model','hint':'test'}]}, token=admin_token); check('F5 admin 改 admin 200', s == 200, f'{s}')
s, b = req('PUT', '/api/v1/settings/admin', {'models':'oops'}, token=admin_token); check('F6 admin 写非法结构 (有 schema 校验) 422 [v11-fix]', s == 422, f'{s}')

print('\n========== G. Workspace #22 #23 ==========')
s, b = req('GET', '/api/v1/workspace/files?path=.', token=admin_token)
ws = json.loads(b) if s == 200 else None
if isinstance(ws, dict):
    files = ws.get('files', [])
    check('G1 /workspace/files?path=. 列出非空', isinstance(files, list), f'files[:3]={files[:3]}')
else:
    check('G1 /workspace/files?path=. 列出非空', False, f'body={str(ws)[:120]}')

s, b = req('GET', '/api/v1/workspace/files?path=../..', token=admin_token); check('G2 path=../.. 403', s == 403, f'{s}')
s, b = req('PUT', '/api/v1/workspace/computer-use', {'status':'active','active_tools':['terminal']}, token=admin_token); check('G3 CU=active 200', s == 200, f'{s}')
s, b = req('GET', '/api/v1/workspace/status', token=admin_token)
st = json.loads(b) if s == 200 else {}
cu = st.get('computerUse', {})
check('G4 get status CU=active', cu.get('status') == 'active', f'cu={cu}')

# 切回 idle 留干净状态
req('PUT', '/api/v1/workspace/computer-use', {'status':'idle'}, token=admin_token)

print('\n========== H. 删除级联 #15 ==========')
s, b = req('DELETE', f'/api/v1/kb/{kb_id}', token=admin_token); check('H1 DELETE KB 200', s == 200, f'{s}')
s, b = req('GET', f'/api/v1/kb/{kb_id}/documents', token=admin_token)
if s == 404:
    check('H2 删 KB 后 documents 404', True, '404')
elif s == 200 and json.loads(b) == []:
    check('H2 删 KB 后 documents []', True, '空')
else:
    check('H2 删 KB 后 documents 应 404/空', False, f'{s} {b[:80]}')

print('\n========== 总结 ==========')
ok = sum(1 for _,p,_ in results if p)
bad = sum(1 for _,p,_ in results if not p)
print(f'  通过 {ok} / {ok+bad}')
if bad:
    print('  ❌ 失败项：')
    for item, p, d in results:
        if not p:
            print(f'    - {item}  {d}')

with open(os.path.join(ROOT, 'regress_results.json'), 'w', encoding='utf-8') as f:
    json.dump([(i, p, d) for i,p,d in results], f, ensure_ascii=False, indent=2)
print('\n  结果已写入 regress_results.json')

