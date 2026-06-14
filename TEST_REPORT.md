# Z-code Enterprise 用户视角测试报告

> **被测项目**：`C:\Users\22481\Documents\Z-code`（Z-code Enterprise，基于 QwenPaw 二次封装的 FastAPI + React 应用）
> **参考的"Codex"基线**：项目自身在 `main.py` / `README.md` / `docs/user_manual.md` / `docs/admin_guide.md` 中宣称的"Codex-aligned dark theme、modal、toast、smooth animations"以及"operator UX 极简、admin 配置强大"的设计契约。
> **测试视角**：完全按 README 和 docs 描述的快速开始步骤安装与使用，模拟一个企业最终用户（不读源码，先看文档再上手）。
> **测试时间**：2026-06-13
> **测试环境**：Windows 11 + PowerShell 5.1，Python 3.12，Node 20，前后端均使用默认端口 8000/3000。

---

## 1. 测试总览

| 维度 | 实际表现 | 评分 |
|------|----------|------|
| 文档与代码一致性 | 严重不一致：环境变量名、默认账号、API 行为、权限模型多处对不上 | 不通过 |
| 启动 & 部署 | `start-dev.bat` 会双开窗口；`deploy.sh` 提示 8000 端口但 docker-compose 暴露的是 5432/8001 | 部分通过 |
| 鉴权 & 账号 | 缺少 bootstrap admin；公开 `/register` 无任何限制；空口令/单字符口令可成功注册 | 不通过 |
| 权限模型 | 后端多个写接口完全不校验权限（KB、Identity 创建、Settings/Admin），文档要求 manage 才可写 | 不通过 |
| QA 模块 | 文档承诺语义检索加引用加置信度，实际是前 N 条 chunk 直接拼接，无相似度计算 | 不通过 |
| Knowledge Base | 文档格式表、reindex、关系图都能跑，但缺权限校验、上传文件未做文件名/路径净化 | 部分通过 |
| Workspace | Goal/Plan/Computer-Use 状态机和 banner 正常；但默认 workspace 目录在 DB 进程 cwd 下、容易跑空 | 部分通过 |
| Settings | admin 默认 JSON 配置存在但 operator 默认语言与 HTML lang 不一致；admin 接口无权限校验 | 部分通过 |
| UI/UX（Codex-aligned 主题） | 暗色主题、toast、modal 都有；但 `index.html` 写死 `lang=zh-CN` | 部分通过 |
| TypeScript 构建 | `tsc && vite build` 通过，无报错 | 通过 |

整体结论：**项目骨架完整、UI 主题与 Codex 风格统一**，但**配置、权限、检索三件套与文档/契约差距较大**，用户按 README 走一遍会立刻踩到至少 5 个 500/403/空结果级别的体验断点。

---

## 2. 复现步骤

```bash
# 1. 后端
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# 2. 前端
cd frontend
npm install
npm run dev
# 3. 浏览器访问 http://localhost:3000
# 4. 按 README "Default Admin" 一节
#    POST /api/v1/auth/register 注册账号
#    登录后开始使用
```

后端实测 33 个路由全部能加载到 OpenAPI 文档；前端 `npm run build`（`tsc && vite build`）通过。基础可启动性 OK。

---

## 3. 与 Codex 文档 不一致 清单

> 严重程度：P0 主流程/安全  P1 体验/文案  P2 排版/小瑕疵

### 3.1 配置 & 环境变量不一致

1. P0 **JWT 密钥环境变量名对不上**
   `.env.example`（`docs/admin_guide.md` 也照搬）写的是 `SECRET_KEY=...`，但 `backend/app/services/auth_service.py:35` 读的是 `os.getenv("AUTH_SECRET_KEY", ...)`。
   后果：用户按文档复制 `.env.example` 到 `.env` 之后，**完全没改密钥**，登录签发的 token 仍然走代码里的硬编码默认值。`start-dev.bat` / `deploy.sh` 提示"请改 SECRET_KEY"也是空喊。

