# Feature Capsule: basic-chat

> **特性描述**：单轮提问经 Streamlit、Flask 编排和 Flask 算法三服务贯通，区分正常标准问题与模型失败降级候选。

- **Feature Name**: `basic-chat`
- **Branch**: `feature/basic-chat`
- **LoopX Goal**: `basic-chat-goal`
- **Current Status**: `DRAFT (Pending Gate 1)`
- **Contract Status**: `DRAFT (Pending Approval)`

## 仓库与审批模式说明

当前仓库为公开练习仓，唯一基线是 `main`；历史任务中的旧仓库链接、旧契约和历史审批记录不再作为当前仓库配置或审批依据。分支 `reference/chatbi-1.3` 及其 PR 仅保留为 ChatBI 1.3 参考实现，不作为 `main` 的功能依赖，也不并入本次 `basic-chat` 实现。

审批模式已更新为 `single_owner`：由仓库负责人核对规格、提交版本和验证证据后，亲自批准 Gate 1 与 Gate 2；不再要求第二 GitHub 审批账号。工作流工具使用仓库 `bin/loopx-flow setup` 固定的 LoopX Workflow 版本，运行态与工具副本留在本地忽略目录。

## 需求来源与当前状态

本规格复用已确认的需求澄清结论 DEC-01 至 DEC-04（见 Multica SHIY-4）：

- V1 仅落地 `REQ-CHAT-01`（完整获准问题三服务贯通）与 `REQ-CHAT-02` / `DEC-04`（模型失败显式降级、只读待确认候选、不自动提交下游、不计入模型成功）；
- `DEC-01`、`DEC-02`、`DEC-03` 的缺参追问、双向拆分、单端权限视角转换留给后续迭代，仅在 V1 响应结构中预留 `clarification`、`results[]` 与视图字段；
- 需求确认尚未替代 Gate 1 契约审批，本目录文档当前均为 DRAFT，不授权业务代码实现。

## 过程文档索引

1. [01-decisions.md](01-decisions.md) - 阶段 1：架构决策与仓库/审批边界
2. [02-prd.md](02-prd.md) - 阶段 2：V1 精益 PRD 与行为口径
3. [03-stories.md](03-stories.md) - 阶段 3：用户故事与验收索引
4. [04-contract.md](04-contract.md) - 阶段 4：三服务接口契约、验收矩阵、验证计划与任务依赖（DRAFT）
5. [05-evidence.md](05-evidence.md) - 阶段 5/6：门禁与验证证据（待执行后回填）

## Gate 1 前待完成事项（不由本文件代替审批）

1. 在已登记的本地环境中注册 `basic-chat-goal`（可在已放置本目录文档和分支后执行 `bin/loopx-flow feature basic-chat` 并核对 `status`）；当前登记环境只有通用 Goal，未注册 Feature Goal 时审批命令会因 `GOAL_NOT_FOUND` 失败。
2. 由获授权提交人创建 `feature/basic-chat → main` 的 Draft PR，PR 说明需列出修改范围与验证方法，并确认规格文件已提交、分支已推送且工作区干净。
3. 由负责人确认本评论中列出的待确认问题并运行 `bin/loopx-flow approve contract basic-chat` 完成 Gate 1；执行方不得代签，Gate 1 冻结前不开始业务代码实现。
