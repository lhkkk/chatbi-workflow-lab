# Quality & Verification Evidence: v3-attr-auth

## 1. LoopX 质量凭据 (Change Quality Receipt)
- **Status**: `PASSING (Strict Mode Verified)`
- **Review Engine**: `Default Semantic Review`
- **Diff SHA256 (scan scope)**: `dcc9cf3fb2cb29e88be533287d1dee5bda1fa33fe190c58019d77a6f7b2334b6`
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
| `REQ-GATE-1:typecheck` | current | `npm run typecheck` | exact_scope | real | current | change-quality:passed | `npm run typecheck` | `0` | 覆盖核心类型与接口定义 | 无 | e52b75209e3b2298c852d9100e013a3333ccaa62 | 1e77e5832dee2c7ab984e8f42147c97bacf0847578188c7f28eae93047a8480e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:lint` | current | `npm run lint` | exact_scope | real | current | change-quality:passed | `npm run lint` | `0` | 语法与格式校验 | 无 | e52b75209e3b2298c852d9100e013a3333ccaa62 | 1e77e5832dee2c7ab984e8f42147c97bacf0847578188c7f28eae93047a8480e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:build` | current | `npm run build` | exact_scope | real | current | change-quality:passed | `npm run build` | `0` | 产物构建与 CLI 入口健康度 | 无 | e52b75209e3b2298c852d9100e013a3333ccaa62 | 1e77e5832dee2c7ab984e8f42147c97bacf0847578188c7f28eae93047a8480e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |
| `REQ-GATE-1:test` | current | `npm run test` | exact_scope | real | current | change-quality:passed | `npm run test` | `0` | 单测套件与独立断言 | 依赖本地环境 | e52b75209e3b2298c852d9100e013a3333ccaa62 | 1e77e5832dee2c7ab984e8f42147c97bacf0847578188c7f28eae93047a8480e | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | no | passed |

## 5. 证据新鲜度失效矩阵 (Freshness Invalidation Matrix)

| Trigger | Observed | State | Effect |
|---|---|---|---|
| scope_fingerprint | 1e77e5832dee2c7ab984e8f42147c97bacf0847578188c7f28eae93047a8480e | current | 指纹漂移会使全部证据投影为 stale |
| headRefOid | e52b75209e3b2298c852d9100e013a3333ccaa62 | current | head 漂移会使门禁证据 stale，必须在新 head 重跑 |
| contract_revision | 750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903 | recorded | 04-contract.md 变化只走 Gate1 SHA，不使运行期证据自动失效 |
| docs-only diff | no | recorded | 纯 docs / 非契约 *.md 变更不使代码证据失效 |
| package.json / package-lock.json | unchanged | current | 依赖 blob 变化使全部 Test 行失效 |

## 6. 需求追溯 (REQ-TRACE-3)

- 无未追踪需求 WARN（02-prd.md 的 REQ 均已在 03-stories.md / 04-contract.md 追踪，或胶囊未提供）。

## 7. CODE 第 1 轮执行记录（首个核心实现，暂停等待真实业务变更演练）

> §1–§6 为 `bin/loopx-flow check --goal-id v3-attr-auth-goal` 自动生成的真实质量凭据原文，未改写；本节记录 CODE 第 1 轮实现范围与暂停点，不硬编码自身指纹。

- **Gate 1 冻结**：负责人 `lhkkk` 在 PR #9 发布 `gate=1;mode=single_owner;contract_sha=750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903;spec_commit=03e3dc73f19062fa7ab05fd726d80eae83fe1708;approver=lhkkk`；`approve contract`、`gate verify contract/decisions` 均 `[GATE PASS]`，冻结标记提交 `dcf1093600f58fc5d31a912c38a9d0945ac459bf`。
- **TDD 顺序**：失败测试提交 `b6e98a1cde34d043d3781dd61bccd7e17b630bd0` → 核心实现提交 `d3f69f22a45e4e24983c1315405349e706432fc5`（`src/workflow_lab/chatbi_attributes.py` 的 `extract`/`derive_attributes`/`merge_slots`/`apply_perspective`，11 项新增单测通过）；证据提交 `946abe0f3c51016fd5e9661b124b75a792769bdb`。
- **暂停点**：按负责人要求暂停，等待真实业务变更演练；未切审核中、未代签、未合入。