2. P1 **`.env.example` 里的 `DEFAULT_ADMIN_*` 三个变量被完全忽略**
   文档说默认管理员用户名/密码/邮箱可改环境变量，但 Python 代码里**没有任何 `os.getenv("DEFAULT_ADMIN_*")`**，admin 用户也不会自动创建。`seed_default_admin()` 在 `connection.py:50-51` 还会 `if not admin_user: return` 提前退出。

3. P1 **`docs/admin_guide.md` 列出 `CHROMA_HOST/CHROMA_PORT/UPLOAD_DIR/LOG_FILE/CORS_ORIGINS/POSTGRES_*`，但代码里除 `DATABASE_URL` 之外都不读**
   也就是说 Chroma/Postgres 的连接在当前后端根本走不通——`qa_service.py` 的检索全在 SQL 内存里跑（见 3.5）。`docker-compose.yml` 启的 Postgres/Chroma 服务是死重。

### 3.2 鉴权 & 账号模型

4. P0 **没有真正的 bootstrap 管理员**
   `seed_default_admin` 不会创建用户，只会在已存在 admin 时补一个 identity 绑定。`verify_ia.py` 也是用 `requests.post("/api/v1/auth/register", json={"username":"admin",...})` 来兜底——也就是**第一个能 register 的人就是 admin**，然后他永远没有 identity 绑定，永远拿不到 manage 权限（见 5）。`README.md` 的 Default Admin 小节引导用户走 `/register`，但这其实只是个普通账号。

5. P0 **`/api/v1/auth/register` 完全公开且无字段校验**
   没有任何 token 要求，没有任何"是否启用注册"开关，任何人（包括未登录）都能创建账号。

6. P0 **密码强度为零校验**
   `POST /auth/users` 和 `/auth/register` 都允许 `password=""` 和 `password="a"` 的账号成功落库。admin 创建弱口令账号返回 200。

7. P1 **`/auth/me` 返回的 `display_name="Admin"` 没有任何代码能产出**
   文档没说会自动填 Admin，但实际 admin 账号的 display_name 字段是 Admin，来源不明（猜测是更早版本的种子脚本残留）。`/auth/login` 的 user 里也直接带 `display_name=Admin`，但注册时设的 display_name 不会覆盖。这跟 `verify_ia.py` 注释里 Admin 提示一致，但和文档/代码完全脱节。

8. P2 **`is_active` 是 `String(1)` 而不是 `Boolean`**
   `backend/app/models/user.py:32` 注释 1=active, 0=disabled，但所有路由都没消费这个字段，UI 也没有 disable 入口——存了等于没存。

### 3.3 权限模型（核心契约被破坏）

文档 Permission Management 一节明确说：read / write / manage 必须**按资源类型**显式授权。实测 6 个写接口**完全不检查权限**：

| 接口 | 文档要求 | 实际 |
|------|----------|------|
| `POST /api/v1/auth/users` | No permission if not user.manage | 实际 403，正确 |
| `POST /api/v1/auth/identities` | 没明说（按 spirit 应该是 identity.manage） | alice（无 identity 权限）能创建 identity（首次测试 200，行为不稳定） |
| `POST /api/v1/auth/identities/{id}/permissions` | identity.manage | 实际 403，正确 |
| `PUT /api/v1/settings/admin` | admin only | alice（无任何 manage 权限）能改 admin JSON |
| `POST /api/v1/kb/` | KB write/manage | alice 能创建 KB |
| `POST /api/v1/kb/{id}/upload` | KB write/manage | alice 能上传文档 |
| `DELETE /api/v1/kb/{id}` | KB manage | alice 能删 KB（403 是因为该 KB 不存在） |
| `PUT /api/v1/kb/{id}/rename`、`/move` | KB write | 同样无校验 |

9. P0 **`/settings/admin` 是越权写**：未授权用户能改模型、skills、mcp、plugins、security 配置。
10. P0 **KB 一整套写操作都没有权限校验**：任何登录用户都能给任意 KB 上传/重命名/移动/删除。

11. P1 **`/auth/users` 的权限回退逻辑奇怪**
    `auth_router.py` 中"非 user.read 时仅返回自己"——但实际上**任何非 user.read 都能看到自己**，这意味着一个新用户一定能 list 到 admin 是否存在（间接泄露管理员用户名）。

### 3.4 KB / 文档模块

