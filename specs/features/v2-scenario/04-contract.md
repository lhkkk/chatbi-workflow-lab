# Feature Contract & Tasks: v2-scenario

- **Contract-Status**: DRAFT (Pending Gate 1 Approval)
- **Feature Branch**: `feature/v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`
- **Allowed Write Scope**: `specs/features/v2-scenario/*.md`
- **Gate 1 后计划写入范围（未生效，须另行授权）**: `src/workflow_lab/chatbi_*.py`, `tests/test_chatbi_*.py`, `specs/features/v2-scenario/05-evidence.md`

> 本文件为 SPEC 第 1 轮送审草稿。Gate 1 未由负责人正式批准前不冻结契约、不开发业务代码。除已确认事实（F1–F8）外，凡标注 P1–P7 的业务口径均待负责人决策；三级分类名称严格复用参考分支映射，不臆造新分类。

## 1. Requirements 与 Scope

依据已确认决策 DEC-01–DEC-04（Multica SHIY-4）、已归档 V1 契约 `specs/archive/basic-chat/04-contract.md` 及只读参考分支 `reference/chatbi-1.3`：

- **REQ-SCENE-01**（Story-1）：在 V1 三服务链路上识别一级业务场景，输出 `primaryScene` 与 `results[].scenario.level1`，按层级核对预期与实际字段。
- **REQ-SCENE-02**（Story-2）：在一级约束下识别二级场景，输出 `secondaryScene` 与 `results[].scenario.level2`，并通过父子一致性校验。
- **REQ-SCENE-03**（Story-3）：在二级约束下识别三级场景与 `thirdSceneConfidence`，输出 `thirdScene` 与 `results[].scenario.level3`，区分明确命中与待确认。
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

### 2.2 已确认的判定优先级（F6、F7）

1. 一级：`ANOMALY_KEYWORDS`（pcdn、拉流、被拉流、访问域名、域名数等）优先 → `异常流量分析`；`top20客户+终端用户+占比` → `流量成分分析`；`COMPOSITION_KEYWORDS`（占比、成分、结构、组成、终端用户；结算详情/结算数据除外）→ `流量成分分析`；其余 `FLOW_KEYWORDS` → `流量流向分析`。参考实现默认回落 `流量流向分析`，V2 是否沿用见 P3。
2. 二级：`异常流量分析 + pcdn` → `PCDN流量分析`；`异常流量分析 + 拉流` 按客户/账号关键词分 `客户流量分析` 或 `IP流量分析`；其余按属性与关键词优先级（客户 > IP > 地域），并受一级合法二级集合约束。
3. 三级：受二级合法三级集合约束；参考分支的显式高优先级包括 `客户id`→`客户`、`端口/上行口/下行口`→`端口`、多 IP→`IP`、`账号`→`账号`、`AS/地市路由/结算详情`→`地市`、`省际/跨省/省内+省外`→`省际`、`网段/ip段/CIDR`→`网段`、单 IP/TOPIP→`IP`。
4. 完整性：`_completeness_check` 缺本端/对端或明确 IP/网段但未给具体值时返回 201 与固定提示；三级置信度低于阈值时按参考文案补问。

### 2.3 已确认事实与待确认口径清单

| 编号 | 内容 | 状态 |
|---|---|---|
| F1–F8 | 三服务边界、V1 响应字段、DEC-04、身份边界、三级映射、优先级、阈值与补问文案、状态码字典 | 已确认事实（见 02-prd.md 第 2.1 节） |
| P1 | 是否原样采纳 `SCENE_MAPPING`，不把 `DEFAULT_THIRD_SCENES` 并入映射 | 待负责人决策 |
| P2 | 三级明确命中阈值（推荐 `>=0.8` 明确、`[0.5,0.8)` 待确认、`<0.5` 歧义）与补问状态码/文案 | 待负责人决策 |
| P3 | 一级无明确关键词时是否禁止默认回落（推荐 202 补问） | 待负责人决策 |
| P4 | 父子不一致的处置（推荐 400 `INVALID_SCENE_MAPPING`） | 待负责人决策 |
| P5 | 自动化仅用确定性桩，不接真实模型 | 待负责人决策 |
| P6 | 降级候选可填已校验父子链、拒绝时清空场景字段 | 待负责人决策 |
| P7 | 顶层场景字段与 `results[].scenario` 同源一致 | 待负责人决策 |

