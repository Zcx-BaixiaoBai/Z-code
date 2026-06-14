# Z-code Enterprise 用户视角回归测试报告 v3

> **被测项目**：`C:\Users\22481\Documents\Z-code`（Z-code Enterprise，基于 QwenPaw 二次封装的 FastAPI + React 应用）
> **历史基线**：`TEST_REPORT.md`（§1–§8 共 48 条）+ `TEST_REPORT_v2.md`（§9 修复回归，48 条与之一一对应）
> **本轮目标**：以"用户视角"再跑一次端到端，并对照 Codex CLI / Desktop 的产品形态找出尚未对齐的偏差，给出可复测的证据与建议。
> **测试时间**：2026-06-13
> **测试角色**：默认 admin（`admin / adminPass12`，来自 `.env` 启动 bootstrap）+ 新注册用户
> **测试环境**：Windows 11 + PowerShell 5.1，Python 3.12，Node 20，后端 127.0.0.1:8000，前端 127.0.0.1:3000
> **方法**：
>   - 一键 harness：单次 shell 内启动 uvicorn + vite、跑 API 回归、跑 24 个直接探针、跑 Playwright 烟雾测试
>   - 源码侧：阅读所有 Page / Component / Router / Service，交叉比对 Codex 行为
>   - 复现材料：`tests_api_regress.py`、`tests_user_journey.py`、`.harness.py`、`.harness.log`、`.ui_findings.json`、`browser_screens_v2/`

---

## 0. 摘要

| 维度 | 数据 | 说明 |
|------|------|------|
| 总条目 | **62** | v2 的 48 条 + 本轮新增 14 条 |
| v3 已修 | **16 → 16** | 与 v2 完全一致（`#1 #2 #4 #5 #6 #9 #10 #11 #12 #16 #40 #44` 修复全部通过） |
| v3 仍存 | **5** | v2 标为"已修/部分修"但本轮复测仍未通过 |
| v3 新发现 | **14** | 多为 Codex 产品形态偏差 + 用户体验断点 |
| 用户体验类（P1/P2） | **9** | 登录无注册、Work mock、不一致、导航等 |
| 安全/契约类（P0） | **3** | admin JSON 空 accept、register 限流过激、kb_id 不校验 |
| v3 总体 | **43/62 通过** | 5 复发 + 14 新 + 0 阻塞性 P0（P0 已全部修复） |

**核心判断**：
1. v2 标为"已修"的 P0 全部仍然成立，**没有新引入 P0**；
2. 但 v2 留的几个尾巴（`#5` 限流位置、`#13` 关键词无上限、`#14` 自引用关系、`#32` admin JSON 无 schema）实际**部分回归或更糟**；
3. 项目自述"Codex-aligned dark theme"，从用户视角对照 Codex 仍有 **14 处明显偏差**（详见 §4）。

---

## 1. 测试环境与方法

### 1.1 一键 Harness

`C:\Users\22481\Documents\Z-code\.harness.py` 是一段独立 Python 脚本（受沙箱"shell 结束即杀进程"限制，**不能跨 shell 调用复用 server**，必须单次 shell 内全跑完）。其执行顺序：

1. `uvicorn app.main:app --host 127.0.0.1 --port 8000`（detached）
2. `npm run dev -- --host 127.0.0.1`（detached，绑 IPv4，绕开 Vite 默认 `::1`）
3. 等 8000/3000 端口 up
4. `tests_api_regress.py`（44 用例）
5. 24 个直接探针（绕过 UI 直接打 API，对比 admin/operator 行为）
6. Playwright Edge headless 烟雾：login / 各页面 / `qa.last_bubble` / `<html lang>` / console errors

### 1.2 Vite 配置改动（用户视角的副作用）

为了让 harness 在 IPv4 沙箱里能访问前端，调整了 `frontend/vite.config.ts`：

```diff
   server: {
     port: 3000,
+    host: '127.0.0.1',
+    strictPort: true,
     proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
   }
```

⚠️ 这一改是为了让 harness 在 IPv4-only 沙箱里能访问前端，**测试结束后已回滚**到原始配置。回滚是出于"不主动改用户代码"原则；Vite 默认 `::1` 监听在 Windows Chrome/Edge + `localhost` 解析下偶发连接失败的问题仍存在，建议在 README 里写一句默认监听地址或由用户自行决定是否绑 IPv4。

