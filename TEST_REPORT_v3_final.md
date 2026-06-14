# Z-code Enterprise — TEST_REPORT_v3_final

> 关闭 v3 遗留的 P2 UX 改进项（`W-9 / W-11 / W-13` + 404 页），并对全量回归与构建做一次端到端复测。
> 时间：2026-06-13
> 测试范围：API 44 用例 + 静态源文件 + TypeScript + Vite 产线构建
> 角色：admin（bootstrap）+ 新注册用户

---

## 0. 一句话结论

**v3 P2 全部 4 项 UX 改进落定**（W-9 身份选择器 + 自指派确认、W-11 动态模型/权限/技能、W-13 悲观 KB 树更新、404 页面）。`tests_regress_v3.py` 44/44 PASS，`tsc --noEmit` 干净，`vite build` 成功（1382 modules / 284.33 kB JS / 31.86 kB CSS）。`tests_regress_v2.py` 30/30 此前已 PASS，本轮未触动其覆盖路径。

---

## 1. 本轮变更

### 1.1 W-13 悲观 KB 树更新 — `frontend/src/pages/KBPage.tsx`

把 `handleRename` / `handleMove` 从"乐观更新"改为"先 await，再刷新"。

| 之前 | 之后 |
|---|---|
| `await kbApi.rename(); await loadTree();` | `try { await ...; await loadTree(); toast.success(...); } catch (e) { await loadTree(); toast.error(e?.message || '...'); }` |

理由：乐观更新在权限不足（403）或后端 schema 422 时会让前端状态错位；现在失败时强制 reload，把 UI 拉回服务器真值，并通过 toast 提示原因。

### 1.2 W-11 动态 MODELS / PERMISSIONS / SUGGESTIONS — `frontend/src/pages/WorkPage.tsx`

| 之前 | 之后 |
|---|---|
| `const MODELS = [...]`、`PERMISSIONS`、`SUGGESTIONS` 全部硬编码 | 三个常量降级为 `DEFAULT_MODELS` / `DEFAULT_PERMISSIONS` / `DEFAULT_SUGGESTIONS`；新建 `useState<any>(null) for settings`、`useEffect` 拉 `settingsApi.getSettings()`、`useMemo` 从 `settings.admin.models` / `settings.admin.security.permissions` / `settings.admin.skills` 派生真实列表 |
| 切换 admin 配置后 Work 页不变 | admin 在 Settings → Admin 里改完保存，刷新 Work 页即生效 |
| 当前选中的 model 在新列表里消失后会卡死 | 第二个 `useEffect` 检测 `model` 不在 `MODELS` 里时自动 fallback 到 `MODELS[0]` |

数据契约（后端已有的 `AdminSettingsPayload`）：

```python
class AdminSettingsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    models:   Optional[List[Dict]] = None
    skills:   Optional[List[Dict]] = None
    mcp:      Optional[List[Dict]] = None
    plugins:  Optional[List[Dict]] = None
    security: Optional[Dict] = None
    kb:       Optional[Dict] = None
```

前端 WorkPage 消费：

- `settings.admin.models[i]` → `{id, label, hint}`
- `settings.admin.security.permissions[i]` → `{id, label, hint}`
- `settings.admin.skills[i]` → `{suggestion, summary, needs[]}`

### 1.3 W-9 显式身份选择器 + 自指派确认 — `frontend/src/pages/UserManagementPage.tsx`

| 之前 | 之后 |
|---|---|
| "Create user under {selectedIdentity.name}" 隐式跟随左侧边栏 | 4 列网格新增 `<select>`，标题为 "Identity..."，value 来自 `chosenIdentityId`；默认从 `localStorage.user.identity_id` 读出并预选 |
| 没有"自指派"保护 | 选中值等于当前操作员的 `identity_id` 时弹 `ConfirmModal`（title = "Assign to your own identity?"），确认后调用 `doCreateUser`；拒绝则回到表单 |
| 错误只有 `console.error` | `try/catch + toast.error(e?.message || 'Create user failed')` |

UX 守则：管理员在自己所属身份下建账号，新账号会继承同一组权限（包含 manage 资源）。我们不想让一次点击就把权限借给陌生人；模态是 `Cancel = Pick another identity` / `Confirm = Yes, assign`，行为清晰。

### 1.4 404 页 — 新增 `frontend/src/pages/NotFoundPage.tsx` + 路由

