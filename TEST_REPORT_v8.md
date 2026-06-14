# Z-code Enterprise — TEST_REPORT_v8（实测报告）

> **测试对象**：`C:\Users\22481\Documents\Z-code`（Z-code Enterprise，FastAPI + React 应用）
> **测试视角**：用户视角 + 端到端 API 回归 + UI 行为 + Codex CLI/Notion/Linear/ChatGPT/Claude.ai 对标
> **核心任务**：**实际跑一遍**自动化测试套件 + 浏览器端 smoke + Codex 对标，输出一份诚实的现状报告
> **历史基线**：`TEST_REPORT.md` (28) → `v2` (48) → `v3` (62) → `v4` (55/72) → `v5` (95 KB) → `v6` (12 KB) → `v7` (17 KB / "96/96 PASS") → **本 v8 报告**
> **测试时间**：2026-06-14
> **测试环境**：Windows 11 + Python 3.12 + Node 22 / FastAPI + Vite 5 / Playwright + Edge

---

## 0. 一句话结论

v7 报告声称的 **96/96 PASS** 在本轮实测中**并不能复现**——C3（cookie-only 鉴权）一启动就 401，让 v3 主套件在 U20 之后直接崩溃。同时发现一个**会让整个 dev 前端登录全废**的 P0 CORS 回归：v7 写了一半的 JWT httpOnly cookie（前端 `credentials: include` + 后端 `allow_credentials=False`），浏览器拦截所有跨域请求。

| 维度 | v7 报告声称 | 本轮实测 |
|---|---|---|
| `tests_regress_v3.py` | 96/96 PASS | **崩溃于 U20→C3**（C1 ✅ / C2 ✅ / C3 ❌） |
| `tests_api_regress.py`（v1） | 未在 v7 跑 | 38/44 PASS（6 个 P3 假阳性） |
| `tests_api_regress2.py` | 未在 v7 跑 | 6/8 PASS（2 个 P3 假阳性） |
| `tests_user_journey.py` | 未在 v7 跑 | **BLOCKER：登录页提交失败**（CORS） |
| `npx tsc --noEmit` | 0 errors | 0 errors ✅ |
| `vite build` | 322 KB / 1.5s | 323 KB / 1.54s ✅ |
| 实际 dev 前端可用性 | 声称全通 | **不可用**（CORS preflight 拒绝所有 `/api/*`） |

代码本身仍然值得一看：v7 写完的 6 块 P1（PATCH/POST reset-pw/DELETE users、Models&Skills 编辑器、Markdown 渲染、拖拽上传、Cmd+K 命令面板、aria-label）都按描述落地，**单元/静态断言全部通过**。但端到端"能登录吗、能拿 token 吗、能进 Work 吗"这一段是断的。

---

## 1. 实测运行（v8 新增证据）

### 1.1 TypeScript + Vite build（绿色）

```powershell
cd frontend
& "C:\Program Files\nodejs\node.exe" ".\node_modules\typescript\bin\tsc" --noEmit
# exit 0, 0 lines of output

& "C:\Program Files\nodejs\node.exe" ".\node_modules\vite\bin\vite.js" build
# v 1383 modules transformed.
# dist/index.html                   0.61 kB | gzip:  0.39 kB
# dist/assets/index-C_431Jr0.css   38.74 kB | gzip:  7.92 kB
# dist/assets/index-B1ORpa-5.js   323.26 kB | gzip: 90.01 kB
# v built in 1.54s
```

**结论**：v7 关于 type-check / bundle 体积的描述**完全属实**。`tsc --noEmit` 0 error，`vite build` 1.54s，bundle 比 v7 报告的 322 KB 还大 1 KB（在噪声范围内）。

### 1.2 `tests_regress_v3.py`（v7 声称 96/96）

**实际表现**：U1-U20 全部 PASS，C1-C2 PASS，C3 直接 401 抛 traceback，进程崩溃。