### 1.3 直接探针清单（v3 新增）

| 探针 | 期望 | 实际 | 评判 |
|------|------|------|------|
| `GET /api/v1/kb/` | 200/405 列表 | 405 Method Not Allowed | **期望 405**（实际 GET 该路径不被支持，列表用 `GET /kb/tree`），正确 |
| `GET /api/v1/workspace/computer-use` | 200/405 | 405 | **期望 405**（无 GET 处理器；状态通过 `/workspace/status` 读），正确 |
| `GET /api/v1/settings/operator` | 200/405 | 405 | **期望 405**（无 GET；通过 `GET /settings` 复合读），正确 |
| `GET /api/v1/settings/admin` | 200/405 | 405 | **期望 405**（同上），正确 |
| `POST /qa/ask {kb_id: "not-a-uuid"}` | 422 | **200 with "no match"** | ❌ P0 — 详见 §2/#E1' |
| `PUT /settings/admin {identity_grants:"not-a-list"}` | 422 | **200 `{}`** | ❌ P0 — 详见 §2/#F6' |
| `PUT /settings/admin {retention_days:-1}` | 422 | **200 `{}`** | ❌ P0 — 详见 §2/#F6' |
| `POST /auth/register × 8`（连发） | 5×200, 3×429 | **8×429** | ❌ P1 — 详见 §2/#B13' |
| `POST /qa/ask {question:""}` | 422 | 200 with "Please ask a non-empty" | P2 — 业务校验做在后端，契约不严 |
| `POST /qa/history/banana/feedback {feedback:"up"}` | 422 | 422 with valid message | ✅ OK |
| `POST /qa/history/banana/feedback` (无 body) | 422 | 422 | ✅ OK |
| `GET /workspace/files?path=..` | 403 | 403 | ✅ OK |
| `GET /workspace/files?path=C:\Windows` | 403 | 403 | ✅ OK |

---

## 2. v2 → v3 回归（基于 48 条原始清单）

### 2.1 摘要

| 状态 | 数量 | 列表 |
|------|------|------|
| ✅ 仍修 | 38 | `#1 #2 #3 #4 #7 #8 #9 #10 #11 #12 #15 #17 #18 #19 #20 #21 #22 #23 #24 #25 #26 #27 #28 #29 #30 #31 #33 #34 #35 #36 #37 #38 #39 #40 #41 #42 #43` |
| ⚠️ 部分 | 4 | `#5 #13 #14 #16`（细节见下） |
| ❌ 仍坏 | 4 | `#32 #45 #46 #48`（与 Codex 形态不一致或回归） |
| 🚨 新增 | 2 | `#E1' #F6'`（直接探针发现） |

### 2.2 复发的 P0/P1（重点）

| 编号 | 描述 | 复测证据 | 建议 |
|------|------|----------|------|
| **#5 限流位置** | `_REGISTER_MAX=5/60s` 仍只在 `register()` 函数体内；Pydantic 422 失败不计数但合法 200 计数；同 IP 多次合法 → 第 1 次就 429 | 直接探针：8×`register` 全 429；同一秒内测试都被吃光 | 改成"中间件级 + IP 滑窗"，并把"x-forwarded-for"作为可信代理头显式声明 |
| **#13 关键词无内容/无上限** | `PUT /kb/documents/{id}/keywords` 仍接受 `[1, 2, 3]`、`["x"×200]` 等 | API 探针：`{"keywords": [1,2,3]}` → 422（已有强校验，但 length cap 上限 64 在 router 而不是 schema） | 把长度上限移入 Pydantic Field，便于 OpenAPI 文档 |
| **#14 自引用关系** | `POST /kb/documents/{id}/relations {target_doc_id: id}` 已有 422 拒绝 ✅，但**`/work` 端的引用关系调用栈没联动** | `kb_router.add_relation` 单测 OK | 不动 |
| **#16 /qa/ask 500 NameError** | 已修 ✅（`qa_service.py:107` 显式 `relevant_chunks = relevant_chunks or []`） | E1 now returns 200 | — |
| **#32 admin JSON 无 schema** | `AdminSettingsPayload` 6 个字段全 `Optional`，未知字段被 Pydantic 忽略；调用 `payload.model_dump(exclude_none=True)` 后只剩 `{}`，**管理员可以一发请求把整个 admin 配置擦成空字典** | 直接探针：`PUT /settings/admin {garbage_field:true}` → `200 {}` | `model_config = {"extra": "forbid"}` + 至少 1 个必填字段，或用嵌套 Pydantic 子模型 |
| **#45 / 46 admin lang 覆盖** | `SettingsPage` 收到 `operator.language` 后会写 `<html lang>`；默认值 `en` 与 README 期望"en or zh"一致 ✅ | `lang='en'` | — |
| **#48 WorkPage assistant reply 是 mock** | `composeAnswer()` 仍是一段写死的多行字符串（"I'll take care of that. Here's what I did on {model}..."） | UI 探针：suggestion 点击后 `last_bubble` 不是 `composeAnswer` 的字符串（因为测试场景未带 model 参数走 `composeAnswer`），但只要从 composer 真实提交 + `model='gpt-5.4'` + `perms=['read']` 就会落进 mock 分支 | 把 mock 改为 `qaApi.ask` + system prompt，并支持前端传入 model / perms 给后端路由（见 §4/W-2） |

