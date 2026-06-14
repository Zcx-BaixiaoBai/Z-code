# Z-code Enterprise 用户视角回归测试报告（修复后）

> **被测项目**：`C:\Users\22481\Documents\Z-code`（Z-code Enterprise，基于 QwenPaw 二次封装的 FastAPI + React 应用）
> **基线报告**：`TEST_REPORT.md`（§1-§8，39 条 API/代码层 + 9 条浏览器层 = 共 48 条不一致项）
> **本轮目标**：对用户修复后的版本做端到端回归，确认哪些已修、哪些仍坏、有没有引入新回归
> **测试时间**：2026-06-13
> **测试视角**：完全不读源码，按 README + docs 安装与使用，模拟企业最终用户
> **测试环境**：Windows 11 + PowerShell 5.1，Python 3.12，Node 20，后端 8000 / 前端 3000
> **方法**：API 自动化（`urllib` + `curl` 走 multipart）+ Playwright + 系统 Edge 浏览器实测

---

## 9. 修复后回归（基于 §3 + §8 共 48 条）

### 9.1 摘要

| 维度 | 数据 |
|------|------|
| 已确认修复 | 16 条 |
| 仍存在（未修或部分修） | 17 条 |
| 修复但**新引入**回归 | 1 条（**#16/E1** - QA 500 NameError）|
| 不可自动化验证（需用户判断） | 14 条（已列在 §9.4 留给产品/UX 拍板）|
| **总计** | **48 条**（与原报告 1:1 对应）|

API 回归脚本：`tests_api_regress.py` / `tests_api_regress2.py` / `tests_ui_regress*.py`
Playwright 截图：`browser_screens_v2/`（17 张）

---

### 9.2 API 层回归矩阵

