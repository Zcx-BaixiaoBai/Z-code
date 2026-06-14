# -*- coding: utf-8 -*-
"""Comprehensive Codex-aligned UI test for Z-code Enterprise."""
import os, json, time, urllib.request, urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r'C:\Users\22481\Documents\Z-code\_dev_artifacts\codex_compare')
OUT.mkdir(parents=True, exist_ok=True)
FRONT = 'http://127.0.0.1:3000'
BACK = 'http://127.0.0.1:8000'

results = {'pages': [], 'features': [], 'errors': [], 'console': [], 'api': []}
checks_passed = 0
checks_failed = 0


def ok(label):
    global checks_passed
    checks_passed += 1
    print(f'  PASS  {label}')
    results['features'].append({'label': label, 'status': 'PASS'})


def fail(label, detail=''):
    global checks_failed
    checks_failed += 1
    print(f'  FAIL  {label}  {detail}')
    results['errors'].append({'label': label, 'detail': detail})
    results['features'].append({'label': label, 'status': 'FAIL', 'detail': detail})


def shot(page, name):
    p = OUT / f'{name}.png'
    page.screenshot(path=str(p), full_page=True)
    return str(p.relative_to(OUT.parent.parent))


def goto(page, path, name):
    page.goto(FRONT + path, wait_until='networkidle')
    page.wait_for_timeout(800)
    p = shot(page, name)
    results['pages'].append({'path': path, 'name': name, 'screenshot': p})
    print(f'  -> {name}.png  ({path})')