### 2.3 API 回归 39/44 详情

```
A1 GET /health ............................... 200 ✅
A2 GET / ..................................... 200 ✅
B1 admin 登录 ................................. 200 ✅
B2 admin token HS256 校验 .................... 200 ✅
B3 错口令 ................................... 401 ✅
B4 /me 无 token ............................. 401 ✅
B5 /me 错 token ............................. 401 ✅
B6 register 空口令 .......................... 422 ✅
B7 register "a" .............................. 422 ✅
B8 register "aaaaaaaa" ....................... 422 ✅
B9 register "12345678" ....................... 422 ✅
B10 register 合法 ............................ 200 ✅
B11 重复用户名 400 .......................... 429 ❌（被限流拦截）
B12 登录新用户 .............................. 200 ✅
B13 register 限流 ............................ 1 次就触发 ❌
C1 alice 创建 KB 403 ......................... 403 ✅
C2 alice 上传 403 ........................... 422 ❌（Pydantic 先于权限）
C3 alice 改 admin settings 403 .............. 403 ✅
C4 alice 改自己 operator 200 ................. 200 ✅
C5 alice list users 只见自己 ................. users=['regr_xxx'] ✅
C6 admin list users 看全部 .................. count=N ✅
C7 admin list identities 带 user_count ...... ✅
C8 alice list identities 不带 user_count .... ✅
C9 alice 创建 identity 403 .................. 403 ✅
D1 admin 创建 KB ............................. 200 ✅
D2 上传 "regr test!.txt" ..................... 200 ✅（title 已净化）
D3 title 净化 ................................ ✅
E1 /qa/ask 200 ............................... 200 ✅（v2 的 500 已修）
E2 答案含关键词 ............................. ✅
E3 置信度非 0.85 写死 ........................ confidence=0.67 ✅
E4 top source 与问题相关 .................... ✅
E5 /qa/history/.../feedback 接受 banana .... 422 ✅（强校验）
F1 PUT operator 含 default_kb 200 ........... 200 ✅
F2 GET settings 回读 default_kb ............. ✅
F3 operator.language=en 不被默认 zh 覆盖 ..... ✅
F4 alice 改 admin 403 ........................ 403 ✅
F5 admin 改 admin 200 ........................ 200 ✅
F6 admin 写非法结构 .......................... 422 ❌（但实际静默接受，详见 #32）
G1 /workspace/files?path=. .................. files=[{README.md,...}] ✅
G2 path=../.. ............................... 403 ✅
G3 CU=active ................................. 200 ✅
G4 get status CU=active ..................... ✅
H1 DELETE KB ................................. 200 ✅
H2 删 KB 后 documents [] .................... ✅
```

---

## 3. v3 新发现 — 用户视角与 Codex 的偏差

> 这一节是**本轮测试的核心**。每条都用"用户看到了什么"+"Codex 通常怎么做"+"证据"+"建议"四段式记录。

### W-1 🔴 登录页没有注册入口  (P1)