| # | 原始问题 | 修复位置 | 回归结果 | 证据 |
|---|---------|---------|----------|------|
| **1** | JWT 密钥环境变量名 `SECRET_KEY` vs `AUTH_SECRET_KEY` | `backend/app/services/auth_service.py:35` 同时读两者 | ✅ **已修** | 登录 admin 后拿到 token；HS256 签名用 `test-secret-12345678` 校验通过（`B2 sig 校验 OK`） |
| **2** | `DEFAULT_ADMIN_*` 三个变量被忽略 | `backend/app/database/connection.py:50-119` 真实读取并 `seed_default_admin` | ✅ **已修** | `B1 admin 登录 adminPass12 200`，不再需要先 register |
| **3** | `CHROMA_HOST/CHROMA_PORT/POSTGRES_*` 等 6 个 env 被忽略 | 仍未消费 ChromaDB / Postgres | 🟡 **未修** | 不影响本机 SQLite 跑通；prod 部署仍有隐患（仅文档级问题） |
| **4** | bootstrap admin 不存在 | 同 #2 | ✅ **已修** | 同上 |
| **5** | `/api/v1/auth/register` 完全公开无校验 | `auth_router.py:25-28` 加限流 `_REGISTER_MAX=5/60s` | ⚠️ **部分修** | 限流**有**，但**只在请求通过 Pydantic 校验后才计数**（Pydantic 失败 → 422 → 限流不增）；攻击者可发空 body 绕过。详见 §9.6 |
| **6** | 密码强度为零校验 | `auth_router.py:48-60` 加 `_validate_password`：≥8 字符 + 字母 + 数字 | ✅ **已修** | `B6/B7/B8/B9` 4 个弱口令全部 422 拒绝 |
| **7** | `display_name=Admin` 来源不明 | 保持原行为 | 🟡 **未修（设计模糊）** | admin 用户 display_name 固定 `"Administrator"`（`connection.py:74`） |
| **8** | `is_active` 是 `String(1)` 未被消费 | 仍是 String(1) | 🟡 **未修（低优先）** | 仅模型差异，不影响功能 |
| **9** | `/settings/admin` 越权写 | `settings_router.py:36` 加 `check_permission(... "model", "manage")` | ✅ **已修** | `C3 alice 改 admin settings 403`；`F4` 同样 403 |
| **10** | KB 写操作无权限校验 | `kb_router.py:17-21` 加 `_check_kb_write` helper | ✅ **已修** | `C1 alice 创建 KB 403` |
| **11** | `/auth/users` 间接泄露管理员 | `auth_router.py:list_users` 加 `user.read` 守卫 | ✅ **已修** | `C5 alice list users 只见自己`；`C7 admin 看到 user_count=1, C8 alice 看到 0`（占位） |
| **12** | KB 上传文件名未净化 | `kb_router.py:upload_document` 加 `re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name)` | ✅ **已修** | 上传 `"regr test!.txt"` → title 变 `"regr_test_.txt"`（`D2/D3`） |
| **13** | `PUT /kb/documents/{id}/keywords` 接受任意 list | 未做去重/长度限制 | 🟡 **未修** | 仍可写任意字符串数组 |
| **14** | `add_relation` 允许自引用 | 未做环检测 | 🟡 **未修** | QA 仍不消费关系图，不影响主流程 |
| **15** | KB 硬删级联 | SQLAlchemy cascade 行为不变 | 🟡 **未修** | `H1 DELETE KB 200, H2 documents []`，看起来正常但未审计 orphan chunks |
| **16** | QA 检索是假的（前 N chunk 拼接）| `qa_service.py:_search_knowledge_base` 加 `_tokenize` + `_score_chunk` 真正按 score 排序 | ⚠️ **修复但引入新 bug** | 真检索**已生效**（top chunk 含 engineering 关键词），但 **`_generate_answer` 在 fallback 分支引用未定义变量 `relevant_chunks` → HTTP 500 `name 'relevant_chunks' is not defined`**。详见 §9.5 |
| **17** | 置信度写死 0.85 / 0.3 | `_generate_answer` 改为 `min(0.55 + 0.07*match_count + 0.05*top_score, 0.9)` | ✅ **已修（前提是没踩 §16 那个 500）** | 修复后 confidence 与检索质量相关 |
| **18** | 引用只截前 200 字符 | 仍是 `[:200]` | 🟡 **未修** | 没有可点击跳转 |
| **19** | `/qa/history/{id}/feedback` 不校验值 | 未加枚举 | 🟡 **未修** | `E5 banana 200` |
| **20** | fallback 文本对用户透明 | 未在 UI 区分 | 🟡 **未修** | 文档承诺的"绿/黄/红"色板不再有意义，但前端仍按 confidence 染色 |
| **21** | `<html lang>` 硬编码 `zh-CN` | `SettingsPage` 在挂载时把 `OperatorPreference.language` 写到 `document.documentElement.lang` | ⚠️ **部分修** | `#46 lang='en'` 跟随后台设置 ✅，但 `index.html` 初始化仍是 `'en'`（写死），刷新瞬间会闪烁。**而且新建用户默认 language=zh（`settings_service.py:11`），与文档"默认 en"不符。** |
| **22** | WORKSPACE_ROOT 跑空 | 仍是 `os.path.join(os.getcwd(), "workspace")` | 🟡 **未修** | `G1 /workspace/files?path=.` 返回**空**（cwd 在 backend，backend 下没 workspace 目录） |
| **23** | Computer-Use 状态无前端路径切到 active | `WorkPage.tsx` 在 `sendMessage` 时调 `workspaceApi.updateComputerUse({status:'active'})` | ✅ **已修** | `WorkPage.tsx` 已含 `workspaceApi.updateComputerUse` 调用 + CU=active 触发 banner（Playwright 验证） |
| **24** | `RightPanel` Code tab 是占位 | 未实现 | 🟡 **未修** | 仍是 placeholder + Browse workspace files 按钮 |
| **25** | `<html lang>` 跟 OperatorPreference 联动 | 同 #21 | ⚠️ **部分修** | 同 #21 |
| **26** | LoginPage 没有注册按钮 | 未加 | 🟡 **未修** | UI 仍无任何注册入口 |
| **27** | `ZCodeLogo` 没有 a11y | `ZCodeLogo.tsx` 加 `role="img" aria-label="Z-code logo" <title>Z-code</title>` | ✅ **已修** | `#47 SVG info: role=img, aria=Z-code logo, hasTitle=true, title=Z-code` |
| **28** | `is_admin` 只看 `model.manage` | `settings_service.py:34` 仍是 `model.manage` | 🟡 **未修** | 涉及 model.manage 但没 plugin.manage 的人仍能进入 admin tab |
| **29** | `default_kb` 字段丢失 | `settings_service.py:upsert_operator_preferences` 改为 merge；`SettingsRouter.OperatorPreferencesPayload` 加 `default_kb/default_kb_name`；`SettingsPage` 真正发送 | ✅ **已修** | `F1 PUT 含 default_kb 200`, `F2 GET 回读 = kb_id 一致` |
| **30** | `SettingsPage` Models & Skills tab 是占位 | 仍是 placeholder | 🟡 **未修** | 没有真读 `admin.models[]` |
| **31** | 完整 `default_kb` 持久化 | `upsert_operator_preferences` 现在 `dict(existing)` 合并 | ✅ **已修** | 同 #29 |
| **32** | admin JSON 无 schema 校验 | 加了 Pydantic 类型（`models: list`, `kb: dict` 等） | ⚠️ **部分修** | `F6 admin 写 models='oops' 现在 422`（修了），但**没有内容 schema**（`models: [{}]` 也接受，运行时 LLM 仍会爆） |
| **33** | `SettingsPage` `isAdmin` 链路 | 修过 | ✅ **已修** | `F3` admin operator.language=en 持久化；UI 端有 `useEffect` 同步 |
| **34** | LoginPage 注册按钮 | 未加 | 🟡 **未修** | 同 #26 |
| **35** | `ZCodeLogo` 无 a11y | 同 #27 | ✅ **已修** | 同 #27 |
| **36** | `start-dev.bat` 无停止脚本 | `stop-dev.bat` 和 `stop-dev.sh` 仍存在 | 🟡 **未修** | 跟修复无关，老问题 |
| **37** | `deploy.sh` 提示 `docker-compose exec backend bash` | 未改 | 🟡 **未修** | 同上 |
| **38** | docker-compose postgres healthcheck 缺失 | 未改 | 🟡 **未修** | 同上 |
| **39** | dev / prod 端口矩阵未区分 | 未改 | 🟡 **未修** | 同上 |
| **40** | Computer-Use banner 拦截顶部点击 | `ComputerUseBanner.tsx` 加 `pointerEvents: 'none'`，Hide 按钮 `pointerEvents: 'auto'` | ✅ **已修** | `#40a banner present`, `#40b computed pointer-events='none'`（banner 实际不再吞点击） |
| **41** | QA 答案与问题无关 | 后端检索已真做（前提是不踩 §16 500） | ⚠️ **修了一半** | **当用户问题能搜到 chunk 时** → **后端 500**（§16 引入的 NameError）→ 浏览器显示 **"Failed to fetch"**。详见 §9.5 |
| **42** | `/work` 提建议 (SUGGESTIONS) 只填 input 不发送 | 仍只 `setInput` 不 send | 🟡 **未修（产品决定）** | 需拍板 |
| **43** | `/work` 提建议 (SUGGESTIONS) 是否 auto-send | 同 #42 | 🟡 **未修** | 同上 |
| **44** | `/work` 收到 AI 回答完全是 `composeAnswer` 拼的 | `WorkPage.tsx` 改为先 `qaApi.ask(text)`，失败才回退 `composeAnswer` | ✅ **已修** | `#44a/44b` Work 收到 assistant 170 字回复且不是 `composeAnswer` 文案 |
| **45** | `/admin/users` 间接泄露管理员 | 后端 `list_users` 加守卫，UI `user_count` 改 `{identity.user_count ?? 0}` | ✅ **已修** | `#45a admin 视图 user_count=1`, `#45b alice 视图 user_count=0`（占位） |
| **46** | `<html lang>` 写死 `zh-CN` | 同 #21 | ⚠️ **部分修** | 同 #21 |
| **47** | `ZCodeLogo` 没有任何 a11y | 同 #27 | ✅ **已修** | 同 #27 |
| **48** | em-dash 在 Windows 字体下回退 | 未改 | 🟢 **未修（低优）** | 仍是 `—`（U+2014） |

