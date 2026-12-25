# Quality & Verification Evidence: v3-attr-auth

## 1. LoopX 质量凭据 (Change Quality Receipt)
- **Status**: `PASSING (Strict Mode Verified)`
- **Review Engine**: `Default Semantic Review`
- **Diff SHA256 (scan scope)**: `c4f4d5206161c5435d1b3601f56a5299d66614811d9fe5039300e873b1ed84e0`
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
| `REQ-GATE-1:typecheck` | current | `npm run typecheck` | exact_scope | real | current | change-quality:passed | `npm run typecheck` | `0` | 覆盖核心类型与接口定义 | 无 | d3f69f22a45e4e24983c1315405349e706432fc5 | 810bb577475e453dc423c3d9a05fd26888f38b70d91fd31e0d9bdb773da79e2e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:lint` | current | `npm run lint` | exact_scope | real | current | change-quality:passed | `npm run lint` | `0` | 语法与格式校验 | 无 | d3f69f22a45e4e24983c1315405349e706432fc5 | 810bb577475e453dc423c3d9a05fd26888f38b70d91fd31e0d9bdb773da79e2e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:build` | current | `npm run build` | exact_scope | real | current | change-quality:passed | `npm run build` | `0` | 产物构建与 CLI 入口健康度 | 无 | d3f69f22a45e4e24983c1315405349e706432fc5 | 810bb577475e453dc423c3d9a05fd26888f38b70d91fd31e0d9bdb773da79e2e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:test` | current | `npm run test` | exact_scope | real | current | change-quality:passed | `npm run test` | `0` | 单测套件与独立断言 | 依赖本地环境 | d3f69f22a45e4e24983c1315405349e706432fc5 | 810bb577475e453dc423c3d9a05fd26888f38b70d91fd31e0d9bdb773da79e2e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |

## 5. 证据新鲜度失效矩阵 (Freshness Invalidation Matrix)

| Trigger | Observed | State | Effect |
|---|---|---|---|
| scope_fingerprint | 810bb577475e453dc423c3d9a05fd26888f38b70d91fd31e0d9bdb773da79e2e | current | 指纹漂移会使全部证据投影为 stale |
| headRefOid | d3f69f22a45e4e24983c1315405349e706432fc5 | current | head 漂移会使门禁证据 stale，必须在新 head 重跑 |
| contract_revision | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | recorded | 04-contract.md 变化只走 Gate1 SHA，不使运行期证据自动失效 |
| docs-only diff | no | recorded | 纯 docs / 非契约 *.md 变更不使代码证据失效 |
| package.json / package-lock.json | unchanged | current | 依赖 blob 变化使全部 Test 行失效 |

## 6. 需求追溯 (REQ-TRACE-3)

- 无未追踪需求 WARN（02-prd.md 的 REQ 均已在 03-stories.md / 04-contract.md 追踪，或胶囊未提供）。

## 7. CODE 第 1 轮执行记录（首个核心实现，暂停等待真实业务变更演练）

> §1–§6 为 `bin/loopx-flow check --goal-id v3-attr-auth-goal` 自动生成的真实质量凭据原文，未改写；本节记录 CODE 第 1 轮实现范围、TDD 顺序与暂停点，不硬编码自身指纹。

- **Gate 1 冻结**：负责人 `lhkkk` 在 PR #9 发布 `gate=1;mode=single_owner;contract_sha=750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903;spec_commit=03e3dc73f19062fa7ab05fd726d80eae83fe1708;approver=lhkkk`，`bin/loopx-flow approve contract v3-attr-auth` 与 `gate verify contract/decisions` 均 `[GATE PASS]`；契约冻结标记提交 `dcf1093600f58fc5d31a912c38a9d0945ac459bf`。
- **TDD 顺序**：失败测试提交 `b6e98a1cde34d043d3781dd61bccd7e17b630bd0`（`tests/test_chatbi_attributes.py` 动态发现契约夹具、核心模块缺失导致可复现失败）→ 核心实现提交 `d3f69f22a45e4e24983c1315405349e706432fc5`（`src/workflow_lab/chatbi_attributes.py` + 测试修正，11 项新增单测全通过）。
- **写入范围**：仅 `src/workflow_lab/chatbi_attributes.py`、`tests/test_chatbi_attributes.py`、`specs/features/v3-attr-auth/05-evidence.md`；V1/V2 归档、既有测试、冻结契约、README、工作流配置与分支保护未改。测试通过 `Path("specs").glob("*/v3-attr-auth/04-contract.md")` 发现夹具，无硬编码 `specs/features/...`。
- **实现范围**：纯算法核心 `extract`（`timeRange` 与 `endpoints` 两项核心属性）、`derive_attributes`（§2.2.1 中文属性键）、`merge_slots`（缺时间补答保留两端与方向）、`apply_perspective`（权限优先、单次获准视角转换、非法二次交换在模型调用前拦截、双向拆分不合并、403 空值结构、DEC-04 降级态）；不含 Flask 两层接线、页面与 Observe 验证，留待真实业务变更演练后的后续 CODE 轮次。
- **门禁与收据**：`bin/loopx-flow check --goal-id v3-attr-auth-goal` 通过（L0/四门禁/严格收据 `ok=true`，`Default Semantic Review` blocker 0 / advisory 0）；`npm run verify` 全绿，`mypy strict` 19 文件无问题、`ruff` 全通过、wheel 构建成功、`pytest -q` 157 passed（V1/V2 基线 146 + V3 新增 11）。
- **未运行 / 暂停项**：两层 `/task/process` 与 `/algorithm/analyze` 接线、Streamlit 页面与哨兵 Observe、真实模型与 41 条真实样本（SHIY-5）、Gate 2 独立复核与归档；本轮按负责人要求暂停等待真实业务变更演练，未切审核中、未代签、未合入。
