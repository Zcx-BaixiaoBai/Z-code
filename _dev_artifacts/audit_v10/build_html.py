"""Build HTML report from audit_v10 dual-theme data."""
import os, json, base64, html, re
from collections import defaultdict, Counter

ROOT = r"C:\Users\22481\Documents\Z-code"
AUDIT_DIR = os.path.join(ROOT, "_dev_artifacts", "audit_v10")
SHOT_DIR = os.path.join(AUDIT_DIR, "screens")
OUT_HTML = os.path.join(ROOT, "BUTTON_AUDIT_REPORT_v10.html")

data = json.load(open(os.path.join(AUDIT_DIR, "audit_v10_results.json"), encoding="utf-8"))
results = data["results"]
console_errors = data.get("console_errors", [])
overview = data.get("overview", [])

buttons = [r for r in results if "tag" in r]

# Group by (page, index) so dark and light can be paired
by_pair = defaultdict(dict)
for b in buttons:
    key = (b["page"], b["index"], b.get("text", ""), b.get("aria", ""))
    by_pair[key][b.get("theme", "?")] = b

by_page = defaultdict(list)
for key, themes in by_pair.items():
    by_page[key[0]].append({"key": key, "themes": themes})

# Cache base64
img_cache = {}
def img_b64(fn):
    if fn in img_cache: return img_cache[fn]
    p = os.path.join(SHOT_DIR, fn)
    if not os.path.exists(p):
        img_cache[fn] = ""
        return ""
    with open(p, "rb") as f:
        img_cache[fn] = base64.b64encode(f.read()).decode("ascii")
    return img_cache[fn]

# Pre-load all images
for b in buttons:
    for k in ("screenshot_before", "screenshot_after"):
        if b.get(k): img_b64(b[k])
for o in overview:
    if o.get("screenshot"): img_b64(o["screenshot"])

def score_color(s):
    if s >= 9: return "#22c55e"
    if s >= 7: return "#eab308"
    if s >= 5: return "#f97316"
    return "#ef4444"

ROLE_ZH = {
    "form-submit": "表单提交",
    "nav-link": "导航链接",
    "external-link": "外部链接",
    "toggle": "开关切换",
    "dropdown-trigger": "下拉菜单",
    "logout": "登出",
    "destructive": "危险操作",
    "refresh": "刷新",
    "save": "保存",
    "create": "创建/新增",
    "tab": "Tab 切换",
    "send": "发送/提问",
    "theme-toggle": "主题切换",
    "icon-only": "仅图标",
    "action": "通用动作",
    "disabled-state": "禁用状态",
    "other": "其他",
}

