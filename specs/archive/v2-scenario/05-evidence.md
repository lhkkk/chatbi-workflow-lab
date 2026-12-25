# Quality & Verification Evidence: v2-scenario

## 1. LoopX 质量凭据 (Change Quality Receipt)
- **Status**: `PASSING (Strict Mode Verified)`
- **Review Engine**: `Default Semantic Review`
- **Diff SHA256 (scan scope)**: `d6471330d0151d18739d1d634f293d150e48459f6a1f17cb4d50c60878e0e840`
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
| `REQ-GATE-1:typecheck` | current | `npm run typecheck` | exact_scope | real | current | change-quality:passed | `npm run typecheck` | `0` | 覆盖核心类型与接口定义 | 无 | 00b4f23c52176076911f4743091b631fbd6cf88c | 605f66996d303c28e1a9b0d454ba494b6e102996c9c99dd7bf920149f541f0ec | 255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea | no | passed |
| `REQ-GATE-1:lint` | current | `npm run lint` | exact_scope | real | current | change-quality:passed | `npm run lint` | `0` | 语法与格式校验 | 无 | 00b4f23c52176076911f4743091b631fbd6cf88c | 605f66996d303c28e1a9b0d454ba494b6e102996c9c99dd7bf920149f541f0ec | 255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea | no | passed |
| `REQ-GATE-1:build` | current | `npm run build` | exact_scope | real | current | change-quality:passed | `npm run build` | `0` | 产物构建与 CLI 入口健康度 | 无 | 00b4f23c52176076911f4743091b631fbd6cf88c | 605f66996d303c28e1a9b0d454ba494b6e102996c9c99dd7bf920149f541f0ec | 255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea | no | passed |
| `REQ-GATE-1:test` | current | `npm run test` | exact_scope | real | current | change-quality:passed | `npm run test` | `0` | 单测套件与独立断言 | 依赖本地环境 | 00b4f23c52176076911f4743091b631fbd6cf88c | 605f66996d303c28e1a9b0d454ba494b6e102996c9c99dd7bf920149f541f0ec | 255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea | no | passed |

## 5. 证据新鲜度失效矩阵 (Freshness Invalidation Matrix)

| Trigger | Observed | State | Effect |
|---|---|---|---|
| scope_fingerprint | 605f66996d303c28e1a9b0d454ba494b6e102996c9c99dd7bf920149f541f0ec | current | 指纹漂移会使全部证据投影为 stale |
| headRefOid | 00b4f23c52176076911f4743091b631fbd6cf88c | current | head 漂移会使门禁证据 stale，必须在新 head 重跑 |
| contract_revision | 255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea | recorded | 04-contract.md 变化只走 Gate1 SHA，不使运行期证据自动失效 |
| docs-only diff | no | recorded | 纯 docs / 非契约 *.md 变更不使代码证据失效 |
| package.json / package-lock.json | unchanged | current | 依赖 blob 变化使全部 Test 行失效 |

## 6. 需求追溯 (REQ-TRACE-3)

- 无未追踪需求 WARN（02-prd.md 的 REQ 均已在 03-stories.md / 04-contract.md 追踪，或胶囊未提供）。

## 7. 更正说明与历史验收记录（CODE 第 3 轮合并保留）

> 本页 §1–§6 为 `bin/loopx-flow check --goal-id v2-scenario-goal` 自动生成的真实质量凭据原文，未改写；§7 从 `git show HEAD:specs/features/v2-scenario/05-evidence.md` 找回并保留 SPEC 1–3 与 CODE 1–2 历史验收记录，同时更正其中不准确表述。本页为证据快照，不硬编码自身指纹；最终完整提交号、刷新后的收据标识与提交后核验记于 SHIY-8 任务结论与 PR 正文。

### 7.0 本轮更正与核实要点

