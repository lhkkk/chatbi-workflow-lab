# Feature Capsule: v2-scenario

> **特性描述**：V2 三级业务场景识别。按一级、二级、三级输出可核对的分类字段，覆盖父子一致性、明确命中、歧义补问、未知/错误、模型失败与权限边界的合成验收用例。

- **Feature Name**: `v2-scenario`
- **Branch**: `feature/v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`
- **Current Status**: `DRAFT (SPEC Round 3, Pending Gate 1)`
- **Contract Status**: `DRAFT (Pending Approval)`
- **Allowed Write Scope（本轮）**: `specs/features/v2-scenario/*.md`

## 仓库与审批边界

- 唯一研发基线为项目绑定公开仓库 `lhkkk/chatbi-workflow-lab` 的 `main`（启动时 `9d2e04e319b12e8e3a1812ec3e0996d77ce56349`）；V1 `basic-chat` 已归档在 `specs/archive/basic-chat/`，其历史记录、Goal 与 Gate 审批均只读，不复活、不修改。
- 参考分支 `reference/chatbi-1.3` 与旧 Draft PR #1 仅作 1.3 分类依据对照，不作为依赖、不并入、不作为审批记录。
- 审批模式 `single_owner`；Gate 1 契约冻结与业务编码须由负责人正式授权，本胶囊不代签、不合入、不实现业务代码。
- 本轮仅提交规格文档与合成验收计划；真实模型、41 条真实样本与原始日志由 SHIY-5 另行处理，不进入本分支。

## 过程文档索引

1. [01-decisions.md](01-decisions.md) - 架构决策与 V1 边界复用（DRAFT）
2. [02-prd.md](02-prd.md) - V2 PRD：已确认事实与待确认业务口径（DRAFT）
3. [03-stories.md](03-stories.md) - 用户故事与 Story↔AC 映射（DRAFT）
4. [04-contract.md](04-contract.md) - 三级分类依据、合成验收用例、AC 矩阵、验证计划与任务图（DRAFT）
5. [05-evidence.md](05-evidence.md) - SPEC 阶段核验结果与门禁待执行项

## Gate 1 前待负责人决策

见 [02-prd.md](02-prd.md) 第 2.2 节与 [04-contract.md](04-contract.md) 的 P1–P8。未经负责人确认并亲自完成 Gate 1，不得冻结契约或开发业务代码。
