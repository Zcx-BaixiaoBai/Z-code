# -*- coding: utf-8 -*-
"""UI regression v2 - 修正 QA 答案选择器 + admin/users 越权视图。
"""
import os, sys, json, time
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

ROOT = r'C:\Users\22481\Documents\Z-code'
SCREEN_DIR = os.path.join(ROOT, 'browser_screens_v2')
os.makedirs(SCREEN_DIR, exist_ok=True)

results = []
def check(item, ok, detail=''):
    mark = '✅' if ok else '❌'
    results.append((item, ok, detail))
    print(f'  {mark} {item}' + (f' — {detail}' if detail else ''))

import urllib.request
BASE = 'http://127.0.0.1:8000'
b = urllib.request.urlopen(urllib.request.Request(
    f'{BASE}/api/v1/auth/login', method='POST',
    data=json.dumps({'username':'admin','password':'adminPass12'}).encode(),
    headers={'Content-Type':'application/json'})).read()
admin_token = json.loads(b)['access_token']
b2 = urllib.request.urlopen(urllib.request.Request(
    f'{BASE}/api/v1/auth/login', method='POST',
    data=json.dumps({'username':'alice_4b9440','password':'goodpw12'}).encode(),
    headers={'Content-Type':'application/json'})).read()
alice_token = json.loads(b2)['access_token']

with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge', headless=True)
    ctx = browser.new_context(viewport={'width':1440,'height':900})
    page = ctx.new_page()
    page.set_default_timeout(15000)

    # === #41 QA 真问题 ===
    print('\n--- #41 QA 真问题 (admin 登录) ---')
    page.goto('http://localhost:3000/login')
    page.fill('input[type=text]', 'admin')
    page.fill('input[type=password]', 'adminPass12')
    page.click('button[type=submit]')
    page.wait_for_url('**/work**', timeout=15000)
    page.goto('http://localhost:3000/qa')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SCREEN_DIR, 'qa_01.png'), full_page=True)

    # 提交
    ta = page.query_selector_all('textarea')
    if ta:
        ta[0].fill('What is the engineering stack?')
        # 找 send 按钮
        send = None
        for b in page.query_selector_all('button'):
            t = ((b.get_attribute('title') or '') + (b.get_attribute('aria-label') or '')).lower()
            if 'send' in t or 'ask' in t:
                send = b
                break
        if send:
            send.click()
        else:
            ta[0].press('Enter')
        page.wait_for_timeout(5000)
        page.screenshot(path=os.path.join(SCREEN_DIR, 'qa_02_after.png'), full_page=True)
        # 找 assistant bubble
        bubbles = page.query_selector_all('.chat-bubble-assistant')
        print(f'  found {len(bubbles)} assistant bubbles')
        if bubbles:
            ans = bubbles[-1].inner_text()
            print(f'  answer head: {ans[:200]!r}')
            has_term = any(t in ans.lower() for t in ['engineering','fastapi','react','typescript','stack','z-code','vite','tailwind','sqlalchemy','qwenpaw'])
            check('#41 QA 答案含相关关键词 (E1 修复后)', has_term, f'ans[:200]={ans[:200]!r}')

    # === #45 /admin/users 越权视图 (admin) ===
    print('\n--- #45a /admin/users admin 视图 ---')
    page.goto('http://localhost:3000/admin/users')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SCREEN_DIR, 'admin_users_admin.png'), full_page=True)
    body = page.inner_text('body') or ''
    # 找 identity 列表行；user_count 会以独立数字形式呈现
    # 找 admin 身份
    has_admin_1 = 'admin\n1' in body or 'Administrator' in body
    print('  admin body[:300]:', body[:300].replace('\n','|'))
    # 验证 user_count 数字 1 出现在 admin 行后面
    import re
    admin_row = re.search(r'admin\s*\n?\s*(\d+)', body)
    check('#45a admin 视图显示 user_count=1 (admin identity)', admin_row and admin_row.group(1) == '1', f'admin_row={admin_row.groups() if admin_row else None}')

    # === #45b /admin/users 越权视图 (alice) ===
    print('\n--- #45b /admin/users alice 视图 ---')
    page.evaluate("() => localStorage.removeItem('token')")
    page.evaluate("(t) => localStorage.setItem('token', t)", alice_token)
    page.goto('http://localhost:3000/admin/users')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SCREEN_DIR, 'admin_users_alice.png'), full_page=True)
    body2 = page.inner_text('body') or ''
    print('  alice body[:300]:', body2[:300].replace('\n','|'))
    # alice 应该看到 admin identity 的 user_count 是 0 (fallback) 或根本看不到列
    admin_row2 = re.search(r'admin\s*\n?\s*(\d+)', body2)
    if admin_row2:
        # 看到的数字应是 0 (fallback 因为 alice 无 user.read)
        check('#45b alice 视图不泄露 admin identity 真实 user_count', admin_row2.group(1) == '0', f'admin_row={admin_row2.groups() if admin_row2 else None}')
    else:
        check('#45b alice 视图完全不显示 user_count 列', True, 'admin row 数字不存在')

    # 恢复
    page.evaluate("() => localStorage.removeItem('token')")
    page.evaluate("(t) => localStorage.setItem('token', t)", admin_token)

    # === /settings default_kb 持久化 ===
    print('\n--- #29 default_kb 持久化 (UI 验证) ---')
    page.goto('http://localhost:3000/settings')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)
    # 切到 workspace tab
    for b in page.query_selector_all('button, [role=tab]'):
        if 'workspace' in (b.inner_text() or '').lower():
            b.click()
            break
    page.wait_for_timeout(500)
    # 找 default_kb input
    dk_input = page.query_selector('input[placeholder*=\"knowledge base\" i]') or page.query_selector('input[placeholder*=\"All knowledge\" i]')
    print('  dk_input:', 'found' if dk_input else 'not found')
    if dk_input:
        dk_input.fill('MyTestKB_Default')
        # 找 Save
        save = None
        for b in page.query_selector_all('button'):
            if 'save' in (b.inner_text() or '').lower() and 'admin' not in (b.inner_text() or '').lower():
                save = b
                break
        if save:
            save.click()
            page.wait_for_timeout(2000)
            # 重新加载
            page.goto('http://localhost:3000/settings')
            page.wait_for_load_state('domcontentloaded')
            page.wait_for_timeout(1500)
            for b in page.query_selector_all('button, [role=tab]'):
                if 'workspace' in (b.inner_text() or '').lower():
                    b.click()
                    break
            page.wait_for_timeout(500)
            new_input = page.query_selector('input[placeholder*=\"knowledge base\" i]') or page.query_selector('input[placeholder*=\"All knowledge\" i]')
            if new_input:
                new_val = new_input.input_value()
                check('#29 default_kb 写入并持久化', new_val == 'MyTestKB_Default', f'new_val={new_val!r}')

    browser.close()

print('\n========== 总结 ==========')
ok = sum(1 for _,p,_ in results if p)
bad = sum(1 for _,p,_ in results if not p)
print(f'  通过 {ok} / {ok+bad}')
if bad:
    print('  ❌ 失败项：')
    for item, p, d in results:
        if not p:
            print(f'    - {item}  {d}')

with open(os.path.join(ROOT, 'ui_regress_results2.json'), 'w', encoding='utf-8') as f:
    json.dump([(i,p,d) for i,p,d in results], f, ensure_ascii=False, indent=2)