- **上轮 pre-review 表述更正**：DeepSeek CODE 第 2 轮复核实测为 L0 六项通过、`governance-invariants-lint` 治理检查两条失败、`typecheck-all` 缺 L1 回执；此前 CODE 1–2 记录中“L0 静态 7 项全通过、仅内部回执缺失”的说法已更正。
- **本轮修复环境核实**：负责人已在登记工作树将本地 `lib` 链接至固定版完整原库并开启本 Goal 质量资格，`bin/loopx-flow check --goal-id v2-scenario-goal` 与完整 `pre-review` 通过：L0 七项、受影响 L1 节点 `typecheck-all` 与严格收据均通过；未改代码、契约、工具、权限、基线，未启用任何豁免。
- **收据字段说明**：§1 的 Diff SHA256 与 §4 的 `Scope Fingerprint` 为 `check` 证据回写前的扫描快照；权威收据标识以 `loopx change-quality verify` 输出的 `receipt_id` / `scope_fingerprint` 为准（提交后如按正式机制刷新，以最终核验为准）。
- **历史页头状态**：原 CODE 第 2 轮页头（`Status: CODE ROUND 2`、`Business AC-1–AC-10: PASSED`，145 passed）已由本页 §1 的本轮真实收据 `PASSING (Strict Mode Verified)` 取代，历史验收明细保留于 §7.1–§7.6。
- **无本机路径秘密**：本页仅记录核实事实与相对路径，不含本机绝对私有路径、密钥、真实样本或原始日志。

### 7.1 SPEC 第 1 轮历史执行快照

> 历史快照，对应提交 `51dfc767f378fac39f0fa9540b317261062407f7`（SPEC 第 1 轮，DeepSeek 复核未通过并写入 `shiy8_rework`）；保留真实原始结论，不追认为当前轮次证据。

| 项目 | 命令 / 方法 | 历史结果 |
|---|---|---|
| 契约结构校验 | `contract-spec verify`（固定版 `24b1870`） | `ok=true`，`errors=[]`，4 Story、写范围 1 项 |
| LoopX 状态与漂移 | `bin/loopx-flow status --next v2-scenario --format json` | `result=SUCCESS`，`drift_alarms=[]`，`gate1_contract=absent` |
| 环境与门禁配置 | `bin/loopx-flow doctor` | 通过；`single_owner`、分支保护匹配；1 告警 change-quality 资格未启用 |
| 四项工程检查 | `npm run verify` | 全绿；`pytest -q` 76 passed |
| 合成夹具 JSON 解析 | 解析 `04-contract.md` 内嵌 JSON 块 | 27 个合法（1 模板 + 26 用例） |
| 干净检出可复现 | `git archive HEAD` 导出复跑 | 文件清单完整、契约校验 `ok=true`、27 JSON 块合法 |
| 独立评审结论 | DeepSeek SPEC 第 1 轮复核 | 未通过，8 项规格矛盾写入 `shiy8_rework`，触发 SPEC 第 2 轮 |

### 7.2 SPEC 第 2 轮历史执行快照

> 历史快照，对应提交 `9e87779bcb50b7ee1d3c5923a77faebb04daf67c`（SPEC 第 2 轮，DeepSeek 复核未通过并写入 `shiy8_rework` 触发 SPEC 第 3 轮）；保留真实原始结论，不追认为当前轮次证据。