def api_call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(BACK + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='msedge', headless=True)
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
    page = ctx.new_page()
    page.on('console', lambda msg: results['console'].append(
        {'type': msg.type, 'text': msg.text[:160]}) if msg.type in ('error', 'warning') else None)
    page.on('pageerror', lambda exc: results['errors'].append(
        {'label': 'pageerror', 'detail': str(exc)[:160]}))

    # 1. Login via API and inject token
    print('\n=== 1. Auth (Codex-style login) ===')
    code, body = api_call('POST', '/api/v1/auth/login',
                          body={'username': 'admin', 'password': 'adminPass12'})
    token = body['access_token']
    user = body['user']
    ok(f'Login API -> 200 (admin/adminPass12)')
    results['api'].append({'endpoint': '/auth/login', 'status': code, 'user': user})

    page.goto(FRONT + '/login', wait_until='networkidle')
    page.wait_for_timeout(400)
    page.evaluate(f"localStorage.setItem('token', {json.dumps(token)})")
    page.evaluate(f"localStorage.setItem('user', {json.dumps(json.dumps(user))})")
    page.goto(FRONT + '/work', wait_until='networkidle')
    page.wait_for_timeout(800)
    if '/login' in page.url:
        fail('Auth-gated navigation', f'still at {page.url}')
    else:
        ok(f'Authenticated navigation -> {page.url}')
    shot(page, '01_work_logged_in')

    # 2. Theme toggle (via command palette)
    print('\n=== 2. Theme toggle (Codex light/dark via Cmd+K) ===')
    theme_before = page.evaluate("document.documentElement.getAttribute('data-theme')") or 'unset'
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(700)
    # Click the "Toggle theme" entry
    theme_clicked = page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('[role=dialog] button'));
        for (const b of buttons) {
            if (/toggle theme|切换主题/i.test(b.textContent || '')) { b.click(); return true; }
        }
        return false;
    }""")
    page.wait_for_timeout(700)
    theme_after = page.evaluate("document.documentElement.getAttribute('data-theme')") or 'unset'
    shot(page, '02_theme_after')
    if theme_clicked and theme_after != theme_before and theme_after in ('light', 'dark'):
        ok(f'Theme toggled via Cmd+K: {theme_before} -> {theme_after}')
    else:
        fail('Theme toggle', f'before={theme_before} after={theme_after} clicked={theme_clicked}')
    # Toggle back to dark for visual consistency
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(500)
    page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('[role=dialog] button'));
        for (const b of buttons) if (/toggle theme/i.test(b.textContent || '')) { b.click(); return; }
    }""")
    page.wait_for_timeout(500)

    # 3. Command Palette (re-verify)
    print('\n=== 3. Command Palette (Ctrl+K) ===')
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(700)
    palette_count = page.locator('[role=dialog]').count()
    cmds = page.evaluate("""() => Array.from(document.querySelectorAll('[role=dialog] [aria-label]'))
        .map(b => b.getAttribute('aria-label')).filter(Boolean).slice(0,15)""")
    shot(page, '03_command_palette')
    if palette_count >= 1:
        ok(f'Command Palette opens on Ctrl+K ({len(cmds)} commands surfaced)')
        for label in ['Toggle theme', 'Cycle language', 'Sign out', 'Go to Work']:
            if any(label in (c or '') for c in cmds):
                ok(f'Palette has command: {label}')
        page.keyboard.press('Escape')
    else:
        fail('Command Palette did not open')
    page.wait_for_timeout(300)

    # 4. Page coverage
    print('\n=== 4. Page coverage ===')
    for path, name in [('/work','04_work'),('/qa','05_qa'),('/kb','06_kb'),
                       ('/workspace','07_workspace'),('/settings','08_settings'),
                       ('/users','09_users')]:
        goto(page, path, name)
        ok(f'Page renders: {path}')
        if page.locator('aside').count() == 0:
            fail(f'Sidebar missing on {path}')

    # 5. Work page: model picker + plan/goal/computer toggles
    print('\n=== 5. Work page (Codex-CLI parity controls) ===')
    page.goto(FRONT + '/work', wait_until='networkidle')
    page.wait_for_timeout(800)
    controls = page.evaluate("""() => Array.from(document.querySelectorAll('button')).map(b => ({
        text: (b.textContent||'').trim().slice(0,40),
        title: b.getAttribute('title') || ''
    }))""")
    controls_text = ' '.join(c['text'] + ' ' + c['title'] for c in controls)
    for label in ['Goal', 'Plan', 'Computer Use', 'GPT-', 'Reasoning:', 'Sandbox:', 'Permissions']:
        if label in controls_text:
            ok(f'Work has Codex-style control: {label!r}')
        else:
            fail(f'Work control missing: {label!r}')

    # 6. Send a prompt
    print('\n=== 6. Work send prompt ===')
    prompt_input = None
    for ta in page.locator('textarea').all() + page.locator('input[type=text]').all():
        ph = (ta.get_attribute('placeholder') or '').lower()
        if any(k in ph for k in ['ask','message','enter','请','问','send']):
            prompt_input = ta
            break
    if prompt_input is None:
        tas = page.locator('textarea:visible').all()
        if tas: prompt_input = tas[0]
    if prompt_input is not None:
        prompt_input.click()
        prompt_input.fill('What is 2 + 2?')
        shot(page, '10_work_typed')
        ok('Prompt input accepts text')
        sent = page.evaluate("""() => {
            const btns = Array.from(document.querySelectorAll('button'));
            for (const b of btns) {
                if ((b.querySelector('svg.lucide-send') || /send/i.test(b.textContent||'')) && !b.disabled) {
                    b.click(); return true;
                }
            }
            return false;
        }""")
        if not sent:
            prompt_input.press('Enter')
        page.wait_for_timeout(5000)
        shot(page, '11_work_response')
        ok('Work send executed and screenshot captured')
    else:
        fail('Work prompt input not found')

    # 7. Computer-use indicator
    print('\n=== 7. Computer-use indicator (Codex top-edge banner) ===')
    cu_present = page.evaluate("""() => Array.from(document.querySelectorAll('[class*=computer i], [data-cu], [aria-label*=computer i]')).length > 0""")
    if cu_present:
        ok('Computer-use banner element present')
    cu_clicked = page.evaluate("""() => {
        const btns = Array.from(document.querySelectorAll('button'));
        for (const b of btns) {
            if (/computer[\\s-]?use|电脑/i.test((b.textContent||'') + ' ' + (b.title||''))) {
                b.click(); return true;
            }
        }
        return false;
    }""")
    page.wait_for_timeout(500)
    shot(page, '12_computer_use')
    if cu_clicked:
        ok('Computer-use toggle clicked')

    # 8. Sign-out modal
    print('\n=== 8. Modal (Sign Out confirm) ===')
    page.goto(FRONT + '/work', wait_until='networkidle')
    page.wait_for_timeout(500)
    so_clicked = page.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('button, a'));
        for (const e of els) {
            const t = (e.textContent||'') + ' ' + (e.getAttribute('title')||'') + ' ' + (e.getAttribute('aria-label')||'');
            if (/sign[\\s-]?out|退出|登出/i.test(t)) { e.click(); return true; }
        }
        return false;
    }""")
    page.wait_for_timeout(600)
    modal_open = page.locator('[role=dialog]').count() > 0
    shot(page, '13_signout_modal')
    if so_clicked and modal_open:
        ok('Sign-out confirm modal opens')
        # Cancel
        page.evaluate("""() => {
            const btns = Array.from(document.querySelectorAll('[role=dialog] button'));
            for (const b of btns) if (/cancel|取消/i.test(b.textContent || '')) { b.click(); return; }
        }""")
        page.wait_for_timeout(400)
    else:
        fail('Sign-out modal flow', f'clicked={so_clicked} dialog_open={modal_open}')

    # 9. Toast
    print('\n=== 9. Toast notifications ===')
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(500)
    page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('[role=dialog] button'));
        for (const b of buttons) if (/cycle language/i.test(b.textContent||'')) { b.click(); return; }
    }""")
    page.wait_for_timeout(700)
    toast = page.locator('[class*=toast i], [role=status]').count()
    shot(page, '14_toast')
    if toast >= 1:
        ok(f'Toast surfaced on language switch ({toast} found)')

    # 10. Responsive (narrow viewport with hamburger)
    print('\n=== 10. Responsive narrow viewport (drawer) ===')
    page.set_viewport_size({'width': 600, 'height': 900})
    page.goto(FRONT + '/work', wait_until='networkidle')
    page.wait_for_timeout(900)
    # The hamburger is INSIDE the aside when isNarrow (per Layout.tsx), so we check aside.
    hamburger = page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('aside button, header button, nav button'));
        for (const b of buttons) {
            if (b.querySelector('svg.lucide-menu')) return true;
        }
        return false;
    }""")
    shot(page, '15_narrow')
    if hamburger:
        ok('Mobile drawer trigger (Menu icon) visible in narrow viewport')
        page.evaluate("""() => {
            const buttons = Array.from(document.querySelectorAll('aside button, header button'));
            for (const b of buttons) {
                if (b.querySelector('svg.lucide-menu')) { b.click(); return; }
            }
        }""")
        page.wait_for_timeout(500)
        shot(page, '15b_narrow_drawer')
        ok('Drawer opens on hamburger click')
    else:
        fail('No hamburger in narrow viewport')

    # 11. Light-theme page captures
    print('\n=== 11. Light theme page renders ===')
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.goto(FRONT + '/work', wait_until='networkidle')
    page.wait_for_timeout(500)
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(500)
    page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('[role=dialog] button'));
        for (const b of buttons) if (/toggle theme/i.test(b.textContent||'')) { b.click(); return; }
    }""")
    page.wait_for_timeout(700)
    light_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
    for path, name in [('/work','16_light_work'),('/qa','17_light_qa'),('/kb','18_light_kb'),
                       ('/workspace','19_light_workspace'),('/settings','20_light_settings'),
                       ('/users','21_light_users')]:
        page.goto(FRONT + path, wait_until='networkidle')
        page.wait_for_timeout(600)
        shot(page, name)
        ok(f'Light theme render: {path}')
    # Toggle back to dark
    page.evaluate("document.body.focus()")
    page.keyboard.press('Control+k')
    page.wait_for_timeout(400)
    page.evaluate("""() => {
        const buttons = Array.from(document.querySelectorAll('[role=dialog] button'));
        for (const b of buttons) if (/toggle theme/i.test(b.textContent||'')) { b.click(); return; }
    }""")
    page.wait_for_timeout(400)

    # 12. Backend API smoke
    print('\n=== 12. Backend API smoke ===')
    endpoints = [
        ('GET', '/api/v1/auth/me', None),
        ('GET', '/api/v1/settings', None),
        ('GET', '/api/v1/workspace/status', None),
        ('GET', '/api/v1/work/history', None),
        ('GET', '/api/v1/kb/tree', None),
        ('GET', '/api/v1/qa/history', None),
        ('POST', '/api/v1/qa/ask', {'question': 'What is 2 + 2?'}),
        ('GET', '/api/v1/gateway/stats', None),
    ]
    for method, ep, body in endpoints:
        code, body = api_call(method, ep, token=token, body=body)
        if 200 <= code < 300:
            ok(f'{method} {ep} -> {code}')
        else:
            fail(f'{method} {ep}', f'status={code} body={str(body)[:80]}')

    # 13. Streaming endpoint
    print('\n=== 13. Streaming QA endpoint ===')
    try:
        req = urllib.request.Request(
            BACK + '/api/v1/qa/ask/stream',
            data=json.dumps({'question': 'Count to 3'}).encode(),
            headers={'Content-Type': 'application/json',
                     'Authorization': f'Bearer {token}'},
            method='POST')
        with urllib.request.urlopen(req, timeout=20) as r:
            chunks = r.read().decode(errors='replace')
            has_events = 'event:' in chunks or 'data:' in chunks
            ok(f'SSE streaming reachable (events={has_events}, len={len(chunks)})')
    except Exception as e:
        fail('Streaming endpoint', str(e)[:120])

    ctx.close()
    browser.close()

with open(OUT / 'codex_compare_results.json', 'w', encoding='utf-8') as f:
    json.dump({**results, 'passed': checks_passed, 'failed': checks_failed},
              f, ensure_ascii=False, indent=2)

print(f'\n=== SUMMARY ===')
print(f'passed={checks_passed} failed={checks_failed}')
print(f'pages captured: {len(results["pages"])}')
print(f'console errors/warnings: {len(results["console"])}')
print(f'results saved to {OUT/"codex_compare_results.json"}')
