# Architecture Decisions: v3-attr-auth

- **Status**: APPROVED BY HUMAN (lhkkk@2026-12-25 07:06:12)
- **Feature**: `v3-attr-auth`
- **LoopX Goal**: `v3-attr-auth-goal`
- **权威需求**: Multica `SHIY-4` 的 `DEC-01`–`DEC-03`、`SHIY-9` 任务描述；负责人于 `2026-12-25T07:18:13Z` 在 `SHIY-9` 提出的真实业务变更（正式修订 `DEC-01` / `REQ-TIME-01`）

## 1. 决策表

| 决策 ID | 关联需求 | 决策内容 | 依据与边界 |
|---|---|---|---|
| `ADR-V3-01` | `REQ-TIME-01` / `DEC-01`（负责人 `2026-12-25T07:18:13Z` 正式修订） | 当查询“甲地到乙地流量”缺少时间且两端与方向可解析、通过鉴权时，**不再追问用户**，默认补齐为“昨天”并标注 `time_source="default_yesterday"`，直接生成 203 标准问题；显式时间标注 `time_source="explicit"`，拒绝态 `time_source=null`。**其余缺参（如端点缺失）仍追问**：返回 202 `clarification`、`missingSlots=["endpoints"]`，保留已识别条件；多轮续接与 `merge_slots` 留 V4。 | 仅覆盖普通地域间流量；默认补齐不扩大权限、不改变物理流向或视角不变量；不把多轮会话恢复（V4）纳入本特性。 |
| `ADR-V3-02` | `REQ-FLOW-01` / `DEC-02` | 端点意图分为 `outbound` / `inbound` / `bidirectional`。未指明方向（“两地之间”）拆分为流入与流出两项 `results[]`，禁止合并求和；明确“甲地到乙地”时仅保留单向，不扩成双向。 | 沿用 V1 已预留的 `results[]` 与 `X-ChatBI-Results: list` 协商语义。 |
| `ADR-V3-03` | `REQ-AUTH-01` / `DEC-03` | **物理流向与展示视角分离**：`physicalFlow` 记录真实物理流向，`view` 记录用户可见的本端/对端/流入流出与端点类型。单端权限视角转换只改 `view` 与派生文案，绝不改 `physicalFlow`、绝不扩充服务端授权端点集合。 | 权限校验必须发生在视角转换之前；拒绝优先于候选生成。 |
| `ADR-V3-04` | `REQ-AUTH-01` / `REQ-CHAT-02` | 采用独立可注入的 V3 属性/视角适配器（默认不改写 V1/V2 行为），保持 Streamlit 8501 → 编排 `/task/process` → 算法 `/algorithm/analyze` 职责边界；继承 V1 脱敏、零调用、零下游提交与 DEC-04 降级不变量。 | V1/V2 归档测试一字不改；只有注入 V3 适配器时启用新属性与视角链路。 |
| `ADR-V3-05` | `REQ-AUTH-01` | 不复制旧版 7 条失败断言（含 6 条端点视角）作为验收标准；以 `SHIY-4` 已确认口径与只读参考分支 `baseline/test_baseline.py:test_perspective` 的不变量为依据重新推导预期，并在 [04-contract.md](04-contract.md) 中以合成夹具固定。 | 旧断言来自 41 条真实样本基线（SHIY-5），本仓不含原始样本与完整失败清单，禁止臆造原断言文本。 |
| `ADR-V3-06` | 质量与归档 | 新增测试不硬编码 `specs/features/v3-attr-auth/...` 路径：夹具内联于测试模块，或通过 `specs/*/v3-attr-auth/04-contract.md` 运行时发现契约；归档从 `features` 迁至 `archive` 后测试仍可复现。 | 参考 V2 归档经验；`.gitignore` 仅放行 `specs/features/*/*.md`，不新增白名单外夹具文件。 |

## 2. 三服务职责边界（不变）

```mermaid title="V3 三服务职责与权限优先路径"
flowchart LR
  UI["Streamlit 8501<br/>提交问题 / 渲染单项或双向列表"] -->|"POST /task/process<br/>sessionId + userInput"| ORCH["Flask 编排 8001<br/>会话权威 / 服务端主体绑定与权限前置<br/>列表协商 / 状态透传 / 脱敏日志"]
  ORCH -->|"POST /algorithm/analyze<br/>文本 + 内部 Bearer + 授权端点"| ALG["Flask 算法 8002<br/>属性抽取 / 方向拆分 / 权限优先视角转换 / 规则候选"]
  ALG -->|"modelStatus + results[]"| ORCH
  ORCH --> UI
  ORCH -.->|"V3 不执行 SQL / 不自动提交下游"| NONE["无下游动作"]
```

- **Streamlit（8501）**：按 `resultType` 展示正常（含缺时间默认补齐“昨天”）、其余缺参追问、双向结果列表、降级只读候选与权限拒绝；按 `X-ChatBI-Results: list` 声明支持多结果。
- **编排（8001）**：服务端主体绑定与授权端点的唯一权威；前置权限校验、内部 Bearer 注入、生成后端点复核、列表协商与 `modelStatus` 透传均在此完成，不接受正文 `auth` 或客户端声明端点赋权。
- **算法（8002）**：无状态输入理解；按已注入的授权端点做权限优先判断，再执行视角转换、双向拆分与标准问题生成；模型失败时按 `DEC-04` 生成降级候选或脱敏错误。

## 3. 与 V1/V2 的关系

- 复用 V1 冻结的蛇形/驼峰归一化、状态字典、身份边界、LOG 白名单与 `resultType` 枚举；复用 V2 的 `ScenarioEngine` 可注入适配器形态与两层深比较协议。
- 本特性只扩展 `timeRange` 与 `endpoints` 两项核心属性、`view`/`physicalFlow` 联动不变量与双向拆分；业务类型、指标、多轮会话恢复、标准问题独立改写、批量评测仍属后续迭代，不在本胶囊 AC 内。