def gen_commentary(themes):
    """Generate Chinese commentary based on dark+light results."""
    out = []
    dark = themes.get("dark") or {}
    light = themes.get("light") or {}
    role = (dark or light).get("role", "other")
    text = (dark or light).get("text", "") or (dark or light).get("aria", "")
    page = (dark or light).get("page", "")
    has_dark = bool(dark)
    has_light = bool(light)
    if not has_dark and not has_light:
        return "无数据"
    if dark.get("click_error"):
        out.append("点击异常：" + str(dark["click_error"])[:50])
    if dark.get("disabled"):
        out.append("默认禁用（需满足前置条件才可点）")
    # role commentary
    if role == "form-submit":
        out.append("表单提交按钮")
        if dark.get("url_changed") or light.get("url_changed"):
            out.append("提交后跳转")
        elif (dark.get("toasts_after", 0) > 0) or (light.get("toasts_after", 0) > 0):
            out.append("提交后弹 toast")
        else:
            out.append("提交后等待处理")
    elif role == "nav-link":
        href = (dark or light).get("href", "")
        out.append("导航到 " + href)
        if (dark or light).get("url_changed"):
            out.append("跳转成功")
    elif role == "theme-toggle":
        out.append("主题切换：dark↔light（data-theme + localStorage）")
    elif role == "toggle":
        d_ap = (dark.get("aria_pressed_before"), dark.get("aria_pressed_after"))
        l_ap = (light.get("aria_pressed_before"), light.get("aria_pressed_after"))
        out.append(f"开关（dark aria-pressed {d_ap[0]}→{d_ap[1]}；light {l_ap[0]}→{l_ap[1]}）")
    elif role == "dropdown-trigger":
        out.append("下拉触发器")
    elif role == "logout":
        out.append("登出" + ("（带确认弹窗）" if (dark.get("modal_opened") or light.get("modal_opened")) else ""))
    elif role == "destructive":
        out.append("危险操作" + ("（带确认弹窗 ✅）" if (dark.get("modal_opened") or light.get("modal_opened")) else "（缺确认 ⚠️）"))
    elif role == "refresh":
        out.append("刷新/重载动作")
    elif role == "save":
        out.append("保存" + ("（含 toast 反馈）" if (dark.get("toasts_after", 0) > 0 or light.get("toasts_after", 0) > 0) else ""))
    elif role == "send":
        out.append("发送/提问，触发流式响应")
    elif role == "icon-only":
        aria = (dark or light).get("aria", "")
        if aria:
            out.append("仅图标按钮，aria-label=`" + aria[:40] + "`（无障碍 ✅）")
        else:
            out.append("仅图标按钮，**缺 aria-label**（无障碍 ⚠️）")
    elif role == "action":
        if (dark.get("modal_opened") or light.get("modal_opened")):
            out.append("通用动作：弹出模态框")
        elif (dark.get("url_changed") or light.get("url_changed")):
            out.append("通用动作：触发跳转")
        elif (dark.get("toasts_after", 0) > 0 or light.get("toasts_after", 0) > 0):
            out.append("通用动作：触发 toast")
        else:
            out.append("通用动作：内部状态变化")
    else:
        out.append("交互元素")
    # theme diff
    if has_dark and has_light:
        d_score = dark.get("score", 0)
        l_score = light.get("score", 0)
        if d_score == l_score:
            out.append(f"两主题评分一致：{d_score}")
        else:
            out.append(f"评分差异：dark={d_score} light={l_score}")
        # theme-specific behavior
        if dark.get("click_error") and not light.get("click_error"):
            out.append("⚠️ 仅在 dark 模式下点击失败")
        elif light.get("click_error") and not dark.get("click_error"):
            out.append("⚠️ 仅在 light 模式下点击失败")
    elif has_dark and not has_light:
        out.append("⚠️ 仅在 dark 模式下可访问；light 模式可能跳转/重定向")
    elif has_light and not has_dark:
        out.append("⚠️ 仅在 light 模式下可访问")
    return "；".join(out)

