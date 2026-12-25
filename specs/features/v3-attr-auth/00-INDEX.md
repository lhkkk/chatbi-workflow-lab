# Feature Capsule: v3-attr-auth

> **特性描述**：V3 查询属性抽取与权限视角。抽取时间范围与端点（源/目标/物理流向），在权限优先前提下完成单端视角转换与双向拆分，保证物理流向不变、权限不扩大。

- **Feature Name**: `v3-attr-auth`
- **Branch**: `feature/v3-attr-auth`
- **LoopX Goal**: `v3-attr-auth-goal`
- **Current Status**: `SPEC ROUND 1 (DRAFT, Pending Gate 1)`
- **Contract Status**: `DRAFT (Pending Approval)`
- **Allowed Write Scope（本轮）**: `specs/features/v3-attr-auth/*.md`
- **Allowed Write Scope（Gate 1 后）**: 见 [04-contract.md](04-contract.md) 文首声明

## 仓库与审批边界

- 唯一研发基线为项目绑定公开仓库 `lhkkk/chatbi-workflow-lab` 的 `main`（本轮起点 `ec7bdebea1b02220ff38cc42813ea666e08daf34`）；V1 `basic-chat` 与 V2 `v2-scenario` 已归档在 `specs/archive/`，其文档、Goal 与 Gate 审批均只读，不复活、不修改。
- 只读参考分支 `reference/chatbi-1.3` 仅用于复核旧版端点视角失败断言与 1.3 契约语义，不作为依赖、不并入、不作为审批记录。
- 审批模式 `single_owner`；Gate 1 契约冻结与业务编码须由负责人正式授权，本胶囊不代签、不合入、不实现业务代码。
- `v3-attr-auth-goal` 已通过原生 `loopx bootstrap` + `LOOPX_REGISTRY` 登记，并启用 `change-quality`（`--change-quality-enabled --change-quality-strict-receipt`）；linked worktree 限制与恢复方式记于本机未跟踪 `.local/loopx-experience/v3-dev.md`，不入公开仓库。
- 本轮仅提交规格文档与合成验收计划；真实模型、41 条真实样本、真实客户数据与原始日志均不在本分支。

## 过程文档索引

1. [01-decisions.md](01-decisions.md) - 架构决策与 V1/V2 边界复用（DRAFT）
2. [02-prd.md](02-prd.md) - V3 PRD 切片：已确认规则、合成样例与待决口径（DRAFT）
3. [03-stories.md](03-stories.md) - 用户故事与 Story↔AC 1:1 映射（DRAFT）
4. [04-contract.md](04-contract.md) - 属性模型、权限视角不变量、合成夹具、AC 矩阵、Scope、Verification Plan 与任务图（DRAFT）
5. [05-evidence.md](05-evidence.md) - SPEC 第 1 轮核验结果与门禁待执行项

## 权威需求追溯

- Multica `SHIY-9`（本卡）：抽取查询属性与权限视角；复核旧版端点视角失败断言，验证交换端点不会改变物理流向或扩大权限。
- Multica `SHIY-4` 已确认规则 1–3：`REQ-TIME-01`（`DEC-01`）、`REQ-FLOW-01`（`DEC-02`）、`REQ-AUTH-01`（`DEC-03`）；规则 4（`DEC-04` / `REQ-CHAT-02`）沿用 V1/V2 降级不变量。
- 需求确认与 Gate 1 独立审批分开记录；未经负责人亲自完成 Gate 1，不得冻结契约或开发业务代码。

## Gate 1 前待负责人决策

见 [02-prd.md](02-prd.md) 第 3 节与 [04-contract.md](04-contract.md) 的 `P1–P4`。未获批准前相关口径标记为 `PENDING`，不得视为已冻结。