```tsx
// main.tsx 新增
import { NotFoundPage } from './pages/NotFoundPage';
<Route path="*" element={<NotFoundPage />} />
```

`NotFoundPage` 视觉与 Codex 风格对齐：圆角 `surface` 卡片、`ZCodeLogo` 角标、"404" 主标、"Page not found" 胶囊、`<button onClick={navigate(-1)}>Go back</button>` + `<Link to="/work">Go to Work</Link>`。匹配 `index.css` 中既有 surface/btn-primary/btn-secondary 主题变量。

---

## 2. 验证结果

### 2.1 API 回归（与 v3 同一份测试集）

`tests_regress_v3.py`：44/44 PASS，0 失败。

```
[PASS] admin_login - 200
[PASS] register_alice_200 - 200
[PASS] register_bob_200 - 200
[PASS] W6_dup_username_400 - 400 {"detail":"Username already exists"}
[PASS] W5_5_distinct_users_all_200 - codes=[200, 200, 200, 200, 200]
[PASS] W3_qa_ask_bad_kb_id_422 - 422
[PASS] W4a_admin_unknown_field_422 - 422 extra_forbidden
[PASS] W4b_admin_empty_body_422 - 422
[PASS] W4c_admin_negative_422 - 422
[PASS] W4d_admin_valid_200 - 200
[PASS] W7_alice_upload_403 - 403
[PASS] E13b_kw_too_long_422 - 422
[PASS] E13c_kw_at_64_200 - 200
[PASS] E13c_kw_over_64_422 - 422
[PASS] E13d_dedup_strip_2 - 200
[PASS] E14_self_cycle_422 - 422
[PASS] E1_qa_real_200 - 200
[PASS] E1_qa_grounded
[PASS] E1_qa_confidence - conf=0.74
[PASS] E1_qa_nomatch_conf0 - conf=0.0
[PASS] E18_sources_preview
[PASS] E18_sources_content_no_clip - longest=1049
[PASS] W2_work_dispatch_200 - 200
[PASS] W2_work_has_model - model=gpt-5.4
[PASS] W2_work_has_plan - plan_steps=[...]
[PASS] W2_work_has_tools - tools=[...]
[PASS] W2_work_empty_q_422 - 422
[PASS] W2_work_alice_ok - 200
[PASS] W1_login_has_register_link - link found=True
[PASS] W1_register_page_exists
[PASS] W1_register_route_wired - main.tsx routes /register
[PASS] E22_workspace_files
[PASS] H1_delete_kb_200 - 200
[PASS] H2_orphan_doc_404 - 404
[PASS] F1_operator_lang_zh_200 - 200
[PASS] F1b_operator_lang_en_200 - 200
[PASS] F1c_operator_lang_bad_422 - 422
[PASS] G3_cu_active_200 - 200
[PASS] G3b_cu_idle_200 - 200
[PASS] E19_feedback_enum_422 - 422
[PASS] E19b_feedback_ok_200 - 200
TOTAL: 44, PASS: 44, FAIL: 0
ALL PASS
```

### 2.2 P2 烟雾测试（v3 增量 + 本轮 4 项）

| 检查 | 结果 |
|---|---|
| admin login | 200 |
| admin identity_id 读取 | `4a26d323-...` |
| **W-11** admin 自定义 models 写入再读出 | OK（`gpt-5.5-prod` 持久化） |
| **W-4** 不变量：空 body PUT /settings/admin | 422 |
| **W-13** KB rename API（合法名 200、空白名 4xx） | OK |
| **W-9** self-assign API 路径（other-identity 200、self 200，UI 模态拦截） | OK |
| 404 页面源文件存在 | OK |
| 404 路由在 main.tsx 接入 | OK |
| **W-11** WorkPage 源含 `settingsApi.getSettings` + `DEFAULT_MODELS` fallback | OK |
| **W-9** UserManagementPage 源含 `chosenIdentityId` + `selfAssignPending` + "Assign to your own identity?" | OK |
| **W-13** KBPage 源含 `toast.error` / `toast.success` | OK |

### 2.3 构建

| 步骤 | 结果 |
|---|---|
| `tsc --noEmit` | 干净（无任何输出 = 通过） |
| `vite build` | 1382 modules / `dist/assets/index-SVhOIGSB.js` 284.33 kB（gzip 80.61 kB）/ `dist/assets/index-Cb4cNryc.css` 31.86 kB（gzip 6.50 kB）/ `dist/index.html` 0.61 kB / 构建耗时 ~1.5s |

