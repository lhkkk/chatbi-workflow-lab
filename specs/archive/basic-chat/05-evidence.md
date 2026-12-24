# Quality & Verification Evidence: basic-chat

## 1. LoopX 质量凭据 (Change Quality Receipt)
- **Status**: `PASSING (Strict Mode Verified)`
- **Review Engine**: `Default Semantic Review`
- **Diff SHA256 (scan scope)**: `61428084a4dab356d23f976f47244a4acf37202ddd99d241cc82df7c66bf2f17`
- **Receipt Chain**: `Fail-Closed (prepare -> record -> verify, gate re-verified in check [3/3])`
- **LoopX Scope Fingerprint**: see the LoopX change-quality receipt

## 2. 代码审查结论 (Code Review Insights)
- **Reviewer**: `Default Semantic Review`
- **Blocker 缺陷数**: `0`
- **Warnings / Advisory**: `0`
- **反熵增治理**: 执行 `delete-first`，彻底消除旧逻辑与废弃变量，零幽灵代码。

## 3. 本地四大硬门禁实测 (4-Slot Fresh Evidence)
- **Gate Results Source**: `loopx_flow_gate_results_v0`
- **Gate Results Schema**: `loopx_flow_gate_results_v0`
- **Gate Verdict**: `passed`

| 门禁动作 | 命令 | 退出码 | 实测状态 | 覆盖说明 | Oracle | Scope | Real-vs-Mock | 残余风险与假设 |
|---|---|---|---|---|---|---|---|---|
| `typecheck` | `npm run typecheck` | `0` | passed | 覆盖核心类型与接口定义 | `npm run typecheck` | exact_scope | real | 无 |
| `lint` | `npm run lint` | `0` | passed | 语法与格式校验 | `npm run lint` | exact_scope | real | 无 |
| `build` | `npm run build` | `0` | passed | 产物构建与 CLI 入口健康度 | `npm run build` | exact_scope | real | 无 |
| `test` | `npm run test` | `0` | passed | 单测套件与独立断言 | `npm run test` | exact_scope | real | 依赖本地环境 |

## 4. 结构化证据合同 (16-Field Evidence Contract)
> 可机检字段固定 16 列；Status 六态：unverified | recorded | current | stale | failed | unavailable。四门禁的 Real-vs-Mock 必须为 real。

| Evidence Ref | Status | Oracle | Scope | Real-vs-Mock | Freshness | Linked Receipt | Command | Exit Code | Coverage | Residual Risk | Head | Scope Fingerprint | Contract Revision | Docs Only | Gate Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `REQ-GATE-1:typecheck` | current | `npm run typecheck` | exact_scope | real | current | change-quality:passed | `npm run typecheck` | `0` | 覆盖核心类型与接口定义 | 无 | 93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b | c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854 | d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951 | no | passed |
| `REQ-GATE-1:lint` | current | `npm run lint` | exact_scope | real | current | change-quality:passed | `npm run lint` | `0` | 语法与格式校验 | 无 | 93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b | c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854 | d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951 | no | passed |
| `REQ-GATE-1:build` | current | `npm run build` | exact_scope | real | current | change-quality:passed | `npm run build` | `0` | 产物构建与 CLI 入口健康度 | 无 | 93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b | c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854 | d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951 | no | passed |
| `REQ-GATE-1:test` | current | `npm run test` | exact_scope | real | current | change-quality:passed | `npm run test` | `0` | 单测套件与独立断言 | 依赖本地环境 | 93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b | c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854 | d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951 | no | passed |

## 5. 证据新鲜度失效矩阵 (Freshness Invalidation Matrix)

| Trigger | Observed | State | Effect |
|---|---|---|---|
| scope_fingerprint | c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854 | current | 指纹漂移会使全部证据投影为 stale |
| headRefOid | 93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b | current | head 漂移会使门禁证据 stale，必须在新 head 重跑 |
| contract_revision | d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951 | recorded | 04-contract.md 变化只走 Gate1 SHA，不使运行期证据自动失效 |
| docs-only diff | no | recorded | 纯 docs / 非契约 *.md 变更不使代码证据失效 |
| package.json / package-lock.json | unchanged | current | 依赖 blob 变化使全部 Test 行失效 |

## 6. 需求追溯 (REQ-TRACE-3)

- 无未追踪需求 WARN（02-prd.md 的 REQ 均已在 03-stories.md / 04-contract.md 追踪，或胶囊未提供）。

## 7. 手工验收、脱敏与快照约定（Verification Plan 第 4 条）