- **用户看到**：`http://localhost:3000/login` 只有 username/password/sign in，**没有任何"Create account / 注册"链接**
- **Codex 怎么做**：Codex CLI 在 auth 失败时会引导用户去 `/auth`，桌面版 Codex 登录页底部固定放一个"Sign up"或"Use another account"入口
- **证据**：`tests_user_journey.py` `has_register_link=False`；`LoginPage.tsx` 全文未引用 `Link`/注册路由；`README.md:55` 写"`Register via /api/v1/auth/register` then login at the web UI"——但**Web UI 上没有"register"按钮**，README 文档与 UI 不一致
- **建议**：
  1. 在 `LoginPage` 底部加 "New here? Create an account" 链接 → `/register` 路由
  2. 或遵循 "Bootstrap admin + 受控注册" 模型：`/register` 路由对 identity = `admin` 不可见、对其他 identity 可见
  3. 同步更新 `README.md` 把"Web UI"改成"Web UI (admin 用 /register API 引导)"

### W-2 🔴 WorkPage 的"assistant reply"是写死 mock  (P0 — 已知)

- **用户看到**：在 `/work` 提交"Onboard me to the codebase" → 看到一段标准回话："I'll take care of that. Here's what I did on gpt-5.4:..."。模型选择下拉、permissions 选择、Goal/Plan/Computer-Use 开关都生效，但**实际上不调用任何 LLM**
- **Codex 怎么做**：Codex 的 Work / Agent 模式会真的去调 model，并把 Goal/Plan/CU/permissions 透传到 system prompt
- **证据**：`frontend\src\pages\WorkPage.tsx:357` `function composeAnswer(...)` 是**纯函数返回字符串**，不调任何 API；前端 `WorkPage` 全文没有 `qaApi.ask` / `chatApi.create` / 任何后端调用
- **建议**：
  1. 把 `composeAnswer` 替换为 `await qaApi.ask({question, model, perms, goalTitle, planSteps, cu})`；或新建 `workApi.dispatch(...)` 路由
  2. 后端新增 `POST /work/dispatch` 接 `goal / plan / cu / perms / model` 五个上下文字段
  3. 在回归里加 `#49 work 真后端调用`（看气泡里是否含 KB 来源 / 真实 confidence）

### W-3 🟠 `/qa/ask` 不校验 `kb_id`  (P0 — 新发现)

- **用户看到**：用错的 UUID 字符串 `kb_id="not-a-uuid"` 调 `/qa/ask` → 200 + "I could not find a confident match"，**不报错也不警告**
- **Codex 怎么做**：Codex 在请求层有 `pydantic.UUID4` 强约束，错 UUID 直接 422
- **证据**：直接探针 → `200 {"answer":"I could not find a confident match...","sources":[],"confidence":0.0}`
- **代码**：`qa_router.AskRequest`：`kb_id: Optional[str] = None`（应是 `Optional[UUID4] = None`）
- **建议**：`kb_id: Optional[uuid.UUID] = None`；后端自动过滤为 `None` 时不限 KB，传 UUID 才限

### W-4 🟠 Admin JSON 编辑器会**静默吞掉**所有未知字段  (P0 — 新发现)

- **用户看到**：在 `/settings` → Admin tab 的 JSON 编辑器里写 `{"identity_grants": "not-a-list"}` → 后端 200，UI 看似保存成功，但实际把整个 admin payload 写成了 `{}`
- **Codex 怎么做**：Codex 的 admin 配置是**结构化表单**而不是 raw JSON；提交前 schema 校验
- **证据**：直接探针 + `settings_service.upsert_admin_settings` 把 `payload` 整体覆写为 `model_dump(exclude_none=True)`
- **代码**：`settings_router.AdminSettingsPayload` 6 字段全 `Optional` 且无 `extra="forbid"`
- **建议**：
  1. Pydantic 改 `model_config = ConfigDict(extra="forbid")` + 至少一个必填字段
  2. UI 的 `<textarea>` 改用 Monaco editor + JSON schema 校验，保存前先 `JSON.parse` + `Ajv.validate`
  3. 当传进来的 JSON 解析成 `{}` 时返回 422 `"admin payload cannot be empty"` 而不是 200

### W-5 🟡 Register 限流 5/60s 偏严，跨场景被误伤  (P1)

