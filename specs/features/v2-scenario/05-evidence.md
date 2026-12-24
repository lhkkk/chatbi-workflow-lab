# Quality & Verification Evidence: v2-scenario

- **Status**: PENDING_EXECUTION (SPEC Round 1)
- **Feature**: `v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`
- **Business AC-1–AC-10**: `NOT_RUN`（须负责人 Gate 1 授权后再实现与执行）

## 1. SPEC 阶段核验记录（仅规格包与基线门禁）

| 项目 | 命令 / 方法 | 结果 |
|---|---|---|
| 契约结构校验 | `node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json` | `ok=true`，`errors=[]`，`goal_id=v2-scenario-goal`，`story_ids=[Story-1..Story-4]`，`allowed_write_scopes=["specs/features/v2-scenario/*.md"]` |
| LoopX 状态与漂移 | `bin/loopx-flow status --next v2-scenario --format json` | `result=SUCCESS`，`exit_code=0`，`drift_alarms=[]`，阶段 `4_contract`，`gate1_contract=absent`（等待负责人 Gate 1），`loopx_status_task_graph=ok` |
| 环境与门禁配置 | `PATH=/opt/homebrew/bin:/opt/homebrew/Cellar/node@22/22.23.1/bin:$PATH bin/loopx-flow doctor` | 通过；`authorization_mode=single_owner`、分支保护匹配、gh 已登录；1 项告警：`v2-scenario-goal` 未启用 change-quality 资格，`check` 前置 fail-closed（与 V1 SPEC 阶段一致，Gate 1 后按流程处理） |
| 四项工程检查 | `npm run verify`（typecheck / lint / build / test） | 全绿；`pytest -q` 76 passed（V1 基线测试，本轮未改源码与测试） |
| 合成夹具 JSON 解析 | 解析 `04-contract.md` 内嵌 JSON 代码块 | 27 个 JSON 块全部合法：1 个 `BINDING-ALL` 模板 + 26 个合成用例（覆盖 L1/L2/L3、PC、AMB、UNK、ERR、MF、PB） |
| 归档路径依赖核查 | 检索 V2 规格引用 `specs/archive/basic-chat/` | 仅作为事实依据与“测试不依赖该路径”的声明出现；V2 夹具仅从 `specs/features/v2-scenario/04-contract.md` 读取，不修改 V1 测试或归档文件 |
| 干净检出可复现 | 提交后以 `git archive` 导出干净树复跑契约校验与 `npm run verify` | 待提交后核验，结果记于 SHIY-8 任务结论，不追写本文件自指指纹 |

## 2. 最终提交号与收据约定

本文件不硬编码发布提交号或自身指纹；最终完整提交号、PR 编号与提交后核验结果记于 SHIY-8 任务结论与 PR 正文，避免为追写自身指纹反复提交。

## 3. 未运行项

- 业务 AC-1–AC-10 的自动化执行（Gate 1 后）。
- 真实模型、41 条真实样本、真实客户数据、原始日志与人工浏览器视觉验收（SHIY-5 另行处理）。
- 主机 OS 用户隔离确认、旧 Excel 批量脚本与批量评测（V6 范围）。
