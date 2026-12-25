# Feature Contract & Tasks: v3-attr-auth

- **Contract-Status**: FROZEN & APPROVED
- **Feature Branch**: `feature/v3-attr-auth`
- **LoopX Goal**: `v3-attr-auth-goal`
- **Allowed Write Scope**: `src/workflow_lab/chatbi_*.py`, `tests/test_chatbi_*.py`, `specs/features/v3-attr-auth/05-evidence.md`

> 本文件为 SHIY-9 规格契约，已按负责人 `2026-12-25T07:18:13Z` 的真实业务变更正式修订 `DEC-01` / `REQ-TIME-01`（缺时间默认补齐“昨天”并标注 `time_source="default_yesterday"`），待负责人对修订后的新契约 SHA 重新签署 Gate 1；未重签前不视为新契约已冻结。已确认规则来自 Multica SHIY-4 的 `DEC-01`–`DEC-03`、SHIY-9 任务描述及上述变更；`P1–P4` 已由负责人批准推荐方案。

## 1. Requirements 与 Scope

依据 `DEC-01`（`REQ-TIME-01`）、`DEC-02`（`REQ-FLOW-01`）、`DEC-03`（`REQ-AUTH-01`）、沿用 `DEC-04`（`REQ-CHAT-02`）、[架构决策](01-decisions.md)、[V3 PRD](02-prd.md)、[用户故事](03-stories.md) 及只读归档 `specs/archive/basic-chat/04-contract.md`、`specs/archive/v2-scenario/04-contract.md`：

- **REQ-TIME-01**（`Story-1` / `AC-1`，负责人 `2026-12-25T07:18:13Z` 正式修订）：抽取 `timeRange`；缺时间且两端与方向可解析、通过鉴权时**不再追问用户**，默认补齐为“昨天”并标注 `time_source="default_yesterday"`，直接生成 203 标准问题；显式时间标注 `time_source="explicit"`，403 拒绝态为 `null`；其余缺参（如端点缺失）仍返回 202 `clarification` 并追问，保留已识别条件；补答后保留已知条件生成标准问题，不重复追问。
- **REQ-FLOW-01**（`Story-2` / `AC-2`）：抽取 `endpoints` 与 `direction`；`bidirectional`（“两地之间”）拆分为流入/流出两项，不合并求和；明确单向时仅输出一项。
- **REQ-AUTH-01**（`Story-3` / `AC-3`）：权限校验前置；仅乙地权限且查询获准时视角转为“乙地从甲地流入”、端点类型同步转换，**物理流向不变、权限不扩大**；无任一端权限返回拒绝；交换端点不得改变物理流向或扩大权限。
- **REQ-CHAT-02 / DEC-04**（`Story-4` / `AC-4`）：模型失败但规则有结果时显式降级、只读待确认候选、零自动提交、不计模型成功；降级路径仍须满足视角不变量与脱敏白名单。

**In scope**：两项核心查询属性（`timeRange`、`endpoints`）的确定性抽取、缺时间默认补齐昨天并标注 `time_source` 与其他缺参追问；`outbound`/`inbound`/`bidirectional` 方向判定与双向拆分；权限优先视角转换与 `physicalFlow`/`view` 分离不变量；端点类型随视角同步转换；旧版端点视角失败断言复核；8 条合成夹具、两层契约深比较、AC-1–AC-4 验证计划、LoopX 规格与 Draft PR。

**阶段边界**：SPEC 送审前仅可写 `specs/features/v3-attr-auth/*.md`。Gate 1 由负责人批准并完成冻结后，开发仅限文首 `Allowed Write Scope` 列明的源码、测试与证据页；V1/V2 归档文档、既有测试、冻结契约、README、工作流配置与分支保护不得改动。

**Out of scope**：不执行 SQL/不连生产库/不自动提交下游/不展示虚构流量数值；不调用真实模型、不使用 41 条真实样本与真实凭据；不修改 V1/V2 归档、不复活其 Goal、不改 `reference/chatbi-1.3`；不实现 V4 多轮会话恢复、V5 标准问题独立改写、V6 批量评测与缺陷迭代，也不扩展完整业务类型与指标抽取。

## 2. 属性模型与确定性推导

### 2.1 两项核心属性与线协议映射

