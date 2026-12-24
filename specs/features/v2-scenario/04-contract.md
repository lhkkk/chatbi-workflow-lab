# Feature Contract & Tasks: v2-scenario

- **Contract-Status**: DRAFT (Pending Gate 1 Approval, SPEC Round 3)
- **Feature Branch**: `feature/v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`
- **Allowed Write Scope**: `specs/features/v2-scenario/*.md`
- **Gate 1 后计划写入范围（未生效，须另行授权）**: `src/workflow_lab/chatbi_*.py`, `tests/test_chatbi_*.py`, `specs/features/v2-scenario/05-evidence.md`

> 本文件为 SPEC 第 3 轮送审草稿，按 DeepSeek 第 2 轮复核清单集中修订（SPEC 第 1、2 轮证据快照留于 `05-evidence.md`）。Gate 1 未由负责人正式批准前不冻结契约、不开发业务代码。已确认事实 F1–F8 与待确认口径 P1–P8 分离；三级分类名称严格复用参考分支映射，不臆造新分类。

## 1. Requirements 与 Scope

依据已确认决策 DEC-01–DEC-04（Multica SHIY-4）、已归档 V1 契约 `specs/archive/basic-chat/04-contract.md` 及只读参考分支 `reference/chatbi-1.3`：

- **REQ-SCENE-01**（Story-1）：在 V1 三服务链路上识别一级业务场景，输出 `primaryScene` 与 `results[].scenario.level1`，按层级核对预期与实际字段。
- **REQ-SCENE-02**（Story-2）：在一级约束下识别二级场景，输出 `secondaryScene` 与 `results[].scenario.level2`，并通过父子一致性校验。
- **REQ-SCENE-03**（Story-3）：在二级约束下识别三级场景与 `thirdSceneConfidence`，输出 `thirdScene` 与 `results[].scenario.level3`，区分明确命中、待确认命中与歧义补问。
- **REQ-SCENE-04**（Story-4）：覆盖歧义补问、未知/错误、模型失败降级（DEC-04）与权限边界，保持 V1 脱敏、零调用与会话隔离不变量。

**In scope**：按一级/二级/三级分别给出可核对的预期与实际结果字段、父子一致性、明确命中、歧义补问、未知/错误、模型失败与权限边界的合成验收用例；准备 LoopX 规格与测试计划、独立 Goal、特性分支与 Draft PR。

**Allowed Write Scope（本轮）**：`specs/features/v2-scenario/*.md`（与 `v2-scenario-goal` 的 `coordination.write_scope` 一致）。

**Out of scope**：不执行 SQL/不连生产库/不自动提交下游；不调用真实模型、不使用 41 条真实样本与真实凭据；不改 V1 归档记录、不复活 `basic-chat-goal`、不改 `reference/chatbi-1.3`、README、工作流配置或分支保护；不提前实现 V3 属性抽取与权限视角转换、V4 多轮会话恢复、V5 标准问题生成、V6 批量评测与缺陷迭代。

## 2. 三级分类依据（复用参考分支，不臆造）

### 2.1 已确认的映射表（F5）

`reference/chatbi-1.3:baseline/service/scene_classification_service.py` 与 `third_scene_classification_service.py` 的 `SCENE_MAPPING` 一致：

| 一级 | 合法二级 | 合法三级 |
|---|---|---|
| 流量流向分析 | 地域流量分析 | `地市`、`省际` |
| 流量流向分析 | 客户流量分析 | `客户`、`账号` |
| 流量流向分析 | IP流量分析 | `IP`、`端口`、`网段` |
| 流量成分分析 | 流量成分分析 | `终端用户` |
| 异常流量分析 | PCDN流量分析 | `账号` |
| 异常流量分析 | IP流量分析 | `IP` |
| 异常流量分析 | 客户流量分析 | `客户` |

参考分支另定义 `DEFAULT_THIRD_SCENES = ["IP","端口","网段","路由器","CR路由器","客户","账号","地市","省际","省外","省内","跨省"]` 与 `ThirdSceneClassifier.threshold = 0.5`（F7）。按 P1 推荐，`DEFAULT_THIRD_SCENES` **仅作歧义候选取值提示**，不直接扩展上表映射。

### 2.2 已确认的判定与状态码事实（F6、F7、F8）

1. 一级：`ANOMALY_KEYWORDS`（pcdn、拉流、被拉流、访问域名、域名数等）优先 → `异常流量分析`；`top20客户+终端用户+占比` → `流量成分分析`；`COMPOSITION_KEYWORDS`（占比、成分、结构、组成、终端用户；结算详情/结算数据除外）→ `流量成分分析`；其余 `FLOW_KEYWORDS` → `流量流向分析`。`FLOW_KEYWORDS` 包含单字 `"下"`、`"按"` 与 `"查询"`；参考 `classify()` 以 `_correct_scene("流量流向分析", user_input)` 兜底，**不存在“无一级分类”分支**。
2. 二级：`异常流量分析 + pcdn` → `PCDN流量分析`；`异常流量分析 + 拉流` 按客户/账号关键词分 `客户流量分析` 或 `IP流量分析`；其余按属性与关键词优先级（客户 > IP > 地域），并受一级合法二级集合约束。
3. 三级：受二级合法三级集合约束；显式高优先级包括 `客户id`→`客户`、`端口/上行口/下行口`→`端口`、多 IP→`IP`、`账号`→`账号`、`AS/地市路由/结算详情`→`地市`、`省际/跨省/省内+省外`→`省际`、`网段/ip段/CIDR`→`网段`、单 IP/TOPIP→`IP`。`score_by_rules` 先对场景名基础匹配 `scene.lower() in user_input_lower or scene.lower() in tokens_lower` 加 `raw=50`（如“终端用户”得 `raw=50` 即 `score=0.5`，达到 `threshold=0.5`）；后处理中 `raw>=90` 的候选被归一为 `raw=100 / score=1.0` 且置 `has_exact_match=True`，**跳过**二级地域/客户/IP 的 +20 调整；仅当无候选达到 `raw>=90` 时才执行对应二级 +20 调整。
4. **状态码与提示（F8、F7）**：
   - `third_scene_classification_service.py` 返回 `code = 203 if chosen else 205`；`confidence>=0.8` 提示“已确认您关注的是{chosen}场景，请提供相关参数继续分析。”，`[0.5,0.8)` 提示“初步判断您可能关注{chosen}场景，请确认或提供更多详细信息。”，未命中或映射验证失败为 `code=205` 并提示“无法精确判断三级场景。请确认您是否关注以下之一：{', '.join(valid_third_scenes)}？”（**英文逗号+空格**分隔）。
   - `scene_classification_service.py:_completeness_check` 缺本端/对端返回 `201` 与“请补充本端信息。”/“请补充对端信息。”/“请补充本端和对端信息。”；缺具体 IP/网段的 `201` 仅在输入含 `'ip'`/`'网段'`、端点无数字、且无 `NON_IP_DETAIL_TERMS` 与 `REGION_KEYWORDS` 豁免时确定性触发，提示“请补充具体的IP地址。”/“请补充具体的网段信息。”。若端点命中 `REGION_KEYWORDS`（含 `外省` 等 `SPECIAL_REGION_TERMS`），`_completeness_check` 返回 `200`；对应“请补充具体的网段信息。”来自提示词特殊规则而非该函数确定性结果，V2 自动化以 §4.0 `injected_completeness` 桩覆盖该分支，不表述为参考规则事实。
   - V1 契约状态码字典含 `100/101/200/201/202/203/204/205/400/403/500`：`201` 场景待补、`202` 缺属性、`205` 三级场景待补；V1 仅测适配不续接。**V2 三级歧义沿用 205，不使用 202 表示三级歧义**，与 `01-decisions.md` 一致；参考分支不存在“无法精确判断一级场景…”文案。

