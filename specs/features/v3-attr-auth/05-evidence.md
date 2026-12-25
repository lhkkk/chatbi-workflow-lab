# Quality & Verification Evidence: v3-attr-auth

> SPEC 证据快照（含第 1 轮基线与第 2 轮返修）。业务 AC-1–AC-4 的自动化执行留至 Gate 1 授权后，结果为 `NOT_RUN`；本文件不硬编码自身指纹，最终完整提交号、PR 编号与远端 CI 结果记于 SHIY-9 任务结论与 PR 正文。

## 1. 基线与 Goal 核对

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 仓库与基线 | `git remote -v`、`git rev-parse origin/main` | `https://github.com/lhkkk/chatbi-workflow-lab`，`main=ec7bdebea1b02220ff38cc42813ea666e08daf34`；特性分支 `feature/v3-attr-auth` 基于该 SHA |
| 固定版工具 | `bin/loopx-flow setup` | 检出 `24b1870c8a80e17acb155b95ace0d8158464d954`，工作树干净 |
| Goal 登记 | `LOOPX_REGISTRY=$PWD/.loopx/registry.json loopx bootstrap --project $PWD --goal-id v3-attr-auth-goal ...` | 已登记 `v3-attr-auth-goal`，state_file 已生成，全局 registry 同步 |
| change-quality 资格 | `loopx configure-goal --goal-id v3-attr-auth-goal --change-quality-enabled --change-quality-strict-receipt --execute` | `enabled=true`、`strict_receipt=true`、`safe_fix=false` |
| 环境与门禁配置 | `bin/loopx-flow doctor` | 通过；`single_owner`、分支保护匹配；required capabilities 全 PASS |
| 状态与漂移 | `bin/loopx-flow status --next --format json` | `drift_alarms=[]`、`gate1_contract=absent`（SPEC 送审预期）、`change_quality_verify=blocked`（尚无业务提交收据）、`github_pr` 在推送后核对 |

## 2. 契约与写入范围预检（固定版 24b1870）

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 契约结构校验 | `node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v3-attr-auth/04-contract.md --stories specs/features/v3-attr-auth/03-stories.md --json` | `ok=true`、`errors=[]`、`goal_id=v3-attr-auth-goal`、`story_ids=[Story-1..Story-4]`、`allowed_write_scopes_declared=true` |
| 写入范围解析 | `extractAllowedWriteScopes(04-contract.md)` | `declared=true`；3 项：`src/workflow_lab/chatbi_*.py`、`tests/test_chatbi_*.py`、`specs/features/v3-attr-auth/05-evidence.md`（完整覆盖源码、测试与证据页，非仅 `*.md`） |
| 合成夹具 JSON | 解析 `04-contract.md` 内嵌 JSON 块 | 9 个合法块（1 模板 + 8 用例：`V3-01`–`V3-08`）；每例 `expected` 与 `BINDING-ALL` 14 键完全一致 |
| Story↔AC 双向核对 | 核对 `03-stories.md` 与 `04-contract.md` AC 矩阵 | 严格 1:1：`Story-1`↔`AC-1`、`Story-2`↔`AC-2`、`Story-3`↔`AC-3`、`Story-4`↔`AC-4`，无悬空编号 |
| 归档韧性 | 检索新增测试与契约对 `specs/features/` 的硬编码 | 契约仅声明测试**禁止**硬编码该路径；尚无新增业务测试；归档路径迁移不影响夹具发现 |

## 3. 本地四大硬门禁（SPEC 基线）

| 门禁动作 | 命令 | 退出码 | 实测状态 |
|---|---|---|---|
| `typecheck` | `npm run typecheck` | `0` | passed（`mypy src tests`） |
| `lint` | `npm run lint` | `0` | passed（`ruff check src tests`） |
| `build` | `npm run build` | `0` | passed（wheel 构建成功） |
| `test` | `npm run test` | `0` | passed（`146 passed`，V1/V2 基线全绿） |

## 4. SPEC 第 2 轮返修记录（对应 Antigravity 独立评审 4 项阻断）

| 阻断项 | 修正与核验 |
|---|---|
| 1. 403 拒绝泄露已解析属性 | §2.2 第 4 条、§3 与 `V3-06`/`V3-07` 统一空值结构：`timeRange=null`、`endpoints=null`、`intermediateResult.attributes={}`、`results=[]`，与 `BINDING-ALL` 同步；脚本断言全部 403 用例一致 |
| 2. `V3-06` 拒绝阶段矛盾 | §2.2 第 4 条分明「无权/未获准前置拒绝」（`V3-07`：`viewSwapCount=0`、全 0 调用）与「获准 1 次视角转换后拦截非法二次交换」（`V3-06`：`viewSwapCount=1`、`modelStatus="not_called"`、模型/下游 0 调用）；§4.0 补充两层执行与编排原样透传路径 |
| 3. `V3-03` 缺请求头约定 | §4.0 与 AC-2 明确 `/task/process` 携带 `X-ChatBI-Results: list`（对齐 `src/workflow_lab/chatbi_http.py:32`），缺头 400 `MULTI_RESULT_UNSUPPORTED`（`P3`）单列为编排层兼容断言，不参与两层等值比较 |
| 4. `expected_source` 与待决口径不齐 | §2.5/§4.0 补齐 `p1_pending`/`p2_pending`/`p3_pending`/`p4_pending` 与受控标签矩阵；§2.2.1/§2.4 明确 `V3-02` 中文属性含 `数据类型=流量`；§4.0 注明 `query_approved` 缺省 `false` 并新增 `NEG-AUTH-01` 单端未获准 403 反例纳入 AC-3 |

第 2 轮复检：`contract-spec.js verify` `ok=true`、`errors=[]`；`extractAllowedWriteScopes` 仍为 3 项完整覆盖；8 条夹具 `BINDING-ALL` 14 键一致、标签矩阵一致；Story-1–4 与 AC-1–4 严格 1:1；本地四门禁与远端 CI 结果记于 SHIY-9 任务结论。

## 5. 未运行项

- 业务 AC-1–AC-4 的自动化与页面/Observe 验证：Gate 1 冻结后进入 CODE 阶段执行。
- 真实模型、41 条真实样本、真实客户数据与原始日志：由 SHIY-5 另行处理，不进入本分支。
- Gate 1 契约冻结、Gate 2 独立复核与归档：由负责人亲自完成，本轮不代签、不合入。