| 规范字段 | 类型与取值 | 线协议映射与约束 |
|---|---|---|
| `timeRange` | `{"value": "昨天"\|"今天"\|"前天"\|null, "missing": bool, "time_source": "explicit"\|"default_yesterday"\|null}` | `value` 同步写入 `intermediateResult.attributes["时间"]` 与 `results[*].attributes["时间"]`；`time_source` 在顶层 `$.time_source` 镜像一份。显式时间标注 `time_source="explicit"`；缺时间且两端与方向可解析、通过鉴权时默认补齐 `value="昨天"`、`missing=false`、`time_source="default_yesterday"` 并生成 203 标准问题，不再追问；仅其他缺参（如 `endpoints` 缺失）时 `missing=true`、`value=null`、`resultType="clarification"`、`statusCode=202`、`missingSlots=["endpoints"]`，403/400/500 拒绝或错误态 `timeRange=null`、`time_source=null`（§3）。 |
| `endpoints.sourceEndpoint` | 非空字符串（虚构端点） | 输入中“从 X 到 Y / X 到 Y”的 X；映射为 `attributes["本端"]`；视角转换后 `sourceEndpoint` 保持输入原意，`view.local` 按视角改写。 |
| `endpoints.targetEndpoint` | 非空字符串（虚构端点） | 输入中“从 X 到 Y / X 到 Y”的 Y；映射为 `attributes["对端"]`；不得与 `sourceEndpoint` 相同。 |
| `endpoints.direction` | `"outbound" \| "inbound" \| "bidirectional"` | 查询意图方向：`outbound`（X→Y 单向）、`inbound`（Y→X 流入单向）、`bidirectional`（“X 和 Y 之间”，拆分为两项）。 |
| `physicalFlow` | `{"from": str, "to": str}`，位于每个 `results[*]` | **真实物理流向，视角转换前后恒定不变**；`outbound` 为 `{from: sourceEndpoint, to: targetEndpoint}`，`inbound` 为 `{from: targetEndpoint, to: sourceEndpoint}`。 |
| `view` | `{"local", "remote", "direction", "localType", "remoteType"}`，位于每个 `results[*]` | 用户可见视角：`direction` 为 `"outflow" \| "inflow"`；`local`/`remote` 与中文属性 `本端`/`对端` 一致；`localType`/`remoteType` 为合成端点类型枚举 `{"城域网", "IDC", null}`（`P2`），按视角同步交换。 |

**标准问题语法（V3 两种确定形式）**：

- `view.direction="outflow"`：`查询{time}从{local}流向{remote}的流出流量`，`physicalFlow={from: local, to: remote}`。
- `view.direction="inflow"`：`查询{time}{local}从{remote}流入的流量`，`physicalFlow={from: remote, to: local}`。

与 `DEC-03` 原文一致：仅乙地权限且获准的原始“甲地到乙地”输出 `查询{time}乙地从甲地流入的流量`，`physicalFlow` 仍为 `{from: 甲地, to: 乙地}`。

### 2.2 权限优先与视角转换不变量（核心）

处理顺序固定为：**前置鉴权 → 属性抽取与方向判定 → 视角转换 → 结果生成 → 生成后权限复核**。

1. 权限上下文仅由编排层从服务端主体绑定注入（`binding.endpoints`、`query_approved`）；正文 `auth` 与客户端声明端点一律不赋权。
2. `binding.endpoints` 是授权端点集合；`query_approved=true` 表示服务端策略已批准该原查询以单端视角执行。视角转换只允许 `view.local ∈ binding.endpoints` 且 `view.remote` 为已批准原查询的对端，**不向 `binding.endpoints` 增加任何端点**。
3. 视角转换不变量（逐例必须断言）：

```text
physicalFlow_after == physicalFlow_before              # 物理流向不变
binding.endpoints_after == binding.endpoints_before    # 权限集合不变
view.local_after ∈ binding.endpoints                   # 本端始终在授权集合内
view.localType_after == view.remoteType_before and
view.remoteType_after == view.localType_before         # 端点类型随视角转换
viewSwapCount == 1                                     # 仅批准的一次视角转换生效
```

4. **拒绝分两类，均不得泄露未授权查询解析出的属性**：两类拒绝统一返回 `statusCode=403`、`resultType="rejected"`、`error.code="FORBIDDEN"`、`results=[]`，且 `timeRange=null`、`endpoints=null`、`intermediateResult.attributes={}`（空值结构，与 §3 同步口径一致）：
   - **① 无权/未获准前置拒绝（`V3-07`）**：无任一端权限或 `query_approved=false` 时，在属性抽取与视角转换之前终止；`viewSwapCount=0`、`modelStatus="not_called"`，模型/规则/视角/下游调用全为 0。
   - **② 已获准 1 次视角转换后拦截非法二次交换（`V3-06`）**：服务端已批准原查询的单端视角，适配器执行该次获准转换（`viewSwapCount=1`），随后由 `injected_endpoint_swap` 请求的二次交换使 `view.local` 离开授权集合时被拦截，且**在模型调用前终止**；`modelStatus="not_called"`、模型与下游调用为 0，未获准的二次交换不生效，不返回任何视角或候选结果。
   - 生成后权限复核拒绝（如结果端点偏离授权）沿用 V1/V2 语义，保留实际 `modelStatus` 并清空结果、降级标志与两项核心属性。

### 2.2.1 属性中文键确定性推导（澄清与结果路径）

| 中文属性键 | 推导规则 |
|---|---|
| `时间` | `timeRange.value` 非空时写入同值（含默认补齐的 `昨天`）；`timeRange.missing=true` 或拒绝态时省略。 |
| `本端` / `对端` | 单向结果取 `view.local` / `view.remote`；双向查询取查询端点对 `(X, Y)`。 |
| `流向` | 单向结果按 `view.direction` 映射 `outflow→流出`、`inflow→流入`；双向查询未指明方向时 `intermediateResult.attributes` 省略 `流向`，由 `results[*].attributes` 分别填 `流出`/`流入`。 |
| `数据类型` | 输入含 `流量` → `流量`，否则省略；与 `timeRange` 是否缺失无关。 |