按 `shiy8_rework` 清单集中修复：Story↔AC 映射、F8 状态码与 P2 口径、UNK-01 输入与 F6 冲突、L1-EX-02 参考规则事实、V1 冻结快照兼容与输入隔离、预期来源与确定性分值、提示文案与桩指令边界、绑定与两层比较协议。

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 契约结构校验 | `node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json` | `ok=true`，`errors=[]`，`goal_id=v2-scenario-goal`，4 Story，写范围 1 项 |
| Story↔AC 一致性 | 核对 `03-stories.md`、`04-contract.md` AC 矩阵、`05-evidence.md` | 通过：Story-1–Story-4 与 AC-1–AC-10 全量映射，无悬空 AC 引用 |
| 合成夹具 JSON 解析与字段完整 | 解析 `04-contract.md` 内嵌 JSON 块并核对 `expected_source`、`BINDING-ALL` 绑定键 | 27 个 JSON 块合法（1 模板 + 26 用例），每例均含 `expected_source` 且 `expected` 与 `BINDING-ALL` 15 个键完全一致 |
| 归档路径与 V1 回归核查 | 检索 `specs/archive/basic-chat/` 引用与 `tests/test_chatbi_contract.py` 差异 | 通过：V2 夹具仅从本特性契约读取；会填场景的用例避开 V1 夹具 A/B，同输入用例限拒绝路径；V1 归档与测试未改 |
| 四项工程检查 | `npm run verify`（typecheck / lint / build / test） | 全绿；`pytest -q` 76 passed（V1 基线 76 项持续通过） |
| LoopX 状态与漂移 | `bin/loopx-flow status --next v2-scenario --format json` | `drift_alarms=[]`、`gate1_contract=absent`、`github_pr=ok`；因 PR #5 仍为 Draft，`pr_review` readiness=false → `result=BLOCKED`（SPEC 送审阶段预期，非漂移） |
| 干净检出可复现 | `git archive HEAD` 导出复跑契约校验与 JSON 解析 | 提交后核验，结果记于 SHIY-8 任务结论，不追写本文件自指指纹 |
| 独立评审结论 | DeepSeek SPEC 第 2 轮复核 | 未通过，确定性分值复算、AMB-03/AMB-02 参考事实、V1 实现层兼容、AC-6 与属性口径等 6 项写入 `shiy8_rework`，触发 SPEC 第 3 轮 |

### 7.3 SPEC 第 3 轮核验记录（仅规格包与基线门禁）

按 `shiy8_rework` 清单集中修复：确定性分值复算（地市/省际 1.0、终端用户 0.5）、AMB-03 桩注入 201 与 `thirdScene=""` 口径、AMB-02 二级默认 `地域流量分析`、V1 实现层兼容适配器与 P8 范围、AC-6 与残留编号清理、五键属性集合与逐用例推导。

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 契约结构校验 | `node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json` | `ok=true`，`errors=[]`，`goal_id=v2-scenario-goal`，4 Story，写范围 1 项 |
| 合成夹具 JSON 解析与绑定一致 | 解析 `04-contract.md` 内嵌 JSON 块并核对 `expected_source` 受控标签、`BINDING-ALL`、`§2.5` 属性表 | 27 个 JSON 块合法（1 模板 + 26 用例），每例 `expected` 与 `BINDING-ALL` 15 键一致；`expected_source` 全为受控标签组合；§2.5 逐用例属性表 18 项与 `expected` 完全一致、其余 8 项错误/拒绝用例为 `{}`/`[]` |
| Story↔AC 一致性 | 核对 `03-stories.md`、`04-contract.md` AC 矩阵、`05-evidence.md` | 通过：Story-1–Story-4 与 AC-1–AC-10 全量映射，无悬空 AC 引用，无残留 `P1–P7` 旧编号 |
| 四项工程检查 | `npm run verify`（typecheck / lint / build / test） | 全绿；`pytest -q` 76 passed（V1 基线 76 项持续通过） |
| LoopX 状态与漂移 | `bin/loopx-flow status --next v2-scenario --format json` | `drift_alarms=[]`、`gate1_contract=absent`、`github_pr=ok`；因 PR #5 仍为 Draft，`pr_review` readiness=false → `result=BLOCKED`（SPEC 送审阶段预期，非漂移） |
| 干净检出可复现 | `git archive HEAD` 导出复跑契约校验与 JSON 解析 | 提交后核验，结果记于 SHIY-8 任务结论 |

### 7.4 CODE 第 1 轮执行与验收记录

> 历史证据快照分为 SPEC 第 1 轮（`51dfc767…`）、SPEC 第 2 轮（`9e87779b…`）、SPEC 第 3 轮（`963f282…`）、Gate 1 冻结（`ae46f3e…` / `31a745c…`）与 CODE 失败测试（`91be79b…`）；本文件不硬编码自身指纹，最终完整提交号、PR 编号与提交后核验结果记于 SHIY-8 任务结论与 PR 正文。

