# -*- coding: utf-8 -*-
"""UI regression v3 - 验证 E1 浏览器侧行为 (应有 500 toast)。"""
import os, sys, json, time
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

ROOT = r'C:\Users\22481\Documents\Z-code'

results = []
def check(item, ok, detail=''):
    mark = '✅' if ok else '❌'
    results.append((item, ok, detail))
    print(f'  {mark} {item}' + (f' — {detail}' if detail else ''))

import urllib.request, urllib.error
BASE = 'http://127.0.0.1:8000'
b = urllib.request.urlopen(urllib.request.Request(
    f'{BASE}/api/v1/auth/login', method='POST',
    data=json.dumps({'username':'admin','password':'adminPass12'}).encode(),
    headers={'Content-Type':'application/json'})).read()
admin_token = json.loads(b)['access_token']

# === 1) API 验证 E1 ===
print('--- API: E1 触发 _generate_answer NameError ---')
try:
    urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/api/v1/qa/ask', method='POST',
        data=json.dumps({'question':'What is the engineering stack?','kb_id':'f539859f-267d-4d8d-9c79-af624fd29d16'}).encode(),
        headers={'Content-Type':'application/json','Authorization':f'Bearer {admin_token}'}), timeout=30)
    check('E1 API 触发 500 (NameError 暴露)', False, '未抛错')
except urllib.error.HTTPError as e:
    body = e.read().decode()
    check('E1 API 触发 500 (NameError 暴露)', e.code == 500 and 'relevant_chunks' in body, f'code={e.code} body={body[:200]}')

# === 2) 浏览器侧验证 E1 ===
print('\n--- Browser: E1 浏览器侧行为 ---')
with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge', headless=True)
    ctx = browser.new_context(viewport={'width':1440,'height':900})
    page = ctx.new_page()
    page.set_default_timeout(15000)

    page.goto('http://localhost:3000/login')
    page.fill('input[type=text]', 'admin')
    page.fill('input[type=password]', 'adminPass12')
    page.click('button[type=submit]')
    page.wait_for_url('**/work**', timeout=15000)
    page.goto('http://localhost:3000/qa')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)

    ta = page.query_selector_all('textarea')
    if ta:
        ta[0].fill('What is the engineering stack?')
        for b in page.query_selector_all('button'):
            t = ((b.get_attribute('title') or '') + (b.get_attribute('aria-label') or '')).lower()
            if 'send' in t:
                b.click()
                break
        else:
            ta[0].press('Enter')
        page.wait_for_timeout(5000)
        page.screenshot(path=os.path.join(ROOT,'browser_screens_v2','qa_e1_browser.png'), full_page=True)
        bubbles = page.query_selector_all('.chat-bubble-assistant')
        if bubbles:
            ans = bubbles[-1].inner_text()
            print(f'  浏览器 QA 答案: {ans[:300]!r}')
            is_err = 'NameError' in ans or 'relevant_chunks' in ans or '500' in ans or 'Request failed' in ans or 'failed' in ans.lower() or 'Internal' in ans or 'undefined' in ans
            check('E1 浏览器侧 QA 触发后端 500 → 错误信息对用户可见', is_err, f'ans head={ans[:200]!r}')
        else:
            check('E1 浏览器侧 QA 出现 assistant 块', False, '没找到 bubble')

    browser.close()

# 清理
urllib.request.urlopen(urllib.request.Request(
    f'{BASE}/api/v1/kb/f539859f-267d-4d8d-9c79-af624fd29d16', method='DELETE',
    headers={'Authorization':f'Bearer {admin_token}'})).read()

print('\n========== 总结 ==========')
ok = sum(1 for _,p,_ in results if p)
bad = sum(1 for _,p,_ in results if not p)
print(f'  通过 {ok} / {ok+bad}')
if bad:
    print('  ❌ 失败项：')
    for item, p, d in results:
        if not p:
            print(f'    - {item}  {d}')

with open(os.path.join(ROOT, 'ui_regress_results3.json'), 'w', encoding='utf-8') as f:
    json.dump([(i,p,d) for i,p,d in results], f, ensure_ascii=False, indent=2)