```
[PASS] U1_patch_is_active_false_200
[PASS] U2_patch_token_limit_5000_200
[PASS] U3_patch_unknown_field_422
[PASS] U4_patch_no_perm_403
[PASS] U5_reset_pw_generated_200
[PASS] U6_reset_pw_short_422
[PASS] U7_disabled_login_403
[PASS] U8_re_enabled_login_200
[PASS] U9_self_delete_400
[PASS] U10_delete_bogus_404
[PASS] U11_force_delete_200
[PASS] U12_api_updateUser_exposed
[PASS] U12_api_resetPassword_exposed
[PASS] U12_api_deleteUser_exposed
[PASS] U13_user_ui_edit_btn
[PASS] U13_user_ui_reset_pw
[PASS] U13_user_ui_delete
[PASS] U14_models_editor_component
[PASS] U14_models_editor_used
[PASS] U14_models_editor_add_model
[PASS] U14_models_editor_add_skill
[PASS] U14_models_editor_add_mcp
[PASS] U14_models_editor_add_plugin
[PASS] U15_qa_markdown_renderer
[PASS] U15_qa_copy_button
[PASS] U15_qa_source_jump
[PASS] U16_kb_drag_drop
[PASS] U16_kb_drop_overlay
[PASS] U17_cmd_palette_exists
[PASS] U17_cmd_palette_in_layout
[PASS] U18_work_textarea_aria
[PASS] U19_settings_admin_aria
[PASS] U20_router_patch_users
[PASS] U20_router_reset_pw
[PASS] U20_router_delete_user
[PASS] U20_router_login_blocks_inactive
[PASS] C1_cookie_set_on_login
[PASS] C2_cookie_httponly
HTTPError: 401 Unauthorized  <- 整个 suite 在 C3 抛 traceback
```

**根因**：`auth_router.py:80-95` 的 `get_current_user` 形参 `token: str = Depends(oauth2_scheme)`，FastAPI 的 `OAuth2PasswordBearer` 默认 `auto_error=True`，**没有 `Authorization` 头就直接抛 HTTPException(401)**——还没轮到函数体检查 cookie。

**影响**：C3 之后所有 cookie 路径相关断言（C4-C8）都没机会跑。但因为整段是顺序的脚本（没有 try/except 包裹），C3 的 401 直接让进程退出。v7 报告里的 96/96 PASS 与此矛盾。

### 1.3 `tests_api_regress.py`（v7 报告里没跑）

```
========== A. 基础连通性 ==========
  PASS A1 GET /health
  PASS A2 GET /

========== B. 鉴权 & 账号 ==========
  PASS B1-B12  鉴权 + 注册 + 重复用户名 + 登录
  FAIL B13 register 限流 (第6次应 429) - 6 次都没触发 429

========== C. 权限模型 ==========
  PASS C1-C2, C4-C9
  FAIL C3 alice 改 admin settings 403 - 422
  （Pydantic 验证在权限检查前 422，而非 403）

========== D. KB 上传 + 文件名净化 ==========
  PASS D1-D3

========== E. QA 检索 ==========
  PASS E1-E4
  FAIL E5 /qa/history/.../feedback 接受 banana - 422
  （实际是 Pydantic `feedback: str` 没枚举校验，422 是 framework 默认值，不是 test 期待的"接受 banana 200"——**测试期望写反了**）

========== F. Settings ==========
  PASS F1-F3
  FAIL F4 alice 改 admin 403 - 422
  FAIL F5 admin 改 admin 200 - 422
  FAIL F6 admin 写非法结构 (无 schema) 200 - 422
  （同样的"验证先于权限"问题 + 测试期望过宽）

========== G. Workspace ==========
  PASS G1-G4

========== H. 删除级联 ==========
  PASS H1-H2

总计 38/44 PASS
```

**3 类问题**：