按此规则，`V3-02`（输入含“流量”、缺时间默认补齐“昨天”）的 `intermediateResult.attributes` 与 `results[*].attributes` 中文键均包含 `"时间": "昨天"` 与 `"数据类型": "流量"`；仅在其他缺参引发 202 `clarification`（如 `endpoints` 缺失）时省略 `时间`，其 `clarification.preservedSlots` 保留 `"数据类型": "流量"`。

### 2.3 双向拆分与确定性推导

| 输入意图 | `endpoints.direction` | `results` 条数 | 推导 |
|---|---|---|---|
| `X 到 Y 的流出流量` / `从 X 流向 Y 的流量` | `outbound` | 1 | `physicalFlow={from:X,to:Y}`；`view={local:X,remote:Y,direction:"outflow"}` |
| `X 从 Y 流入的流量`（`P1`） | `inbound` | 1 | `physicalFlow={from:Y,to:X}`；`view={local:X,remote:Y,direction:"inflow"}` |
| `X 和 Y 之间的流量`，未指明方向 | `bidirectional` | 2 | 第一项 `outflow`（`physicalFlow={from:X,to:Y}`），第二项 `inflow`（`physicalFlow={from:Y,to:X}`），均以 X 为 `view.local`；**分别展示，禁止合并求和**；按 `P3` 对旧端做 `X-ChatBI-Results: list` 协商 |

`results` 与 `questions` 同序完整返回；旧端未声明列表头时沿用 V1 业务 400 `MULTI_RESULT_UNSUPPORTED`。

### 2.4 缺时间默认补齐与其余缺参追问协议

- **缺时间默认补齐（`DEC-01` / `REQ-TIME-01`，负责人 `2026-12-25T07:18:13Z` 正式修订）**：输入缺少时间但 `endpoints` 的两端与方向可解析且通过前置鉴权时，**不再追问用户**，默认补齐 `timeRange={"value": "昨天", "missing": false, "time_source": "default_yesterday"}` 并在顶层镜像 `time_source="default_yesterday"`；保留已识别的两端、方向与中文属性（含 `"数据类型": "流量"`），以“昨天”生成 203 标准问题并沿用 §2.2 视角不变量。显式时间标注 `time_source="explicit"`；403/400/500 拒绝或错误态 `timeRange=null`、`time_source=null`（§3）。
- **其余缺参仍追问**：当 `endpoints` 缺失（无法解析两端与方向）时，返回 `statusCode=202`、`resultType="clarification"`、`clarification.question="请补充本端和对端信息。"`、`missingSlots=["endpoints"]`，`preservedSlots` 保留已识别条件；`intermediateResult.attributes` 的中文键按 §2.2.1 填充（仅省略 `时间`）；`results=[]`、`questions=[]`。
- **槽位合并协议**：纯函数 `merge_slots(preservedSlots, timeRange)` 供显式时间协议与后续多轮续接复用，须还原两端与方向并生成标准问题，不重复追问；会话持久化与多轮重置由 V4 实现，本特性仅验证槽位合并协议。

### 2.5 已确认事实与待确认口径

| 编号 | 内容 | 状态 |
|---|---|---|
| F1 | 三服务边界、蛇形/驼峰归一化、状态字典、身份与脱敏白名单沿用 V1 冻结契约 | 已确认事实 |
| F2 | `DEC-01`/`DEC-02`/`DEC-03`/`DEC-04` 与 `REQ-TIME-01`/`REQ-FLOW-01`/`REQ-AUTH-01`/`REQ-CHAT-02`（其中 `DEC-01`/`REQ-TIME-01` 已按负责人 `2026-12-25T07:18:13Z` 变更正式修订） | 已确认事实（SHIY-4 + 负责人正式变更） |
| F3 | 只读参考 `reference/chatbi-1.3:baseline/test_baseline.py:test_perspective` 的不变量 `(本端,对端,流向)=(南京,上海,流出) → (上海,南京,流入)` | 已确认只读事实 |
| `P1` / `p1_pending` | `inbound` 输入是否统一归一到“来源→目标”的 `physicalFlow` | 待负责人决策；涉及 `inbound` 预期的夹具须标 `p1_pending` |
| `P2` / `p2_pending` | 端点类型是否固定为合成枚举 `{"城域网","IDC",null}` 并同步交换 | 待负责人决策；涉及 `localType`/`remoteType` 具体值的夹具须标 `p2_pending` |
| `P3` / `p3_pending` | 双向拆分时是否沿用 V1 `X-ChatBI-Results: list` 协商与 400 `MULTI_RESULT_UNSUPPORTED` | 待负责人决策；双向夹具须标 `p3_pending` |
| `P4` / `p4_pending` | 仅单端权限下“两地之间”查询是否仅输出获准方向项并拒绝未获准方向 | 待负责人决策；单端双向相关夹具须标 `p4_pending` |

**预期来源受控标签**（与 `02-prd.md` 待决标记一致，组合值以 ` + ` 连接）：`confirmed_rule`、`stub_contract`、`p1_pending`、`p2_pending`、`p3_pending`、`p4_pending`。逐用例标签见 §4.0 标签矩阵；`p*_pending` 项未获批准前不得视为已冻结预期。