## 8. 真实业务变更与中断恢复演练（同一开发者续跑）

- **变更来源**：负责人于 `2026-12-25T07:18:13Z` 在本卡提出真实业务变更：当查询“甲地到乙地流量”缺少时间时，不再追问用户，而是默认补齐为“昨天”并标注 `time_source="default_yesterday"`；其余缺参仍追问。
- **契约冲突与处置**：该变更与 Gate 1 冻结契约 `750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903` 的 `DEC-01` / `REQ-TIME-01` / §2.4 / `V3-02`（缺时间 `202 clarification`）冲突。按“禁止代签 Gate 1 / 不得擅自修改冻结范围”约束，**冻结的 `04-contract.md`、`01-decisions.md`、`02-prd.md`、`03-stories.md` 一字不改**，`bin/loopx-flow gate verify contract v3-attr-auth` 仍 `[GATE PASS]`；变更预期以 `CHANGE_OVERRIDES` 显式记录在 `tests/test_chatbi_attributes.py`，并在本节登记待负责人正式修订契约与重新发布 Gate 1（不代签）。
- **中断恢复核对**：续跑先核对 PR #9、HEAD `946abe0f3c51016fd5e9661b124b75a792769bdb`、工作区干净、Goal `v3-attr-auth-goal` 与已有 157 passed 证据；未重做已完成实现、未重置基线、未新建或改派任务。
- **TDD 顺序**：先提交失败测试 `07f9e25527b94fd06f52ac8409d6ee6989d6c77a`（4 项失败，覆盖默认昨天、单端视角不变量、其余缺参追问），再提交实现 `e52b75209e3b2298c852d9100e013a3333ccaa62`。
- **实现与断言**：`extract` 的 `timeRange` 增加 `time_source`（`explicit`/`default_yesterday`/拒绝态 `null`）；`apply_perspective` 在两端与方向可解析且通过鉴权时，缺时间默认 `昨天` 并标注 `time_source="default_yesterday"`，直接生成标准问题（203 normal/degraded_candidate），不再追问；端点等其余缺参仍返回 202 `clarification`（`missingSlots=["endpoints"]`）；403 空值结构与物理流向/权限不变量保持不变。新增 3 项变更测试，V3 单测 14 passed。
- **门禁与收据**：`npm run verify` 全绿（mypy strict 19 文件、ruff、wheel、`pytest -q` **160 passed**）；`bin/loopx-flow check --goal-id v3-attr-auth-goal` 严格收据 `ok=true`，`Default Semantic Review` blocker 0 / advisory 0；`gate verify contract/decisions` 均 `[GATE PASS]`。
- **未运行与待办**：两层 Flask 接线、Streamlit 页面、哨兵 Observe、真实模型与 41 条真实样本（SHIY-5）、Gate 2 独立复核与归档；**契约修订与 Gate 1 重新冻结待负责人亲自完成**，未代签、未合入。

## 9. 正式修订冻结契约（负责人授权，待重签 Gate 1）

> §8 记录的是「中断恢复演练期间不改写冻结文档」的阶段处置；本节为该演练之后的独立步骤：负责人已明确同意正式修订冻结契约，授权回写 `DEC-01` / `REQ-TIME-01` 并删除测试内 `CHANGE_OVERRIDES`。