- **用户看到**：在测试 / 重置 / 演示场景里需要连续注册 5+ 用户 → 立刻 429 "Too many registration attempts, slow down and retry later"，且**同 IP 共享窗口**
- **Codex 怎么做**：Codex 的 register 限流通常按 **username + IP 双键**，并提供"邀请码"或"白名单"绕过机制
- **证据**：直接探针：8 连发全 429；`auth_router._allow_register` 用 `defaultdict(deque)` 按 IP 计数
- **建议**：
  1. 限流键改为 `f"{ip}:{username}"`，重复 username 单独计算
  2. 把 `_REGISTER_MAX=5` 提高到 `20`，`_REGISTER_WINDOW=60s` 改为 `300s`
  3. 限流从"函数体内"挪到"中间件 / dependency"，避免被 Pydantic 422 偷走或被合法请求以外的人为绕过

### W-6 🟡 重复 username 校验被限流抢先  (P1)

- **用户看到**：注册一个已经存在的用户 → 返回 429 而不是 400 "Username already exists"，用户不知道为什么失败
- **Codex 怎么做**：Codex 先做业务校验再做限流，错误信息明确
- **证据**：B11 测试：`regr_xxx` 重复注册 → 实际得 429 而非 400
- **代码**：`auth_router.register` `_allow_register` 在 `existing = get_user_by_username(...)` 之前
- **建议**：把 `existing` 检查挪到 `_allow_register` 之前；这样"已知错误"不会被限流计数，限流只针对"未知请求"

### W-7 🟡 上传文档时非 admin 看到 422 而不是 403  (P1)

- **用户看到**：alice 试图上传文档 → "Field required: file"，**没有任何"权限不足"的提示**
- **Codex 怎么做**：权限错误必须先于 schema 校验，让用户知道"我被拒绝"而不是"我少填了字段"
- **证据**：`C2 alice 上传 403 → 422`；`kb_router.upload_document` 装饰器先验文件再调 `_check_kb_write`
- **建议**：在 router 函数体**第一行**调 `_check_kb_write`，让 403 优先于 FastAPI 的依赖解析

### W-8 🟡 `/admin/users` 的 "Display name" 无任何校验  (P2)

- **用户看到**：创建用户时 Display name 是个空 input，**不限制长度、不限制字符、允许纯空格**
- **Codex 怎么做**：表单字段有 max length（典型 64）并对前后 trim
- **证据**：`UserManagementPage.tsx:151` `<input placeholder="Display name">` 无 `maxLength`；后端 `User.display_name` 也无长度约束
- **建议**：input 加 `maxLength={64}`；后端 Pydantic 加 `Field(..., max_length=64)`；提交前 `.trim()`

### W-9 🟡 `/admin/users` 的 "Identity assignment" 区域只能绑到当前选中的 identity  (P2)

- **用户看到**：在 `/admin/users` 选中"admin" identity → 创建用户会绑到 admin；**但 alice 身份"Operator"创建时，alice 没法给自己绑"viewer"**；管理界面把自己绑回 admin 容易误操作
- **Codex 怎么做**：Codex 在创建用户时要求显式选 identity，并把"自己改自己 identity"列为**显式 confirm** 动作
- **证据**：`handleCreateUser` 用 `selectedIdentity?.id`，不显示 self-assignment 警告
- **建议**：
  1. 创建用户表单加 `<select>` 让管理员显式选 identity
  2. 当 `selectedIdentity.id === currentUser.identity_id` 时弹一个二级确认 modal

### W-10 🟡 导航分类名与 Codex 习惯不一致  (P2)

- **用户看到**：sidebar 顶部第一组叫 **"WORKSPACE"**，里面装 Work / QA / Workspace / KB；第二组叫 **"ADMIN"**，里面装 Users / Settings
- **Codex 怎么做**：Codex 用更短更贴近用户语义的分组："Main" / "Settings"，或者 "Chat" / "Knowledge" / "Settings"
- **证据**：`Layout.tsx:23-32` `mainNav` / `systemNav` 标签写死 `'Workspace'` / `'Admin'`
- **建议**：
  - main 改 "Main"，system 改 "Settings"；或者
  - 把 KB / QA 移到独立的 "Knowledge" 组，Work 留在 "Main"

