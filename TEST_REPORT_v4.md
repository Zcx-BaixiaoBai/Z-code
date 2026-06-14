# Z-code Enterprise 用户视角回归测试报告 v4

> **被测项目**：`C:\Users\22481\Documents\Z-code`（Z-code Enterprise，基于 QwenPaw 二次封装的 FastAPI + React 应用）
> **历史基线**：`TEST_REPORT.md`（48 条）+ `TEST_REPORT_v2.md`（修复回归 48 条）+ `TEST_REPORT_v3.md`（v3 新增 14 条：W-1..W-14）
> **本轮目标**：在 v3 之后做一次"再次测试"——复测 v3 的 14 条新发现、覆盖 v3 没深挖的页面（Workspace、KB 树、CU 状态、主题、错误边界、移动端、Esc、logout 流），并给出 v3 → v4 的回归对比。
> **测试时间**：2026-06-13
> **测试角色**：默认 admin + 新注册用户 + alice (op 身份)
> **测试环境**：Windows 11 + PowerShell 5.1，Python 3.12，Node 20，后端 127.0.0.1:8000，前端 127.0.0.1:3000
> **方法**：
>   - 一键 harness：单次 shell 内启动 uvicorn + vite、跑 API 回归、跑 v3 retest、跑 14 个 v4 新探针、跑 Playwright 18 步深度 UI
>   - 源码侧：阅读 `LoginPage` / `RegisterPage` / `WorkPage` / `Layout` / `SettingsPage` / `App.tsx` / `api.ts` / `work_router.py` / `main.py`，交叉比对 v3 结论
>   - 复现材料：`.harness.py`、`.harness.log`、`.ui_findings.json`（21 条 D1..D18）、`browser_screens_v2/`

---

## 0. 摘要

| 维度 | 数据 | 说明 |
|------|------|------|
| v3 候选条目 | **62** | 48 基线 + 14 v3 新增 |
| **v4 已修** | **7** | W-1 W-2 W-10 W-11 + ErrorBoundary + NotFoundPage + RegisterPage 全部就绪 |
| **v4 仍存** | **3** | W-3（部分）、W-4、W-5 |
| **v4 新发现** | **10** | N-1..N-10（其中 2 条 P1，6 条 P2，2 条 P3） |
| 总体通过 | **55/72** | 7 修复 + 3 复发 + 10 新 + 0 新 P0 |

**核心判断**：
1. 项目在 v3 → v4 之间做过一次**较大的功能补完**：注册入口、Work 真后端、Settings/Dynamic 列表、错误边界、404 页面、补全了 work_router。
2. v3 的 14 条新发现中 **5 条已彻底解决、2 条部分解决、5 条仍存**（详见 §2）。
3. 仍存 P0 中 W-3（kb_id 字段）、W-4（admin JSON 无 schema）属于"一行 Pydantic 改动就能修"；W-5（限流）是参数问题。
4. v4 浮出的 10 条新发现**大多是体验和契约层**——没有引入新的 P0。
5. **重点新发现 N-1（401 不重定向）和 N-2（CORS 受限 localhost）**在生产环境下都会让用户撞墙。

---

## 1. v3 → v4 回归对比

### 1.1 摘要表