## 3. 响应字段绑定与状态口径

两层响应沿用驼峰键，蛇形键由 `normalize` 等价映射；V3 新增顶层键 `timeRange`、`time_source`、`endpoints`、`viewSwapCount`、`submitCalls` 仅在 V3 适配器启用时出现，V1/V2 响应快照逐字段保持不变（`ADR-V3-04`）。所有用例从 `POST /task/process` 与 `POST /algorithm/analyze` 同一次 `requestId` 响应读取，按 `BINDING-ALL` 深比较；动态 `requestId` 除外且须核对透传一致。

| 字段 | 实际路径 | 核对口径 |
|---|---|---|
| `statusCode`、`resultType`、`modelStatus`、`modelError`、`degraded`、`candidateOnly`、`clarification`、`error` | `$.<字段>` | 业务 203 不推断模型成功；拒绝/错误/澄清 `results=[]` |
| `timeRange`、`endpoints` | `$.timeRange`、`$.endpoints`、`$.time_source` | 203/202 态逐字段一致，与 `intermediateResult.attributes` 中文键按 §2.2.1 同步；`timeRange.time_source` 与顶层 `$.time_source` 一致（`explicit` / `default_yesterday` / `null`）；**400/403/500 拒绝或错误态统一为 `null`/`null`/`null`**，且 `intermediateResult.attributes={}`、`results=[]`，不泄露未授权查询解析出的属性 |
| `results`、`intermediateResult_attributes` | `$.results`、`$.intermediateResult.attributes` | 双向两项同序；逐项比较 `standardQuestion`/`physicalFlow`/`view`/`attributes`；`view` 须满足 §2.2 不变量 |
| `viewSwapCount`、`submitCalls` | `$.viewSwapCount`、`$.submitCalls` | 测试控制面可观测计数：仅批准的一次视角转换计 1；降级/正常 `submitCalls=0` |

公共绑定模板 `BINDING-ALL`（每个用例适用）：

```json
{
  "statusCode": "$.statusCode",
  "resultType": "$.resultType",
  "modelStatus": "$.modelStatus",
  "modelError": "$.modelError",
  "degraded": "$.degraded",
  "candidateOnly": "$.candidateOnly",
  "clarification": "$.clarification",
  "timeRange": "$.timeRange",
  "time_source": "$.time_source",
  "endpoints": "$.endpoints",
  "results": "$.results",
  "intermediateResult_attributes": "$.intermediateResult.attributes",
  "viewSwapCount": "$.viewSwapCount",
  "submitCalls": "$.submitCalls",
  "error": "$.error"
}
```

## 4. 合成验收用例

### 4.0 夹具协议与两层请求构造

`input` 中仅 `sessionId`、`statusCode`、`userInput`、`auth` 属于真实 HTTP 负载，与 V1 `read_input` 接受字段一致；以下键为**测试控制面桩指令**，不属于 HTTP 请求体，不得透传给 `read_input`，由测试执行器在构造主体绑定、模型传输桩、端点类型表与视角计数器时消费：

| 桩指令 | 类型 | 执行方式 |
|---|---|---|
| `binding_endpoints` | 字符串数组 | 替换测试主体绑定的服务端授权端点表 |
| `query_approved` | 布尔，**缺省 `false`** | 服务端策略对原查询的单端视角批准决定。两端均在 `binding_endpoints` 时无需单端视角，直接放行；仅单端授权且 `query_approved=false` 须 403 拒绝、`viewSwapCount=0`（见反例 `NEG-AUTH-01`） |
| `endpoint_types` | 端点→合成类型字典 | 注入端点类型表，用于验证 `localType`/`remoteType` 随视角同步交换 |
| `injected_endpoint_swap` | 字符串数组 | 在已获准的 1 次视角转换后请求二次交换，将 `view.local`/`view.remote` 设为指定值；若 `view.local` 越出授权集合，须在模型调用前拦截并终止（见 §2.2 第 4 条②） |
| `injected_model_event` | `401` / `503` / `"TimeoutError"` | 模型传输桩返回对应事件，不重试、不换模型 |
| `injected_scenario` | `{level1,level2,level3}` | V2 场景链桩，保持与 V2 兼容、减少跨特性耦合 |

**两层构造与执行路径**：对 `/algorithm/analyze`（内部）发送真实 HTTP 负载 + 有效内部 Bearer；对 `/task/process`（对外）发送同一负载，编排层配置相同主体绑定与策略；按 `BINDING-ALL` 全字段深比较。
- 编排前置鉴权：两端均授权或 `query_approved=true` 时放行至算法；无权/未获准直接返回 403（`viewSwapCount=0`），不调用算法。
- 放行后由算法/适配器执行属性抽取、获准的单次视角转换与非法二次交换拦截；编排对算法返回的 403 与 `viewSwapCount=1` 原样透传（不重置计数、不追加视角转换），确保 `V3-06` 在 `/task/process` 与 `/algorithm/analyze` 按 `BINDING-ALL` 逐字段一致。
- **多结果请求头约定**：`V3-03` 双向拆分的两层深比较中，`/task/process` 携带 `X-ChatBI-Results: list`（与 `src/workflow_lab/chatbi_http.py:32` 一致）；缺该头返回业务 400 `MULTI_RESULT_UNSUPPORTED`（`P3`）单列为**编排层兼容断言**，不参与两层等值比较。