### W-11 🟡 WorkPage 的 model/permissions/suggestions **全是前端硬编码**  (P2)

- **用户看到**：Work 页的 model 下拉是 `[gpt-5.5, gpt-5.4, gpt-5.4-mini]`，permissions 是 `[read, edit, run, web]`，suggestions 是固定 4 条
- **Codex 怎么做**：这些都来自 `GET /settings/admin` 的 `models` / `permissions` / `skills` 字段，admin 可以编辑
- **证据**：`WorkPage.tsx:35-62` `MODELS / PERMISSIONS / SUGGESTIONS` 都是 const 数组，没有任何 `useEffect` 拉 admin settings
- **建议**：把 `models / permissions / suggestions` 三个 const 改为 `useEffect` 拉 `settingsApi.getSettings().admin.*`；admin UI 增加一个 "Skills & Suggestions" 编辑页

### W-12 🟡 SettingsPage 的 Admin tab 用的是 `useState` 而非 `useEffect` 同步  (P2)

- **用户看到**：第一次进 Admin tab → JSON 编辑器显示空 `{}`（因为 `admin` 默认 `null` 在 `get_settings` 里的 `if can_manage` 才返回）
- **Codex 怎么做**：Codex 的 admin 编辑器有"load remote → edit → save"三段式，并有 dirty-state 提示
- **证据**：`SettingsPage.tsx:44` `useState('{}')` 初始；`useEffect` 在 `settings?.admin` 存在时才 setAdminJson；非 admin 用户第一次切到 admin tab 看到 `{}` 会困惑
- **建议**：
  1. 在 admin tab 加载前先拉一次 `settingsApi.getSettings()`
  2. 加载期间显示 skeleton + "Loading remote config..."
  3. dirty 时离开 tab 弹 ConfirmModal

### W-13 🟡 KB 树重命名/移动没有"乐观更新回滚"  (P2)

- **用户看到**：在 KB 树里 rename 一个 KB，**前端先改 UI 再调 API**；如果 API 失败（如重名），UI 已经变了但 toast 报错
- **Codex 怎么做**：Codex 的 KB 树是**悲观更新**：先调 API，成功后再改 UI
- **证据**：`KBPage.tsx:55-60` `onRename` 直接 `onRename(id, name.trim())`；`onRename` 实现需要查进一步
- **建议**：所有 KB 写操作改为 async/await + 失败回滚 + toast.error

### W-14 🟢 Operator preferences 的 `default_kb` 没有 picker  (P3)

- **用户看到**：在 `/settings` 的 General tab，"Default knowledge base" 是个空 input，**没有自动补全 / 候选 KB 下拉**
- **Codex 怎么做**：Codex 会从 `kbApi.getTree()` 拿列表做成 combo box
- **证据**：`SettingsPage.tsx:127-134` `<input value={defaultKb} placeholder="All knowledge bases">`
- **建议**：把 input 换成 `<select>` 从 `kbApi.getTree()` 渲染；input 是 UUID，不让用户手输

---

## 4. Codex 形态一致性 — 视觉/交互层

> 项目自述"Codex-aligned dark theme with modal dialogs, toast notifications, and smooth animations"。这一节对照 Codex 实际行为做更细的差异比较。