def render_pair_card(key, themes, idx):
    page, index, text, aria = key
    dark = themes.get("dark") or {}
    light = themes.get("light") or {}
    primary = dark or light
    role = primary.get("role", "other")
    role_zh = ROLE_ZH.get(role, role)
    title = primary.get("text") or primary.get("aria") or "(空标签)"
    score = max(dark.get("score", 0), light.get("score", 0))
    commentary = gen_commentary(themes)
    badges = []
    if primary.get("has_icon"): badges.append("<span class='badge badge-icon'>图标</span>")
    if primary.get("in_form"): badges.append("<span class='badge badge-form'>表单内</span>")
    if primary.get("disabled"): badges.append("<span class='badge badge-disabled'>禁用</span>")
    if primary.get("aria"): badges.append("<span class='badge badge-a11y'>aria</span>")
    if primary.get("href"): badges.append(f"<span class='badge badge-nav'>href={primary['href'][:30]}</span>")
    if primary.get("modal_opened"): badges.append("<span class='badge badge-modal'>弹窗</span>")
    if primary.get("toasts_after", 0) > 0: badges.append(f"<span class='badge badge-toast'>toast×{primary['toasts_after']}</span>")
    has_dark = bool(dark)
    has_light = bool(light)
    if has_dark and has_light: badges.append("<span class='badge badge-both'>双主题</span>")
    elif has_dark: badges.append("<span class='badge badge-dark'>仅 dark</span>")
    elif has_light: badges.append("<span class='badge badge-light'>仅 light</span>")
    # Build 2x2 grid
    def cell(theme, key_name):
        b = themes.get(theme) or {}
        if not b:
            return f"<div class='shot-cell shot-empty'><div class='shot-label'>{theme} · {key_name}</div><div class='shot-missing'>未采集</div></div>"
        fn = b.get(f"screenshot_{key_name}", "")
        if not fn:
            return f"<div class='shot-cell shot-empty'><div class='shot-label'>{theme} · {key_name}</div><div class='shot-missing'>截图缺失</div></div>"
        b64 = img_b64(fn)
        if not b64:
            return f"<div class='shot-cell shot-empty'><div class='shot-label'>{theme} · {key_name}</div><div class='shot-missing'>文件缺失</div></div>"
        return f"<div class='shot-cell theme-{theme}'><div class='shot-label'>{theme} · {key_name}</div><img src='data:image/png;base64,{b64}' loading='lazy'/></div>"
    grid = "<div class='shot-grid'>" + cell("dark", "before") + cell("dark", "after") + cell("light", "before") + cell("light", "after") + "</div>"
    # meta
    meta_lines = []
    meta_lines.append(f"<div class='meta-row'><span class='meta-k'>标签</span><span class='meta-v'>{primary.get('tag','')}</span></div>")
    meta_lines.append(f"<div class='meta-row'><span class='meta-k'>文字</span><span class='meta-v'>{(primary.get('text') or '').strip()[:60] or '(空)'}</span></div>")
    if primary.get("aria"):
        meta_lines.append(f"<div class='meta-row'><span class='meta-k'>aria-label</span><span class='meta-v'>{primary['aria'][:60]}</span></div>")
    if primary.get("href"):
        meta_lines.append(f"<div class='meta-row'><span class='meta-k'>href</span><span class='meta-v'>{primary['href'][:60]}</span></div>")
    meta_lines.append(f"<div class='meta-row'><span class='meta-k'>类型</span><span class='meta-v'>{primary.get('type','') or '(无)'}</span></div>")
    # effect per theme
    def effect_line(b):
        if not b: return "未采集"
        parts = []
        if b.get("url_changed"): parts.append("URL 变化 → " + (b.get("url_after","")[:50]))
        if b.get("modal_opened"): parts.append("弹出模态框")
        if b.get("toasts_after", 0) > 0: parts.append(f"toast×{b['toasts_after']}")
        if b.get("aria_pressed_before") != b.get("aria_pressed_after"):
            parts.append(f"aria-pressed {b.get('aria_pressed_before')}→{b.get('aria_pressed_after')}")
        if b.get("aria_expanded_before") != b.get("aria_expanded_after"):
            parts.append(f"aria-expanded {b.get('aria_expanded_before')}→{b.get('aria_expanded_after')}")
        if b.get("click_error"): parts.append("点击错误: " + b["click_error"][:50])
        return "; ".join(parts) if parts else "无可见变化"
    meta_lines.append(f"<div class='meta-row'><span class='meta-k'>dark 效果</span><span class='meta-v'>{effect_line(dark)}</span></div>")
    meta_lines.append(f"<div class='meta-row'><span class='meta-k'>light 效果</span><span class='meta-v'>{effect_line(light)}</span></div>")
    meta = "<div class='meta'>" + "".join(meta_lines) + "</div>"
    return f"""
    <div class='card' data-page='{page}' data-role='{role}' data-score='{score}' data-theme='{('both' if has_dark and has_light else ('dark' if has_dark else 'light'))}'>
      <div class='card-header'>
        <div class='card-id'>#{idx:02d} · {page}</div>
        <div class='card-score' style='background:{score_color(score)}'>{score}</div>
        <div class='card-role'>{role_zh}</div>
      </div>
      <div class='card-title'>{html.escape(title)}</div>
      <div class='card-badges'>{''.join(badges)}</div>
      <div class='card-commentary'>{html.escape(commentary)}</div>
      {grid}
      {meta}
    </div>
    """

