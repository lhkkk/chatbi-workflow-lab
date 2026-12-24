# Quality & Verification Evidence: v2-scenario

- **Status**: CODE ROUND 1（Gate 1 已冻结并执行合成验收；待独立评审与 Gate 2）
- **Feature**: `v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`
- **Business AC-1–AC-10**: `PASSED`（26 个冻结合成用例两层深比较与规则反例全部通过；真实模型与 41 条真实样本仍未运行）

## 1. SPEC 第 1 轮历史执行快照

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

## 2. SPEC 第 2 轮历史执行快照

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

## 3. SPEC 第 3 轮核验记录（仅规格包与基线门禁）

按 `shiy8_rework` 清单集中修复：确定性分值复算（地市/省际 1.0、终端用户 0.5）、AMB-03 桩注入 201 与 `thirdScene=""` 口径、AMB-02 二级默认 `地域流量分析`、V1 实现层兼容适配器与 P8 范围、AC-6 与残留编号清理、五键属性集合与逐用例推导。

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 契约结构校验 | `node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json` | `ok=true`，`errors=[]`，`goal_id=v2-scenario-goal`，4 Story，写范围 1 项 |
| 合成夹具 JSON 解析与绑定一致 | 解析 `04-contract.md` 内嵌 JSON 块并核对 `expected_source` 受控标签、`BINDING-ALL`、`§2.5` 属性表 | 27 个 JSON 块合法（1 模板 + 26 用例），每例 `expected` 与 `BINDING-ALL` 15 键一致；`expected_source` 全为受控标签组合；§2.5 逐用例属性表 18 项与 `expected` 完全一致、其余 8 项错误/拒绝用例为 `{}`/`[]` |
| Story↔AC 一致性 | 核对 `03-stories.md`、`04-contract.md` AC 矩阵、`05-evidence.md` | 通过：Story-1–Story-4 与 AC-1–AC-10 全量映射，无悬空 AC 引用，无残留 `P1–P7` 旧编号 |
| 四项工程检查 | `npm run verify`（typecheck / lint / build / test） | 全绿；`pytest -q` 76 passed（V1 基线 76 项持续通过） |
| LoopX 状态与漂移 | `bin/loopx-flow status --next v2-scenario --format json` | `drift_alarms=[]`、`gate1_contract=absent`、`github_pr=ok`；因 PR #5 仍为 Draft，`pr_review` readiness=false → `result=BLOCKED`（SPEC 送审阶段预期，非漂移） |
| 干净检出可复现 | `git archive HEAD` 导出复跑契约校验与 JSON 解析 | 提交后核验，结果记于 SHIY-8 任务结论 |

## 4. CODE 第 1 轮执行与验收记录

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

**未启用项说明（非漂移）**：`v2-scenario-goal` 的 `change_quality_qualification.enabled` 未启用（SPEC 各轮 doctor 已记录同一告警），因此 `bin/loopx-flow check` 在严格质量收据阶段 fail-closed、`change_quality_verify=not_applicable`；`bin/loopx-flow pre-review` 的 L0 静态检查 7 项全通过（含 `write-scope-guard`），仅固定版工具内部 `governance-invariants-lint`/`typecheck-all` 运行时回执缺失。按授权边界未擅自启用门禁或修改工具配置，以 `npm run verify` 与 LoopX 四项门禁/状态检查作为本轮质量证据。

## 5. 未运行项

- 真实模型与 41 条真实样本、真实客户数据、原始日志与人工浏览器视觉验收（SHIY-5 另行处理）。
- 主机 OS 用户隔离确认、旧 Excel 批量脚本与批量评测（V6 范围）。
- Gate 2 独立复核与归档（由负责人/评审执行，不得自动合入或代签）。