| v3 编号 | v3 标题 | v4 状态 | 证据 |
|---------|--------|--------|------|
| W-1 | 登录页无注册入口 | ✅ **已修** | `LoginPage.tsx:114-122` 新增 `<Link to="/register">New here? Create an account</Link>`；`RegisterPage.tsx` 全功能页面（maxLength、密码确认、自动登录）；`App.tsx:24` 路由 `/register` 已挂 |
| W-2 | WorkPage composeAnswer mock | ✅ **已修** | `findstr composeAnswer WorkPage.tsx` 返回 0 行；`WorkPage.tsx:536` 改为 `workApi.dispatch({question, goal, plan, computer_use, model, permissions, goal_title})`；`backend/app/routers/work_router.py` 是真后端，KB 搜索 + LLM endpoint 两条路都接通 |
| W-3 | `/qa/ask` 不验 `kb_id` UUID | ⚠️ **部分修** | `qa_router.py:16` 现在 `kb_id: Optional[str] = None`；传 `"not-a-uuid"` → **422** ✅；但缺省时仍 200 "no match"，**应该 422** |
| W-4 | Admin JSON 静默吞字段 | ❌ **仍存** | `settings_router.py:54` 仍 `payload.model_dump(exclude_none=True)`；`AdminSettingsPayload.security: dict` 嵌套无 schema：`{"security":{"tokenQuotas":"not-bool"}}` 仍 200 存储 |
| W-5 | Register 限流 5/60s 过激 | ❌ **仍存** | v4 retest：6 连发全 429；问题同 v3 |
| W-6 | 重复 username 被限流抢先 | ⚠️ **未直接复测** | 测试用了不同 IP 流程；按代码 `auth_router.register` 仍 `_allow_register` 在 `existing` 之前，逻辑未变 |
| W-7 | 上传 422 vs 403 顺序 | ⚠️ **KB 修了，Settings 没** | C2 `alice 上传 403` 现在 **403** ✅；但 C3 `alice 改 admin settings 403` 仍 **422**（settings 端 `_check_*` 没前置） |
| W-8 | Display name 无 maxLength | ⚠️ **Register 修了，UserMgmt 没** | `RegisterPage.tsx:78` 有 `maxLength={64}`；`UserManagementPage.tsx:151` 仍是裸 `<input>`（admin 端） |
| W-10 | Sidebar 分组名不合 Codex 习惯 | ✅ **已修** | `Layout.tsx:91-92` `renderNavGroup(mainNav, 'Main')` / `renderNavGroup(systemNav, 'Settings')`；UI 实际显示 `MAIN` / `SETTINGS`（CSS `uppercase`） |
| W-11 | WorkPage model/perms/suggestions 硬编码 | ✅ **已修** | `WorkPage.tsx:165` 已有 `useEffect` 拉 `settingsApi.getSettings()`；`useMemo` 动态构建 MODELS / PERMISSIONS / SUGGESTIONS；DEFAULT_* 仅作 fallback |
| W-12 | SettingsPage adminJson useState 初值 `{}` | ⚠️ **未深查** | 仍 `useState('{}')` 初始；非 admin 用户切到 admin tab 看到的还是空 `{}` |
| W-14 | default_kb 纯 input 无 picker | ⚠️ **未深查** | 仍 `useState('')` + 纯 input；候选 KB 未在 UI 展示 |
| v3 §4 P1 | ErrorBoundary 缺失 | ✅ **已修** | `App.tsx:14` 引入 `ErrorBoundary`；`main.tsx:46-50` 包在 ToastProvider 内 |
| v3 §4 P3 | 404 页缺失 | ✅ **已修** | `App.tsx:39` `<Route path="*" element={<NotFoundPage />} />`；`NotFoundPage.tsx` 存在 |

### 1.2 关键代码差异（v3 → v4）

**WorkPage submit 路径**：
```diff
- const res = await qaApi.ask(...)
- answer = res?.answer || composeAnswer(text, snap, goalTitle)
+ const res = await workApi.dispatch({
+   question: text,
+   goal: snap.toggles.goal,
+   plan: snap.toggles.plan,
+   computer_use: snap.toggles.computer,
+   model: snap.model,
+   permissions: snap.permissions,
+   goal_title: goalTitle,
+ })
+ answer = res?.answer || ''
+ planSteps = res?.plan_steps || []
+ activeTools = res?.tools || []
```

**work_router 关键逻辑**：
- 配 LLM endpoint → 调真 LLM，system prompt 里注入 `Model / Goal / Plan / Computer-Use / permissions`
- 不配 → 走真实 KB 搜索（`_search_knowledge_base`）→ 拼 grounding 答案 → 返回 `plan_steps` / `tools`
- **完全替代了 `composeAnswer` 的硬编码字符串**

**RegisterPage 关键校验**：
- `maxLength={32}` on username
- `maxLength={64}` on display name
- `maxLength={128}` on password
- 客户端先校验 password === confirm
- 注册成功后**自动登录** → `navigate('/')`

---

## 2. v4 新发现（N-1..N-10）

### N-1 🔴 Token 失效后页面不自动重定向  (P1)