**Gate 1 与写入范围**：负责人 `lhkkk` 在 PR #5 发布 `gate=1;mode=single_owner;contract_sha=255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea;spec_commit=ae46f3e…`，`bin/loopx-flow gate verify contract v2-scenario` 与 `gate verify decisions v2-scenario` 均 `[GATE PASS]`，已有冻结直接复用、未重复批准。按冻结契约第 7 行 Allowed Write Scope 仅写入 `src/workflow_lab/chatbi_*.py`、`tests/test_chatbi_*.py`、`specs/features/v2-scenario/05-evidence.md`；V1 归档、既有测试、冻结契约、README、工作流配置与分支保护未改，未重置基线。

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 失败测试先行（t2） | `tests/test_chatbi_scenario_contract.py` 在 `91be79b`（实现前） | `ModuleNotFoundError: workflow_lab.chatbi_scenario`，可复现失败；随后提交实现 `2ac400a…` |
| 26 例三层两层深比较 | `uv run --frozen python -m pytest -q tests/test_chatbi_scenario_contract.py` | 26 passed：按冻结契约 §4.0 拆分真实 HTTP 负载与桩指令，`/task/process` 与 `/algorithm/analyze` 按 `BINDING-ALL` 15 键逐字段一致，动态 `requestId` 透传一致 |
| 规则反例与不变量 | `uv run --frozen python -m pytest -q tests/test_chatbi_scenario_rules.py` | 16 passed：无按题目硬编码、确定性分值 1.0/0.5/<0.5、地域豁免、映射全分支、审计日志白名单 |
| V1 回归与兼容（P8） | 独立可注入 V2 适配器，未注入时 V1 路径逐字不变 | `tests/test_chatbi_contract.py` 等 76 项 V1 用例持续通过，夹具 A/B 快照未改 |
| 四项工程检查 | `npm run verify`（typecheck / lint / build / test） | 全绿；`mypy strict` 15 文件无问题、`ruff` 全通过、wheel 构建成功、118 passed |
| LoopX 写范围与租约 | `bin/loopx-flow check` 写范围核验、`loopx todo list --goal-id v2-scenario-goal`、`bin/loopx-flow doctor` | 写范围 `contract_allowed_write_scope` 通过；仅 `user_gate` done、无其他 agent 租约；`drift_alarms=[]`（推送后）；`single_owner` 与分支保护匹配 |
| PR 与 CI | `gh pr view 5` / `gh pr checks 5` | PR #5 Draft OPEN，`baseRefName=main`，最终提交与远端一致；CI 结果记于 SHIY-8 任务结论 |

**未启用项说明（更正，历史快照）**：该轮 `v2-scenario-goal` 的 `change_quality_qualification.enabled` 未启用，`bin/loopx-flow check` 在严格质量收据阶段 fail-closed、`change_quality_verify=not_applicable`。上轮关于 `pre-review` L0 七项全通过、仅工具内部回执缺失的说法不准确：DeepSeek CODE 第 2 轮复核实测为 L0 六项通过、`governance-invariants-lint` 两条失败、`typecheck-all` 缺 L1 回执。该轮按授权边界未擅自启用门禁或修改工具配置，以 `npm run verify` 与 LoopX 门禁/状态检查作为当轮证据。

### 7.5 CODE 第 2 轮执行与验收记录

> 按 DeepSeek CODE 第 1 轮复核写入的 `shiy8_rework`（基线 `2ddd12d4115261b61c11567c7a9936c003bf37e3`）集中修复 4 项阻断项；仍受 Gate 1 冻结契约与 Allowed Write Scope 约束，仅写 `src/workflow_lab/chatbi_*.py`、`tests/test_chatbi_*.py`、`specs/features/v2-scenario/05-evidence.md`。本文件为证据快照，不硬编码自身指纹；最终完整提交号、PR 编号与提交后核验记于 SHIY-8 任务结论与 PR 正文。