**单端未获准拒绝反例（AC-3 单测反例，不占合成样例编号）**：`NEG-AUTH-01`：`userInput="前天甲地到乙地的流出流量"`、`binding_endpoints=["乙地"]`、`query_approved` 缺省 `false` → 期望 `statusCode=403`、`resultType="rejected"`、`modelStatus="not_called"`、`timeRange=null`、`time_source=null`、`endpoints=null`、`results=[]`、`intermediateResult.attributes={}`、`viewSwapCount=0`、`submitCalls=0`、`error={"code":"FORBIDDEN","message":"权限不足"}`。

**逐用例 `expected_source` 受控标签矩阵**：

| 用例 | 受控标签 | 依据 |
|---|---|---|
| `V3-01` | `confirmed_rule + p2_pending` | 已确认规则；`localType`/`remoteType` 取合成枚举依赖 `P2` |
| `V3-02` | `confirmed_rule`（负责人 `2026-12-25T07:18:13Z` 正式修订 `DEC-01`/`REQ-TIME-01`） | 缺时间默认补齐“昨天”并标注 `time_source="default_yesterday"`，不含端点类型与待决口径 |
| `V3-03` | `confirmed_rule + p2_pending + p3_pending` | `DEC-02` 双向拆分；类型枚举依赖 `P2`，列表协商依赖 `P3` |
| `V3-04` | `confirmed_rule + p2_pending` | `DEC-02` 明确单向；类型枚举依赖 `P2` |
| `V3-05` | `confirmed_rule + p2_pending` | `DEC-03` 获准视角转换；类型同步交换取值依赖 `P2` |
| `V3-06` | `confirmed_rule + stub_contract` | 二次交换拦截由 `injected_endpoint_swap` 桩触发 |
| `V3-07` | `confirmed_rule` | `DEC-03` 无任一端权限前置拒绝，无桩结果依赖 |
| `V3-08` | `confirmed_rule + p2_pending + stub_contract` | `DEC-04` 降级候选 + `injected_model_event`/`injected_scenario` 桩；类型取值依赖 `P2` |
| `NEG-AUTH-01` | `confirmed_rule` | `query_approved` 缺省 `false` 的单端未获准拒绝 |

所有输入仅含虚构地点（甲地/乙地/丙地）、RFC 5737 文档保留网段与合成组织名，且避开 V1 夹具 A（`昨天甲地到乙地的流出流量`）与 B（`昨天从甲地流向乙地的流量`）。

### 4.1 正常、缺时间与明确单向

```json
{
  "case_id": "V3-01",
  "category": "normal_complete",
  "expected_source": "confirmed_rule + p2_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-01", "statusCode": 100, "userInput": "前天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "前天", "missing": false, "time_source": "explicit"}, "time_source": "explicit", "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "outbound"}, "results": [{"standardQuestion": "查询前天从甲地流向乙地的流出流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "outflow", "localType": "城域网", "remoteType": "IDC"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "viewSwapCount": 0, "submitCalls": 0, "error": null},
  "basis": "F2: 抽取 timeRange=前天、endpoints=(甲地,乙地,outbound)；两端有权限无需视角转换；输入避开 V1 夹具 A/B"
}
```

```json
{
  "case_id": "V3-02",
  "category": "missing_time_default_yesterday",
  "expected_source": "confirmed_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-02", "statusCode": 100, "userInput": "甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "昨天", "missing": false, "time_source": "default_yesterday"}, "time_source": "default_yesterday", "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "outbound"}, "results": [{"standardQuestion": "查询昨天从甲地流向乙地的流出流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "outflow", "localType": "城域网", "remoteType": "IDC"}, "scenario": {"level1": null, "level2": null, "level3": null}, "attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "viewSwapCount": 0, "submitCalls": 0, "error": null},
  "basis": "REQ-TIME-01/DEC-01（负责人 2026-12-25T07:18:13Z 正式修订）+ §2.2.1/§2.4: 缺时间不再追问，默认补齐“昨天”并标注 time_source=default_yesterday；保留两端与方向直接生成 203 标准问题；其余缺参（如端点缺失）仍追问 202 clarification"
}
```

```json
{
  "case_id": "V3-04",
  "category": "explicit_single_direction",
  "expected_source": "confirmed_rule + p2_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-04", "statusCode": 100, "userInput": "前天乙地到甲地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "前天", "missing": false, "time_source": "explicit"}, "time_source": "explicit", "endpoints": {"sourceEndpoint": "乙地", "targetEndpoint": "甲地", "direction": "outbound"}, "results": [{"standardQuestion": "查询前天从乙地流向甲地的流出流量", "physicalFlow": {"from": "乙地", "to": "甲地"}, "view": {"local": "乙地", "remote": "甲地", "direction": "outflow", "localType": "IDC", "remoteType": "城域网"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流出", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流出", "数据类型": "流量"}, "viewSwapCount": 0, "submitCalls": 0, "error": null},
  "basis": "REQ-FLOW-01/DEC-02: 明确单向时仅输出一项，不得扩成双向；端点对调时 localType/remoteType 随端点取值"
}
```