# Page order
PAGE_ORDER = ["login", "register", "work", "qa", "kb", "workspace", "settings", "admin_users"]
PAGE_ZH = {"login":"登录","register":"注册","work":"Work","qa":"问答","kb":"知识库","workspace":"工作区","settings":"设置","admin_users":"用户管理"}

# Per-page cards
sections_html = []
for page in PAGE_ORDER:
    if page not in by_page: continue
    pairs = sorted(by_page[page], key=lambda x: x["key"][1])
    cards = "".join(render_pair_card(p["key"], p["themes"], i+1) for i, p in enumerate(pairs))
    sections_html.append(f"""
    <section class='page-section' data-page='{page}'>
      <h2 class='page-title'>{PAGE_ZH.get(page, page)} <span class='page-count'>{len(pairs)} 按钮</span></h2>
      <div class='cards'>{cards}</div>
    </section>
    """)

# Overview section
overview_html = []
for page in PAGE_ORDER:
    parts = []
    for theme in ("dark", "light"):
        o = next((x for x in overview if x.get("page")==page and x.get("theme")==theme), None)
        if not o or not o.get("screenshot"): continue
        b64 = img_b64(o["screenshot"])
        if not b64: continue
        parts.append(f"<div class='ov-cell theme-{theme}'><div class='ov-label'>{theme}</div><img src='data:image/png;base64,{b64}' loading='lazy'/></div>")
    if parts:
        overview_html.append(f"<div class='ov-page'><h3>{PAGE_ZH.get(page,page)}</h3><div class='ov-grid'>{''.join(parts)}</div></div>")

# Stats
all_buttons = list(by_pair.values())
score_dist = Counter()
role_dist = Counter()
theme_match = Counter()
for themes in all_buttons:
    d = themes.get("dark", {})
    l = themes.get("light", {})
    score_dist[max(d.get("score",0), l.get("score",0))] += 1
    role_dist[(d or l).get("role","other")] += 1
    has_d = bool(d)
    has_l = bool(l)
    if has_d and has_l:
        if d.get("score",0) == l.get("score",0) and d.get("click_error") == l.get("click_error"):
            theme_match["完全一致"] += 1
        else:
            theme_match["有差异"] += 1
    elif has_d:
        theme_match["仅 dark"] += 1
    else:
        theme_match["仅 light"] += 1

stats_rows = "".join(f"<tr><td>{role}</td><td>{ROLE_ZH.get(role,role)}</td><td>{n}</td></tr>" for role, n in role_dist.most_common())