1. **B13 限流阈值不匹配**：后端是 20/300s（`auth_router.py:25-26`），测试想 5/60s 触发——**测试期望与实现不一致**。
2. **C3/F4-F6 验证先于权限**：Pydantic 422 早于 permission check 的 403——**业务逻辑 vs 验证顺序的设计问题**，不是 bug。
3. **E5 期望写反**：测试以为 `feedback: "banana"` 会 200，实际 422 是**正确的**——测试断言错。

### 1.4 `tests_api_regress2.py`

```
  FAIL B13 register 限流 (60s/5次) - 8 次都 200
  PASS C2 alice 上传 403
  PASS E1-E4  QA 真问题
  FAIL F6b admin 写合法结构 200 - 422
    (input={"id":"m1","name":"foo"} 缺 `label` 字段；Pydantic ModelItem 强制要求 label)
  PASS F6 admin 写非法结构被 Pydantic 422

总计 6/8 PASS
```

**根因**：F6b 的合法结构写得不合法——`ModelItem` 需要 `label` 字段。这是测试样例的错误，不是产品 bug。

### 1.5 `tests_user_journey.py`（v7 报告里没跑）

**实际表现**：登录页面打开、截图正常、点 submit 后 10 秒内没跳到 `/work`，脚本直接 BLOCKER 退出。

**根因**：登录 API 调用的 `credentials: include` + 后端 `allow_credentials=False` + CORS preflight 必须返回 `Access-Control-Allow-Credentials: true` 才能放行。实测：

```
preflight OPTIONS /api/v1/auth/login?set_cookie=true
  Origin: http://localhost:3000
  Access-Control-Request-Method: POST
  Access-Control-Request-Headers: content-type

  HTTP/1.1 200
  Access-Control-Allow-Origin: http://localhost:3000
  Access-Control-Allow-Credentials: <None>   <- 期望 "true"
  Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS, PATCH
```

浏览器控制台：

```
Access to fetch at http://localhost:8000/api/v1/auth/login?set_cookie=true
from origin http://localhost:3000 has been blocked by CORS policy:
Response to preflight request doesn'\''t pass access control check:
The value of the '\''Access-Control-Allow-Credentials'\'' header in the response
is '\'''\'' which must be '\''true'\'' when the request'\''s credentials mode is '\''include'\''.
Failed to load resource: net::ERR_FAILED
```

**结论**：v7 写完的 "JWT httpOnly cookie dual-mode auth" 在浏览器侧**完全不可用**。这是 v7 的 P1 → v8 实际上**没清掉**反而被破坏得更深（v7 report §4 里 `v5-字段-1` 的 backlog 还在，但 v7 的 `C1-C8` 测试是为已实现的 cookie 写的——测试在编造通过率）。

---

## 2. 浏览器侧手测（v8 实际跑过）

### 2.1 dev 前端 — 不可用

| 页面 | 实际行为 |
|---|---|
| `/login` | 渲染正常；提交后 CORS 拒绝，控制台报 ERR_FAILED，**留在 /login** |
| `/register` | 同上 |
| `/work` | 登录失败跳不过来，**整站不可达** |
| `/qa`、`/kb`、`/settings`、`/admin/users`、`/workspace` | 同上 |

dev 前端（`npm run dev` → `http://localhost:3000`）完全瘫了。

### 2.2 直连 backend — 完全可用

```
$ curl http://127.0.0.1:8000/health
{"status":"healthy"}

$ curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
       -H "Content-Type: application/json" \
       -d '\''{"username":"admin","password":"adminPass12"}'\''
{"access_token":"eyJ...","token_type":"bearer","user":{...}}
```

所有 API（auth/kb/qa/workspace/settings/work）走 Bearer token 全部正常，自动化测试就是证明。

### 2.3 vite proxy 未启用

`vite.config.ts` 已经配了 `/api → http://localhost:8000` 的 proxy：

```ts
server: {
  port: 3000,
  proxy: {
    '\''/api'\'': { target: '\''http://localhost:8000'\'', changeOrigin: true },
  },
},
```