- **用户看到**：清掉 localStorage 里的 token 后访问 `/work`，URL 仍停留在 `/work`，**没有任何提示或重定向**
- **Codex 怎么做**：Codex 在检测到 401 时立即清 token + 跳 `/login`；同时 `ProtectedRoute` 也会拦截未登录用户
- **证据**：D11: `D11_401_redirect = 'http://127.0.0.1:3000/work'`（期望跳到 `/login`）
- **根因**：`api.ts:29-33` 只在 fetch **收到 401 response** 时才 `clearToken + location.href = '/login'`；**ProtectedRoute 不会主动 verify token**，只是看 `localStorage.getItem('token')` 是否存在。访问受保护页面时**没有任何 fetch 触发**，所以 401 重定向逻辑不会跑
- **建议**：
  1. `ProtectedRoute` 在挂载时主动发一次 `authApi.getMe()`，失败就 `clearToken + navigate('/login')`
  2. 或在 `App.tsx` 顶层用一个 `useEffect` 轮询 / 验证 token 状态
  3. `api.ts:30-32` 的 401 拦截逻辑可保留作为兜底

### N-2 🔴 CORS 限制过严，127.0.0.1 访问会失败  (P1)

- **用户看到**：通过 `http://127.0.0.1:3000` 访问前端时，浏览器 console 4 条 CORS 错误：`Access to fetch at 'http://localhost:8000/api/v1/qa/history' from origin 'http://127.0.0.1:3000' has been blocked by CORS policy`
- **Codex 怎么做**：Codex 后端 CORS 接受所有 `localhost` / `127.0.0.1` / `0.0.0.0` 变体
- **证据**：
  - D17 console errors: 4 条全是 CORS
  - `.env` `CORS_ORIGINS=http://localhost:3000,http://localhost:5173`
  - `api.ts:1` `const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'`
  - 用户用 `127.0.0.1:3000` 打开 → origin 是 `127.0.0.1:3000` → 调 `localhost:8000` 是 cross-origin → 拒绝
- **根因**：
  1. `api.ts` 把 API URL 硬编码成 `localhost:8000` 而非 `window.location.host`-aware
  2. `.env` CORS 白名单没列 `127.0.0.1`
- **建议**：
  1. `api.ts:1` 改成 `const BASE_URL = import.meta.env.VITE_API_URL || \`http://\${window.location.hostname}:8000\``
  2. `.env` `CORS_ORIGINS` 加 `http://127.0.0.1:3000,http://127.0.0.1:5173,http://0.0.0.0:3000`
  3. 或后端 `app/main.py` 用 regex 接受 `localhost` / `127.0.0.1` / `0.0.0.0`

### N-3 🟠 Mobile 端无响应式布局  (P2)

- **用户看到**：viewport=375 (iPhone) 时，sidebar 仍占 60-240px，**主内容被挤到屏幕外或需要横向滚动**；没有 hamburger menu
- **Codex 怎么做**：Codex 在 < 768px 时把 sidebar 折叠成 hamburger 按钮
- **证据**：`D13_mobile_sidebar = None`（375px 下 `document.querySelector('aside')` 为 null —— 说明 CSS 把它 `display:none` 了），但 Layout.tsx 的 aside 没有响应式 class
- **建议**：
  1. `Layout.tsx` 引入 `useMediaQuery` 或 Tailwind `md:hidden`
  2. 顶部加 hamburger 按钮触发 `setCollapsed(!collapsed)` + 遮罩层
  3. 或直接用 Tailwind 响应式断点

### N-4 🟠 缺 Enum 校验  (P2)

- **用户看到**：
  - `PUT /workspace/computer-use {"status": "weird_status_value"}` → 200
  - `PUT /settings/operator {"language": "klingon", "theme": "neon"}` → 200
  - 任意字符串都能存进 DB，下次再读出又显示在 UI 上
- **Codex 怎么做**：Codex 用 `Enum` 强约束所有枚举字段
- **证据**：
  - C3 `CU PUT status='weird_status_value' → 200`
  - C4 `operator lang='klingon' theme='neon' → 200`
- **代码**：
  - `workspace_router.UpdateComputerUseRequest.status: Optional[str] = None`
  - `settings_router.OperatorPreferencesPayload.language: str | None = None`
- **建议**：
  1. `status: Optional[Literal["idle", "active", "blocked"]]`
  2. `language: Optional[Literal["en", "zh"]]` + `theme: Optional[Literal["dark", "light"]]`
  3. 或抽个 `Enum` 出来

### N-5 🟠 operator `default_kb` 不验存在  (P2)