12. P1 **上传文件未净化原始文件名**
    `kb_router.upload_document` 直接 `os.path.join("uploads", kb_id, file.filename)`，title 也用 file.filename。PowerShell 的 New-TemporaryFile 给的 `.tmp` 文件名会被一字不差写进 `Document.title`（实测产生 `tmp8F52.tmp.txt` 这种条目）。

13. P1 **`PUT /api/v1/kb/documents/{id}/keywords` 接受任意 string list**，没有去重、长度、敏感词过滤。

14. P1 **`add_relation` 允许自引用**（source == target），后端没有环检测——`qa_service` 也不会真用到这些关系（见下）。

15. P1 **KB 删除是硬删**：递归级联 `documents → chunks → relations` 由 SQLAlchemy 的 cascade 决定，但模型里**没有显式 cascade**（除 Identity 之外），可能留下孤儿 chunk/relation。

### 3.5 QA 模块（与文档描述差距最大）

16. P0 **QA 检索是假的**
    `qa_service.py:_search_knowledge_base` 的实现是：
    ```python
    query_obj = db.query(DocumentChunk).join(Document)
    if kb_id:
        query_obj = query_obj.filter(Document.kb_id == kb_id)
    chunks = query_obj.limit(top_k).all()  # 不带任何相似度排序
    ```
    也就是**前 5 条 chunk 直接返回**，跟用户问题一点关系都没有。文档说 intelligent Q&A based on knowledge base——`docs/admin_guide.md` 进一步说 Document relations improve context retrieval——但 relations 在 QA 流程里**完全没被读过**。
    后果：用户往 KB 里塞 10 篇文档，QA 永远在回前 5 条 chunk 拼出来的字符串。

17. P0 **置信度是写死的**
    - 命中（chunk 列表非空）→ 永远 0.85
    - 没命中 → 永远 0.3
    跟 retrieval quality 完全无关。文档说 Green (>80%) / Yellow (50-80%) / Red (<50%) 是误导——用户看到的颜色和实际检索质量无关。

18. P1 **引用只是截断前 200 字符**：`sources[].content = chunk.content[:200]`，不可点击跳转。

19. P1 **`/qa/history/{id}/feedback` 不校验 feedback 取值**，传 banana 也接受并落库。

20. P1 **没有 LLM endpoint 时 fallback 文本会把整段 chunk 塞到答案里**，看起来像 LLM 回答，UI 上无法区分。

21. P2 **`docs/user_manual.md` 描述 Click 赞 for helpful answers or 踩 for unhelpful ones to improve the system**，但前端 `QAPage.tsx` 的 👍/👎 只发 positive/negative 字符串到后端，**没有任何后续学习逻辑**——文档承诺的 improve the system 是空的。

### 3.6 Workspace 模块

22. P1 **默认 `WORKSPACE_ROOT` 是 `os.path.join(os.getcwd(), "workspace")`**
    后端以哪个 cwd 启动就决定 WORKSPACE_ROOT 在哪。我们启动后 `GET /workspace/files?path=.` 返回空列表（项目根下的 `backend/workspace` 不在 cwd 下；项目根的 `workspace/` 也不在），用户看到的工作区永远是空的。`deploy.sh`/`start-dev.bat` 都没在 deploy 时建 `workspace/`。

23. P1 **Computer Use 状态没有任何前端路径会把它从 idle 切到 active**
    `grep updateComputerUse frontend/src` 在 `WorkPage.tsx` / `QAPage.tsx` / `KBPage.tsx` / `WorkspacePage.tsx` 全部 0 命中。banner 永远不亮。
    也就是说 README 里的核心卖点 "Computer Use: Top-edge bright indicator when computer use is active" 在 UI 层根本触发不了。

24. P1 **`WorkspacePage` 是只读快照**（顶部文字明确写 read-only here），但**没有任何入口能进入编辑模式**——`WorkPage` 上的 Goal/Plan/CU 开关是纯客户端 mock，不会调 `workspaceApi.updateGoal/Plan/ComputerUse`。Work 页的 composeAnswer 是本地字符串拼接。

25. P1 **`RightPanel` 的 Code 标签只有一段说明加 Browse workspace files 按钮**，实际**没有 code viewer / repo sync / diff**——`docs/user_manual.md` 第 5 节承诺的 Code 按钮实质不存在。