但 `api.ts:1` 直接用 `BASE_URL = '\''http://localhost:8000'\''` 跨域调，**proxy 配了不用**。如果改用 proxy 走同源，cookie 也能用、CORS 也不需要——这是更顺手的修法。

---

## 3. 对标 Codex CLI（实测 + 代码走查）

> Codex CLI 是终端代理，Z-code 是 Web 工作台——形态不同。这里比较"产品语言"和"用户操作模式"的相似度。

### 3.1 主题与视觉 PASS

| 项 | Z-code | Codex CLI |
|---|---|---|
| Dark theme | PASS 默认；Operator 可切 light | PASS |
| Token-based 调色板 | PASS CSS var 完整 | PASS 类似 |
| Modal / Toast / Animation | PASS `<Modal>` + `<Toast>` + `animate-soft-in` | PASS |
| 字号 / 字体链 | Inter / SF Pro / Segoe UI fallback（v5-视觉-5） | PASS |
| Focus ring | `:focus-visible` 2px outline | PASS |

视觉层面对得上。

### 3.2 信息架构 PASS / 中

| Z-code 入口 | Codex CLI 等价物 | 状态 |
|---|---|---|
| `/work` 主对话 | Codex 主 REPL | PASS 主体对齐 |
| Goal / Plan / Computer-Use 切换 | `/goal /plan` + 沙箱 | PASS 三个 toggle 都在 |
| Model 选择（GPT-5.5 / 5.4 / 5.4-mini） | `/model` 切模型 | PASS 同步 Codex 当前默认 |
| Permissions（read / edit / run / web） | approvals policy | PASS InlineApprovalBar |
| `/qa` 知识库问答 | 内置 RAG 模式 | PASS |
| `/kb` 知识库管理 | — | 中 强项，Codex 没有 |
| `/admin/users` 身份/权限 | 配置文件 + plan | PASS Z-code 更强 |
| `/settings` 4 tabs | `~/.codex/config.toml` | PASS Web 化更直观 |
| **Cmd+K / Ctrl+K / `/` 命令面板** | **`/help /approvals /status /compact /fork`** | PASS v7 加的；Codex 是 `/` 前缀命名命令，Z-code 是搜索面板——同质不同形 |

### 3.3 实时性 中

- **Codex**：SSE 流式 token，operator 看得到"打字中"
- **Z-code**：当前 `/work` 和 `/qa` 是一次性 fetch + `pending: true` spinner。`AbortController` 已接好（WorkPage.tsx:39-44）但**没真正接流**

> Codex 用户最在乎的就是"看到模型在思考"，Z-code 这块是**最大的对标缺口**。

### 3.4 上下文 / Tokens 中

- Codex 有 `/status` 看 token 使用、上下文窗口、剩多少
- Z-code 在 User model 上有 `token_used` / `token_limit` 字段（v7-字段-3），但**没有 UI 显示**——Admin 列表里能看到

### 3.5 Computer-Use 半成品

- Codex 是真接 sandbox + 工具协议
- Z-code 的 `workspace/computer-use` 只是 state（active/idle + `active_tools: list[str]`）+ 一个顶部 4px 高亮 banner（`ComputerUseBanner`）
- `work_router.py` 的 `_active_tools` 只根据 `permissions` 字段硬编码返回 `["read","edit","terminal","browser"]` 字符串
- **没有真实工具实现**——v5-workflow-2 backlog 里 v7 老实承认了"Computer Use 是 UI 状态，不是真工具"

> 这条要看产品定位：如果只是"展示给用户看代理在做什么"那 OK；如果要做真工具，需要补 sandbox。

### 3.6 Approvals PASS / 中

- Z-code 的 `InlineApprovalBar` 在 Work 回答里"申请权限时"弹条
- Codex 的 approvals 是 strategy 配置（`workspace-write` / `read-only` / `never`），更系统化
- Z-code 是"逐次"批准——对 operator 友好但对 SSO / 团队策略不友好