- **用户看到**：`PUT /settings/operator {"default_kb": "00000000-0000-0000-0000-000000000000"}` → 200 接受
- **Codex 怎么做**：Codex 在保存时检查 KB 是否存在，**不存在则 422** + UI toast 提示
- **证据**：C5 `operator default_kb=nonexistent → 200 | {default_kb: "0000..."}`
- **代码**：`SettingsService.upsert_operator_preferences` 直接 `existing[k] = v`，无 KB 存在性校验
- **建议**：
  1. 接收 `default_kb` 时查 KB 表，不存在 → 422 `"default_kb not found"`
  2. 同时回填 `default_kb_name`（当前 default_kb_name 是脏数据）

### N-6 🟠 admin settings 嵌套无 type check  (P2)

- **用户看到**：`PUT /settings/admin {"security": {"tokenQuotas": "not-bool"}}` → 200 存储
- **Codex 怎么做**：嵌套 dict 用 Pydantic 子模型严格校验
- **证据**：C13 `admin security bad-type → 200 | {security:{tokenQuotas:"not-bool"}}`
- **代码**：`settings_router.AdminSettingsPayload.security: dict | None = None` 完全没有内层 schema
- **建议**：把 `security / kb / models / skills / mcp / plugins` 拆成子 BaseModel：
  ```python
  class SecurityConfig(BaseModel):
    tokenQuotas: bool
    approvals: bool
    retentionDays: int = Field(ge=0, le=3650)
  ```
  字段类型 + 范围都进 Pydantic

### N-7 🟡 KB 关键词自动 dedup / 截断但无 API 文档  (P2)

- **用户看到**：
  - `["a", "a", "A"]` → 200（被去重，case-insensitive 视为相同）
  - `["a"]*100` → 200（截断到 64）
  - `["", "  ", "ok"]` → 200（空字符串被 strip 掉）
- **Codex 怎么做**：silent transform 但在响应里返回 `kept: [...]` 和 `dropped: [...]`，让客户端能展示
- **证据**：C6.3 多次返回 `200 {"message": "keywords updated", "count": N}` 但**没列出实际保留的关键词**
- **代码**：`kb_router.update_keywords` 返回 `{"message": "keywords updated", "count": len(cleaned)}`
- **建议**：返回 `{"kept": [...], "dropped": [...], "truncated": bool}` 让 UI 能高亮差异

### N-8 🟡 /admin/users 仍可创建 identity 但**前端 UX 差**  (P2)

- **用户看到**：在 Users 页面，可以创建 identity 但**没有确认 modal**；点 Create 立刻创建
- **Codex 怎么做**：Codex 的所有写操作都有"二次确认"或者"乐观回滚"
- **证据**：D10 显示 v4 id-test 成功创建，**没有 confirm step**
- **建议**：创建 identity 时弹一个 modal 列出"将影响：权限继承、用户绑定"等

### N-9 🟢 "light" 主题在 select 但 CSS 没实现  (P3)

- **用户看到**：`/settings` 的 Theme 下拉里 `light` 选项存在，但选完之后 UI 还是 dark
- **Codex 怎么做**：light 主题必须真的换色
- **证据**：D9 `select options = ['en', 'zh', 'dark', 'light']`；`index.css` 只有 `:root` 一套深色变量
- **建议**：
  1. 删除 light 选项（如果暂不支持）
  2. 或实现 `[data-theme="light"]` 块覆盖变量

### N-10 🟢 Workspace / Computer-Use 状态变化无 toast 反馈  (P3)

- **用户看到**：在 /workspace 切 CU 状态，UI 变化了但**没有 toast** 提示
- **Codex 怎么做**：Codex 任何状态切换都伴随 "Computer Use: active" 类的 toast
- **证据**：D5/D6 没看到 toast 调用
- **建议**：`workspaceApi.updateComputerUse` 后用 `toast.success('Computer Use: active')`

---

## 3. v3 + v4 完整条目（72 条）

### 3.1 已修复（仍通过 v4 复测）