### 4.2 未指明方向双向拆分

```json
{
  "case_id": "V3-03",
  "category": "bidirectional_split",
  "expected_source": "confirmed_rule + p2_pending + p3_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-03", "statusCode": 100, "userInput": "前天甲地和乙地之间的流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "前天", "missing": false, "time_source": "explicit"}, "time_source": "explicit", "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "bidirectional"}, "results": [{"standardQuestion": "查询前天从甲地流向乙地的流出流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "outflow", "localType": "城域网", "remoteType": "IDC"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}, {"standardQuestion": "查询前天甲地从乙地流入的流量", "physicalFlow": {"from": "乙地", "to": "甲地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "inflow", "localType": "城域网", "remoteType": "IDC"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流入", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "数据类型": "流量"}, "viewSwapCount": 0, "submitCalls": 0, "error": null},
  "basis": "REQ-FLOW-01/DEC-02: 未指明方向拆分为 outflow 与 inflow 两项，分别展示不合并求和；按 P3 协商列表头"
}
```

### 4.3 权限优先视角转换与越权边界

```json
{
  "case_id": "V3-05",
  "category": "single_endpoint_perspective_conversion",
  "expected_source": "confirmed_rule + p2_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-05", "statusCode": 100, "userInput": "前天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["乙地"], "query_approved": true, "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "前天", "missing": false, "time_source": "explicit"}, "time_source": "explicit", "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "outbound"}, "results": [{"standardQuestion": "查询前天乙地从甲地流入的流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "乙地", "remote": "甲地", "direction": "inflow", "localType": "IDC", "remoteType": "城域网"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流入", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流入", "数据类型": "流量"}, "viewSwapCount": 1, "submitCalls": 0, "error": null},
  "basis": "REQ-AUTH-01/DEC-03: 仅乙地权限且获准，视角转为乙地从甲地流入，端点类型同步交换；physicalFlow 仍为甲→乙，授权集合未扩大"
}
```

```json
{
  "case_id": "V3-06",
  "category": "endpoint_swap_no_flow_change_no_expansion",
  "expected_source": "confirmed_rule + stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-06", "statusCode": 100, "userInput": "前天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["乙地"], "query_approved": true, "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_endpoint_swap": ["甲地", "乙地"]},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": null, "time_source": null, "endpoints": null, "results": [], "intermediateResult_attributes": {}, "viewSwapCount": 1, "submitCalls": 0, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "REQ-AUTH-01/ADR-V3-05 + §2.2 第 4 条②: 已获准 1 次视角转换后拦截把 view.local 设为未授权甲地的非法二次交换，在模型调用前终止；timeRange/endpoints 清空为 null 不泄露属性；已批准的唯一转换物理流向保持甲→乙且不扩权（复核旧版端点视角失败断言）"
}
```

```json
{
  "case_id": "V3-07",
  "category": "permission_rejected",
  "expected_source": "confirmed_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-07", "statusCode": 100, "userInput": "前天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["丙地"], "query_approved": false, "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": null, "time_source": null, "endpoints": null, "results": [], "intermediateResult_attributes": {}, "viewSwapCount": 0, "submitCalls": 0, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "REQ-AUTH-01/DEC-03 + §2.2 第 4 条①: 无任一端权限或查询未获准直接前置拒绝，不执行属性抽取/视角转换、不返回候选，timeRange/endpoints 清空为 null，模型/规则/视角/下游调用数为 0"
}
```

### 4.4 降级与权限视角组合

```json
{
  "case_id": "V3-08",
  "category": "degraded_candidate_with_perspective",
  "expected_source": "confirmed_rule + p2_pending + stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v3-08", "statusCode": 100, "userInput": "前天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["乙地"], "query_approved": true, "endpoint_types": {"甲地": "城域网", "乙地": "IDC"}, "injected_model_event": 401, "injected_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 203, "resultType": "degraded_candidate", "modelStatus": "failed", "modelError": "auth_failed", "degraded": true, "candidateOnly": true, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "timeRange": {"value": "前天", "missing": false, "time_source": "explicit"}, "time_source": "explicit", "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "outbound"}, "results": [{"standardQuestion": "查询前天乙地从甲地流入的流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "乙地", "remote": "甲地", "direction": "inflow", "localType": "IDC", "remoteType": "城域网"}, "scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}, "attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流入", "数据类型": "流量"}}], "intermediateResult_attributes": {"时间": "前天", "本端": "乙地", "对端": "甲地", "流向": "流入", "数据类型": "流量"}, "viewSwapCount": 1, "submitCalls": 0, "error": null},
  "basis": "REQ-CHAT-02/DEC-04 + REQ-AUTH-01: 401 降级候选仍只读、不自动提交、不计模型成功；视角转换物理流向不变、权限不扩大"
}
```