css = """
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; background: #0a0a0a; color: #e5e5e5; line-height: 1.55; }
.wrap { max-width: 1280px; margin: 0 auto; padding: 32px 24px 96px; }
header.top { border-bottom: 1px solid #262626; padding-bottom: 24px; margin-bottom: 32px; }
h1 { font-size: 28px; margin: 0 0 8px; color: #fafafa; }
.subtitle { color: #a3a3a3; font-size: 14px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 24px 0; }
.sum-card { background: #171717; border: 1px solid #262626; border-radius: 10px; padding: 16px; }
.sum-num { font-size: 32px; font-weight: 700; color: #fafafa; }
.sum-label { color: #a3a3a3; font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; margin-top: 4px; }
.section { background: #171717; border: 1px solid #262626; border-radius: 12px; padding: 20px; margin-bottom: 24px; }
.section h2 { margin: 0 0 16px; font-size: 18px; color: #fafafa; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 8px 12px; text-align: left; border-bottom: 1px solid #262626; font-size: 13px; }
th { color: #a3a3a3; font-weight: 600; }
.filter-bar { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; padding: 14px 16px; background: #171717; border: 1px solid #262626; border-radius: 10px; margin-bottom: 24px; position: sticky; top: 0; z-index: 10; }
.filter-bar label { font-size: 12px; color: #a3a3a3; }
.filter-bar select, .filter-bar input { background: #0a0a0a; color: #e5e5e5; border: 1px solid #404040; border-radius: 6px; padding: 6px 10px; font-size: 13px; }
.page-section { margin-bottom: 40px; }
.page-title { font-size: 22px; color: #fafafa; margin: 0 0 16px; padding-bottom: 8px; border-bottom: 1px solid #262626; display: flex; align-items: baseline; gap: 12px; }
.page-count { font-size: 13px; color: #a3a3a3; font-weight: 400; }
.cards { display: grid; grid-template-columns: 1fr; gap: 16px; }
.card { background: #171717; border: 1px solid #262626; border-radius: 12px; padding: 16px; }
.card-header { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 6px; }
.card-id { font-family: monospace; font-size: 12px; color: #737373; }
.card-score { font-weight: 700; font-size: 13px; padding: 4px 10px; border-radius: 999px; color: #0a0a0a; }
.card-role { font-size: 12px; padding: 4px 10px; border-radius: 999px; background: #262626; color: #d4d4d4; }
.card-title { font-size: 15px; color: #fafafa; margin: 4px 0 8px; word-break: break-word; }
.card-badges { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.badge { font-size: 11px; padding: 3px 8px; border-radius: 999px; background: #262626; color: #d4d4d4; }
.badge-icon { background: #1e3a8a; color: #93c5fd; }
.badge-form { background: #14532d; color: #86efac; }
.badge-disabled { background: #52525b; color: #d4d4d8; }
.badge-a11y { background: #4c1d95; color: #c4b5fd; }
.badge-nav { background: #7c2d12; color: #fdba74; }
.badge-modal { background: #831843; color: #f9a8d4; }
.badge-toast { background: #155e75; color: #67e8f9; }
.badge-both { background: #166534; color: #bbf7d0; }
.badge-dark { background: #1f2937; color: #93c5fd; }
.badge-light { background: #fef3c7; color: #92400e; }
.card-commentary { background: #0a0a0a; border: 1px solid #262626; border-radius: 8px; padding: 10px 12px; font-size: 13px; color: #d4d4d4; margin-bottom: 12px; }
.shot-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
.shot-cell { border: 1px solid #262626; border-radius: 8px; overflow: hidden; background: #0a0a0a; }
.shot-cell.theme-dark { border-color: #1f2937; }
.shot-cell.theme-light { border-color: #fef3c7; }
.shot-empty { padding: 32px 16px; text-align: center; color: #737373; }
.shot-missing { font-size: 12px; margin-top: 4px; }
.shot-label { font-size: 11px; color: #a3a3a3; padding: 6px 8px; background: #262626; }
.shot-cell img { display: block; width: 100%; height: auto; }
.meta { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 16px; font-size: 12px; }
.meta-row { display: flex; gap: 8px; padding: 4px 0; border-bottom: 1px dashed #262626; }
.meta-k { color: #737373; flex: 0 0 110px; }
.meta-v { color: #d4d4d4; flex: 1; word-break: break-word; }
.ov-page { margin-bottom: 24px; }
.ov-page h3 { margin: 0 0 8px; font-size: 16px; color: #d4d4d4; }
.ov-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.ov-cell { border: 1px solid #262626; border-radius: 8px; overflow: hidden; }
.ov-cell.theme-dark { border-color: #1f2937; }
.ov-cell.theme-light { border-color: #fef3c7; }
.ov-cell img { display: block; width: 100%; }
.ov-label { font-size: 11px; color: #a3a3a3; padding: 6px 8px; background: #262626; }
footer { margin-top: 64px; padding-top: 24px; border-top: 1px solid #262626; color: #737373; font-size: 12px; }
"""