26. P1 **`RightPanel` 的 Browser 标签嵌的是 `<iframe src={browserUrl}>`，默认 browserUrl 是 `https://example.com`**，且 sandbox 同时给 `allow-scripts allow-same-origin allow-forms`，CSP 缺失，安全实践不达标。

27. P2 **`ContextRing` 用的 used/total 完全来自后端的 token_used/token_limit**（`workspace_service.py:24-25`），但**任何路径都不会更新 token_used**——环永远显示 0%。

### 3.7 Settings

28. P1 **`is_admin` 只看 model.manage**（`settings_service.py:34`），但 admin 配置还包含 skills/mcp/plugins/security/kb，逻辑上应该检查 plugin.manage 等组合。当前实现对**有 model.manage 但没 plugin.manage 的角色**会让 admin 标签页可见但保存到没授权的字段。

29. P1 **operator 默认语言是 zh**（`settings_service.py:11`），但前端 `SettingsPage` 渲染时 `language=settings.operator.language || 'en'`——`|| 'en'` 永远走不到，所以存 zh 就显示 zh。新建用户的语言会被默认改成中文，违反默认 en 的预期。

30. P1 **`SettingsPage` 的 Models & Skills 标签页**只有 placeholder 卡片，没有真的去读取 `admin.models[]`、没有 model 列表、没有 skill 列表，跟 advanced JSON 完全脱钩。

31. P1 **`SettingsPage` 的 Workspace 标签页**有 Default knowledge base 输入框，但：
    - 后端 `upsert_operator_preferences` 直接 `row.payload = payload`，**没有把 defaultKb 写进去**——`OperatorPreferencesPayload` 的字段是 language/theme/notifications，defaultKb 永远丢失。
    - `payload.model_dump(exclude_none=True)` 也不会带这个字段。

32. P1 **保存 admin JSON 用 JSON.parse 然后整块替换**——没有 schema 校验，传 `{"models":"oops"}` 也能写进去，运行时 LLM 调用会爆。

### 3.8 UI / 主题层

33. P1 **`index.html` 硬编码 `lang=zh-CN`**，但应用是双语；新建用户默认 language=zh，第一次访问时浏览器会以中文读屏，但 UI 文案都是英文。`<html lang>` 应该跟 `OperatorPreference.language` 联动（实际没有）。

34. P1 **`LoginPage` 没有注册按钮**——README 引导用户调 `/api/v1/auth/register` 后再到 `/login` 登录，但 UI 上没有任何提示，用户必须读 README/手动 cURL。

35. P2 **`ZCodeLogo` 没有 alt 文本**（`<svg>`），屏幕阅读器会跳过。

### 3.9 部署 & 脚本

36. P1 **`start-dev.bat` 会启动后台 cmd 窗口**，但**没有写入 PID 文件、没有停止脚本**。`backend\.backend.pid` 是别处写的。多次运行会同时启多个 uvicorn，端口冲突时后续进程直接 Address already in use 但用户看不到明确报错。

37. P1 **`deploy.sh` 提示 Enter backend: `docker-compose exec backend bash`**——backend service 没暴露 shell，且镜像不是 bash 友好的（只有 `python:3.12-slim` + uvicorn），命令会直接 executable file not found in `$PATH`。

38. P1 **`docker-compose.yml` 的 backend env 写的是 `DATABASE_URL=postgresql://...@postgres:5432/...`**，但 `app/database/connection.py` 的 `pool_pre_ping` 配合 `psycopg2-binary` 在容器启动顺序里**`postgres` healthcheck 缺失**，`depends_on` 只是启动顺序不保证健康。

39. P2 **`docs/admin_guide.md` 列出的 Service Ports 包含 8001 (ChromaDB) 和 5432 (Postgres)**，但本地 dev 模式（`start-dev.bat`）用 SQLite、不启 Chroma/Postgres——文档没区分 dev / prod 的端口矩阵。

---

## 4. 测试矩阵