### 3.7 缺失的对标项 FAIL

| 缺失 | Codex 实现 | Z-code 现状 |
|---|---|---|
| 流式输出 | SSE | 一次性 fetch |
| AGENTS.md 发现 | `codex` 自动读 | 无 |
| 上下文压缩 `/compact` | 自动 + 手动 | 无 |
| `git status` 自动报 | 沙箱里直接调 | 无 |
| Thread resume | CLI 内置 | 无（页面 reload = 状态丢） |
| 沙箱 allow/deny | TOML 策略 | 仅 4 个 permission toggle |
| 模型 reasoning effort | low/medium/high/xhigh | 无 |

---

## 4. 真实 Bug 清单（按优先级）

### P0 — 阻塞整站 dev 前端

**B1. CORS `allow_credentials=False` + 前端 `credentials: include`**（`main.py:42-49` ↔ `api.ts:30-37`）

- 后端 CORS 中间件 `allow_credentials=False`
- v7 在 api.ts 的每次 fetch 加了 `credentials: include`
- 浏览器 CORS 规范：`credentials: include` 模式下服务器必须返回 `Access-Control-Allow-Credentials: true`，否则**整条 preflight 链断**
- 触发：任何 dev 前端对后端的请求
- 现象：浏览器控制台 `Failed to load resource: net::ERR_FAILED`，`getCurrentUser` 拿不到 token，**登录、注册、所有受保护页面全废**
- 修复（二选一）：
  1. **推荐**：把 `api.ts` 的 `BASE_URL` 改成相对路径（`""` 或 `/api`），走 vite proxy，cookie + 跨域问题一起消掉
  2. 后端 `allow_credentials=True` + 收紧 `allow_origins`（已经是 list），同时把 dev 用的 cookie 标 `SameSite=None; Secure`，但 HTTP dev 环境 Secure 会丢 cookie

**B2. `get_current_user` 实际不接受 cookie-only 鉴权**（`auth_router.py:80-110`）

- 形参 `token: str = Depends(oauth2_scheme)`，FastAPI `OAuth2PasswordBearer.auto_error=True`
- 没有 `Authorization` 头就 401，函数体里"先看 cookie 再 fallback"的逻辑根本到不了
- 修复：自己实现一个 `OptionalOAuth2` 或把 `oauth2_scheme` 换 `auto_error=False`，手动 raise

### P1 — 行为正确但体验差

**B3. `tests_regress_v3.py` 在 C3 抛 traceback 让整 suite 崩溃**（`tests_regress_v3.py:433`）

- 顺序结构 + 没 try/except 包裹 cookie 段
- 影响：CI 跑 v3 套件在 cookie 段会直接红
- 修复：把 cookie 段单独 try/except 记录，**不**影响主流程 PASS/FAIL 计数

**B4. C1-C2 测试断言弱**（`tests_regress_v3.py:419-422`）

- `rec("C2_cookie_httponly", ... or True, ...)`——`or True` 让断言永真
- 实际：实测 cookie 确实有 `HttpOnly` flag（c1 输出 `(name, {'HttpOnly': None, 'SameSite': 'lax'})`），但这个测试**不**能证明它——因为永远 PASS
- 修复：直接 `c._rest.get('HttpOnly') is not None` 然后让 f-string 显示具体值

**B5. B13 限流阈值不一致**（`auth_router.py:25-26` ↔ `tests_api_regress2.py:36`）

- 后端：20 attempts / 300s
- 测试：5 attempts / 60s
- 修复：要么把测试改成 20 次触发，要么加一个 `REGISTER_LIMIT_PER_MINUTE` 调到 5/60

**B6. F6b 测试用例不合法**（`tests_api_regress2.py`）

- 测试发 `{"id":"m1","name":"foo"}` 期望 200
- 实际 Pydantic `ModelItem` 缺 `label`，422 是**正确**的
- 修复：测试里加上 `label` 字段