js = """
const filterPage = document.getElementById('filterPage');
const filterRole = document.getElementById('filterRole');
const filterScore = document.getElementById('filterScore');
const filterTheme = document.getElementById('filterTheme');
const filterText = document.getElementById('filterText');
function applyFilters() {
  const p = filterPage.value;
  const r = filterRole.value;
  const s = parseInt(filterScore.value, 10) || 0;
  const t = filterTheme.value;
  const txt = (filterText.value || '').toLowerCase();
  document.querySelectorAll('.card').forEach(c => {
    const cp = c.dataset.page, cr = c.dataset.role, cs = parseInt(c.dataset.score,10), ct = c.dataset.theme;
    const title = c.querySelector('.card-title').textContent.toLowerCase();
    let ok = (!p || cp===p) && (!r || cr===r) && (cs>=s) && (!t || ct===t) && (!txt || title.includes(txt));
    c.style.display = ok ? '' : 'none';
  });
  document.querySelectorAll('.page-section').forEach(s => {
    const any = Array.from(s.querySelectorAll('.card')).some(c => c.style.display !== 'none');
    s.style.display = any ? '' : 'none';
  });
}
[filterPage, filterRole, filterScore, filterTheme, filterText].forEach(el => el && el.addEventListener('input', applyFilters));
"""

# Build overview section
overview_section = ""
if overview_html:
    overview_section = f"<section class='section'><h2>页面整体预览（深/浅双主题）</h2>{''.join(overview_html)}</section>"

# Page filter options
page_opts = "<option value=''>全部页面</option>" + "".join(f"<option value='{p}'>{PAGE_ZH.get(p,p)}</option>" for p in PAGE_ORDER)
role_opts = "<option value=''>全部角色</option>" + "".join(f"<option value='{r}'>{zh}</option>" for r, zh in ROLE_ZH.items())
theme_opts = "<option value=''>全部主题</option><option value='both'>双主题都有</option><option value='dark'>仅 dark</option><option value='light'>仅 light</option>"

html_doc = f"""<!DOCTYPE html>
<html lang='zh-CN'>
<head>
<meta charset='UTF-8'>
<title>Z-code 按钮审计报告 · Round 13 双主题版</title>
<style>{css}</style>
</head>
<body>
<div class='wrap'>
<header class='top'>
<h1>Z-code 按钮审计 · Round 13（双主题版）</h1>
<div class='subtitle'>深色 + 浅色双主题对照测试 · 每个按钮 4 张截图（dark before/after + light before/after）· 共 {len(by_pair)} 个按钮 · {len(console_errors)} 个 console error</div>
</header>

<div class='summary-grid'>
<div class='sum-card'><div class='sum-num'>{len(by_pair)}</div><div class='sum-label'>按钮总数</div></div>
<div class='sum-card'><div class='sum-num'>{len(by_page)}</div><div class='sum-label'>页面数</div></div>
<div class='sum-card'><div class='sum-num'>{sum(1 for t in theme_match.values() if t)}</div><div class='sum-label'>已测试</div></div>
<div class='sum-card'><div class='sum-num'>{sum(v for k,v in theme_match.items() if k=='有差异')}</div><div class='sum-label'>主题差异</div></div>
</div>

<section class='section'>
<h2>主题对照分布</h2>
<table>
<tr><th>分类</th><th>计数</th></tr>
{''.join(f'<tr><td>{k}</td><td>{v}</td></tr>' for k,v in theme_match.items())}
</table>
</section>

<section class='section'>
<h2>角色分布</h2>
<table>
<tr><th>role</th><th>中文</th><th>计数</th></tr>
{stats_rows}
</table>
</section>

{overview_section}

<div class='filter-bar'>
<label>页面 <select id='filterPage'>{page_opts}</select></label>
<label>角色 <select id='filterRole'>{role_opts}</select></label>
<label>最低评分 <select id='filterScore'><option value='0'>全部</option><option value='5'>≥5</option><option value='7'>≥7</option><option value='9'>≥9</option></select></label>
<label>主题 <select id='filterTheme'>{theme_opts}</select></label>
<label>搜索 <input id='filterText' type='text' placeholder='按钮标题...'></label>
</div>

{''.join(sections_html)}

<footer>
生成时间：{__import__('datetime').datetime.now().isoformat(timespec='seconds')} · 共 {len(by_pair)} 个按钮 · {sum(1 for x in img_cache.values() if x)} 张截图嵌入
</footer>
</div>
<script>{js}</script>
</body>
</html>
"""

with open(OUT_HTML, "w", encoding="utf-8") as f:
    f.write(html_doc)
print("Wrote", OUT_HTML, "size:", os.path.getsize(OUT_HTML))