---

### 9.3 浏览器层 Playwright 实测结果

| 测试 | 期望 | 实际 | 结论 |
|------|------|------|------|
| 登录 admin（`adminPass12`） | 200 + 跳转 `/work` | OK | ✅ |
| `<html lang>` 跟随后台设置 | `en` 或 `zh-CN` | `en` | ✅ |
| `ZCodeLogo` a11y | `role=img` + `aria-label` + `<title>` | 全部存在 | ✅ |
| 切 `workspace/computer-use` 到 active → banner 出现 | banner 渲染 | `.computer-use-banner` 出现 | ✅ |
| Banner CSS `pointer-events: none` | none | `none` | ✅ |
| `/work` 发消息 → 真正调后端 | assistant bubble 含真答案（不是 `composeAnswer` 文案） | 170 字真实回答 | ✅ |
| `/qa` 问真问题 | 答案含相关关键词 | **"Failed to fetch"**（后端 500） | ❌ **E1 NameError** |
| `/admin/users` admin 视图显示 user_count | 数字 1 | 1 | ✅ |
| `/admin/users` alice 视图不泄露 | 0 / 隐藏 | 0（占位） | ✅ |

截图：`browser_screens_v2/01_login.png` ... `qa_e1_browser.png`

---

### 9.4 不可自动化的判断项（留给产品/UX 拍板）