### 2.3 已确认事实与待确认口径清单

| 编号 | 内容 | 状态 |
|---|---|---|
| F1–F8 | 三服务边界、V1 响应字段、DEC-04、身份边界、三级映射、优先级、阈值与提示文案、状态码字典（含 205） | 已确认事实（见 02-prd.md 第 2.1 节） |
| P1 | 是否原样采纳 `SCENE_MAPPING`，不把 `DEFAULT_THIRD_SCENES` 并入映射 | 待负责人决策 |
| P2 | 三级阈值/歧义带与状态码是否沿用参考（`>=0.8` 明确、`[0.5,0.8)` 待确认命中、`chosen=None` 用 205）；若改严为 `202` 澄清三级歧义则属偏离 V1/1.3 | 待负责人决策 |
| P3 | 一级无明确关键词时是否禁止参考默认回落，改用 202 补问与新文案（偏离 V1/1.3） | 待负责人决策 |
| P4 | 父子不一致的处置（推荐 400 `INVALID_SCENE_MAPPING`） | 待负责人决策 |
| P5 | 自动化仅用确定性桩，不接真实模型 | 待负责人决策 |
| P6 | 降级候选可填已校验父子链、拒绝时清空场景字段 | 待负责人决策 |
| P7 | 顶层场景字段与 `results[].scenario` 同源一致，澄清路径 `results=[]` 且由 `preservedSlots`/`intermediateResult.attributes` 承载已知条件，并清空尚未确认的二级/三级半截链（如 `AMB-02` 二级保留参考默认 `地域流量分析` 但 `thirdScene=""`，`AMB-03` 二级保留参考 `IP流量分析` 但 `thirdScene=""`） | 待负责人决策 |
| P8 | V1 冻结快照兼容：实现层以独立 V2 场景填充适配器旁路（默认不改写 V1 快照），V2 用例输入另与 V1 夹具 A/B 隔离；若要求同输入填充场景改变既有行为，须单列 `tests/test_chatbi_contract.py` 调整范围并另行授权 | 待负责人决策 |

### 2.4 预期来源分类与确定性规则分值

每个用例的 `expected_source` 明确区分预期来源，禁止把桩值写成参考规则事实。使用受控标签（组合值以 ` + ` 连接，含义为各标签叠加）：

| 标签 | 含义 | 用例 |
|---|---|---|
| `reference_rule` | 由 F5–F8 参考分支规则在合成输入上确定性推导，分值可复算 | `L1-EX-01`、`L1-EX-02`、`L1-EX-03`、`L2-EX-01`、`L2-EX-02`、`L3-EX-01`–`L3-EX-06` 的场景链与分值；`AMB-02` 的二级默认与 201 缺本端；`AMB-03` 的二级 `IP流量分析` |
| `stub_contract` | 由测试控制面桩指令（`injected_model_event`、`injected_model_confidence`、`injected_model_scenario`、`injected_model_result_endpoints`、`injected_completeness`）注入，或配合 P4 父子映射冲突断言，非确定性规则结果 | `PC-BAD-01`、`PC-BAD-02`、`AMB-01`、`AMB-03` 的 201 网段提示、`MF-01`、`MF-02`、`MF-03`、`PB-03` 对应事件 |
| `v1_contract` | 来自 V1 冻结契约的状态字典、别名冲突、身份与透传不变量 | `ERR-01`、`ERR-02`、`PB-01`、`PB-02`、`PB-04` 及所有用例公共字段 |
| `p3_pending` | 依赖 P3 新口径（偏离参考默认回落），未获批准前不得视为已确认 | `UNK-01` |
| `p7_pending` | 依赖 P7 新口径（澄清路径 `results=[]` 且清空尚未确认的二级/三级半截链），未获批准前不得视为已确认 | `AMB-01`、`AMB-02`、`AMB-03` 的 `thirdScene=""` 与 `results=[]` |

**分值复算要点（参考 `score_by_rules` 与 `classify_third_scene`）**：

