# -*- coding: utf-8 -*-
"""UI regression v1 - 验证 #40-#48 浏览器侧 9 条问题是否仍存在。
使用 Playwright + 系统 Edge。
"""
import os, sys, json, time
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright, expect

ROOT = r'C:\Users\22481\Documents\Z-code'
SCREEN_DIR = os.path.join(ROOT, 'browser_screens_v2')
os.makedirs(SCREEN_DIR, exist_ok=True)

results = []
def check(item, ok, detail=''):
    mark = '✅' if ok else '❌'
    results.append((item, ok, detail))
    print(f'  {mark} {item}' + (f' — {detail}' if detail else ''))

with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge', headless=True)
    ctx = browser.new_context(viewport={'width':1440,'height':900})
    page = ctx.new_page()
    page.set_default_timeout(15000)

    # 监听 console error
    console_errors = []
    page.on('console', lambda msg: console_errors.append(f'{msg.type}: {msg.text}') if msg.type == 'error' else None)
    page.on('pageerror', lambda err: console_errors.append(f'pageerror: {err}'))

    # === Step 0: 登录 ===
    print('--- 0. 登录 admin ---')
    page.goto('http://localhost:3000/login')
    page.wait_for_load_state('domcontentloaded')
    page.screenshot(path=os.path.join(SCREEN_DIR, '01_login.png'), full_page=True)
    # 输入框 placeholder / 类型
    page.fill('input[type=text]', 'admin')
    page.fill('input[type=password]', 'adminPass12')
    page.click('button[type=submit]')
    page.wait_for_url('**/work**', timeout=15000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '02_work_login.png'), full_page=True)

    # === #46: html lang ===
    print('\n--- #46 <html lang> 跟随 operator preference ---')
    lang = page.evaluate("() => document.documentElement.lang")
    check('#46 <html lang> 跟随设置 (期望 en 或 zh-CN)', lang in ('en','zh-CN','en-us','zh'), f'lang={lang!r}')

    # === #47: ZCodeLogo a11y ===
    print('\n--- #47 ZCodeLogo a11y ---')
    svg_info = page.evaluate('''() => {
      const svgs = document.querySelectorAll('svg');
      return Array.from(svgs).slice(0, 5).map(s => ({
        role: s.getAttribute('role'),
        aria: s.getAttribute('aria-label'),
        hasTitle: !!s.querySelector('title'),
        title: s.querySelector('title')?.textContent || null,
      }));
    }''')
    print('  SVG info:', json.dumps(svg_info, ensure_ascii=False))
    zcode_svgs = [s for s in svg_info if s.get('aria') and 'zcode' in (s.get('aria') or '').lower() or s.get('title') == 'Z-code']
    check('#47 ZCodeLogo 有 role/aria-label/<title>', len(zcode_svgs) > 0, f'找到 {len(zcode_svgs)} 个 zcode svg')

    # === /work 主页 ===
    print('\n--- /work 主页 ---')
    page.wait_for_timeout(1000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '02_work.png'), full_page=True)

    # === #40: CU banner 拦截点击 ===
    print('\n--- #40 CU banner 不拦截顶部点击 ---')
    # 用 API 把 CU 切到 active
    import urllib.request, urllib.error
    BASE = 'http://127.0.0.1:8000'
    b = urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/api/v1/auth/login', method='POST',
        data=json.dumps({'username':'admin','password':'adminPass12'}).encode(),
        headers={'Content-Type':'application/json'})).read()
    admin_token = json.loads(b)['access_token']
    urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/api/v1/workspace/computer-use', method='PUT',
        data=json.dumps({'status':'active','active_tools':['terminal']}).encode(),
        headers={'Content-Type':'application/json','Authorization':f'Bearer {admin_token}'})).read()
    # 等 banner 出现 (5s poll)
    page.wait_for_timeout(7000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '03_work_cu_active.png'), full_page=True)
    banner = page.query_selector('.computer-use-banner')
    check('#40a CU=active 时 banner 出现', banner is not None, f'banner={"present" if banner else "absent"}')
    if banner:
        # 测试 banner 上面的元素是否可点击
        # 比如顶部的 History 按钮
        # banner 用 pointer-events: none 应该让出
        # 找到 History 按钮位置
        hist = page.query_selector('button[aria-label=\"Open history\"]') or page.query_selector('button[title*=\"istory\"]') or page.query_selector('aside button')
        # 检查 banner 元素实际位置
        banner_box = banner.bounding_box()
        # 检查 banner 的 pointer-events CSS
        pe = page.evaluate('''() => {
          const b = document.querySelector('.computer-use-banner');
          return b ? getComputedStyle(b).pointerEvents : null;
        }''')
        check('#40b banner CSS pointer-events: none', pe == 'none', f'computed pointer-events={pe!r}')

    # === #44: work 消息真有回复 ===
    print('\n--- #44 work 真发消息 ---')
    # 输入框
    textareas = page.query_selector_all('textarea')
    print(f'  found {len(textareas)} textareas')
    if textareas:
        ta = textareas[0]
        ta.fill('Onboard me to the codebase test 123')
        # 找发送按钮
        send_btn = page.query_selector('button[aria-label*=\"end\"]') or page.query_selector('button[title*=\"end\"]') or page.query_selector('button.send-btn') or page.query_selector('form button[type=submit]')
        if not send_btn:
            # 找带 Send 图标的 button
            all_btns = page.query_selector_all('button')
            for b in all_btns:
                t = (b.get_attribute('title') or '') + (b.get_attribute('aria-label') or '')
                if 'send' in t.lower():
                    send_btn = b
                    break
        if not send_btn:
            # 试按 Ctrl+Enter
            ta.press('Control+Enter')
        else:
            send_btn.click()
        page.wait_for_timeout(4000)
        page.screenshot(path=os.path.join(SCREEN_DIR, '04_work_sent.png'), full_page=True)
        # 找 assistant bubble
        bubbles = page.query_selector_all('.chat-bubble-assistant')
        print(f'  found {len(bubbles)} assistant bubbles')
        if bubbles:
            txt = bubbles[-1].inner_text()
            check('#44a /work 收到 assistant 回复', len(txt) > 20, f'len={len(txt)} head={txt[:120]!r}')
            # 看是真是假
            looks_simulated = "I'll take care" in txt or 'Engaged Computer Use' in txt or 'composed' in txt.lower() or 'simulated' in txt.lower() or 'I took care' in txt
            check('#44b work 回复非 composeAnswer mock', not looks_simulated, f'looks_simulated={looks_simulated} text head={txt[:200]!r}')

    # === /qa ===
    print('\n--- /qa 页面 ---')
    page.click('a[href=\"/qa\"]') if page.query_selector('a[href=\"/qa\"]') else page.goto('http://localhost:3000/qa')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '05_qa.png'), full_page=True)

    # === #41: QA 真问题 ===
    print('\n--- #41 QA 真问题 ---')
    # 用 admin 再建一个带 engineering 关键词的 KB
    # 选 EKB
    # 直接提交
    qa_input = page.query_selector('textarea[placeholder*=\"ask\" i]') or page.query_selector('input[placeholder*=\"ask\" i]') or (page.query_selector_all('textarea') or [None])[0]
    if qa_input:
        qa_input.fill('What is the engineering stack?')
        # 找发送
        qa_send = None
        for b in page.query_selector_all('button'):
            t = ((b.get_attribute('title') or '') + (b.get_attribute('aria-label') or '')).lower()
            if 'send' in t or 'ask' in t:
                qa_send = b
                break
        if qa_send:
            qa_send.click()
        else:
            qa_input.press('Control+Enter')
        page.wait_for_timeout(5000)
        page.screenshot(path=os.path.join(SCREEN_DIR, '06_qa_answered.png'), full_page=True)
        # 找答案
        ans_el = page.query_selector('.qa-answer') or page.query_selector('.answer') or page.query_selector('.message-assistant')
        if ans_el:
            ans = ans_el.inner_text()
            check('#41 QA 答案含相关关键词', any(t in ans.lower() for t in ['engineering','fastapi','react','typescript','stack','z-code','vite','tailwind','sqlalchemy','qwenpaw']), f'ans head={ans[:200]!r}')
        else:
            # 抓所有 message 块
            msgs = page.query_selector_all('[class*=\"answer\" i], [class*=\"bubble\" i]')
            print(f'  没有 .qa-answer 元素; 抓到 {len(msgs)} 个可能答案块')
            check('#41 QA 答案含相关关键词', False, '找不到答案元素')

    # === /settings workspace tab ===
    print('\n--- /settings workspace tab + default_kb ---')
    page.goto('http://localhost:3000/settings')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1000)
    # 切到 workspace tab
    ws_tab = None
    for b in page.query_selector_all('button, [role=tab]'):
        if 'workspace' in (b.inner_text() or '').lower() and 'default' not in (b.inner_text() or '').lower():
            ws_tab = b
            break
    if ws_tab:
        ws_tab.click()
        page.wait_for_timeout(500)
    page.screenshot(path=os.path.join(SCREEN_DIR, '07_settings_workspace.png'), full_page=True)
    # 找 default knowledge base input
    dk_input = page.query_selector('input[placeholder*=\"knowledge base\" i]') or page.query_selector('input[placeholder*=\"KB\" i]')
    check('#29a Settings 有 default_kb input', dk_input is not None, f'dk_input={"found" if dk_input else "not found"}')
    if dk_input:
        old_val = dk_input.input_value()
        dk_input.fill('MyTestKB_Default')
        # 找 save
        save_btn = None
        for b in page.query_selector_all('button'):
            if 'save' in (b.inner_text() or '').lower():
                save_btn = b
                break
        if save_btn:
            save_btn.click()
            page.wait_for_timeout(1500)
            # 重载
            page.goto('http://localhost:3000/settings')
            page.wait_for_load_state('domcontentloaded')
            page.wait_for_timeout(1000)
            for b in page.query_selector_all('button, [role=tab]'):
                if 'workspace' in (b.inner_text() or '').lower():
                    b.click()
                    break
            page.wait_for_timeout(500)
            new_input = page.query_selector('input[placeholder*=\"knowledge base\" i]')
            if new_input:
                new_val = new_input.input_value()
                check('#29b default_kb 写入再读回一致', new_val == 'MyTestKB_Default', f'old={old_val!r} new={new_val!r}')

    # === /admin/users 越权 ===
    print('\n--- /admin/users 越权 (#11) ---')
    # 现在是 admin，能看到 user_count
    page.goto('http://localhost:3000/admin/users')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '08_admin_users_admin.png'), full_page=True)
    body_text = page.inner_text('body') or ''
    # admin 应能看到 user_count 列
    check('#45a admin 视图显示 user_count', 'user_count' in body_text.lower() or 'user count' in body_text.lower(), f'body[:200]={body_text[:200]!r}')

    # 切换为 alice (用 API 登录然后跳到 /admin/users)
    print('  --- 切换 alice 看用户列表 ---')
    # 登出
    page.evaluate("() => localStorage.removeItem('token')")
    # 重新登录 alice
    b2 = urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/api/v1/auth/login', method='POST',
        data=json.dumps({'username':'alice_4b9440','password':'goodpw12'}).encode(),
        headers={'Content-Type':'application/json'})).read()
    alice_token = json.loads(b2)['access_token']
    page.evaluate(f'(tok) => localStorage.setItem("token", tok)', alice_token)
    page.goto('http://localhost:3000/admin/users')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SCREEN_DIR, '09_admin_users_alice.png'), full_page=True)
    body_text2 = page.inner_text('body') or ''
    check('#45b alice 视图不显示 user_count 列', 'user_count' not in body_text2.lower(), f'body[:300]={body_text2[:300]!r}')
    # alice 应该只看到自己 + 没有 Create identity 按钮
    check('#45c alice 只看到自己', 'alice_4b9440' in body_text2, f'body 中包含 alice_4b9440')

    # 恢复 admin 登录
    page.evaluate("() => localStorage.removeItem('token')")
    page.evaluate(f'(tok) => localStorage.setItem("token", tok)', admin_token)

    # === /kb 文件名净化 UI 验证 ===
    print('\n--- /kb 页面 ---')
    page.goto('http://localhost:3000/kb')
    page.wait_for_load_state('domcontentloaded')
    page.wait_for_timeout(1000)
    page.screenshot(path=os.path.join(SCREEN_DIR, '10_kb.png'), full_page=True)

    # 收 CU 状态
    urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/api/v1/workspace/computer-use', method='PUT',
        data=json.dumps({'status':'idle'}).encode(),
        headers={'Content-Type':'application/json','Authorization':f'Bearer {admin_token}'})).read()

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

print('\n  console errors collected:')
for e in console_errors[:20]:
    print('   ', e)

with open(os.path.join(ROOT, 'ui_regress_results.json'), 'w', encoding='utf-8') as f:
    json.dump({'results':[(i,p,d) for i,p,d in results], 'console_errors':console_errors[:50]}, f, ensure_ascii=False, indent=2)