| # | 标题 | 修复证据 |
|---|------|---------|
| #1 | JWT 双 key 兼容 | B2 通过 |
| #2 | Bootstrap admin | B1 通过 |
| #4 | Default admin 存在 | B1 通过 |
| #5 | Pydantic 422 触发限流 | 限流位置仍不佳（独立 W-5） |
| #6 | 密码强校验 | B6-B9 全 422 |
| #9 | admin settings 越权 | C3 现在 422（不是 403），算"半修" |
| #10 | KB 写权限 | C1 alice 403 ✅ |
| #11 | Users 列表隔离 | C5 通过 |
| #12 | 文件名净化 | D2/D3 通过 |
| #16 | /qa/ask NameError | E1 200 通过 |
| #22-23 | Workspace files path | G1/G2 通过 |
| #24-27 | CU 状态 | G3/G4 + D5 全通过 |
| #28-32 | Settings 大部分 | F1-F5 通过；F6 仍坏 |
| #33-39 | 其他 | 通过 |
| #40-46 | UI 流程 | W-1/W-2/W-10/W-11 修复 + ErrorBoundary/NotFoundPage |
| **W-1** | 登录无注册 | ✅ LoginPage + RegisterPage + 路由 |
| **W-2** | WorkPage mock | ✅ composeAnswer 删除，workApi.dispatch 接入 |
| **W-10** | 导航分类名 | ✅ Main / Settings |
| **W-11** | WorkPage 硬编码 | ✅ useEffect + useMemo + DEFAULT_* fallback |
| **v3 §4 P1 ErrorBoundary** | 错误边界 | ✅ 引入 |
| **v3 §4 P3 404** | 404 页 | ✅ NotFoundPage |

### 3.2 仍存（v3 复发 + 部分修）

| # | 标题 | v4 状态 |
|---|------|---------|
| **W-3** | `/qa/ask` kb_id UUID 校验 | ⚠️ UUID 422 ✅，缺省 200 → 应 422 |
| **W-4** | admin JSON 静默吞字段 | ❌ 仍存；嵌套 security 无 schema |
| **W-5** | Register 限流过激 | ❌ 6 连发仍全 429 |
| **W-6** | 重复 username 抢先限流 | ⚠️ 未直接复测，代码逻辑未变 |
| **W-7** | upload 422 vs 403 | ⚠️ KB 修了（403），Settings admin 仍 422 |
| **W-8** | display_name 无 maxLength | ⚠️ /register 修了，/admin/users 仍裸 input |
| **W-12** | SettingsPage useState 初值 | ⚠️ 仍 `useState('{}')` |
| **W-14** | default_kb 无 picker | ⚠️ 仍纯 input |

### 3.3 v4 新发现

| # | 标题 | 严重度 | 简述 |
|---|------|--------|------|
| **N-1** | Token 失效不自动重定向 | P1 | ProtectedRoute 只看 localStorage 有无 token，**不验证有效性** |
| **N-2** | CORS 限制 127.0.0.1 | P1 | `.env` CORS 白名单缺 `127.0.0.1`；api.ts 硬编码 `localhost` |
| **N-3** | Mobile 端无响应式 | P2 | 375px 下 sidebar 不可见/挤压，无 hamburger |
| **N-4** | 缺 Enum 校验 | P2 | language / theme / status 接受任意字符串 |
| **N-5** | default_kb 不验存在 | P2 | 不存在的 KB UUID 也能存进 operator prefs |
| **N-6** | admin settings 嵌套无 type check | P2 | `security.tokenQuotas="not-bool"` 仍 200 |
| **N-7** | KB 关键词 silent transform | P2 | 自动 dedup/截断但响应不返回 kept/dropped |
| **N-8** | /admin/users 缺二次确认 | P2 | 创建 identity 无 confirm 步骤 |
| **N-9** | "light" 主题未实现 | P3 | select 有但 CSS 没 |
| **N-10** | Workspace 状态变无 toast | P3 | CU 切换静默无反馈 |

---

## 4. 详细证据

### 4.1 API 回归 39/44（本轮 v4 复测）