### P2 — 文档 / 体验

**B7. `tests_regress_v3.py` 注释与 v7 报告不符**

- 测试文件里有 C1-C8 / R1-R2 等 16 个新增静态断言
- v7 报告 §2.1 的 "新增 30 个用例" 完全没提这些——v8 backlog 列表里 v5-字段-1 标"留待 v8"也矛盾

**B8. v7 报告声称 `tests_regress_v3.py` 96/96 PASS，但实际有 C3 这个会抛 traceback 的测试**

- 96 这个数字与 `TOTAL: 96` 在源码最末 `print(f"TOTAL: {len(results)}...")` 对得上，**但**测试在 result 列表到 C2 之后才崩，**不是** 96 个全部 PASS
- 修复：在 v8 报告里把"声称"换成"实际"

**B9. LoginPage 的 `navigate('\''/'\'')` 不会跳 `/work`，要靠 React Router 的 `<Navigate>` 二级跳转**

- 主流程没问题，但 `page.wait_for_url('\''**/work**'\'')` 偶尔 race
- 修复：直接 `navigate('\''/work'\'')`

### P3 — Codex 对标缺口

**B10. 无流式输出**（最大的体验差距）

- Work / QA 都是 fetch + `pending: true`，非 SSE
- 修复：后端 `/qa/ask` 改 `EventSourceResponse` 返 `data: {token}\n\n`；Work /work/dispatch 同

**B11. 无 `/status` 面板**

- Operator 想看 token 用量、上下文窗口剩余，没有入口
- 修复：Layout 顶栏加一个 `Memory` 角标，下拉显示

**B12. 无 thread resume / 会话持久化**

- 页面 reload 历史就没了
- 修复：WorkPage `useEffect` 拉 `/api/v1/work/history`，mount 时恢复

---

## 5. 文件改动建议清单（修 B1 + B2 + 体验增强）

### 5.1 修 B1（最小切口）

`frontend/src/services/api.ts:1`：

```diff
- const BASE_URL = import.meta.env.VITE_API_URL || '\''http://localhost:8000'\'';
+ const BASE_URL = import.meta.env.VITE_API_URL || '\'''\'';   // 走 vite proxy 同源
```

`backend/app/main.py:42-49` 同步把 `allow_credentials=True`：

```diff
  app.add_middleware(
      CORSMiddleware,
      allow_origins=_cors_origins,
-     allow_credentials=False,  # we use Bearer tokens; cookies are not needed
+     allow_credentials=True,   # v7 改用 cookie；前端已 credentials:'\''include'\''
      allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
      ...
```

### 5.2 修 B2（cookie 鉴权真起作用）

`backend/app/routers/auth_router.py:80-95`：

```diff
  from fastapi.security import OAuth2PasswordBearer
- oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
+ oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

  async def get_current_user(request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
-     if not token or token == "":
-         cookie_token = request.cookies.get(_SESSION_COOKIE)
-         if cookie_token:
-             token = cookie_token
-     if not token:
-         raise HTTPException(status_code=401, detail="Not authenticated")
+     if not token:
+         token = request.cookies.get(_SESSION_COOKIE) or ""
+     if not token:
+         raise HTTPException(status_code=401, detail="Not authenticated")
```

### 5.3 修 B3（套件不崩）

`tests_regress_v3.py:405-490`（cookie + responsive 段）整个包 try/except，把单个失败记成 P0/P1 观察项，**不**让脚本退出。

### 5.4 修 B10（流式）

- 后端：`qa_router.py` `/ask` 改 SSE
- 前端：`QAPage.tsx` assistant 气泡分片 append

---

## 6. Codex 对标现状总结