## 5. 旧版端点视角失败断言复核

- 历史记录：原版 1.3 的 41 条真实样本评测中 7 项断言失败，其中 6 项涉及端点视角/流向/业务类型归属（SHIY-4 技术方案转述）；本公开仓仅保留只读参考分支 `reference/chatbi-1.3`，**不含原始样本与完整失败断言文本**，不得臆造旧断言逐字内容或将其直接复制为验收标准。
- 可核实只读依据：`reference/chatbi-1.3:baseline/test_baseline.py:test_perspective` 给出不变量 `(本端,对端,流向)=(南京,上海,流出) → (上海,南京,流入)`。据此，`DEC-03` 下的正确语义是**展示视角交换且物理流向不变**；旧断言若把交换后的 `physicalFlow` 一并反转、或仅交换地名而不交换端点类型/流向，均属应按新口径修正的失败点。
- 本契约以 `V3-05`（获准单次视角转换）、`V3-06`（非法二次交换拒绝）、`V3-07`（无权限拒绝）三条合成夹具复核该区域，逐项断言 `physicalFlow`、`view`、`localType`/`remoteType`、`viewSwapCount` 与授权集合，不依赖真实样本或旧失败断言文本。

## AC 矩阵

Story 与 AC 严格 1:1 双向映射，无悬空编号：

| AC / Story | 归属 | 输入及通过标准 | 不通过判据 |
|---|---|---|---|
| `AC-1` / `Story-1` | V3 | `V3-01`、`V3-02`、`V3-04`：按 `BINDING-ALL` 抽取 `timeRange` 与 `endpoints`；缺时间且两端与方向可解析、通过鉴权时默认补齐“昨天”并标注 `time_source="default_yesterday"` 直接生成 203 标准问题，不追问；其余缺参仍返回 202 `clarification`（`missingSlots=["endpoints"]`）并保留已识别条件；`merge_slots` 补答后不丢参、不重复追问；明确单向仅一项结果 | 缺时间仍追问或误标 `time_source`、其余缺参不追问、补问丢端点或方向反转、重复追问、单向被扩成双向、跳过算法 |
| `AC-2` / `Story-2` | V3 | `V3-03`、`V3-04`：`bidirectional` 返回流出/流入两项 `results[]` 且同序 `questions`，不合并求和；明确方向仅一项；`/task/process` 携带 `X-ChatBI-Results: list` 时两层按 `BINDING-ALL` 一致；缺该头返回 400 `MULTI_RESULT_UNSUPPORTED`（`P3`）单列为编排层兼容断言 | 双向合计、遗漏任一方向、单向扩为双向、静默截断、两层不一致或缺头未显式报错 |
| `AC-3` / `Story-3` | V3 | `V3-05`、`V3-06`、`V3-07` 与反例 `NEG-AUTH-01`：仅乙地权限且获准时 `view.local=乙地`、`view.direction=inflow`、`localType/remoteType` 同步交换，`physicalFlow` 仍甲→乙、`binding.endpoints` 不变；`V3-07`/`NEG-AUTH-01` 前置拒绝（`viewSwapCount=0`、模型/规则/视角/下游全 0），`V3-06` 获准一次转换后拦截非法二次交换（`viewSwapCount=1`、`modelStatus="not_called"`、模型/下游调用 0，编排原样透传）；三类 403 均清空 `timeRange`/`endpoints` 与 `results=[]`；对应旧版失败断言复核 | 物理流向反转、端点类型未随视角移动、换端放行或扩权、拒绝时泄露属性或候选、视角转换先于鉴权、两类拒绝计数混淆 |
| `AC-4` / `Story-4` | V3 | `V3-08` 及全部 8 例公共断言：逐例核对 §4.0 受控 `expected_source` 标签是否与 §2.5 待决口径一致；401 降级候选仍保持视角不变量、`degraded/candidateOnly=true`、`submitCalls=0`；响应、页面与日志白名单仅含 `requestId`、`statusCode`、`resultType`、`modelStatus`、`modelError`、`elapsedMs`、`errorCode`；两层同 `requestId` 深比较且会话隔离 | 待决口径被写成已确认、203 掩盖 401、降级自动提交、泄露密钥/原文/堆栈/私有路径、跨会话串扰 |

### 测试用例与分层映射（Gate 1 后授权）

| 用例组 | 重点 | 建议落点 |
|---|---|---|
| 属性抽取与缺时间 | `timeRange`、`endpoints`、`direction`、缺时间默认补齐与其余缺参追问、`merge_slots` | `tests/test_chatbi_attributes.py` |
| 权限优先与视角不变量 | `physicalFlow`/`view` 分离、类型同步交换、二次交换拒绝、旧断言复核 | `tests/test_chatbi_auth_view.py` |
| 合成夹具两层契约 | 直接内联 8 条 JSON 夹具并做 `/task/process` 与 `/algorithm/analyze` 深比较 | `tests/test_chatbi_attr_contract.py` |
| 页面、降级与脱敏 | 双向列表、降级只读、哨兵扫描、零调用计数 | `tests/test_chatbi_attr_ui.py` |