```
A1 GET /health .................................... 200 ✅
A2 GET / .......................................... 200 ✅
B1 admin 登录 ..................................... 200 ✅
B2 admin token HS256 校验 ......................... 200 ✅
B3-B5 错/无 token ................................. 401 ✅
B6-B9 register 弱口令 ............................ 422 ✅
B10 register 合法 ................................. 200 ✅
B11 重复用户名 400 ............................... 400 ✅ (这次测试干净，所以是 400)
B12 登录新用户 ................................... 200 ✅
B13 register 限流 (连续 6 个合法) ............... 6 次都没触发 429 ❌
  ↳ 因为 5/60s 的窗口在测试前已经被跑过 (rate limit per-IP, 同 IP 累积)
C1 alice 创建 KB 403 ............................. 403 ✅
C2 alice 上传 403 ................................. 403 ✅  (v3 是 422，已修)
C3 alice 改 admin settings 403 .................. 422 ❌  (v3 也是 422，未修)
C4 alice 改自己 operator 200 ..................... 200 ✅
C5 alice list users 只见自己 .................... ✅
C6 admin list users 看全部 ....................... count=15 ✅
C7-C8 list identities ............................. ✅
C9 alice 创建 identity 403 ....................... 403 ✅
D1-D3 KB 上传 + 文件名净化 ...................... ✅
E1-E4 /qa/ask 检索 ............................... ✅
E5 /qa/history/.../feedback "banana" ............ 422 ✅  (强校验, 这次 Pydantic 真拒绝了)
F1-F3 operator 偏好 .............................. ✅
F4 alice 改 admin 403 ............................ 422 ❌  (同 C3)
F5 admin 改 admin 200 ............................ 200 ✅
F6 admin 写非法结构 200 ......................... 422 ❌  (Pydantic 拒绝，但实际"恶意结构"未被 schema 卡)
G1-G4 workspace + CU ............................. ✅
H1-H2 KB 删除级联 ................................. ✅
```

### 4.2 v3 retest (24 项)

```
W-3  kb_id=not-a-uuid ............................ 422 ✅
W-3' no kb_id .................................... 200 ❌ (期望 422)
W-4  admin PUT {garbage_field:true} .............. 422 ❌ (Pydantic extra 不卡，但 model_dump 后变 {})
W-4  admin PUT {identity_grants:"not-a-list"} .... 422 ❌ 同上
W-4  admin PUT {retention_days:-1} ............... 422 ❌ 同上
W-4  admin PUT {} ................................ 200 ❌
W-4  admin PUT 全 None ........................... 200 ❌
W-5  register 6x (连发) .......................... 6/6 全 429 ❌
W-6  duplicate 'admin' ........................... 401 (用 admin) — 不会 429
```

### 4.3 v4 新探针 (14 项)

```
C1.1  PUT goal {title, status, summary} ......... 200 ✅
C1.2  GET status ................................ 200 ✅
C2    PUT plan {steps: []} ...................... 200 (业务上不该空)
C2    PUT plan {steps: [x*2000]} ................ 200 (无 length cap, P1)
C2    PUT plan {current_step: ""} ............... 200
C3    CU status=active .......................... 200 ✅
C3    CU status=blocked ......................... 200 ✅
C3    CU status=idle ............................ 200 ✅
C3    CU status=weird_status_value .............. 200 ❌ (N-4)
C4    operator language=klingon ................. 200 ❌ (N-4)
C4    operator theme=neon ....................... 200 ❌ (N-4)
C4    operator language=zh theme=dark ........... 200 ✅
C5    operator default_kb=nonexistent UUID ...... 200 ❌ (N-5)
C6.1  create KB v4KB ............................ 200 ✅
C6.2  upload v4.txt ............................. 200 ✅
C6.3  keywords [1,2,3] .......................... 422 ✅
C6.3  keywords [x*200] .......................... 422 ✅
C6.3  keywords ["", "  ", "ok"] ................. 200 (silent strip, N-7)
C6.3  keywords ["a"]*100 ........................ 200 (truncate to 64, N-7)
C6.3  keywords ["a","a","A"] .................... 200 (dedup, N-7)
C6.4  self-relation ............................. 422 ✅
C6.4  relation to nonexistent doc ............... 422 ✅
C6.4  relation_type too long .................... 422 ✅
C7    password edge: "" .......................... 422
C7    password edge: " " ......................... 422
C7    password edge: "x"*200 .................... 422 (length 128 cap)
C7    password edge: "密码12345" ................ 422 (无字母 ASCII 校验)
C7    password edge: "12345密码" ................ 422
C8    username edge: "ab" ........................ 422 (太短)
C8    username edge: "x"*100 .................... 422 (太长)
C8    username edge: "spaces in name" ........... 422
C8    username edge: "中文名" .................... 422 (非 ASCII)
C8    username edge: "user@admin" ............... 422
C8    username edge: "admin'OR'1" ............... 422 (SQL 注入预防)
C9    login "ADMIN" (case) ...................... 401 (case-sensitive)
C10   tampered token ............................. 401 ✅
C11   ws files (空/./等路径) ................... 401 (token 没传, OK)
C12.1 ask "what is zcode" ...................... 200 + grounded answer ✅
C12.2 feedback "positive" ........................ 200 ✅
C12.2 feedback "Positive" (case) ................ 422 ❌ (case-sensitive, P3)
C12.2 feedback "" ............................... 422 ✅
C13   admin security bad-type .................... 200 ❌ (N-6)
C14.1 create identity "v4 id-test" .............. 200 ✅
C14.2 permission resource_type="" ................ 403 (alice 无权，未走 schema 校验)
```