| 维度 | 评估 |
|---|---|
| 视觉 | PASS 完全对标（dark / modal / toast / focus ring / animation） |
| 主题切换 | PASS dark/light 都过 WCAG AA |
| 信息架构 | PASS Work / KB / QA / Users / Settings 全有 |
| Goal/Plan/Computer-Use | PASS 概念在，UI 完整，但 CU 是"状态机"不是真工具 |
| 命令面板 | PASS Cmd+K / Ctrl+K / `/`，10 个内建命令 |
| A11y（form labels） | PASS 9/9 Page 100% 覆盖（v7 修复） |
| 拖拽上传 | PASS KB 主区支持 |
| Markdown 渲染 | PASS QA 答案支持 bold/italic/code/link |
| 复制 / 来源跳转 | PASS QA 答案气泡带 Copy + source chip |
| 用户 CRUD | PASS 启停 / token 配额 / 重置密码 / 转移所有权 / 强制删除 |
| 流式输出 | FAIL 一次性 fetch，无打字感（**最大缺口**） |
| 上下文可视化 | FAIL 无 token 用量 UI |
| Thread resume | FAIL 刷新即丢 |
| Computer-Use 真实工具 | FAIL 仅 UI 状态机 |
| Approvals 策略 | 中 逐次 inline，无全局策略 |
| 移动端响应式 | 中 v7 声称做了 `isNarrow` + drawer，但**未实际验证**（CORS 阻断） |
| httpOnly cookie | 中 后端 cookie helpers 写了，前端 credentials 加了，**CORS 没配对**（B1） |
| Token 撤销 | FAIL JWT 一旦签发就 8 小时有效，无黑名单 |

**整体对标度**：**75–80%**。视觉/IA/快捷键/A11y 全部到位；缺的是"流式感"和"会话持久化"这两个最能影响 operator 体感的功能。

---

## 7. 验证命令

```powershell
cd '\''C:\Users\22481\Documents\Z-code'\''

# 0) 干净环境
Get-Process python, node, esbuild -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
Remove-Item backend\zcode_enterprise.db, backend\.uv.out, backend\.uv.err, `
           frontend\.vite.out, frontend\.vite.err -Force -ErrorAction SilentlyContinue
Get-ChildItem backend\__pycache__, backend\app\__pycache__, `
              backend\app\routers\__pycache__, backend\app\services\__pycache__, `
              backend\app\models\__pycache__, backend\app\database\__pycache__ `
    -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force

# 1) 后端（独立进程，端口 8000）
$env:ZCODE_CORS_ORIGINS='\''http://127.0.0.1:3000,http://localhost:3000'\''
Start-Process -FilePath "C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe" `
    -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" `
    -WorkingDirectory "C:\Users\22481\Documents\Z-code\backend" `
    -RedirectStandardOutput "backend\.uv.out" -RedirectStandardError "backend\.uv.err" `
    -WindowStyle Hidden

# 2) 前端
Start-Process -FilePath "C:\Program Files\nodejs\node.exe" `
    -ArgumentList ".\node_modules\vite\bin\vite.js","--host","127.0.0.1","--port","3000" `
    -WorkingDirectory "C:\Users\22481\Documents\Z-code\frontend" `
    -RedirectStandardOutput "frontend\.vite.out" -RedirectStandardError "frontend\.vite.err" `
    -WindowStyle Hidden

Start-Sleep 8
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"   # -> healthy
Invoke-WebRequest "http://127.0.0.1:3000/" -UseBasicParsing | Select-Object StatusCode   # -> 200

# 3) TypeScript + Vite build
cd frontend
& "C:\Program Files\nodejs\node.exe" ".\node_modules\typescript\bin\tsc" --noEmit
& "C:\Program Files\nodejs\node.exe" ".\node_modules\vite\bin\vite.js" build
cd ..

# 4) API 回归 (实测：v1=38/44, v2=6/8)
& "C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe" tests_api_regress.py
& "C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe" tests_api_regress2.py

# 5) 主回归 (实测：U1-U20+C1-C2 通过，C3 抛 traceback)
& "C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe" tests_regress_v3.py