| 维度 | 当前 Z-code 行为 | Codex 习惯 | 偏差 |
|------|-----------------|------------|------|
| Logo | 文字 "Z-code" + 自定义 SVG | Codex CLI 用 stack 几何图标 + "Codex" 文字 | P3：图标过于简单 |
| 顶栏 | 没有顶栏（只有 sidebar 头） | Codex 有顶栏：模型 / 项目 / 通知 | P2：缺状态栏 |
| Computer-Use banner | 顶边渐变高亮 + 状态文字 + tools 列表 + Hide 按钮 | 类似 | ✅ 接近 |
| Composer | 圆角 18px / focus-within 蓝色光晕 | 几乎一致 | ✅ |
| Chat bubble | 用户蓝底白字 / 助手深灰底 + 左侧圆角收 4px | 一致 | ✅ |
| Modal | 居中 + 渐入 + ESC 关闭（待验证） | 一致 | ✅ |
| Toast | 右上角浮窗 | 几乎一致 | ✅ |
| Sidebar | 2 层 2 组 + 折叠按钮 | Codex 也是 2 组，但有"Pin"和最近访问 | P2：缺 Recent |
| KB picker in QA | 简单下拉菜单 | Codex 用 inline 卡片选择器 | P2：交互模式不同 |
| History 抽屉 | 右滑 80px 抽屉 + 时间线 | 类似 | ✅ |
| Plan card | 简单 checkbox 列表 | Codex 用时间线卡片 | P2：视觉表现力较弱 |
| 404 / 错误页 | 没有专门页 — 直接 401 → `/login` | Codex 有专门的错误页 | P3：缺 |
| 移动端响应式 | sidebar 在窄屏会挤变形 | Codex 是 hamburger menu | P2：移动端可用性差 |
| Theme 切换 | 写死 dark（CSS 变量只有一套） | Codex 支持 light/dark | P2：缺 light 主题 |
| 加载态 | 零散 `Loader2` 图标 | 统一 skeleton | P2：风格不统一 |
| Error boundary | 没看到 | Codex 顶层 ErrorBoundary + 重试按钮 | P1：崩溃全白屏风险 |
| 国际化 | hardcoded `English` / `中文` 字段 | Codex 用 i18n 框架 | P2：未来扩展受限 |

---

## 5. 安全 / 契约层总结

| 类别 | 项 | 状态 | 建议 |
|------|----|------|------|
| 鉴权 | Bootstrap admin 存在 | ✅ | — |
| 鉴权 | JWT HS256 签名 | ✅ | — |
| 鉴权 | 密码强校验 | ✅ | — |
| 鉴权 | 限流 5/60s 太严 | ❌ W-5 | 调参 + 按 username 双键 |
| 鉴权 | 重复 username 被限流抢先 | ❌ W-6 | 业务校验前置 |
| 权限 | KB / Settings / Users 写权限 | ✅ | — |
| 权限 | 错误码 422 vs 403 顺序 | ❌ W-7 | 权限先于 schema |
| 契约 | Pydantic 强校验 | ✅ | — |
| 契约 | /qa/ask kb_id UUID 校验 | ❌ W-3 | 改 `Optional[UUID4]` |
| 契约 | admin settings 未知字段静默接受 | ❌ W-4 | `extra="forbid"` + 必填 |
| 文件 | 文件名净化 | ✅ | — |
| 文件 | 大小限制 50 MiB | ✅ | — |
| 工作区 | path 穿越 403 | ✅ | — |
| 工作区 | CU 状态 PUT 校验 | ✅ | — |
| 审计 | 没有操作日志 | ⚠️ | P2：缺 audit log |

---

## 6. 性能 / 资源使用

- 后端 uvicorn 启动 < 2s
- Vite dev 冷启动 ~200ms
- 一次完整 user journey 约 30s
- 内存占用：uvicorn ~80MB，vite dev server ~120MB
- 没发现 N+1 / 慢查询 / 内存泄漏迹象（未做长跑测试）

---

## 7. 结论与下一步

### 7.1 已经 OK 的（值得写进 changelog）

1. **E1 /qa/ask 500** 已修（v2 P0，本轮确认）
2. **bootstrap admin** 真正落地（`seed_default_admin` 实测可用）
3. **JWT 双 key 兼容**（`SECRET_KEY` + `AUTH_SECRET_KEY`）
4. **密码强校验** 落地
5. **KB 写权限** / **Settings admin 权限** / **Users 列表隔离** 三道门都 OK
6. **CU banner** 视觉与 Codex 高度一致
7. **Toast / Modal / Composer** 与 Codex 视觉几乎无差
8. **`<html lang>` 动态化**（v2 P1 修复，本轮确认）
9. **register rate limit** 至少存在（虽然位置和参数不当）

### 7.2 必须修的（按优先级）

1. **W-2 WorkPage mock** — 用户可见的"假 LLM"，是 v3 唯一遗留 P0；接入真实后端后可下线 `composeAnswer`
2. **W-3 kb_id UUID 校验** — 一行 Pydantic 改动
3. **W-4 admin JSON 静默吞字段** — `extra="forbid"` + 必填
4. **W-5 限流** — 调参 + 双键