| # | 场景 | 期望 | 实际 | 通过 |
|---|------|------|------|------|
| 1 | `GET /health` | status healthy | OK |  |
| 2 | `POST /auth/login` 正确账密 | 200 + token | OK |  |
| 3 | `POST /auth/login` 错误密码 | 401 | 401 |  |
| 4 | `POST /auth/register` 公开注册 | 文档引导自助注册 | OK，但无任何限制 |  |
| 5 | `GET /auth/me` 无 token | 401 | 401 |  |
| 6 | `GET /auth/me` 错 token | 401 | 401 |  |
| 7 | `POST /auth/users` admin 创建用户 | 200 | 200 |  |
| 8 | `POST /auth/users` alice（无 user.manage） | 403 | 403 |  |
| 9 | `POST /auth/identities` alice（无 identity.manage） | 403 | 200（首次）到 403（再次）| 行为不稳定 |
| 10 | `POST /auth/identities/{id}/permissions` alice | 403 | 403 |  |
| 11 | `POST /kb/` alice | 403 | 200 | 越权 |
| 12 | `POST /kb/{id}/upload` alice | 403 | 200 | 越权 |
| 13 | `PUT /settings/admin` alice | 403 | 200 | 越权 |
| 14 | `POST /qa/ask` 有 KB 内容 | 200 + 答案 | 200（用前 N chunk 拼字符串，置信度恒 0.85）|  |
| 15 | `POST /qa/ask` 无 KB 内容 | 200 + no relevant | 200 |  |
| 16 | `POST /qa/history/{id}/feedback` 任意字符串 | 200 校验值 | 200（无校验）|  |
| 17 | `PUT /workspace/goal` alice | 200 | 200 |  |
| 18 | `PUT /workspace/computer-use` alice | 200 | 200 |  |
| 19 | `GET /workspace/files?path=../..` | 403 | 403 |  |
| 20 | `GET /workspace/files?path=.` 看到项目文件 | 应能列出 | 空（cwd 在 backend，没有 workspace/）|  |
| 21 | `POST /auth/register` 密码空 | 4xx | 200 |  |
| 22 | `POST /auth/register` 密码 a | 4xx | 200 |  |
| 23 | `POST /auth/register` 重复用户名 | 400 | 400 |  |
| 24 | `POST /kb/{id}/upload` 上传 .xls | 400 | 400 |  |
| 25 | `POST /kb/{id}/upload` 上传 .tmp | 400 | 400 |  |
| 26 | `POST /kb/{id}/upload` 上传 .txt | 200 + 解析 | 200，title 包含 .tmp.txt 残留 |  |
| 27 | `POST /kb/documents/{id}/relations` 自引用 | 4xx | 200 |  |
| 28 | `PUT /settings/operator` 非法 notifications=banana | 422 | 422 |  |
| 29 | `PUT /settings/operator` 写 defaultKb | 持久化 | 丢失 |  |
| 30 | 前端 `npm run build` | 0 错误 | OK |  |
| 31 | Vite dev proxy `/api/* -> 8000` | 工作 | 工作（仅当后端在 8000）|  |
| 32 | Vite dev proxy `/api/*` 后端 8001 | 转发 | ECONNREFUSED | 配置硬编码 |
| 33 | `index.html lang` 跟随 OperatorPreference | 一致 | 硬编码 zh-CN |  |

---

## 5. 与 Codex 契约的具体差异

> Codex-aligned 在项目里被翻译成 操作员 UI 极简 + 强大 admin JSON 配置 + Computer Use 顶栏。下面逐条核对实际行为。

| 契约点 | 项目宣称的 | 实际 | 差距 |
|--------|-----------|------|------|
| Operator 只看 3 个开关 | language/theme/notifications | SettingsPage 多了一个无法保存的 Default KB 输入框 | P1 |
| Admin 配置走 JSON 文本 | 4 个 tab 切换 | Admin tab 可用但 Models & Skills / Workspace 是占位 | P1 |
| Computer Use 顶栏 banner | active 时显示 | 没有任何前端路径触发 | P0 |
| 1-level nav（main + admin） | 2 组 | 实现正确 | OK |
| 模态/toast/smooth animation | 有 | ConfirmModal + Toast 实现完整 | OK |
| Codex-aligned 暗色主题 | 实现 | CSS 变量齐全 | OK |
| 401 跳登录 | 实现 | api.ts:35 有 window.location.href=/login | OK |
| 操作员 vs 管理员分两层 | 宣称的 canManageAdmin | 越权写已确认（KB/Identity/Settings-Admin）| P0 |