- **修订范围**：`01-decisions.md`（`ADR-V3-01`、`Streamlit` 展示口径）、`02-prd.md`（`REQ-TIME-01`、`V3-02`、反例）、`03-stories.md`（`Story-1` 保持与 `AC-1` 1:1）、`04-contract.md`（`REQ-TIME-01`、§2.1 `timeRange`/`time_source`、§2.2.1、§2.4、§2.5 F2、§3 `BINDING-ALL` 15 键、§4.0 标签矩阵、`V3-02` 203 夹具、AC-1、Verification Plan、任务表）、`tests/test_chatbi_attributes.py`（删除 `CHANGE_OVERRIDES`，直接按 `CORE_KEYS` 含 `time_source` 与修订后夹具逐字段深比较）。
- **契约变更**：`V3-02` 由 202 `clarification`（缺时间追问）改为 203 `normal`（默认补齐“昨天”、`timeRange.time_source="default_yesterday"`、顶层 `time_source="default_yesterday"`）；显式时间为 `explicit`、403/400/500 为 `null`；其余缺参仍返回 202 `clarification`（`missingSlots=["endpoints"]`）；`BINDING-ALL` 由 14 键增至 15 键（新增 `$.time_source`）。
- **固定版 `24b1870` 实测反应**：`gate verify contract` 因新 SHA 与锁定基线 `750cff4e679b4d88ae8a7b0e4bd27f2172c2af78979afc8e82ce28c9aa18d903` 不一致而 `[FAIL-CLOSED] CONTRACT_TAMPERED`（`exit=1`，物理熔断，属预期）；`gate verify decisions` 仍 `[GATE PASS]`（文本校验）；`status --next` 为 `NOT_VERIFIED`、`stage=gate1`、`gate1_contract=blocked/reason_code=contract_tampered`；`check` 在重签前受 `verifyContractStage` 阻断。真实反应已记入本机 `.local/loopx-experience/v3-dev.md`。
- **本轮验证**：`npm run verify` 全绿（mypy strict、ruff、wheel、`pytest -q` **160 passed**）；固定版 `contract-spec.js verify` `ok=true`（`goal_id=v3-attr-auth-goal`、`Story-1`–`Story-4` 与 AC 1:1、写入范围解析覆盖源码 glob、测试 glob 与 `05-evidence.md`）；8 条夹具 JSON 解析与 `BINDING-ALL` 15 键一致。
- **交接与待签**：推送 PR #9 后由 `approve contract v3-attr-auth --prepare` 生成新 `contract_sha` 与 Gate 1 授权评论模板，**待负责人亲自在 PR #9 重签 Gate 1**；执行方不代签、不合入、不切审核中，重签后再执行 `approve contract` 与 `check` 刷新严格收据。

## 10. CODE 第 2 轮：新 Gate 1 重签与 Flask 两层接线

- **Gate 1 重签**：负责人 `lhkkk` 于 `2026-12-25T07:38:05Z` 在 PR #9 发布 `gate=1;mode=single_owner;contract_sha=29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed;spec_commit=e04d16deb55254210576b92479efe59aa0d6f100;approver=lhkkk;...`；`bin/loopx-flow approve contract v3-attr-auth` 锁定新指纹，`gate verify contract/decisions` 均 `[GATE PASS]`，审批落款提交 `289441e613ced1e0952fdc6fff7dc68c381dacc4`。
- **TDD 顺序**：先提交两层回归失败测试 `3a95504d838ddc3cced29d73fe4518c3c69a185b`（`ModuleNotFoundError: workflow_lab.chatbi_v3`），再提交实现 `67987692547142faa53b900ec6d97b5efc030e5c`。
- **两层接线**：新增 `src/workflow_lab/chatbi_v3.py`（`V3Directives`、`parse_v3_directives`、`V3Engine`、`_envelope`）；`chatbi_algorithm.algorithm()` 与 `chatbi_orchestrator.orchestrator()` 新增可选 `v3` 注入参数，未注入时 V1/V2 逐字段不变。编排层前置鉴权、算法层抽取与视角转换、两类 403 计数与空值结构、缺时间默认补齐昨天与 `time_source`、多结果 `X-ChatBI-Results: list` 协商与缺头 400 `MULTI_RESULT_UNSUPPORTED`、脱敏白名单与零提交均已按 §2.2/§3/§4.0 落实。
- **回归与未运行**：新增 `tests/test_chatbi_attr_contract.py`（8 条夹具 + `NEG-AUTH-01` + 缺列表头 400 + 会话隔离，共 11 项），`npm run verify` 全绿（mypy strict、ruff、wheel、`pytest -q` **171 passed**），固定版 `contract-spec.js verify` `ok=true`；Streamlit 页面、真实模型与 41 条真实样本（SHIY-5）、Gate 2 独立复核与归档仍未运行。