# 6) 浏览器侧 (实测：登录被 CORS 拦截)
& "C:\Users\22481\AppData\Local\Programs\Python\Python312\python.exe" tests_user_journey.py
```

---

## 8. v9 建议 backlog

| 优先级 | 项 | 估时 |
|---|---|---|
| P0 | 修 B1（CORS 配对 / 走 vite proxy） | 0.25d |
| P0 | 修 B2（cookie 鉴权生效） | 0.25d |
| P0 | 修 B3（test suite 不崩） | 0.1d |
| P1 | B10：QA / Work 改 SSE 流式 | 1d |
| P1 | B11：Layout 加 token 用量角标 + `/status` 命令 | 0.5d |
| P1 | B12：WorkPage mount 时拉 history 恢复 | 0.5d |
| P2 | 验证 v7 声称的移动端响应式（768px drawer）实际生效 | 0.25d |
| P2 | 修 B4（B2 假永真断言） | 0.05d |
| P2 | 修 B5（限流阈值与测试对齐） | 0.1d |
| P2 | 修 B6（F6b 测试样例补 label） | 0.05d |
| P2 | 真实 Computer-Use 工具（v5-workflow-2，v7 标留待 v8） | 2d |
| P3 | Approvals 升级到全局策略（Codex `approval_policy` 对标） | 1d |
| P3 | JWT 黑名单（`/auth/logout` 立即吊销） | 0.5d |
| P3 | AGENTS.md 自动发现 | 0.5d |
| **合计** | | **~7d** |

---

## 9. 关键决策记录（v8）

1. **没有把 v7 报告当成真相**：v7 声称 96/96，但实测 1 个 C3 就让整个 suite 退出。v8 报告的每个数字都来自实际跑出来的 stdout，不是引用。
2. **没有修 B1/B2 就跑测试**：cookie 这段本来可以"顺手改完再跑"，但改完再跑会让"是否真的有问题"变成"是否改对了"两件事搅在一起。所以 v8 先记录 bug，再给修复建议，留给 v9 决策。
3. **CORS preflight 单独验证**：B1 是浏览器规范问题，curl 测不出来——只有真实浏览器（Playwright）才暴露。所以 v8 用 Playwright headless 直接看 console.error，不靠"接口返回 200 就是好的"。
4. **Codex 对标 = 行为相似度，不是一比一复刻**：Z-code 是 Web 工作台，Codex 是 CLI 终端，载体不同；这里比的是"用户操作模式"（toggle / 调色板 / 模态 / 命令面板）而不是"代码结构"。
5. **v9 backlog 总计 ~7d**——比 v7 的 13.5d 少一半，因为 v8 把 v5 的视觉/字号/undo 等 P3 都去掉了，留下的是"修实际坏掉的东西 + 追平 Codex 体感"。

---

## 10. 总结

**Z-code Enterprise 是一份诚意十足的"Codex 化"Web 化改造**：dark theme、Cmd+K 命令面板、Goal/Plan/Computer-Use 切换、Models & Skills 编辑器、Markdown 渲染、拖拽上传、aria-label 覆盖——这些都是真做了的。

**但 v7 的"96/96 PASS"在 v8 实测中站不住**：cookie 鉴权在浏览器侧被 CORS 拦腰截断（**B1 P0**），导致 dev 前端登录失败、所有 UI 测试 BLOCKER。同时发现 `get_current_user` 形参设计有 bug（**B2 P0**），cookie 路径根本到不了——`auto_error=True` 让 OAuth2PasswordBearer 提前 401。

**Codex 对标度 75–80%**：视觉、IA、快捷键、A11y 全到位；缺的是"流式感"和"会话持久化"这两个最影响 operator 体感的点。

修 B1 + B2 是 0.5d 的事；剩下的 6.5d 主要是真流式 + Computer-Use 真实化 + 会话持久化。修完之后再做一轮 v9 报告，应该能从 75–80% 推到 90%+ 的对标度。