- `L1-EX-01` / `L3-EX-01`（输入含显式 `"地市"`）：`地市` 的基础名匹配 +50（`"地市" in user_input_lower`）+ `city_keyword` +40 = `raw=90` → 触发 `raw>=90` 归一为 `raw=100 / score=1.0` 且 `has_exact_match=True`，**跳过**地域二级 +20；`省际` 无基础名匹配、无 `province_keyword`、无虚构省份名命中（甲地/乙地非真实 `PROVINCE_NAMES`），`raw=0 / score=0.0`。故确定性结果 `地市=1.0、省际=0.0`，`chosen=地市`、`code=203`，与 `explicit_hit` 及 P2 的 `>=0.8` 明确命中带一致（不是 `0.6/0.2`）。
- `L3-EX-02`（输入含显式 `"省际"`）：`省际` 基础名匹配 +50 + `province_keyword` +40 = `raw=90` → 归一 `1.0`、跳过 +20；`地市` 无基础名匹配与 `city_keyword`，`raw=0 / score=0.0`。故 `省际=1.0、地市=0.0`，不是 `0.6`。
- `L1-EX-02`（输入含 `"终端用户"`）：`终端用户` 基础名匹配 +50、`raw=50 / score=0.5`，无 `raw>=90` 候选，流量成分分析二级无 +20 调整 → `chosen=终端用户`、`confidence=0.5`、`code=203`，落在 P2 `[0.5,0.8)` 待确认命中带。
- `MF-01` / `MF-02` 的降级规则链由同一输入确定性推导：`PrimarySceneClassification`（FLOW_KEYWORDS 命中流出/流量/地市 → 流量流向分析）→ `SceneClassifier`（地域端点 → 地域流量分析，完整性 200）→ `ThirdSceneClassifier`（地市 1.0 ≥ 0.5 → 地市）；降级候选的 `thirdSceneConfidence` 按 DEC-04 置 `null`，不伪造 1.0。
- `AMB-01` 的 `0.35` 来自 `injected_model_confidence` 桩且 `chosen=None`（无 LLM 回退），触发 `<0.5` 的 205 补问。

### 2.5 属性视图字段集合与确定性推导

V2 属性视图沿用 V1 归档 `normal`/`degraded_candidate` 的五个标准键 `时间/本端/对端/流向/数据类型`（不新增属性抽取逻辑，完整属性抽取属 V3 范围），并按以下合成夹具确定性子集填列，未命中项**省略而非置空对象**；`results_attributes` 与 `intermediateResult_attributes` 在正常/降级路径逐字段相同，澄清路径 `results_attributes=[]`、`intermediateResult_attributes` 与 `clarification.preservedSlots` 的中文属性键逐字段相同（`preservedSlots` 中的 `level1`/`level2` 等层级键不进入属性表）：

| 键 | 合成夹具确定性推导 |
|---|---|
| `时间` | 输入显式含 `昨天`/`前天` → 同值；否则省略 |
| `本端` | `X到Y`/`X与Y`/`从X到Y` 中描述本端的连续字面片段（如 `甲地`、`甲省`、`示例客户A`、`家宽账号`、`192.0.2.4`、`203.0.113网段`）；输入无本端时省略 |
| `对端` | 上述结构中描述对端的连续字面片段（如 `乙地`、`乙省`）；输入无对端时省略 |
| `流向` | 输入含 `流出` → `流出`；含 `流入` → `流入`；否则省略 |
| `数据类型` | 输入含 `流量` → `流量`；否则省略 |

按此规则，每个用例的属性集合由 `input.userInput` 独立复算，逐字段深比较在两层与跨用例一致；下表逐用例固定属性集合，权威值以各用例 `expected` 为准（未列出的 8 个错误/拒绝用例 `PC-BAD-01`、`PC-BAD-02`、`ERR-01`、`ERR-02`、`MF-03`、`PB-01`、`PB-02`、`PB-03` 的 `intermediateResult_attributes={}`、`results_attributes=[]`）：