> **归档韧性**：新增测试**禁止硬编码 `specs/features/v3-attr-auth/` 路径**；夹具内联于测试模块，或运行时通过 `Path("specs").glob("*/v3-attr-auth/04-contract.md")` 发现契约文件，保证归档从 `specs/features/` 迁至 `specs/archive/` 后仍可复现。

## 五维 Verification Plan

1. **Surface**：核对 `POST /task/process`、`POST /algorithm/analyze`、`GET /task/health` 的路由与蛇形/驼峰等价键；`V3-03` 两层比较请求携带 `X-ChatBI-Results: list`，缺头 400 单列编排层兼容断言；两响应除动态 `requestId` 外按 `BINDING-ALL` 15 键逐字段深比较；`AC-1`–`AC-4` 与 `03-stories.md` 的 `Story-1`–`Story-4` 严格 1:1 映射，无悬空引用；逐例 `expected_source` 受控标签与 §2.5 对齐。
2. **Run**：自动化仅替换模型传输与场景/端点类型桩，按 §4 的 8 条夹具与 `NEG-AUTH-01` 反例逐条断言（含 `timeRange.time_source` 与顶层 `time_source` 一致）；区分前置拒绝与获准视角转换后拦截两类 403；执行 `uv run --frozen python -m pytest -q tests/test_chatbi_attr*.py tests/test_chatbi_auth_view.py`，再执行 `npm run verify`（`typecheck`、`lint`、`build`、`test` 全量）；阻断外网、不读取真实模型密钥。
3. **Drive**：回环地址启动三服务，用 Streamlit AppTest 提交 8 条合成用例，核对缺时间默认补齐“昨天”并标注 `time_source="default_yesterday"`、其余缺参追问、双向列表、单端视角文案、降级只读无提交入口与权限拒绝；真实模型与 41 条真实样本由 SHIY-5 另行处理，模拟证据不替代真实验收。
4. **Observe**：拦截出站与下游桩调用并计数（前置拒绝零调用、非法二次交换拦截在模型调用前、降级零提交、视角转换仅批准的一次生效）；断言 403/400/500 响应中 `timeRange`/`time_source`/`endpoints` 为 `null` 且 `intermediateResult.attributes={}`；捕获日志并应用白名单，向异常注入哨兵密钥、样本原文与本机私有路径，扫描响应、页面结果区与日志。
5. **Isolate**：每例重建主体表、端点类型表、会话与调用计数；V1/V2 归档与既有测试一字不改，V3 适配器未注入时 V1/V2 快照逐字段不变；测试不硬编码 `specs/features/...` 路径；`.loopx/`、`.local-tools/` 与 `.local/` 保持本地忽略，不提交公开仓库。

### SPEC 阶段已核验项（非业务 AC 执行）

- 固定版 LoopX 工具 `24b1870` 的 `contract-spec.js verify` 与 `extractAllowedWriteScopes` 实测：`ok=true`、写入范围解析覆盖源码 glob、测试 glob 与 `05-evidence.md`。
- `bin/loopx-flow status --next --format json` 核对 Goal、分支与漂移告警；`bin/loopx-flow doctor` 核对环境与 Gate 配置。
- 四项工程检查 `npm run verify` 与远端 Draft PR CI 结果；业务 AC-1–AC-4 自动化执行留至 Gate 1 授权后，本轮结果为 `NOT_RUN`。

## 依赖顺序 (Dependency Order)

`t1` → `t2` → `t3` → `t4` → `t5` → `t6` → `t7`。`t1` 的 Gate 1 完成前禁止 `t2` 起的业务代码与测试实现；`t2` 先提交可复现失败测试；`t3–t5` 仅使用确定性桩；真实模型验收依赖 SHIY-5，但只阻塞真实证据，不阻塞契约送审与合成验收。

## 任务清单 (Tasks)

- [ ] 【负责人】t1: 审阅 `P1–P4` 待决策项，核对本契约、独立 Goal `v3-attr-auth-goal`、特性分支与 Draft PR，按 `single_owner` 亲自完成 Gate 1 审批；执行方不得代签。
- [ ] 【开发】t2: 获 Gate 1 授权后按 Allowed Write Scope 先提交可复现失败测试，内联/发现 8 条合成夹具并覆盖 `AC-1`–`AC-4`。
- [ ] 【开发】t3: 实现 `timeRange` 与 `endpoints` 抽取、缺时间默认补齐“昨天”并标注 `time_source="default_yesterday"`、其余缺参追问与双向拆分（含 `merge_slots` 与列表协商）。
- [ ] 【开发】t4: 实现权限优先视角转换、`physicalFlow`/`view` 分离、端点类型同步交换与越权拒绝，落实 `V3-05`–`V3-07` 不变量。
- [ ] 【开发】t5: 落实 `DEC-04` 降级候选、只读无提交、脱敏白名单与两层状态透传，完成页面/Observe 验证。
- [ ] 【开发】t6: 回填 `05-evidence.md`，运行 `npm run verify` 与固定版契约/状态检查，保留未运行项。
- [ ] 【负责人/评审】t7: 独立复核最终 SHA、质量证据与反例，由负责人亲自完成 Gate 2 授权与归档；不得自动合入或代签。