| 返修项 | 修复与核验方法 | 结果 |
|---|---|---|
| 1. V2 页面/Drive | `chatbi_web.py render()` 展示一级/二级/三级场景与 `thirdSceneConfidence`（无置信度显示“待确认”）、补问 `preservedSlots` 已知条件、降级只读警示与脱敏原因；`ATTR_KEYS` 部分属性安全读取，避免 `KeyError`；`main()` 无提交入口；新增 `tests/test_chatbi_scenario_ui.py`（11 项 AppTest） | 11 passed：三态展示、部分属性安全（L1-EX-02/L1-EX-03/L2-EX-02/L3-EX-02/L3-EX-05）、补问保留（AMB-01/AMB-02/UNK-01）、降级只读（MF-01）、无提交按钮；V1 `tests/test_chatbi_ui.py` 断言未改 |
| 2. 参考 F6 规则关键词 | `chatbi_scenario.py` 补全 `FLOW_KEYWORDS`（含客户/地域/省份/idc/城域网/man/专线/top/top10/top20/top1000/排名/清单/详情/topip/结算详情/结算数据/细分/剔除/对应/经过）与 `ANOMALY_KEYWORDS`（含 `cdntype` 及参考长尾异常短语）；`classify_level1` 对齐参考优先级与结算豁免；`test_reference_keyword_sets_complete` 与 10 条非 fixture 关键词反例 | `昨天甲地到乙地客户top10`、`昨天甲地结算详情数据` 等判一级 `流量流向分析`，`昨天甲地cdntype统计` 判 `异常流量分析`；规则反例合计 32 passed，无按题目硬编码 |
| 3. 权限边界 | `ScenarioEngine.allows` 增加 `binding.subject.strip()` 与 `binding.token.strip()` 非空校验，对齐 V1 `Binding.allows`；`_run_model(text, models)` 改为传入用户输入 `text` | 4 组空主体/空白主体/空 token/空端点拒绝反例 + 完整绑定接受/越权端点拒绝；26 用例断言 `model_texts == [payload["userInput"]]` |
| 4. 测试反例与 Observe | `test_chatbi_scenario_contract.py` 的 `build_layers` 通过 `engine.seed_session` 真实预置 `PB-04` 上一会话场景，断言 prior 状态仍在且两套响应均无 prior 场景值残留；运行时向 `ScenarioEngine` 注入 `SENTINEL`（假密钥/样本/私有路径），扫描双层响应、Streamlit 页面结果区、caplog 与 capsys，并核对七键审计白名单 | 26 例两层深比较全部通过；`SENTINEL` 未在响应/页面/日志出现；日志事件仅含 `requestId`、`statusCode`、`resultType`、`modelStatus`、`modelError`、`elapsedMs`、`errorCode` |

**测试数量与四项工程检查**：`tests/test_chatbi_scenario_contract.py` 26 passed、`tests/test_chatbi_scenario_rules.py` 32 passed、`tests/test_chatbi_scenario_ui.py` 11 passed（V2 合计 69 passed）+ V1 回归 76 passed = `npm run verify` 全绿：`mypy strict` 16 文件无问题、`ruff` 全通过、wheel 构建成功、`pytest -q` **145 passed**。

**Gate 1 与 LoopX（更正，历史快照）**：`bin/loopx-flow gate verify contract v2-scenario` 与 `gate verify decisions v2-scenario` 均 `[GATE PASS]`（`contract_sha=255de02348bd6d8159aba6cd6d52e6310c567ce158b576f8efe029a84dd3fbea`）；`doctor` 通过、`drift_alarms=[]`。该轮 `change_quality_qualification=disabled`、Draft PR `pr_review readiness=false` 与 `pre-review` L0 六项通过 / 治理检查两条失败 / L1 缺回执均为当轮历史状态；CODE 第 3 轮负责人已链接本地 lib 至固定版完整原库并开启本 Goal 质量资格，本轮 `check --goal-id v2-scenario-goal` 后 L0 七项、L1 与严格收据均通过。未代签或合入。

### 7.6 未运行项

- 真实模型与 41 条真实样本、真实客户数据、原始日志与人工浏览器视觉验收（SHIY-5 另行处理）。
- 主机 OS 用户隔离确认、旧 Excel 批量脚本与批量评测（V6 范围）。
- Gate 2 独立复核与归档（由负责人/评审执行，不得自动合入或代签）。