**快照约定**：第 1–6 节为 LoopX 自动模板，保留为真实原始记录，其 `Head` 与 `Scope Fingerprint` 是**历史执行快照**（四门禁与语义审查实际运行点 `93a7c9a1f1faaaacf44bbb9a00d388c6bcdfff5b`，写回证据前指纹 `c9b6ed2d5ba27b85a2a6a91428b12863775b51ecdf3a487cec188a54553d2854`）的实测值。**证据发布提交**是包含本节的提交（`git rev-parse HEAD`）；因精确范围指纹绑定提交号并包含证据文件字节，本节不追写自身指纹，也不把历史快照中的 `current` 冒充发布提交的 current。最终提交号、差异指纹与有效收据在提交后由 `loopx change-quality verify --goal-id basic-chat-goal --format json` 核验，并记录在 PR #3 正文与 SHIY-7 任务中；禁止为追写自身指纹反复提交。

- **环境**：macOS、Python 3.13.5（`.venv` / uv 0.10.2）、Flask 3.1.3、Streamlit 1.69.0；LoopX 控制面使用 Node 22.23.1（内嵌 SQLite 3.53.4；本机默认 Node 24.11.0 的 SQLite 3.50.4 未通过权威运行时资格检查，需在 PATH 前置合格 Node 并执行 `loopx doctor --restart-runtime`）。仅回环地址与合成模型桩，无外网、无真实模型凭据。
- **命令与结果**（历史执行快照 `93a7c9a`）：`uv sync --frozen`、`uv lock --check` 通过；`uv run --frozen python -m pytest -q tests/test_chatbi_*.py` 73 项业务测试通过（原有 33 项 + 新增 40 项）；`npm run verify`（typecheck / lint / build / test）全绿，其中全量 76 项测试通过（上述 73 项业务测试 + 原有 3 项非 basic-chat 测试）；`bin/loopx-flow check --goal-id basic-chat-goal` 通过；`bin/loopx-flow gate verify contract basic-chat` 与 `gate verify decisions basic-chat` 通过；`bin/loopx-flow pre-review --base origin/main --json` 通过。发布提交的有效收据与差异指纹见 PR #3 正文与 SHIY-7 任务（提交后核验，不在本证据页硬编码）。
- **AC 映射**：AC-1 / REQ-CHAT-01 由 `test_chatbi_contract.py`（快照、蛇形/驼峰、别名冲突、状态字典、健康检查、会话隔离、列表协商、前置权限/凭据拒绝、504/502 拆分）与 `test_chatbi_algorithm.py`（认证先于业务校验）覆盖；AC-2 / REQ-CHAT-02 由 `test_chatbi_algorithm.py`、`test_chatbi_contract.py::test_two_layer_failures`、`test_legacy_excel_read_path` 覆盖模型故障、只读候选、零提交与旧读取路径；AC-3 由 `test_metrics` 与 `test_ac3_two_layer_service_path`（两层服务真实路径、时间改前天但语义保留）覆盖；AC-4 由 `test_two_layer_failures` 与 `test_chatbi_ui.py`（四态可见文案、401/5xx/unavailable 文案、哨兵扫描）覆盖。
- **本轮复审反例**：`test_gateway_transport_vs_corrupt`、`test_real_connection_refused`（连接拒绝/OSError/超时→504，坏 JSON/结构损坏→502）；`test_clarification_strict` 与 `test_clarification_recheck`（202 的 isNewTask 类型、额外字段、模型失败状态、clarification 结构、越权 preservedSlots）；`test_auth_before_body_validation`（无/错凭据叠加空字段、坏 JSON、错误方法均 401/业务 403 且零模型调用）；`test_is_new_task_semantics`（内部/协议错误 isNewTask=false）；`test_render_error_text`、`test_page_unavailable_text`、`test_page_isolation_guard`、`test_loopback_startup_guards`。
- **调用与脱敏计数**：`test_page` 经 AppTest 回环 HTTP 完成 4 次页面请求、4 次编排、3 次算法、3 次模型桩调用、0 次下游提交；应用日志 7 条事件均限于白名单字段（requestId / statusCode / resultType / modelStatus / modelError / elapsedMs / errorCode）；哨兵 `FAKE_SECRET`、`/synthetic/private`、`fake-bearer`、样本原文与 `Traceback` 在响应、页面、标准流与日志中命中 0 次。
- **P2-3 治理披露（负责人已接受的一次性例外）**：README 六行撤回涉及的治理例外已由负责人明确接受——仅限本次、如实披露，不追认为原基线核验通过，不改变冻结契约，不构成 Gate 2 授权；净分支相对 `origin/main` 零差异。原 Todo `todo_8e1478f4ff4ae0ff03c66acf` 经原生 `todo update` 增列 `README.md`（5 项扩为 6 项），并于 2026-12-24 02:34:39 重新领取租约（`baseline_head=9a088d5`），原单任务基线守卫未被实际执行，不按“原基线核验通过”记录；冻结契约、Goal 五项写入范围和 Gate 1 授权均未变，不得将重新领租重置基线作为常规做法。
- **未运行项**：真实模型调用、真实客户样本、人工浏览器验收、主机 OS 用户隔离确认、旧 Excel 批量脚本执行、批量评测与 V2–V6、远端 CI 结果（由 GitHub 触发，不在此等待）；合成桩证据不替代上述真实验收。