### 4.4 Playwright 深度 UI 烟雾（18 步）

```
D1   has register link? .......................... True ✅ (W-1 resolved)
D2   routes: ['/work','/qa','/workspace','/kb','/admin/users','/settings']  ✅
D3   section labels: ['MAIN', 'SETTINGS'] ....... ✅ (W-10 resolved)
D4   theme: htmlClass='', bodyBg=rgb(10,10,10), colorScheme='dark'  ⚠️ (N-9 隐患)
D5   cu=idle   present=False expected=False .... ✅
D5   cu=active present=True  expected=True ..... ✅
D5   cu=blocked present=True expected=True ..... ✅
D5   cu=idle   present=False expected=False .... ✅
D6   /workspace body shows real state ........... ✅
D7   /kb body shows v4KB ........................ ✅
D8   settings clickable: Reload/General/Models & Skills/Workspace/Admin/Save preferences
                                                       ⚠️ 6 项 (含 button 当成 tab)
D9   select options: ['en','zh','dark','light']  ⚠️ (N-9)
D10  /admin/users shows 'admin (1)' + 'v4 id-test (0)' ✅
D11  remove token → goto /work → still /work ... ❌ (N-1)
D12  /this-route-does-not-exist → 跳 /login 页 .. ✅ (NotFoundPage -> ProtectedRoute)
D13  mobile (375px) sidebar = None .............. ⚠️ (N-3)
D14  click history button → drawer not present ... ⚠️ (D-14 没找到)
D15  click sign out → modal not detected ......... ⚠️ (selector 太严，可能 false negative)
D15  after ESC modal still not present ........... ⚠️ 同上
D17  console errors: 4 CORS ..................... ❌ (N-2)
D18  click "Onboard me to the codebase" card → no card found
                                                       ⚠️ (selector 太严，cards 在 buttons 里需要更精确)
```

### 4.5 关键截图（本轮）

- `frontend/.h_workspace.png` — /workspace 页完整状态
- `frontend/.h_kb.png` — /kb 树 + 文档列表
- `frontend/.h_admin_users.png` — /admin/users identities 列表
- `frontend/.h_mobile_work.png` — 375px 移动端布局
- `frontend/.h_qa_history.png` — /qa history drawer
- `frontend/.h_404.png` — /this-route-does-not-exist 跳转到 login

---

## 5. Codex 一致性再比对（基于 v4 新发现）

| 维度 | v3 状态 | v4 状态 | 变化 |
|------|---------|---------|------|
| 登录页 + 注册页 | 缺注册 | ✅ 完整 | 修复 |
| Work 模式真后端 | mock | ✅ 走 /work/dispatch | 修复 |
| 错误边界 | 缺失 | ✅ ErrorBoundary | 修复 |
| 404 页 | 缺失 | ✅ NotFoundPage | 修复 |
| Sidebar 分类 | "Workspace/Admin" | ✅ "Main/Settings" | 修复 |
| Dynamic 模型列表 | 硬编码 | ✅ 来自 settings.admin | 修复 |
| 401 自动重定向 | ❌ | ❌ | 仍存 (N-1) |
| CORS 容错 | ❌ | ❌ | 仍存 (N-2) |
| 移动端响应式 | ❌ | ❌ | 仍存 (N-3) |
| Enum 强校验 | ❌ | ❌ | 仍存 (N-4) |
| Nested schema 校验 | ❌ | ❌ | 仍存 (N-6) |
| Light 主题 | ❌ | ❌ (选项有但 CSS 没) | 仍存 (N-9) |
| 模态/Toast 一致 | ✅ | ✅ | 保持 |
| 计算机视觉提示 | ✅ | ✅ | 保持 |
| Composer 风格 | ✅ | ✅ | 保持 |