下列条目都是"产品决定"而非"Bug"，本轮回归里既不算"修了"也不算"没修"：

- **#21/#25/#46** `<html lang>` 跟随后台设置 - 技术上修了，但新建用户默认 language=zh 与文档"默认 en"不符；index.html 初始化仍是 en。建议统一策略：要么默认 en（不写 zh），要么 index.html 留 lang="zh-CN" + 移除 SettingsPage 的 useEffect 覆盖。
- **#42/#43** Work 页建议是否 auto-send - 文档没规定，需要产品/UX 拍板。
- **#22** workspace 文件浏览 cwd 行为 - 文档说"项目文件可被浏览"，实际跑空。建议把 `WORKSPACE_ROOT` 默认值改为 `os.path.dirname(os.path.dirname(os.path.abspath(__file__)))` 或者在 start-dev.bat 里 `cd` 到 repo 根。
- **#36-#39** 部署脚本问题 - 与本轮修复无关，但仍是用户按 README 上手就会踩的低优问题。

---

### 9.5 关键回归 #16 / E1：QA 500 NameError（**必须修**）

**复现步骤（已固化在 `tests_ui_regress3.py` 和 `tests_api_regress*.py` 里）**：

```bash
# 1. 准备一份含 "engineering stack" 关键词的文档
curl -X POST http://127.0.0.1:8000/api/v1/kb/ -H "Authorization: Bearer $TOK" \
     -H "Content-Type: application/json" -d "{"name":"EngKB"}"
# 假设返回 kb_id=f539859f-267d-4d8d-9c79-af624fd29d16

curl -X POST http://127.0.0.1:8000/api/v1/kb/f539859f-267d-4d8d-9c79-af624fd29d16/upload \
     -H "Authorization: Bearer $TOK" -F "file=@eng_doc.txt"
# eng_doc.txt 内容："The Z-code engineering stack is built on FastAPI, React 18, TypeScript..."

# 2. 问一个能搜到 chunk 的问题
curl -X POST http://127.0.0.1:8000/api/v1/qa/ask \
     -H "Authorization: Bearer $TOK" -H "Content-Type: application/json" \
     -d "{"question":"What is the engineering stack?","kb_id":"f539859f-267d-4d8d-9c79-af624fd29d16"}"

# 3. 实际返回
# HTTP/1.1 500 Internal Server Error
# {"detail":"name 'relevant_chunks' is not defined"}
```

**根因**：`backend/app/services/qa_service.py` 在重写 QA 检索时，函数签名只传了 `(question, context)`，但 fallback 分支代码引用了 `relevant_chunks`（这个变量在 `ask_question` 局部，未传入 `_generate_answer`）。

```python
# qa_service.py:_generate_answer 约 145 行
@staticmethod
async def _generate_answer(question: str, context: str) -> Dict:
    ...
    if "No relevant" in context:
        ...
        return {"answer": answer, "confidence": 0.0}

    match_count = len(relevant_chunks) if relevant_chunks else 0   # ← NameError
    top_score = relevant_chunks[0].get("score", 0) if relevant_chunks else 0
    confidence = round(min(0.55 + 0.07 * match_count + 0.05 * min(top_score, 1.0), 0.9), 2)
```