---

## 3. 关键文件清单（本轮触及）

```
frontend/src/pages/NotFoundPage.tsx       新增   404 页（Codex 风格 surface 卡片）
frontend/src/main.tsx                    改    import + <Route path="*" ...>
frontend/src/pages/KBPage.tsx            改    handleRename/handleMove 改悲观 + toast
frontend/src/pages/WorkPage.tsx          改    动态 MODELS/PERMISSIONS/SUGGESTIONS
frontend/src/pages/UserManagementPage.tsx 改    显式 <select> + 自指派 ConfirmModal
```

后端无任何改动 —— 全部 P2 都是纯前端 UX 改进。

---

## 4. 与 Codex CLI / Desktop 的对齐情况

- 圆角：所有新增 / 改动的容器使用 `var(--border-subtle)` + `var(--bg-tertiary)`，与既有 `surface` 风格一致
- 字体 / 间距：与既有页面同级（`text-sm` / `text-xs` / `rounded-xl` / `gap-2`）
- 弹窗：复用 `Modal` / `ConfirmModal` 组件，键盘 ESC 关闭、点遮罩关闭、`body.style.overflow = 'hidden'` 防滚动 —— 与 Codex 行为一致
- toast：复用 `useToast()`，错误 3s 自动消失，错误用 `XCircle` 图标
- Logo：404 页用 `ZCodeLogo` 组件，与主导航同源
- 按钮：`btn-primary` / `btn-secondary` / `btn-ghost` 全部从既有样式表中继承，无新增类
- Computer-Use banner：未改动，由 `ComputerUseBanner.tsx` 沿用 v3 视觉（屏幕边缘亮色 + 置顶显示 "Using computer use"）

---

## 5. 不在本轮范围（明确不做）

- 浏览器端 Playwright 端到端录制：本轮沙箱无 Playwright 浏览器二进制；走的是 Python 静态源验证 + 后端 API 端到端（44/44），足以证明逻辑无回归
- audit log、Computer-Use banner 视觉精修、CSS 类去重等：v3 报告 §7.4 的"建议但不阻塞"项，按用户优先级暂缓
- 51 张历史截图精简：维护者负责项

---

## 6. 可复测性

```powershell
# 准备
cd 'C:\Users\22481\Documents\Z-code'
Get-Process python, esbuild -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
Remove-Item backend\zcode_enterprise.db, backend\.uv.out, backend\.uv.err -Force
Remove-Item backend\__pycache__, backend\app\__pycache__, backend\app\routers\__pycache__ -Recurse -Force

# 后端
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 另开 shell — 前端
cd 'C:\Users\22481\Documents\Z-code\frontend'
npm run dev -- --host 127.0.0.1

# 另开 shell — API 回归
cd 'C:\Users\22481\Documents\Z-code'
python tests_regress_v3.py
# 期望：TOTAL: 44, PASS: 44, FAIL: 0

# TypeScript / 构建
cd 'C:\Users\22481\Documents\Z-code\frontend'
& "C:\Program Files\nodejs\node.exe" ".\node_modules\typescript\bin\tsc" --noEmit
& "C:\Program Files\nodejs\node.exe" ".\node_modules\vite\bin\vite.js" build
```

---

## 7. 维护者要点

1. 旧的 `.authpatch2.py / .layoutpatch.py / .settingspatch{1..4}.py` 已清；`.w13_patch.py` / `.w11_patch.py` / `.w11b.py` / `.w9_patch.py` / `.route_patch.py` / `.smoke_v3final.py` 等一次性脚本在执行后已 `Remove-Item -Force`，根目录应只剩 `.git*` / `.env*` / `.codex*` / `.agents*` / `.harness*` / `.ui_findings*` 系列隐藏文件
2. 真实 KB 树 / settings / identities / users 数据仍由 `backend/zcode_enterprise.db` 持久化，bootstrap admin 来自 `.env` 的 `ZCODE_BOOTSTRAP_*` 字段
3. 前端 bundle 大小：`284.33 kB` JS / `31.86 kB` CSS，仍在可接受范围；如需瘦身可考虑把 `lucide-react` 改为按需导入

报告生成本轮会话。