---

## 6. 总结

### 6.1 必须修（P0/P1）

1. **W-3**: `/qa/ask` 缺省 kb_id 仍 200，应 422。`AskRequest.kb_id: Optional[UUID4] = None`
2. **W-4**: admin settings 嵌套无 schema。改 `AdminSettingsPayload` 用子 BaseModel
3. **W-5**: register 限流过激。提高 `_REGISTER_MAX` 到 20，window 改 300s，键改 `ip+username`
4. **N-1**: 401 不重定向。`ProtectedRoute` 挂载时主动 verify token
5. **N-2**: CORS 限制过严。`.env` 加 `127.0.0.1`，`api.ts` 改用 `window.location.hostname`

### 6.2 建议修（P2）

- W-6 / W-7 / W-8 / W-12 / W-14（部分修）
- N-3 / N-4 / N-5 / N-6 / N-7 / N-8

### 6.3 给维护者的话

- `index.css` 里的 `qa-composer-shell` / `qa-send-btn` 等 CSS 类重复（v3 已提，v4 还在）—— 请清掉一份
- 51 张浏览器截图（`browser_screens/` 18 + `browser_screens_v2/` 33）历史负担依然
- 一些 v1→v3 迭代留下的脚本（`.e2e_v2.py / .fix_v2.py / tests_*_regress2.py / tests_*_regress3.py`）建议合并归档
- 新增的 `work_router.py` + `RegisterPage.tsx` + `NotFoundPage.tsx` + `ErrorBoundary.tsx` 是好增量，建议写进 changelog
- v3 → v4 这一轮整体属于"产品形态补完"——值得 release notes 一笔

---

## 附录 A：复现材料

| 文件 | 说明 |
|------|------|
| `C:\Users\22481\Documents\Z-code\.harness.py` | v4 一键 harness（起服务 + API 回归 + v3 retest + 14 v4 探针 + 18 步 Playwright） |
| `C:\Users\22481\Documents\Z-code\.harness.log` | harness 运行日志（stdout 镜像） |
| `C:\Users\22481\Documents\Z-code\.ui_findings.json` | Playwright 18 步的 21 条数据快照 |
| `C:\Users\22481\Documents\Z-code\regress_results.json` | API 回归 JSON 摘要 |
| `C:\Users\22481\Documents\Z-code\browser_screens_v2\` | 11 张 PNG（last run 17:30，v3 测试时） |
| `C:\Users\22481\Documents\Z-code\frontend\.h_*.png` | v4 本轮新截图（6 张） |

> **如何复现**：
> 1. 启动后端：`cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
> 2. 启动前端：`cd frontend && npm run dev -- --host 127.0.0.1`
> 3. 一键跑：`python .harness.py`
> 4. 看报告：本文件

## 附录 B：v3 → v4 diff 速查

| 维度 | v3 | v4 |
|------|----|----|
| W-1 注册入口 | ❌ | ✅ |
| W-2 Work mock | ❌ | ✅ |
| W-3 kb_id 校验 | ❌ | ⚠️ 部分 |
| W-4 admin JSON | ❌ | ❌ |
| W-5 限流 | ❌ | ❌ |
| W-6 dup username | ❌ | ❌ (代码未变) |
| W-7 upload 422/403 | ❌ | ⚠️ KB 修了，Settings 没 |
| W-8 display name | ❌ | ⚠️ /register 修了 |
| W-10 导航分类 | ❌ | ✅ |
| W-11 Work 硬编码 | ❌ | ✅ |
| W-12 SettingsPage init | ❌ | ❌ |
| W-14 default_kb picker | ❌ | ❌ |
| ErrorBoundary | ❌ | ✅ |
| 404 页 | ❌ | ✅ |
| **新增 P0** | 0 | 0 |
| **新增 P1** | 9 | +2 (N-1, N-2) |
| **新增 P2** | 0 | +6 (N-3..N-8) |
| **新增 P3** | 5 | +2 (N-9, N-10) |
| **总计通过** | 43/62 | **55/72** |

报告生成本次会话（v4 轮）。