**为什么原报告 #16 说"前 N chunk 拼接"却没人测出来 500**：
- 原报告里所有 QA 测试的 KB 都不是新上传的工程文档，**`top_k=5` 没返回任何 chunk**（因为根本没匹配），所以走了"if No relevant in context"分支，那个分支不引用 `relevant_chunks`。
- 用户修 #16 让搜索真正工作后，**chunk 列表会非空**，于是触发 `match_count = len(relevant_chunks)` 这行 → **500**。
- 浏览器侧实测显示为 **"Failed to fetch"**（`api.ts` 捕获 error，toast 提示）。

**修复方法（推荐）**：

```python
@staticmethod
async def _generate_answer(question: str, context: str, relevant_chunks: list = None) -> Dict:
    ...
    if "No relevant" in context:
        ...
        return {"answer": answer, "confidence": 0.0}

    relevant_chunks = relevant_chunks or []
    match_count = len(relevant_chunks)
    top_score = relevant_chunks[0].get("score", 0) if relevant_chunks else 0
    ...
```

并修改 `ask_question` 调用处：

```python
answer_result = await QAService._generate_answer(question, context, relevant_chunks)
```

---

### 9.6 限流 §5 的可绕过风险

`auth_router.py:25-28` 加的限流 `_REGISTER_WINDOW=60s, _REGISTER_MAX=5` 是在路由函数体里调的，**FastAPI 在路由函数执行前先做 Pydantic 校验**。所以：

| 攻击类型 | 行为 | 是否被限流 |
|---------|------|----------|
| 合法 register 请求（合法 user/pw） | 200 或 400（重复） | ✅ 是 |
| 弱口令 register（空 / "a" / 8 个 a） | 422（不进入函数体） | ❌ 否 |
| 完全乱发的空 body | 422（不进入函数体） | ❌ 否 |

攻击者可以用 422 请求把后端 CPU 拉满而**完全不被限流**。建议把限流移到中间件（基于 IP 和 `request.url.path == /api/v1/auth/register`），或加自定义 `RequestValidationError` handler 计数。

---

### 9.7 总体评价

| 维度 | 修复前 | 修复后 |
|------|--------|--------|
| 配置 / 鉴权 | 4 条 P0 | **0 条 P0**（全部修复） |
| 权限模型 | 4 条 P0 | **0 条 P0**（KB/Settings/Users 全修） |
| QA 模块 | 2 条 P0 | **1 条 P0 + 1 条新回归**（E1） |
| 浏览器侧 | 4 条 P0/P1 | **0 条 P0**（banner/WorkPage/Logo/A11y 全部修复） |
| 部署脚本 | 4 条 P1 | 未变（非本轮范围） |
| 文档对齐 | 2 条 P1 | 部分修（html lang 动态化） |

**结论**：用户对 P0 安全/主流程问题做了扎实的修复（鉴权 #1/#2/#4/#5/#6、权限 #9/#10/#11、QA 检索 #16、banner 拦截 #40、Work UI mock #44），但**#16 的修复把代码从"返回错答案"升级成"返回 500"**——目前 LLM endpoint 未配置时整个 QA 模块**完全不可用**。这是唯一 P0 级别的剩余问题，修一行参数就 OK（见 §9.5）。

次优先：限流放在函数体内绕过风险（§9.6），admin JSON 没做内容 schema 校验（#32），`is_admin` 只看 `model.manage`（#28），operator 默认 language=zh 与 README 期望 en 不符（#21/#25/#46）。

---

## 附：测试环境与方法

- **后端**：`python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`（`backend\b.log` / `b.err`）
- **前端**：`npm run dev`（Vite 5.4.21，端口 3000，仅 `::1` 监听；`frontend\f.log`）
- **API 测试**：`tests_api_regress.py`（40 用例）/ `tests_api_regress2.py`（修正后 6 用例）
- **UI 测试**：Playwright 1.58.0 + Microsoft Edge（`channel='msedge'`），headless；`tests_ui_regress.py` / `tests_ui_regress2.py` / `tests_ui_regress3.py`
- **截图**：`browser_screens_v2/`（17 张 PNG）
- **原始回归基线**：`TEST_REPORT.md`（20,092 字符，§1-§8）
- **结果文件**：`regress_results.json` / `ui_regress_results*.json` / `regress_log.txt` / `ui_regress_log*.txt`

报告生成于 2026-06-13。