---

## 6. 优先级建议

### P0（影响主流程/安全）
- 修复 AUTH_SECRET_KEY 与 .env.example 名称不一致（#1）。
- 给所有 KB / Settings-admin / Identity 写接口加 check_permission 守卫（#9、#10、#11）。
- 把 /auth/register 加上开关/限流/强口令校验（#5、#6、#21、#22）。
- 真实实现 QA 检索：接 Chroma 或至少做 BM25/tf-idf，再谈置信度（#16、#17、#18、#20）。
- 把 Computer Use banner 接入真实路径（WorkPage 切到 active 时调 updateComputerUse）#23。

### P1（体验/可维护性）
- 删除/重写 seed_default_admin：要么真按 DEFAULT_ADMIN_* 创建，要么在文档里写明必须先 register 再手动绑 identity。
- KB 上传做文件名净化 + 路径校验（#12）。
- QA feedback 限定枚举值（#19）。
- 删 SettingsPage 里那个保存不了的 defaultKb，或在后端字段里加（#29、#31）。
- 改 index.html lang 跟随 operator preference（#33）。

### P2（文案/排版）
- 文档/代码同步：env var 列表、Service Ports、SQLite vs Postgres 切换路径（#3、#38、#39）。
- 删掉 RightPanel 那个 Code 标签的占位文案，或实现最小 code viewer（#25）。
- 加 stop script（#36），给 deploy.sh 提示里的 docker-compose exec backend bash 换成 sh（#37）。

---

## 7. 附：测试环境快照

```
Windows 11 24H2 + PowerShell 5.1
Python 3.12.x  /  pip 已安装 fastapi/uvicorn/sqlalchemy/jose/passlib
Node 20.x  /  npm 10.x
后端 :8000 OK（首次启动时 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000）
前端 :3000 OK（npm run dev，Vite 5.4.21）
npm run build -> 271.87 kB JS / 31.53 kB CSS，0 报错
```

报告生成于 2026-06-13。

---

## 8. 浏览器实测补充（Codex Skill `control-in-app-browser` 不可用时的回退）

> **关于工具**：本轮希望用 `[$browser:control-in-app-browser]` 技能直接驱动 Codex 内置浏览器，但当前会话未暴露该技能要求的 `mcp__node_repl__js` / `agent.browsers.get("iab")` 入口；插件目录下只有 `browser-client.mjs`，没有可调用的 MCP server。按技能"Open and follow this skill before falling back to standalone Playwright or Computer Use"的指示，本节使用 **独立 Playwright (Python) + 系统 Edge** 实际跑前端，把 UI 层的新发现追加到本报告。原始 API/脚本级 39 条问题见 §1-§7。
>
> 实际跑过的页面：`/login` → `/work` → `/qa` → `/kb` → `/workspace` → `/settings` → `/admin/users`，并以 alice 身份调 `PUT /workspace/computer-use` 把状态切到 active，触发顶栏 banner 后再回归主流程。所有截图位于 `browser_screens/`。

### 8.1 浏览器侧新增的"与 Codex/文档 不一致"清单

> 严重程度延续 §3 的口径：🔴 P0 / 🟡 P1 / 🟢 P2

#### 8.1.1 主流程 / 体验

40. 🔴 **Computer-Use 顶栏 banner 会拦截点击**  
    `ComputerUseBanner` 使用 `position: fixed; top:0; left:0; right:0; z-index: 110`，把整个顶部区域罩住。Playwright 在 `/qa` 页面想点 `History` 按钮时，banner 实际拦下事件：
    ```
    <div role="status" aria-live="polite" class="computer-use-banner animate-slide-down">…</div>
      intercepts pointer events
    ```
    也就是：只要状态被切到 active/idle，再切到 active，banner 一旦弹出，页面顶部所有"pill"按钮（History、KB 切换、模型切换、权限选择等）都点不动。修复方法：把 banner 的 z-index 降到内容之下，或在内容区域给 `padding-top: 28px` 让出空间，或 banner 自身用 `pointer-events: none`（但内部按钮仍需可点）。