> 依据事实缺口：参考分支 `score_by_rules` 对“终端用户”没有显式打分分支，即使 `SCENE_MAPPING` 将 `终端用户` 列为 `流量成分分析` 的唯一三级，规则路径也可能落到低置信度补问；V2 在 P2/P3 决策前不得臆造其分值或强行命中。

## 3. 分层预期与实际结果字段对照

两层响应沿用 V1 驼峰键；蛇形键请求经 `normalize` 等价映射。以下绑定定义各层预期字段与**实际结果字段路径**，所有用例均从 `POST /task/process` 与 `POST /algorithm/analyze` 同一次 `requestId` 的响应中读取并逐字段比较；任一父子字段不一致即失败。

| 层级 | 预期字段（合成夹具 `expected`） | 实际结果字段路径（`actual`） | 核对口径与父子一致性约束 |
|---|---|---|---|
| 公共 | `statusCode`、`resultType`、`modelStatus`、`modelError`、`degraded`、`candidateOnly`、`clarification`、`error` | `$.statusCode`、`$.resultType`、`$.modelStatus`、`$.modelError`、`$.degraded`、`$.candidateOnly`、`$.clarification`、`$.error` | 业务 203 不推断模型成功；`degraded/candidateOnly` 仅模型失败且有规则候选时为 true；拒绝/错误 `results=[]` |
| 一级 | `primaryScene`、`results[0].scenario.level1` | `$.primaryScene`、`$.results[0].scenario.level1` | 两视图相等；值须属于 F5 一级集合；未知/拒绝时为空串/`null` |
| 二级 | `secondaryScene`、`results[0].scenario.level2` | `$.secondaryScene`、`$.results[0].scenario.level2` | 与顶层同源；必须属于当前一级在 `SCENE_MAPPING` 下的合法二级集合 |
| 三级 | `thirdScene`、`thirdSceneConfidence`、`results[0].scenario.level3` | `$.thirdScene`、`$.thirdSceneConfidence`、`$.results[0].scenario.level3` | 与顶层同源；必须属于当前二级合法三级集合；未明确命中时 `thirdScene` 为空串、`thirdSceneConfidence` 为 `null` 或低于阈值并触发补问 |
| 属性视图 | `intermediateResult.attributes`、`clarification.missingSlots`、`clarification.preservedSlots` | `$.intermediateResult.attributes`、`$.clarification.missingSlots`、`$.clarification.preservedSlots` | 与 `results[0].attributes` 一致；补问不得丢已知条件；不跨会话残留 |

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
  "clarification": "$.clarification",
  "error": "$.error"
}
```

## 4. 合成验收用例

所有输入仅含虚构地点（甲地/乙地/丙地、甲省/乙省）、RFC 5737 文档保留网段（192.0.2.0/24、198.51.100.0/24、203.0.113.0/24）与合成组织名（示例客户A）。置信度为模拟分类器桩返回值，不代表真实模型输出。每个用例的 `expected` 为待核对预期，`actual_binding` 指向第 3 节实际字段路径；执行时两层响应须与 `expected` 完全一致（动态 `requestId` 除外，且须核对透传）。

### 4.1 一级场景明确命中（L1）

```json
{
  "case_id": "L1-EX-01",
  "level": 1,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-01", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": 0.9, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F6/F5: FLOW_KEYWORDS 命中流量流向分析；地域端点与地市关键词收敛到地域流量分析/地市（P2 阈值）"
}
```

```json
{
  "case_id": "L1-EX-02",
  "level": 1,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-02", "statusCode": 100, "userInput": "昨天甲地到乙地的终端用户占比", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 202, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量成分分析", "secondaryScene": "流量成分分析", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": true, "question": "无法精确判断三级场景。请确认您是否关注以下之一：终端用户？", "missingSlots": ["thirdScene"], "preservedSlots": {"level1": "流量成分分析", "level2": "流量成分分析"}}, "error": null},
  "basis": "F6/F7/P2: 占比+终端用户命中一级/二级流量成分分析；参考规则未给终端用户打分，按 P2 进入单候选确认而非臆造命中"
}
```

```json
{
  "case_id": "L1-EX-03",
  "level": 1,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l1-03", "statusCode": 100, "userInput": "昨天甲地拉流IP明细", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "异常流量分析", "secondaryScene": "IP流量分析", "thirdScene": "IP", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "异常流量分析", "level2": "IP流量分析", "level3": "IP"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F6/F5: 拉流属 ANOMALY_KEYWORDS 最高优先级；无客户/账号关键词时二级为 IP流量分析、三级为 IP"
}
```

### 4.2 二级场景明确命中与父子一致性（L2 / PC）

```json
{
  "case_id": "L2-EX-01",
  "level": 2,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l2-01", "statusCode": 100, "userInput": "昨天示例客户A到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "客户流量分析", "thirdScene": "客户", "thirdSceneConfidence": 0.9, "results_scenario": [{"level1": "流量流向分析", "level2": "客户流量分析", "level3": "客户"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F5/F7: 客户关键词收敛到流量流向分析/客户流量分析/客户；父子均在 SCENE_MAPPING 合法集合内"
}
```

```json
{
  "case_id": "L2-EX-02",
  "level": 2,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l2-02", "statusCode": 100, "userInput": "昨天甲地PCDN账号流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "异常流量分析", "secondaryScene": "PCDN流量分析", "thirdScene": "账号", "thirdSceneConfidence": 0.9, "results_scenario": [{"level1": "异常流量分析", "level2": "PCDN流量分析", "level3": "账号"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F5/F6/F7: pcdn → 异常流量分析/PCDN流量分析；账号关键词命中 ACCOUNT_KEYWORDS → 三级账号"
}
```

```json
{
  "case_id": "PC-BAD-01",
  "level": 2,
  "category": "parent_child_conflict",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pc-01", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_scenario": {"level1": "流量流向分析", "level2": "地域流量分析", "level3": "终端用户"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_SCENE_MAPPING", "message": "场景层级不匹配"}},
  "basis": "F5/P4: 终端用户不属于流量流向分析/地域流量分析的合法三级；模型仍为 succeeded，但业务判映射冲突并清空场景与结果"
}
```

```json
{
  "case_id": "PC-BAD-02",
  "level": 2,
  "category": "parent_child_conflict",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pc-02", "statusCode": 100, "userInput": "昨天甲地拉流IP明细", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_scenario": {"level1": "异常流量分析", "level2": "地域流量分析", "level3": "地市"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_SCENE_MAPPING", "message": "场景层级不匹配"}},
  "basis": "F5/P4: 异常流量分析下不存在地域流量分析，父子冲突不得输出半截分类链"
}
```

### 4.3 三级场景明确命中（L3）

```json
{
  "case_id": "L3-EX-01",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-01", "statusCode": 100, "userInput": "昨天甲地各地市到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": 0.9, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 地市关键词命中三级地市，父子映射合法"
}
```

```json
{
  "case_id": "L3-EX-02",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-02", "statusCode": 100, "userInput": "昨天甲省与乙省省际流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "省际", "thirdSceneConfidence": 0.9, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "省际"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 省际关键词命中三级省际，父子映射合法"
}
```

```json
{
  "case_id": "L3-EX-03",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-03", "statusCode": 100, "userInput": "昨天家宽账号到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "客户流量分析", "thirdScene": "账号", "thirdSceneConfidence": 0.8, "results_scenario": [{"level1": "流量流向分析", "level2": "客户流量分析", "level3": "账号"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: ACCOUNT_KEYWORDS（家宽账号）命中三级账号，二级为客户流量分析"
}
```

```json
{
  "case_id": "L3-EX-04",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-04", "statusCode": 100, "userInput": "昨天192.0.2.4到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "IP", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "IP"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 单完整 IP 命中 IP流量分析/IP；使用 RFC 5737 文档地址"
}
```

```json
{
  "case_id": "L3-EX-05",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-05", "statusCode": 100, "userInput": "昨天192.0.2.4端口详情到乙地的流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "端口", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "端口"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: PORT_KEYWORDS（端口详情）优先于 IP 识别，二级仍为 IP流量分析"
}
```

```json
{
  "case_id": "L3-EX-06",
  "level": 3,
  "category": "explicit_hit",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-l3-06", "statusCode": 100, "userInput": "昨天203.0.113网段到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "网段", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "网段"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F7: 网段关键词命中三级网段；203.0.113 属 RFC 5737 文档保留网段"
}
```

### 4.4 歧义补问、未知与错误（AMB / UNK / ERR）

```json
{
  "case_id": "AMB-01",
  "level": 3,
  "category": "ambiguity_clarification",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-01", "statusCode": 100, "userInput": "昨天甲地到乙地的交互流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_confidence": 0.35},
  "expected": {"statusCode": 202, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "", "thirdSceneConfidence": 0.35, "results_scenario": [], "clarification": {"needed": true, "question": "无法精确判断三级场景。请确认您是否关注以下之一：地市、省际？", "missingSlots": ["thirdScene"], "preservedSlots": {"level1": "流量流向分析", "level2": "地域流量分析", "本端": "甲地", "对端": "乙地"}}, "error": null},
  "basis": "F7/P2: 置信度低于阈值，仅追问三级并保留已知父子与端点，不臆造分类"
}
```

```json
{
  "case_id": "AMB-02",
  "level": 2,
  "category": "ambiguity_clarification",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-02", "statusCode": 100, "userInput": "昨天到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 201, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": true, "question": "请补充本端信息。", "missingSlots": ["本端"], "preservedSlots": {"时间": "昨天", "对端": "乙地", "流向": "流出"}}, "error": null},
  "basis": "F7: 缺本端，按参考文案追问并保留已知条件"
}
```

```json
{
  "case_id": "AMB-03",
  "level": 3,
  "category": "ambiguity_clarification",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-amb-03", "statusCode": 100, "userInput": "昨天外省网段到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 201, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "网段", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": true, "question": "请补充具体的网段信息。", "missingSlots": ["具体网段"], "preservedSlots": {"时间": "昨天", "本端": "外省网段", "对端": "乙地"}}, "error": null},
  "basis": "F7: 省份+网段占位符缺具体地址时追问，不臆造具体网段"
}
```

```json
{
  "case_id": "UNK-01",
  "level": 1,
  "category": "unknown_input",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-unk-01", "statusCode": 100, "userInput": "昨天查询一下", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 202, "resultType": "clarification", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": true, "question": "无法精确判断一级场景。请确认您是否关注以下之一：流量流向分析、流量成分分析、异常流量分析？", "missingSlots": ["primaryScene"], "preservedSlots": {"时间": "昨天"}}, "error": null},
  "basis": "P3 推荐：无明确一级证据时补问而非默认流量流向分析；若负责人批准沿用参考默认回落，需同步修改本用例预期"
}
```

```json
{
  "case_id": "ERR-01",
  "level": 1,
  "category": "invalid_input",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-err-01", "statusCode": 200, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_INPUT", "message": "输入无效"}},
  "basis": "F8 与 V1 契约：入口状态 200–205 的续接请求在 V2 仍显式业务 400，不偷偷重跑新任务"
}
```

```json
{
  "case_id": "ERR-02",
  "level": 1,
  "category": "alias_conflict",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-err-02", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "primary_scene": "流量流向分析", "primaryScene": "异常流量分析"},
  "expected": {"statusCode": 400, "resultType": "error", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "INVALID_INPUT", "message": "输入无效"}},
  "basis": "V1 契约：同义键不同值拒绝，模型与规则调用数为 0"
}
```

### 4.5 模型失败与降级（MF）

所有降级用例保持业务状态 203 与 `modelStatus=failed` 并存；按 DEC-04，`candidateOnly=true`、不自动提交下游、不计入模型成功；模拟桩不得重试或静默更换凭据/模型。

```json
{
  "case_id": "MF-01",
  "level": 3,
  "category": "model_failure_with_candidate",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-01", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": 401},
  "expected": {"statusCode": 203, "resultType": "degraded_candidate", "modelStatus": "failed", "modelError": "auth_failed", "degraded": true, "candidateOnly": true, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": null, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F3/P6: 规则候选父子链已校验；置信度不伪造，降级候选只读"
}
```

```json
{
  "case_id": "MF-02",
  "level": 1,
  "category": "model_failure_with_candidate",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-02", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": "TimeoutError"},
  "expected": {"statusCode": 203, "resultType": "degraded_candidate", "modelStatus": "failed", "modelError": "timeout", "degraded": true, "candidateOnly": true, "primaryScene": "流量流向分析", "secondaryScene": "地域流量分析", "thirdScene": "地市", "thirdSceneConfidence": null, "results_scenario": [{"level1": "流量流向分析", "level2": "地域流量分析", "level3": "地市"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "F3/P6: 超时故障分类 timeout；降级规则同 MF-01"
}
```

```json
{
  "case_id": "MF-03",
  "level": 1,
  "category": "model_failure_without_candidate",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-mf-03", "statusCode": 100, "userInput": "昨天到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "injected_model_event": 503},
  "expected": {"statusCode": 500, "resultType": "error", "modelStatus": "failed", "modelError": "upstream_5xx", "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "MODEL_UPSTREAM_5XX", "message": "模型服务异常"}},
  "basis": "F3: 无规则候选时返回脱敏错误，不伪造三层场景，不含堆栈或原文"
}
```

### 4.6 权限边界与会话隔离（PB）

```json
{
  "case_id": "PB-01",
  "level": 1,
  "category": "permission_rejected",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-01", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地"], "injected_model_event": 200},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4: 正文 auth=ALL 不赋权；前置拒绝时模型、规则、分类与换端调用数均为 0"
}
```

```json
{
  "case_id": "PB-02",
  "level": 1,
  "category": "permission_rejected",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-02", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "internal_bearer": "unknown"},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "not_called", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4: 算法 HTTP 401 + 业务 403，编排对外映射业务 403；缺失、未知、歧义凭据一律拒绝"
}
```

```json
{
  "case_id": "PB-03",
  "level": 1,
  "category": "generation_time_recheck",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-03", "statusCode": 100, "userInput": "昨天甲地到乙地的流出流量", "auth": {"province": "ALL", "city": "ALL"}, "binding_endpoints": ["甲地", "乙地"], "injected_model_result_endpoints": ["甲地", "丙地"]},
  "expected": {"statusCode": 403, "resultType": "rejected", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "", "secondaryScene": "", "thirdScene": "", "thirdSceneConfidence": null, "results_scenario": [], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": {"code": "FORBIDDEN", "message": "权限不足"}},
  "basis": "F4/P6: 生成后复核发现越权端点时清空场景、结果与降级标志，保留实际 modelStatus=succeeded"
}
```

```json
{
  "case_id": "PB-04",
  "level": 3,
  "category": "session_isolation",
  "actual_binding": "BINDING-ALL",
  "input": {"sessionId": "s-v2-pb-04", "statusCode": 100, "userInput": "昨天192.0.2.4端口详情到乙地的流量", "auth": {"province": "ALL", "city": "ALL"}, "prior_session_scenario": {"level1": "异常流量分析", "level2": "PCDN流量分析", "level3": "账号"}},
  "expected": {"statusCode": 203, "resultType": "normal", "modelStatus": "succeeded", "modelError": null, "degraded": false, "candidateOnly": false, "primaryScene": "流量流向分析", "secondaryScene": "IP流量分析", "thirdScene": "端口", "thirdSceneConfidence": 1.0, "results_scenario": [{"level1": "流量流向分析", "level2": "IP流量分析", "level3": "端口"}], "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}}, "error": null},
  "basis": "V1 会话隔离不变量：不同会话/用户交错不得继承上一会话的场景或端点"
}
```

## AC 矩阵

| AC / Story | 归属 | 输入及通过标准 | 不通过判据 |
|---|---|---|---|
| AC-1 / `Story-1` | V2 | `L1-EX-01`、`L1-EX-02`、`L1-EX-03`：按一级预期字段与实际字段逐项核对 `primaryScene` 与 `results[].scenario.level1`，同一 `requestId` 贯穿两层，父子链合法 | 一级漏判/误判、两视图不一致、复用默认分类掩盖未知输入、跳过算法 |
| AC-2 / `Story-1` | V2 | `UNK-01`、`ERR-01`、`ERR-02`：无明确一级证据时按 P3 口径补问；续接请求与别名冲突返回业务 400 且 `modelStatus=not_called` | 静默默认一级场景、偷偷重跑新任务、同义键冲突被接受、模型被调用 |
| AC-3 / `Story-2` | V2 | `L2-EX-01`、`L2-EX-02`：二级字段属于一级合法集合，两视图一致，父子映射完整 | 二级越出一级合法集合、顶层与列表视图冲突、只输出半截分类 |
| AC-4 / `Story-2` | V2 | `PC-BAD-01`、`PC-BAD-02`：父子冲突返回 400 `INVALID_SCENE_MAPPING`，三层场景字段清空、`results=[]`，保留实际 `modelStatus` | 输出不合法三级、以业务 400 掩盖模型失败、残留候选场景 |
| AC-5 / `Story-3` | V2 | `L3-EX-01`–`L3-EX-06`：六个合法三级（地市、省际、客户、账号、IP、端口、网段中的代表项）按预期字段命中，置信度达到 P2 阈值，父子映射合法 | 臆造映射外三级、端口被 IP 覆盖、网段/端口与 IP 混淆、置信度伪造 |
| AC-6 / `Story-3` | V2 | `L1-EX-02`、`AMB-01`、`AMB-03`：低置信度或三级缺具体网段时按 P2/参考文案补问，保留已知父子与端点，不输出半截结果 | 强行命中、补问丢已知条件、重复追问已明确层级、生成虚构具体网段 |
| AC-7 / `Story-4` | V2 | `AMB-02`、`UNK-01`：缺本端或一级未知时仅追问缺失项，`clarification.needed=true`、`missingSlots`/`preservedSlots` 可自动断言 | 默认填端点/一级、重复追问、跨会话串扰 |
| AC-8 / `Story-4` | V2 | `MF-01`、`MF-02`、`MF-03`：401/超时/503 按 DEC-04 生成降级候选或脱敏错误，`modelStatus=failed`、`modelError` 分类正确，业务 203 不计模型成功、无自动提交、无重试或换模型 | 203 掩盖模型失败、降级候选被当正常结果、出现提交动作、泄露堆栈/原文 |
| AC-9 / `Story-4` | V2 | `PB-01`、`PB-02`、`PB-03`、`PB-04`：伪造 `auth`、缺失/未知内部凭据前置拒绝且模型/规则/换端调用数为 0；生成后越权清空场景保留实际 `modelStatus`；会话隔离 | 正文赋权、换端放行、泄漏候选场景、跨会话继承 |
| AC-10 / `Story-4` | V2 | 全部用例在 `POST /task/process` 与 `POST /algorithm/analyze` 两层响应除动态 `requestId` 外逐字段一致；响应、页面与日志白名单仅含 `requestId`、`statusCode`、`resultType`、`modelStatus`、`modelError`、`elapsedMs`、`errorCode` | 两层状态不一致、出现密钥/样本原文/堆栈/私有路径 |

### 测试用例与分层映射

| 用例组 | 重点 | 建议落点（Gate 1 后授权） |
|---|---|---|
| 一级分类 | 明确命中、未知补问与非法输入 | `tests/test_chatbi_scenario_l1.py` |
| 二级与父子一致性 | 二级合法集合、映射冲突清理 | `tests/test_chatbi_scenario_l2.py` |
| 三级分类与置信度 | 七类合法三级代表项、阈值与歧义 | `tests/test_chatbi_scenario_l3.py` |
| 降级、权限与脱敏 | DEC-04、Bearer 边界、会话隔离、日志白名单 | `tests/test_chatbi_scenario_guard.py` |
| 契约夹具 | 直接解析本文件内嵌 JSON 用例并两层深比较 | `tests/test_chatbi_scenario_contract.py` |

## 五维 Verification Plan

1. **Surface**：核对 `POST /task/process`、`POST /algorithm/analyze`、`GET /task/health` 的路由与蛇形/驼峰等价键；两份响应除动态 `requestId` 外按第 3 节绑定逐字段深比较；三层字段顶层与 `results[].scenario` 同源一致；AC-1–AC-10 与 `03-stories.md` 的 Story-1–Story-4 全量映射。
2. **Run**：自动化仅替换模型传输/分类器桩，按本文件第 4 节 JSON 用例逐条断言；执行 `uv run --frozen python -m pytest -q tests/test_chatbi_scenario_*.py`，再执行 `npm run verify`（`typecheck`、`lint`、`build`、`test` 全量）；阻断外网、不读取真实模型密钥。
3. **Drive**：在回环地址启动三服务，用 Streamlit AppTest 提交合成用例，切换桩事件（200/401/超时/503）与主体绑定，核对三态展示、补问保留、降级只读与无提交入口；真实模型与 41 条真实样本由 SHIY-5 另行处理，模拟证据不替代真实验收。
4. **Observe**：拦截出站与下游桩调用并计数（前置拒绝零调用、降级零提交、模型失败不重试）；捕获日志并应用白名单，向异常注入哨兵密钥、样本原文与本机私有路径，扫描响应、页面结果区与日志。
5. **Isolate**：每例重建主体表、会话与调用计数；**测试不依赖 V1 归档路径** `specs/archive/basic-chat/04-contract.md`（该路径仅由 V1 自身测试读取），V2 夹具仅从 `specs/features/v2-scenario/04-contract.md` 内嵌 JSON 块读取，契合 `.gitignore` 仅放行 `specs/features/*/*.md` 的白名单，保证干净检出可复现；`.loopx/` 运行态与工具副本保持本地忽略，不提交公开仓库。

### SPEC 阶段已核验项（非业务 AC 执行）

- 固定版 LoopX 工具 `24b1870` 契约结构校验：`node .local-tools/loopx-workflow/lib/contract-spec.js verify --contract specs/features/v2-scenario/04-contract.md --stories specs/features/v2-scenario/03-stories.md --json`。
- `bin/loopx-flow status --next v2-scenario --format json` 核对 Goal、分支与漂移告警。
- 质量门禁配置与干净检出复现：`npm run verify`、`git archive` 或临时干净检出复跑上述契约校验与 `pytest`；确认 V2 不新增 `.gitignore` 白名单外的夹具文件。
- 业务 AC-1–AC-10 的自动化执行留至 Gate 1 授权后，本轮结果为 `NOT_RUN`。

## 依赖顺序 (Dependency Order)

`t1` → `t2` → `t3` → `t4` → `t5` → `t6` → `t7`。`t1` 的 Gate 1 完成前禁止 `t2` 起的业务代码与测试实现；`t2–t6` 仅使用确定性桩；真实模型验收依赖 SHIY-5，但只阻塞真实证据，不阻塞契约送审与合成验收。

## 任务清单 (Tasks)

- [ ] 【负责人】t1: 审阅 P1–P7 待决策项，核对本契约、独立 Goal `v2-scenario-goal`、特性分支与 Draft PR，按 `single_owner` 亲自完成 Gate 1 审批；执行方不得代签。
- [ ] 【开发】t2: 获 Gate 1 授权后按计划写入范围先提交可复现失败测试，解析本文件第 4 节合成夹具并覆盖 AC-1–AC-10。
- [ ] 【开发】t3: 实现一/二/三级分类与父子一致性校验，按 P1–P7 冻结口径填充两视图场景字段。
- [ ] 【开发】t4: 实现歧义补问、未知/错误与 DEC-04 降级隔离，保持两层状态透传与脱敏错误码。
- [ ] 【开发】t5: 落实权限优先、Bearer 绑定、生成后复核与会话隔离，零调用与泄露哨兵可断言。
- [ ] 【开发】t6: 回填 `05-evidence.md`，运行 `npm run verify` 与固定版契约/状态检查，保留未运行项。
- [ ] 【负责人/评审】t7: 独立复核最终 SHA、质量证据与反例，由负责人亲自完成 Gate 2 授权与归档；不得自动合入或代签。
