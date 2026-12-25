# Quality & Verification Evidence: v3-attr-auth

## 1. LoopX 质量凭据 (Change Quality Receipt)
- **Status**: `PASSING (Strict Mode Verified)`
- **Review Engine**: `Default Semantic Review`
- **Diff SHA256 (scan scope)**: `3768d8459bfc2147639af57097785a68b269b7550158d31734fe29ca1e2f3cdc`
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
| `REQ-GATE-1:typecheck` | current | `npm run typecheck` | exact_scope | real | current | change-quality:passed | `npm run typecheck` | `0` | 覆盖核心类型与接口定义 | 无 | 818a240d25606a59a88956791778b14c9dad5786 | 832779b209eeb8e17898fdcf00cf4c9bbfb1208699b235f4df2dd71d05bb5294 | 29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed | no | passed |
| `REQ-GATE-1:lint` | current | `npm run lint` | exact_scope | real | current | change-quality:passed | `npm run lint` | `0` | 语法与格式校验 | 无 | 818a240d25606a59a88956791778b14c9dad5786 | 832779b209eeb8e17898fdcf00cf4c9bbfb1208699b235f4df2dd71d05bb5294 | 29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed | no | passed |
| `REQ-GATE-1:build` | current | `npm run build` | exact_scope | real | current | change-quality:passed | `npm run build` | `0` | 产物构建与 CLI 入口健康度 | 无 | 818a240d25606a59a88956791778b14c9dad5786 | 832779b209eeb8e17898fdcf00cf4c9bbfb1208699b235f4df2dd71d05bb5294 | 29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed | no | passed |
| `REQ-GATE-1:test` | current | `npm run test` | exact_scope | real | current | change-quality:passed | `npm run test` | `0` | 单测套件与独立断言 | 依赖本地环境 | 818a240d25606a59a88956791778b14c9dad5786 | 832779b209eeb8e17898fdcf00cf4c9bbfb1208699b235f4df2dd71d05bb5294 | 29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed | no | passed |

## 5. 证据新鲜度失效矩阵 (Freshness Invalidation Matrix)

| Trigger | Observed | State | Effect |
|---|---|---|---|
| scope_fingerprint | 832779b209eeb8e17898fdcf00cf4c9bbfb1208699b235f4df2dd71d05bb5294 | current | 指纹漂移会使全部证据投影为 stale |
| headRefOid | 818a240d25606a59a88956791778b14c9dad5786 | current | head 漂移会使门禁证据 stale，必须在新 head 重跑 |
| contract_revision | 29b7ec6fff883d57836d981c574015d801fd7ecee4ff36a7ed2fefbc6dcbf9ed | recorded | 04-contract.md 变化只走 Gate1 SHA，不使运行期证据自动失效 |
| docs-only diff | no | recorded | 纯 docs / 非契约 *.md 变更不使代码证据失效 |
| package.json / package-lock.json | unchanged | current | 依赖 blob 变化使全部 Test 行失效 |

## 6. 需求追溯 (REQ-TRACE-3)

- 无未追踪需求 WARN（02-prd.md 的 REQ 均已在 03-stories.md / 04-contract.md 追踪，或胶囊未提供）。