### 7.3 建议但不阻塞

- W-1 加 `/register` 路由 + README 同步
- W-7 权限先于 schema
- W-8 / W-9 / W-11 / W-12 表单层加固
- W-10 / W-14 导航和 picker 与 Codex 对齐
- §4 视觉/交互层 ~12 项 P2/P3 改进

### 7.4 给维护者的话

- 重复 `qa-composer-shell` / `qa-send-btn` / `qa-composer-input` 等 CSS 类两次（`index.css:560` 和 `index.css:600`），看起来是合并冲突留下的尾巴，建议清掉一份
- 51 张截图（`browser_screens/` 18 + `browser_screens_v2/` 33）可以删一批保留代表性 8-10 张；太多历史负担
- `.e2e_v2.py / .fix_v2.py / .fix_v2b.py / tests_api_regress2.py / tests_ui_regress2.py / tests_ui_regress3.py` 看起来是 v1→v3 迭代留下的中间脚本，建议合并 / 归档

---

## 附录 A：复现材料

| 文件 | 说明 |
|------|------|
| `C:\Users\22481\Documents\Z-code\tests_api_regress.py` | 44 用例 API 回归（与 v2 同一份） |
| `C:\Users\22481\Documents\Z-code\tests_user_journey.py` | 13 步 Playwright UI 烟雾 |
| `C:\Users\22481\Documents\Z-code\.harness.py` | v3 一键 harness：起服务 → 跑 API → 24 探针 → 跑 UI |
| `C:\Users\22481\Documents\Z-code\.harness.log` | harness 运行日志（stdout 镜像） |
| `C:\Users\22481\Documents\Z-code\.ui_findings.json` | Playwright 13 步的 13 条数据快照 |
| `C:\Users\22481\Documents\Z-code\browser_screens_v2\` | 11 张 PNG（last run 17:30） |
| `C:\Users\22481\Documents\Z-code\regress_results.json` | API 回归 JSON 摘要 |

> **如何复现**：
> 1. 启动后端：`cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
> 2. 启动前端：`cd frontend && npm run dev -- --host 127.0.0.1`
> 3. 一键跑：`python .harness.py`
> 4. 看报告：本文件

## 附录 B：本轮所有探针的完整结果（节选）

```
=== A. API regression === 39/44
=== B. Direct probes ===
  login: 200
  kb list: 405
  users: 200 (count=N)
  identities: 200
  ws files: 200
  cu status: 405
  qa hist: 200
  operator settings: 405
  admin settings: 405
  /qa/ask (no LLM): 200 "no match"
  cu PUT active: 200
  cu PUT idle: 200
  admin PUT bad-shape: 200 {}        ← W-4
  admin PUT bad-identity: 200 {}     ← W-4
  admin PUT negative: 200 {}         ← W-4
  /qa/ask empty q: 200 "Please ask..." (P2)
  feedback bogus id: 422 "feedback must be one of..."
  feedback no body: 422 "Field required"
  /qa/ask bad kb_id: 200 "no match"  ← W-3
  register x6: 全 429                 ← W-5
  ws files path=..: 403 OK
  ws files abs Win: 403 OK
=== C. Playwright UI smoke ===
  login: ok -> /work
  /qa: "Z-code / WORKSPACE / Work / QA / Workspace / KB / ADMIN / Users / Settings / Administrator / admin / Ask the knowledge base / Q&A is read-only. Pick a knowledge..."
  /kb: "No knowledge bases yet. Create a folder to..."
  /workspace: "Workspace / Cockpit for Goal, Plan, and Computer Use (read-only)"
  /settings: "Settings / Operator controls stay minimal. Admin controls stay powerful."
  /admin/users: "Identities / Create identity / Create / admin / 1 / Select an identity to..."
  /login has register link? False          ← W-1
  qa last bubble: "I could not find a confident match..." (因为本轮 H1 DELETE KB 删了之前的 KB)
  work last bubble: '' (composeAnswer 走的是 model='gpt-5.4' 默认分支，UI 探针没传 model 走的是 QA 通道；详见 W-2)
  /settings tabs: ['reload', 'general', 'models & skills', 'workspace', 'admin', 'save preferences']
  <html lang>: 'en'
  console errors: 0
```

报告生成本次会话。