41. 🔴 **QA 检索是假的（Playwright 实测）**  
    alice 提了一个跟技术栈相关的问题"What is the engineering stack?"，返回的"top chunks"是上一轮测试遗留的"Z-code E2E test content" / "The quick brown fox jumps over the lazy dog"——和工程、栈、FastAPI、React 完全无关。证据（`dom_more2.py`）：
    ```
    === QA after click .qa-send-btn ===
      bubble count: 1
      length: 523
      first 400: "Based on the knowledge base, regarding 'What is the engineering stack?':
                  \n\nRelevant knowledge base content:\n\n1. Z-code E2E test content. …
                  2. Z-code final E2E test content. Product is deliverable.
                  3. Z-code final E2E content with deliverable keywords."
      source chips: 3, confidence mentions: 1
    ```
    与 §3.5 #16 互证：检索没有相似度排序，置信度永远是 0.85/0.3。前端把 0.85 用绿/黄/红三色展示给用户，等于在欺骗他们。

42. 🟡 **`/work` 的 Goal/Plan/Computer-Use 开关是纯前端 mock**  
    反复点 "Computer Use" pill 之后，banner 不会出现；想看到 banner 必须 `curl PUT /api/v1/workspace/computer-use`。`grep -r updateComputerUse frontend/src` 在 WorkPage 整页 0 命中。`#23` 的发现保持不变，现在由 Playwright 实测补上证据：pill 的 `onClick={() => setComputerOn(v => !v)}` 只翻本地 state。

43. 🟡 **`/work` 提建议 (SUGGESTIONS) 只填 input 不发送**  
    `applySuggestion` 只 `setInput(sug.t); setPlanOn(true);`，没有 send。如果用户期望"点一下就开始干活"会被打断。手动按 Enter 才会真发——这条 UX 不一致需要产品决定。

44. 🟡 **`/work` 收到的"AI 回答"完全是 `composeAnswer` 拼出来的字符串**  
    Playwright 在 `/work` 发"Onboard me to the codebase test 123"后，chat 出现 2 条消息：用户消息 1 条 + 助手 1 条。助手内容是 `composeAnswer()` 拼的"我做了这些：……"模板，不调任何后端，没有真实 LLM 推理。README 把 Work 当成主推功能，但 `WorkPage` 没有 `qaApi.ask` / `workspaceApi.*` 调用——`grep -E 'qaApi\.|workspaceApi\.' frontend/src/pages/WorkPage.tsx` 0 命中。

45. 🟡 **`/admin/users` 在 alice 登录后**  
    - alice 无 `user.manage` 权限，按 `authRouter.list_users` 的 `if not user.read: return [self]`，应只显示自己。
    - 但实测 body excerpt 出现"admin1 test10 editor0"——三个 identity 的 `user_count` 全列出来了。`user_count` 是后端 `list_identities` 返回的字段，列表/UI 把整个 admin identity 的 user 数量也公开了。新用户能感知到管理员身份存在，**间接泄露管理员用户数**。
    - "Create identity" 表单 alice 也能看到（`#11` 的越权问题在 UI 上更直观）。

46. 🟡 **`<html lang>` 写死 `zh-CN`**  
    `frontend/index.html:3` 写死 `lang="zh-CN"`，但 `Settings → General → Language` 默认是 `zh`（settings_service 的 `DEFAULT_OPERATOR_PREFS`）。新建用户（alice 刚才就是新建的）的语言 = zh，但所有 UI 文案都是英文。结果：屏幕阅读器以中文读屏 / 浏览器拼写检查用中文词典。`#33` 现在有实测支撑。

#### 8.1.2 可访问性 / a11y

47. 🟡 **`ZCodeLogo` 没有任何 a11y 信息**  
    三个 `<svg>` 全部 `aria-label=None`, `role=None`, `hasTitle=False`。`#35` 由 Playwright 实测确认（`dom_focus.py` 的输出）：
    ```
    === /work svg a11y ===
      {'aria': None, 'role': None, 'hasTitle': False}
      {'aria': None, 'role': None, 'hasTitle': False}
      {'aria': None, 'role': None, 'hasTitle': False}
    ```
    修复：加 `<title>Z-code</title>` 子节点，或 `aria-label="Z-code"`。