| 用例 | `intermediateResult_attributes` / `results_attributes[0]`（正常/降级）或 `intermediateResult_attributes`（澄清） |
|---|---|
| `L1-EX-01` | `{"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `L1-EX-02` | `{"时间": "昨天", "本端": "甲地", "对端": "乙地"}` |
| `L1-EX-03` | `{"时间": "昨天", "本端": "甲地"}` |
| `L2-EX-01` | `{"时间": "昨天", "本端": "示例客户A", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `L2-EX-02` | `{"时间": "昨天", "本端": "甲地", "数据类型": "流量"}` |
| `L3-EX-01` | `{"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `L3-EX-02` | `{"时间": "昨天", "本端": "甲省", "对端": "乙省", "数据类型": "流量"}` |
| `L3-EX-03` | `{"时间": "昨天", "本端": "家宽账号", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `L3-EX-04` | `{"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `L3-EX-05`、`PB-04` | `{"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "数据类型": "流量"}` |
| `L3-EX-06` | `{"时间": "昨天", "本端": "203.0.113网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |
| `AMB-01` | `{"时间": "昨天", "本端": "甲地", "对端": "乙地", "数据类型": "流量"}`（`results_attributes=[]`） |
| `AMB-02` | `{"时间": "昨天", "对端": "乙地", "流向": "流出", "数据类型": "流量"}`（`results_attributes=[]`） |
| `AMB-03` | `{"时间": "昨天", "本端": "外省网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}`（`results_attributes=[]`） |
| `UNK-01` | `{"时间": "昨天", "本端": "甲地"}`（`results_attributes=[]`） |
| `MF-01`、`MF-02` | `{"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}` |

## 3. 分层预期与实际结果字段对照

两层响应沿用 V1 驼峰键；蛇形键请求经 `normalize` 等价映射。以下绑定定义各层预期字段与**实际结果字段路径**，所有用例均从 `POST /task/process` 与 `POST /algorithm/analyze` 同一次 `requestId` 的响应中读取并逐字段比较；任一父子字段不一致即失败。

| 层级 | 预期字段（合成夹具 `expected`） | 实际结果字段路径（`actual`） | 核对口径与父子一致性约束 |
|---|---|---|---|
| 公共 | `statusCode`、`resultType`、`modelStatus`、`modelError`、`degraded`、`candidateOnly`、`clarification`、`error` | `$.statusCode`、`$.resultType`、`$.modelStatus`、`$.modelError`、`$.degraded`、`$.candidateOnly`、`$.clarification`、`$.error` | 业务 203 不推断模型成功；`degraded/candidateOnly` 仅模型失败且有规则候选时为 true；拒绝/错误 `results=[]` |
| 一级 | `primaryScene`、`results_scenario[*].level1` | `$.primaryScene`、`$.results[*].scenario.level1` | 两视图相等；值须属于 F5 一级集合；未知/拒绝时为空串/`null` |
| 二级 | `secondaryScene`、`results_scenario[*].level2` | `$.secondaryScene`、`$.results[*].scenario.level2` | 与顶层同源；必须属于当前一级在 `SCENE_MAPPING` 下的合法二级集合 |
| 三级 | `thirdScene`、`thirdSceneConfidence`、`results_scenario[*].level3` | `$.thirdScene`、`$.thirdSceneConfidence`、`$.results[*].scenario.level3` | 与顶层同源；必须属于当前二级合法三级集合；未明确命中时 `thirdScene` 为空串、`thirdSceneConfidence` 为 `null` 或低于阈值并触发 205 补问 |
| 属性视图 | `intermediateResult_attributes`、`results_attributes`、`clarification.missingSlots`、`clarification.preservedSlots` | `$.intermediateResult.attributes`、`$.results[*].attributes`、`$.clarification.missingSlots`、`$.clarification.preservedSlots` | 字段集合与推导见 §2.5；正常/降级路径 `intermediateResult.attributes` 与 `results[0].attributes` 逐字段一致；**澄清路径 `results=[]`、`questions=[]`、`analysisResult=clarification.question`**，已知条件仅由 `clarification.preservedSlots` 与 `intermediateResult.attributes` 承载（`preservedSlots` 中的 `level1`/`level2` 等层级键不进入属性表），不要求 `results` 非空 |

公共绑定模板 `BINDING-ALL`（每个用例适用）：

```json
{
  "statusCode": "$.statusCode",
  "resultType": "$.resultType",
  "modelStatus": "$.modelStatus",
  "modelError": "$.modelError",
  "degraded": "$.degraded",
  "candidateOnly": "$.candidateOnly",
  "primaryScene": "$.primaryScene",
  "secondaryScene": "$.secondaryScene",
  "thirdScene": "$.thirdScene",
  "thirdSceneConfidence": "$.thirdSceneConfidence",
  "results_scenario": "$.results[*].scenario",
  "results_attributes": "$.results[*].attributes",
  "intermediateResult_attributes": "$.intermediateResult.attributes",
  "clarification": "$.clarification",
  "error": "$.error"
}
```

## 4. 合成验收用例

### 4.0 夹具协议、桩指令边界与两层请求构造

**真实 HTTP 负载 vs 测试控制面指令**：`input` 中仅 `sessionId`、`statusCode`、`userInput`、`auth`、`primaryScene`/`secondaryScene`/`thirdScene`（及蛇形别名）属于真实 HTTP 负载，与 V1 `read_input` 接受字段一致；以下 `input` 键均为**测试控制面桩指令**，不属于 HTTP 请求体，**不得透传给 `read_input`**，由测试执行器在构造主体表、模型传输桩、内部凭据与会话状态时消费：

| 桩指令 | 类型 | 执行方式 |
|---|---|---|
| `injected_model_event` | `401` / `503` / `"TimeoutError"` | 模型传输桩返回对应事件（401、5xx、抛超时），不重试、不换模型 |
| `injected_model_confidence` | `0.0–1.0` | 三级分类器桩返回该置信度且 `chosen=None`（模拟无 LLM 回退），触发 205 补问 |
| `injected_model_scenario` | `{level1,level2,level3}` | 模型桩返回的场景三元组，用于父子一致性校验 |
| `injected_model_result_endpoints` | 字符串数组 | 模型桩生成结果中的端点，用于生成后权限复核 |
| `injected_completeness` | `{"statusCode": 201, "question": "...", "missingSlots": [...]}` | 测试控制面模拟 `_completeness_check` 指定分支返回（覆盖提示词特殊规则而非确定性函数结果的场景），不依赖输入文本豁免 |
| `binding_endpoints` | 字符串数组 | 替换测试主体绑定的授权端点表 |
| `internal_bearer` | `"unknown"` / `"ambiguous"` / 有效串 | 注入算法侧内部 Bearer 凭据，触发拒绝或鉴权通过分支 |
| `prior_session_scenario` | `{level1,level2,level3}` | 预置上一会话的场景状态，用于会话隔离反例 |

**文案协议**：候选列表统一使用参考分支的英文逗号+空格 `", "` 分隔；三级歧义与缺项文案沿用 F7 参考原文；“无法精确判断一级场景…”在参考中不存在，属 `UNK-01` 的 P3 新文案待决定项。

**AC-10 两层比较的请求构造与可比较字段**：

1. 对 `/algorithm/analyze`（内部）：发送 `input` 的真实 HTTP 负载 + 有效内部 Bearer；`PB-02` 改发 `internal_bearer` 指定凭据，触发算法 HTTP 401 + 业务 403。
2. 对 `/task/process`（对外）：发送同一真实 HTTP 负载，编排层配置相同主体绑定与会话状态；`PB-02` 由编排配置注入未知/歧义内部凭据，对外仍为 HTTP 200 + 业务 403。
3. 两响应按 `BINDING-ALL` 全字段深比较（动态 `requestId` 除外，且须核对透传一致）；对 `PB-01`/`PB-02`/`ERR-01`/`ERR-02` 等单层或前置拒绝用例，两层均按上述方式构造并可比较全部业务字段，且模型、规则、换端调用数均为 0。

所有输入仅含虚构地点（甲地/乙地/丙地、甲省/乙省）、RFC 5737 文档保留网段与合成组织名；会填充场景字段的用例均避开 V1 夹具 A（`昨天甲地到乙地的流出流量`）与 B（`昨天从甲地流向乙地的流量`）。

**V1 实现层兼容机制（与 §「V1 兼容与回归策略」一致）**：V2 场景填充通过独立、可注入的 `v2-scenario` 分类适配器完成；仅当该适配器返回经父子映射校验的场景三元组时，才覆盖顶层 `primaryScene/secondaryScene/thirdScene` 与 `results[].scenario`，否则保持 V1 空场景语义（`""`/`null`）与 V1 状态码/结果快照。V1 `tests/test_chatbi_contract.py` 仅注入 V1 模型桩、不注入 V2 适配器，因此夹具 A/B 在 V2 实现上仍与 V1 四个快照逐字段一致，不依赖“仅换 V2 测试输入”这一不充分条件。若负责人要求同输入下由 V2 填充场景而改变既有行为，属 P8 待授权范围，须单列既有测试调整范围，不得静默放宽 V1 快照。

### 4.1 一级场景明确命中（L1）

```json
{
  "case_id": "L1-EX-01",
  "level": 1,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-01", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "results_attributes": [{"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F6/F5/F7: FLOW_KEYWORDS 命中流量流向分析，地域端点收敛地域流量分析；score_by_rules 地市基础匹配 +50 + city_keyword +40 = raw90 → 归一 1.0（省际 0.0），确定性 chosen=地市（>=0.8 明确命中带）；属性按 §2.5 推导；输入避开 V1 夹具 A/B"
}
```

```json
{
  "case_id": "L1-EX-02",
  "level": 1,
  "category": "tentative_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-02", "statusCode": 100, "userInput": "昨天甲地到乙地的终端用户占比", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量成分分析", "secondaryScene": "流量成分分析", "thirdScene": "终端用户", "thirdSceneConfidence": 0.5, "results_scenario": [{"level1": "流量成分分析", "level2": "流量成分分析", "level3": "终端用户"}], "results_attributes": [{"时间": "昨天", "本端": "甲地", "对端": "乙地"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F6/F7: COMPOSITION_KEYWORDS 命中流量成分分析；score_by_rules 基础名匹配给终端用户 raw=50 → 0.5 ≥ threshold=0.5，参考实际 chosen=终端用户、confidence=0.5、code=203、提示“初步判断您可能关注终端用户场景，请确认或提供更多详细信息。”，并非补问。若负责人按 P2 改严为 >=0.8 才命中，则应改为 205 澄清，属待决定偏离"
}
```

```json
{
  "case_id": "L1-EX-03",
  "level": 1,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-03", "statusCode": 100, "userInput": "昨天甲地拉流IP明细", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "异常流量分析", "secondaryScene": "IP流量分析", "thirdScene": "IP", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "异常流量分析", "level2": "IP流量分析", "level3": "IP"}], "results_attributes": [{"时间": "昨天", "本端": "甲地"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F6/F5/F7: 拉流属 ANOMALY_KEYWORDS 最高优先级；无客户/账号关键词时二级为 IP流量分析，异常+拉流分支设三级 IP 为 1.0"
}
```

### 4.2 二级场景明确命中与父子一致性（L2 / PC）

```json
{
  "case_id": "L2-EX-01",
  "level": 2,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l2-01", "statusCode": 100, "userInput": "昨天示例客户A到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "客户流量分析", "thirdScene": "客户", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "客户流量分析", "level3": "客户"}], "results_attributes": [{"时间": "昨天", "本端": "示例客户A", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "示例客户A", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F5/F7: 客户关键词收敛到流量流向分析/客户流量分析；CUSTOMER_KEYWORDS 加分并经客户流量分析分支设三级客户为 1.0，父子映射合法"
}
```

```json
{
  "case_id": "L2-EX-02",
  "level": 2,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l2-02", "statusCode": 100, "userInput": "昨天甲地PCDN账号流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "异常流量分析", "secondaryScene": "PCDN流量分析", "thirdScene": "账号", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "异常流量分析", "level2": "PCDN流量分析", "level3": "账号"}], "results_attributes": [{"时间": "昨天", "本端": "甲地", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F5/F6/F7: pcdn → 异常流量分析/PCDN流量分析；账号关键词命中 ACCOUNT_KEYWORDS 并设三级账号为 1.0"
}
```

```json
{
  "case_id": "PC-BAD-01",
  "level": 2,
  "category": "parent_child_conflict",
  "expected_source": "stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pc-01", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "终端用户"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_SCENE_MAPPING", "message": "场景层级不匹配"}},
  "basis": "F5/P4: 注入模型三元组中终端用户不属于流量流向分析/地域流量分析合法三级；模型 succeeded，业务判映射冲突并清空场景、属性与结果"
}
```

```json
{
  "case_id": "PC-BAD-02",
  "level": 2,
  "category": "parent_child_conflict",
  "expected_source": "stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pc-02", "statusCode": 100, "userInput": "昨天甲地拉流IP明细", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_scenario": {"level1": "异常流量分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_SCENE_MAPPING", "message": "场景层级不匹配"}},
  "basis": "F5/P4: 异常流量分析下不存在地域流量分析，父子冲突不得输出半截分类链"
}
```

### 4.3 三级场景明确命中（L3）

```json
{
  "case_id": "L3-EX-01",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-01", "statusCode": 100, "userInput": "昨天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "results_attributes": [{"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: score_by_rules 地市基础匹配 +50 + city_keyword +40 = raw90 → 归一 1.0（省际 0.0），确定性命中三级地市，父子映射合法，属 >=0.8 明确命中带"
}
```

```json
{
  "case_id": "L3-EX-02",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-02", "statusCode": 100, "userInput": "昨天甲省与乙省省际流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "省际", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "省际"}], "results_attributes": [{"时间": "昨天", "本端": "甲省", "对端": "乙省", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲省", "对端": "乙省", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 省际基础匹配 +50 + province_keyword +40 = raw90 → 归一 1.0（地市 0.0），跳过 +20；甲省/乙省为虚构标签，不命中真实 PROVINCE_NAMES，故无额外 +60；属 >=0.8 明确命中带"
}
```

```json
{
  "case_id": "L3-EX-03",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-03", "statusCode": 100, "userInput": "昨天家宽账号到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "客户流量分析", "thirdScene": "账号", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "客户流量分析", "level3": "账号"}], "results_attributes": [{"时间": "昨天", "本端": "家宽账号", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "家宽账号", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: ACCOUNT_KEYWORDS（家宽账号）经账号特殊分支设三级账号为 1.0，二级客户流量分析"
}
```

```json
{
  "case_id": "L3-EX-04",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-04", "statusCode": 100, "userInput": "昨天192.0.2.4到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "IP", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "IP"}], "results_attributes": [{"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 单完整 IP 命中 IP流量分析/IP，单 IP 特殊分支设 1.0；使用 RFC 5737 文档地址"
}
```

```json
{
  "case_id": "L3-EX-05",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-05", "statusCode": 100, "userInput": "昨天192.0.2.4端口详情到乙地的流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "端口", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "端口"}], "results_attributes": [{"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: PORT_KEYWORDS（端口详情）优先于 IP 识别并设三级端口为 1.0，二级仍为 IP流量分析"
}
```

```json
{
  "case_id": "L3-EX-06",
  "level": 3,
  "category": "explicit_hit",
  "expected_source": "reference_rule",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-06", "statusCode": 100, "userInput": "昨天203.0.113网段到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "网段", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "网段"}], "results_attributes": [{"时间": "昨天", "本端": "203.0.113网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "203.0.113网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 网段关键词+SEGMENT_RE 命中三级网段 raw=100 → 1.0；203.0.113 属 RFC 5737 文档保留网段"
}
```

### 4.4 歧义补问、未知与错误（AMB / UNK / ERR）

```json
{
  "case_id": "AMB-01",
  "level": 3,
  "category": "ambiguity_clarification",
  "expected_source": "stub_contract + p7_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-01", "statusCode": 100, "userInput": "昨天甲地到乙地的交互流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_confidence": 0.35},
  "expected": {"statusCode": 205, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "", "thirdSceneConfidence": 0.35, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "数据类型": "流量"}, "clarification": {"needed": true, "question": "无法精确判断三级场景。请确认您是否关注以下之一：地市, 省际？", "missingSlots": ["thirdScene"], "preservedSlots": {"level1": "流量流向分析", "level2": "地域流量分析", "时间": "昨天", "本端": "甲地", "对端": "乙地", "数据类型": "流量"}}, "error": null},
  "basis": "F8/F7/P2/P7: 桩注入 0.35 < 0.5，参考返回 code=205 与英文逗号+空格分隔文案；P7 澄清口径 results=[]、thirdScene 清空，仅追问三级并保留已知父子与 §2.5 属性"
}
```

```json
{
  "case_id": "AMB-02",
  "level": 2,
  "category": "ambiguity_clarification",
  "expected_source": "reference_rule + p7_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-02", "statusCode": 100, "userInput": "昨天到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 201, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {"时间": "昨天", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": true, "question": "请补充本端信息。", "missingSlots": ["本端"], "preservedSlots": {"level1": "流量流向分析", "level2": "地域流量分析", "时间": "昨天", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}, "error": null},
  "basis": "F7/F8/P7: 缺本端，_completeness_check 确定性返回 201 与参考原文提示；参考 _rule_based_scene_classification 无匹配关键词时默认地域流量分析（在完整性检查之前），故 secondaryScene 保留该参考默认值；P7 澄清口径 results=[] 且 thirdScene 清空以避免半截分类链，保留已知父子与 §2.5 属性"
}
```

```json
{
  "case_id": "AMB-03",
  "level": 3,
  "category": "ambiguity_clarification",
  "expected_source": "reference_rule + stub_contract + p7_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-03", "statusCode": 100, "userInput": "昨天外省网段到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_completeness": {"statusCode": 201, "question": "请补充具体的网段信息。", "missingSlots": ["具体网段"]}},
  "expected": {"statusCode": 201, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {"时间": "昨天", "本端": "外省网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": true, "question": "请补充具体的网段信息。", "missingSlots": ["具体网段"], "preservedSlots": {"level1": "流量流向分析", "level2": "IP流量分析", "时间": "昨天", "本端": "外省网段", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}, "error": null},
  "basis": "F7/F8/P7: 二级由参考 has_ip_keyword('网段') 确定性得 IP流量分析；注意该输入因 外省 ∈ REGION_KEYWORDS 命中地域豁免，参考 _completeness_check 实际返回 200 且三级判网段(203)，故本例 201 与“请补充具体的网段信息。”由 injected_completeness 桩覆盖提示词特殊规则，thirdScene=\"\" 与 results=[] 属 P7 澄清清理口径，均不作为参考确定性事实"
}
```

```json
{
  "case_id": "UNK-01",
  "level": 1,
  "category": "unknown_input",
  "expected_source": "p3_pending",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-unk-01", "statusCode": 100, "userInput": "昨天甲地", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 202, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {"时间": "昨天", "本端": "甲地"}, "clarification": {"needed": true, "question": "无法精确判断一级场景。请确认您是否关注以下之一：流量流向分析, 流量成分分析, 异常流量分析？", "missingSlots": ["primaryScene"], "preservedSlots": {"时间": "昨天", "本端": "甲地"}}, "error": null},
  "basis": "P3 新口径（偏离参考）: 输入不含 F6 FLOW_KEYWORDS/COMPOSITION_KEYWORDS/ANOMALY_KEYWORDS 任一词；参考 classify() 仍默认回落流量流向分析/203，V2 保守方案改为 202 补问，且该一级补问文案在参考中不存在，须负责人确认新文案与状态码"
}
```

```json
{
  "case_id": "ERR-01",
  "level": 1,
  "category": "invalid_input",
  "expected_source": "v1_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-err-01", "statusCode": 200, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_INPUT", "message": "输入无效"}},
  "basis": "F8 与 V1 契约：入口状态 200–205 的续接请求在 V2 仍显式业务 400，不偷偷重跑新任务"
}
```

```json
{
  "case_id": "ERR-02",
  "level": 1,
  "category": "alias_conflict",
  "expected_source": "v1_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-err-02", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "primary_scene": "流量流向分析", "primaryScene": "异常流量分析"},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_INPUT", "message": "输入无效"}},
  "basis": "V1 契约：同义键不同值拒绝，模型与规则调用数为 0"
}
```

### 4.5 模型失败与降级（MF）

所有降级用例保持业务状态 203 与 `modelStatus=failed` 并存；按 DEC-04，`candidateOnly=true`、不自动提交下游、不计入模型成功；模拟桩不得重试或静默更换凭据/模型。降级规则链选择地市的可复现依据见 2.4 节。

```json
{
  "case_id": "MF-01",
  "level": 3,
  "category": "model_failure_with_candidate",
  "expected_source": "reference_rule + stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-01", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": 401},
  "expected": {"statusCode": 203, "resultType": "degraded_candidate", "modelStatus": "failed", "modelError": "auth_failed", "degraded": true, "candidateOnly": true, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": null, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "results_attributes": [{"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F3/P6: 规则链由输入显式地市关键词确定性推导地市（参考分值 1.0，降级候选 thirdSceneConfidence=null 不伪造分值），不复用模型半成品；401 决定 modelError=auth_failed；属性按 §2.5 推导；输入避开 V1 夹具 A/B"
}
```

```json
{
  "case_id": "MF-02",
  "level": 1,
  "category": "model_failure_with_candidate",
  "expected_source": "reference_rule + stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-02", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": "TimeoutError"},
  "expected": {"statusCode": 203, "resultType": "degraded_candidate", "modelStatus": "failed", "modelError": "timeout", "degraded": true, "candidateOnly": true, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": null, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "results_attributes": [{"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "前天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F3/P6: 超时故障分类 timeout；规则链与 MF-01 相同且可复现；输入避开 V1 夹具 A/B"
}
```

```json
{
  "case_id": "MF-03",
  "level": 1,
  "category": "model_failure_without_candidate",
  "expected_source": "stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-03", "statusCode": 100, "userInput": "昨天到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": 503},
  "expected": {"statusCode": 500, "resultType": "error", "modelStatus": "failed", "modelError": "upstream_5xx", "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "MODEL_UPSTREAM_5XX", "message": "模型服务异常"}},
  "basis": "F3: 无规则候选时返回脱敏错误，不伪造三层场景，不含堆栈或原文"
}
```

### 4.6 权限边界与会话隔离（PB）

```json
{
  "case_id": "PB-01",
  "level": 1,
  "category": "permission_rejected",
  "expected_source": "v1_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-01", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地"], "injected_model_event": 200},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4: 正文 auth=ALL 不赋权；前置拒绝时模型、规则、分类与换端调用数均为 0；预期与 V1 denied 快照一致"
}
```

```json
{
  "case_id": "PB-02",
  "level": 1,
  "category": "permission_rejected",
  "expected_source": "v1_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-02", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "internal_bearer": "unknown"},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4: 算法 HTTP 401 + 业务 403，编排对外映射业务 403；缺失、未知、歧义凭据一律拒绝"
}
```

```json
{
  "case_id": "PB-03",
  "level": 1,
  "category": "generation_time_recheck",
  "expected_source": "stub_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-03", "statusCode": 100, "userInput": "前天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "injected_model_result_endpoints": ["甲地", "丙地"]},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "results_attributes": [], "intermediateResult_attributes": {}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4/P6: 生成后复核发现越权端点时清空场景、结果与降级标志，保留实际 modelStatus=succeeded"
}
```

```json
{
  "case_id": "PB-04",
  "level": 3,
  "category": "session_isolation",
  "expected_source": "v1_contract",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-04", "statusCode": 100, "userInput": "昨天192.0.2.4端口详情到乙地的流量", "auth": {"province": "ALL", "city": "ALL"}, "prior_session_scenario": {"level1": "异常流量分析", "level2": "PCDN流量分析", "level3": "账号"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "端口", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "端口"}], "results_attributes": [{"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "数据类型": "流量"}], "intermediateResult_attributes": {"时间": "昨天", "本端": "192.0.2.4", "对端": "乙地", "数据类型": "流量"}, "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "V1 会话隔离不变量：不同会话/用户交错不得继承上一会话的场景或端点"
}
```

## AC 矩阵

| AC / Story | 归属 | 输入及通过标准 | 不通过判据 |
|---|---|---|---|
| AC-1 / `Story-1` | V2 | `L1-EX-01`、`L1-EX-02`、`L1-EX-03`：按一级预期字段与实际字段逐项核对 `primaryScene` 与 `results[].scenario.level1`，同一 `requestId` 贯穿两层，父子链合法；`L1-EX-02` 按参考 0.5 待确认命中断言 | 一级漏判/误判、两视图不一致、把待确认命中误作补问、跳过算法 |
| AC-2 / `Story-1` | V2 | `UNK-01`（P3 待决）、`ERR-01`、`ERR-02`：无明确一级证据时按 P3 口径补问；续接请求与别名冲突返回业务 400 且 `modelStatus=not_called` | 静默默认一级场景而未获 P3 批准、偷偷重跑新任务、同义键冲突被接受、模型被调用 |
| AC-3 / `Story-2` | V2 | `L2-EX-01`、`L2-EX-02`：二级字段属于一级合法集合，两视图一致，父子映射完整 | 二级越出一级合法集合、顶层与列表视图冲突、只输出半截分类 |
| AC-4 / `Story-2` | V2 | `PC-BAD-01`、`PC-BAD-02`：父子冲突返回 400 `INVALID_SCENE_MAPPING`，三层场景字段清空、`results=[]`，保留实际 `modelStatus` | 输出不合法三级、以业务 400 掩盖模型失败、残留候选场景 |
| AC-5 / `Story-3` | V2 | `L3-EX-01`–`L3-EX-06`：六个合法三级代表项按确定性规则分值命中，父子映射合法 | 臆造映射外三级、端口被 IP 覆盖、网段/端口与 IP 混淆、置信度伪造 |
| AC-6 / `Story-3` | V2 | `L1-EX-02`、`AMB-01`、`AMB-02`、`AMB-03`：`L1-EX-02` 按参考 0.5 待确认命中（203，不补问）；`AMB-01` 0.35 < 0.5 按 `205` 补问三级；`AMB-02` 缺本端与 `AMB-03` 桩注入缺具体网段按 `201` 补问，保留已知父子与端点，不输出半截结果 | 把待确认命中误作补问、强行命中、状态码偏离 205/201、补问丢已知条件、生成虚构具体网段 |
| AC-7 / `Story-4` | V2 | `AMB-02`、`AMB-03`、`UNK-01`：缺本端、缺具体网段或一级未知时仅追问缺失项，`clarification.needed=true`、`missingSlots`/`preservedSlots` 可自动断言，澄清路径 `results=[]`、`thirdScene=""` | 默认填端点/一级、重复追问、跨会话串扰、澄清路径误填结果或残留半截三级 |
| AC-8 / `Story-4` | V2 | `MF-01`、`MF-02`、`MF-03`：401/超时/503 按 DEC-04 生成降级候选或脱敏错误，`modelError` 分类正确，业务 203 不计模型成功、无自动提交、无重试或换模型；降级规则链地市（参考分值 1.0，候选置信度置 null）可复现 | 203 掩盖模型失败、降级候选被当正常结果、出现提交动作、泄露堆栈/原文 |
| AC-9 / `Story-4` | V2 | `PB-01`、`PB-02`、`PB-03`、`PB-04`：伪造 `auth`、缺失/未知内部凭据前置拒绝且模型/规则/换端调用数为 0；生成后越权清空场景保留实际 `modelStatus`；会话隔离 | 正文赋权、换端放行、泄漏候选场景、跨会话继承 |
| AC-10 / `Story-4` | V2 | 全部 26 用例按 §4.0 两层请求构造与 `BINDING-ALL` 比较，除动态 `requestId` 外逐字段一致并核对透传；响应、页面与日志白名单仅含 `requestId`、`statusCode`、`resultType`、`modelStatus`、`modelError`、`elapsedMs`、`errorCode` | 两层状态不一致、比较字段遗漏、出现密钥/样本原文/堆栈/私有路径 |

### 测试用例与分层映射

| 用例组 | 重点 | 建议落点（Gate 1 后授权） |
|---|---|---|
| 一级分类 | 明确/待确认命中、未知补问与非法输入 | `tests/test_chatbi_scenario_l1.py` |
| 二级与父子一致性 | 二级合法集合、映射冲突清理 | `tests/test_chatbi_scenario_l2.py` |
| 三级分类与置信度 | 七类合法三级代表项、确定性分值与歧义 | `tests/test_chatbi_scenario_l3.py` |
| 降级、权限与脱敏 | DEC-04、Bearer 边界、会话隔离、日志白名单 | `tests/test_chatbi_scenario_guard.py` |
| 契约夹具 | 直接解析本文件内嵌 JSON 用例并两层深比较 | `tests/test_chatbi_scenario_contract.py` |

## 五维 Verification Plan

1. **Surface**：核对 `POST /task/process`、`POST /algorithm/analyze`、`GET /task/health` 的路由与蛇形/驼峰等价键；两份响应除动态 `requestId` 外按第 3 节 `BINDING-ALL` 逐字段深比较；三层字段顶层与 `results[].scenario` 同源一致；AC-1–AC-10 与 `03-stories.md` 的 Story-1–Story-4 全量映射，无悬空 AC 编号。
2. **Run**：自动化仅替换模型传输/分类器桩，按本文件第 4 节 JSON 用例与 §4.0 桩指令协议逐条断言；执行 `uv run --frozen python -m pytest -q tests/test_chatbi_scenario_*.py`，再执行 `npm run verify`（`typecheck`、`lint`、`build`、`test` 全量）；阻断外网、不读取真实模型密钥。
3. **Drive**：在回环地址启动三服务，用 Streamlit AppTest 提交合成用例，切换桩事件（200/401/超时/503）与主体绑定，核对三态展示、补问保留、降级只读与无提交入口；真实模型与 41 条真实样本由 SHIY-5 另行处理，模拟证据不替代真实验收。
4. **Observe**：拦截出站与下游桩调用并计数（前置拒绝零调用、降级零提交、模型失败不重试）；捕获日志并应用白名单，向异常注入哨兵密钥、样本原文与本机私有路径，扫描响应、页面结果区与日志。
5. **Isolate**：每例重建主体表、会话与调用计数；**测试不依赖 V1 归档路径** `specs/archive/basic-chat/04-contract.md`（该路径仅由 V1 自身测试读取），V2 夹具仅从 `specs/features/v2-scenario/04-contract.md` 内嵌 JSON 块读取，契合 `.gitignore` 仅放行 `specs/features/*/*.md` 的白名单，保证干净检出可复现；`.loopx/` 运行态与工具副本保持本地忽略，不提交公开仓库。

### V1 兼容与回归策略

- V1 归档文档与 `tests/test_chatbi_contract.py` 一字不改；`pytest` 全量 76 项须持续通过。
- **实现层兼容机制**：V2 场景填充由独立、可注入的 `v2-scenario` 分类适配器提供，仅在适配器返回父子映射校验通过的场景三元组时覆盖顶层与 `results[].scenario`；适配器未注入或返回空载荷时保持 V1 空场景语义（`""`/`null`）与 V1 状态码/结果快照。V1 `test_snapshots` 用夹具 A/B 调用同一算法/编排时仅挂 V1 模型桩、不挂 V2 适配器，因此 `normal`/`degraded_candidate`/`error`/`denied` 四个快照逐字段保持通过，不依赖“仅换 V2 测试输入”这一不充分条件。
- 所有会填充场景字段的 V2 用例另与 V1 夹具 A/B 输入隔离；与夹具 A 同输入的 V2 用例仅限拒绝/非法路径且预期与 V1 `denied`/`error`/`INVALID_INPUT` 快照一致。
- 若负责人希望 V2 在夹具 A/B 原输入上也填充场景（即改变同输入行为，P8），须明确授权修改既有 V1 测试断言范围并单列回归证据，不得在本特性内静默放宽 V1 快照。

### SPEC 阶段已核验项（非业务 AC 执行）

- 固定版 LoopX 工具 `24b1870` 契约结构校验：`node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json`。
- `bin/loopx-flow status --next v2-scenario --format json` 核对 Goal、分支与漂移告警。
- 质量门禁配置与干净检出复现：`npm run verify`、`git archive` 干净导出复跑上述契约校验与 JSON 解析；确认 V2 不新增 `.gitignore` 白名单外的夹具文件。
- 业务 AC-1–AC-10 的自动化执行留至 Gate 1 授权后，本轮结果为 `NOT_RUN`。

## 依赖顺序 (Dependency Order)

`t1` → `t2` → `t3` → `t4` → `t5` → `t6` → `t7`。`t1` 的 Gate 1 完成前禁止 `t2` 起的业务代码与测试实现；`t2–t6` 仅使用确定性桩；真实模型验收依赖 SHIY-5，但只阻塞真实证据，不阻塞契约送审与合成验收。

## 任务清单 (Tasks)

- [ ] 【负责人】t1: 审阅 P1–P8 待决策项，核对本契约、独立 Goal `v2-scenario-goal`、特性分支与 Draft PR，按 `single_owner` 亲自完成 Gate 1 审批；执行方不得代签。
- [ ] 【开发】t2: 获 Gate 1 授权后按计划写入范围先提交可复现失败测试，解析本文件第 4 节合成夹具并覆盖 AC-1–AC-10。
- [ ] 【开发】t3: 实现一/二/三级分类与父子一致性校验，按 P1–P8 冻结口径填充两视图场景字段。
- [ ] 【开发】t4: 实现歧义补问（205/201）、未知/错误与 DEC-04 降级隔离，保持两层状态透传与脱敏错误码。
- [ ] 【开发】t5: 落实权限优先、Bearer 绑定、生成后复核与会话隔离，零调用与泄露哨兵可断言。
- [ ] 【开发】t6: 回填 `05-evidence.md`，运行 `npm run verify` 与固定版契约/状态检查，保留未运行项。
- [ ] 【负责人/评审】t7: 独立复核最终 SHA、质量证据与反例，由负责人亲自完成 Gate 2 授权与归档；不得自动合入或代签。