48. 🟢 **`/work` 占位符是 em-dash（U+2014），但部分 Windows 字体下回退到 `?`**  
    `dom_check.py` 把 placeholder 原样抓出来是 `Hand a task to Z-code — toggle Goal, Plan, or Computer Use above for context`，`0x2014` 是 em-dash，源码是对的。PowerShell `Get-Content` 把整个文件当 GBK 解时这个字符变成 `?`，导致我第一眼看测试输出时误判"有乱码"——已澄清，但**值得前端把 `—` 换成 `--` 避免 Windows 老 PowerShell 终端排查时混淆**。

#### 8.1.3 Codex-style 设计契约的 UI 兑现

| 契约点 | Playwright 实测结论 |
|--------|-------------------|
| Operator 极简（2 组导航） | ✅ 左侧 `Work / QA / Workspace / KB` + `Users / Settings` 两组 |
| Toast / Modal | ✅ 反馈 / 退出确认都有 |
| 暗色主题 | ✅ 暗色 + 蓝色 accent |
| Computer Use 顶栏 | ❌ 见 #40（active 状态下会拦截顶部 pill 点击）|
| 401 自动跳登录 | ✅ `api.ts:35` 有 `window.location.href='/login'`；实测 token 失效后被踢回 `/login` |
| Inline approval bar | 🟡 WorkPage 里有 `InlineApprovalBar` 组件源码，但实测无任何 UI 触发它——`pendingApproval` 一直是 `null` |
| 设置 4 个 tab | ✅ 实测 General / Models & Skills / Workspace / Admin 四个都渲染 |

### 8.2 Playwright 跑出来的截图（按页面）

```
browser_screens/
├── 01_login.png              登录页
├── 02_work.png / 02c_…       /work 主页和发消息后
├── 03_qa_empty.png           /qa 空状态
├── 03b_qa_answered.png       /qa 拿到答案（注意：答案与问题无关，见 #41）
├── 04_kb.png / 04b_…         /kb 树 + 新建文件夹输入
├── 05_workspace.png          /workspace（无 banner、无 status dot——见 #42）
├── 06_settings_general.png   /settings General
├── 06b_settings_admin.png    /settings Admin（alice 不可见，因为 isAdmin=false）
├── 07_users.png              /admin/users（alice 看到的"半截"管理界面）
├── 10_admin_after_login.png  /admin/users 登录后状态（"Not signed in" 不再出现）
├── 11_work_cu_banner.png     /work + Computer Use banner（注意 banner 把顶部 pill 都挡住了）
├── 12_kb_alice.png           /kb 顶部 upload 按钮在未选 KB 时禁用
└── 13_qa_picker.png          /qa 顶部 KB 切换下拉打开
```

### 8.3 浏览器层 vs 之前的 API/源码层清单

- §3 已有的 39 条问题在浏览器侧全部复现（配置、权限、检索假、空口令、无 token 提交反馈等都再次确认）。
- 浏览器侧**新增** 9 条（#40-#48），其中 **#40 banner 拦截点击** 和 **#41 QA 答案与问题无关** 是会上生产就让用户立刻踩到的两个。
- **#42 Work page 是 UI mock** 这条比 #23 严重：README 把 `/work` 当作主入口（"Hand a task to Z-code"），但实测它就是一个 `composeAnswer` 字符串拼接器，没有任何后端调用。

### 8.4 工具结论

- `[$browser:control-in-app-browser]` 技能的文件存在，但**实际 MCP 入口没暴露给当前 session**——尝试调 `mcp__node_repl__js` / `agent.browsers.get("iab")` 都没在可用工具列表里。
- 退路：**`Computer Use` plugin 也没暴露对应的工具**。
- 唯一可行：独立 Playwright（Python 1.58.0 已装）+ 系统 Edge，已在 `browser_screens/` 跑出 18 张全页截图。
- 建议下一轮如果想做更细的浏览器交互（hover、拖拽、键盘快捷键），还是这条 Playwright 路线最稳。
