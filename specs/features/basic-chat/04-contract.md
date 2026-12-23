# Feature Contract & Tasks: basic-chat

- **Contract-Status**: DRAFT (Pending Approval)
- **Feature Branch**: feature/basic-chat
- **LoopX Goal**: basic-chat-goal

## Requirements 与 Scope

依据已确认需求 DEC-01 至 DEC-04、[架构决策](01-decisions.md)、[V1 PRD](02-prd.md)和[用户故事](03-stories.md)。权威追溯为 Multica SHIY-4 的已确认决策。本文件是 Gate 1 送审草稿，冻结前不授权实现；当前仓库为公开练习仓，基线为 `main`，参考实现 `reference/chatbi-1.3` 仅作 1.3 行为对照，不作为本 Feature 的依赖或审批记录。

- **REQ-CHAT-01**（Story-1）完整且获准的问题经 Streamlit 8501 → 编排 8001 → 算法 8002，保留条件并兼容 1.3 旧客户端的读取路径。
- **REQ-CHAT-02 / DEC-04**（Story-2、Story-3）独立报告模型结果；模型失败且有规则候选时只读展示待确认候选，不自动提交下游，不计入模型成功；无候选时返回脱敏错误。
- **In scope** V1 单轮链路、1.3 协议适配、两层权限拦截、模型故障传播与规则候选、单条评测断言、页面四态与脱敏证据。源码和测试放在现有 `workflow_lab` 包与 `tests` 目录中，符合仓库 `.gitignore` 白名单和 `mypy`/`ruff`/`pytest` 扫描范围；按需在 `pyproject.toml` 声明 Flask、Streamlit 等运行时依赖并同步 `uv.lock`。
- **Allowed Write Scope**: `src/workflow_lab/chatbi_*.py`, `tests/test_chatbi_*.py`, `pyproject.toml`, `uv.lock`, `specs/features/basic-chat/05-evidence.md`
- **Out of scope** 不执行 SQL、不连生产库、不提交下游、不展示虚构流量数值；自动化测试禁止真实模型、真实凭据、真实客户样本和外网调用；不含 V2–V6 的三级场景细化、复杂属性、双向拆分、权限视角转换、多轮续接、完整改写和批量评测；不修改/合并 `reference/chatbi-1.3`；不修改现有 `src/workflow_lab/__init__.py`、现有测试、README、工作流、分支保护或 LoopX 配置。既有测试必须保持通过。

## 1.3 兼容边界

参考隔离的 ChatBI 1.3 实现（`reference/chatbi-1.3`，只读参考）及其中既有接口：保留 `POST /task/process`、`POST /algorithm/analyze`，均收 JSON 对象并递归接受蛇形/驼峰两种键名，同义键不同值拒绝；编排转发及两层响应统一 lowerCamelCase，中文属性键保持原样。保留 `GET /task/health`，HTTP 200 仅返回 `{"llmDisabled":true}` 或 `{"llmDisabled":false}`，对应离线开关，不调用模型。

| 两层 JSON 键 | 内部键与用途 | 类型、缺省和边界 |
|---|---|---|
| sessionId | session_id → session.session_id | 非空字符串；缺失时编排生成新 ID 并回传，禁止共享默认会话 |
| statusCode | status_code → 流程入口 | 整数，默认 100，见状态字典 |
| userInput | user_input → text | 必填非空字符串，去首尾空白 |
| historyInput | history_input → 历史 | 默认 []，元素为 role、content 字符串对象；兼容 historyChat/history_chat |
| primaryScene / secondaryScene / thirdScene | primary_scene / secondary_scene / third_scene | 字符串，缺省或 null 归一为空串 |
| intermediateResult | intermediate_result | 对象，默认 {}；attributes 为对象，missingAttributes、keywords 为数组，缺省为空 |
| questions | questions | 字符串数组，默认 [] |
| auth | auth → 仅兼容读取 | 可省；province、city 字符串对象，`ALL` 不具有赋权效力 |
| requestId | request_id → 追踪 | 编排生成非空唯一字符串，算法沿用；内部请求缺失时由算法生成 |

旧客户端首问示例（蛇形键；驼峰键等价）：

```json
{"session_id":"s1","status_code":100,"user_input":"昨天甲地到乙地的流出流量","history_input":[],"primary_scene":"","secondary_scene":"","third_scene":"","intermediate_result":{},"questions":[],"auth":{"province":"ALL","city":"ALL"}}
```

V1 不从 history、场景、问题或中间结果恢复权限或继承条件，内部 turn_no=1、prior_slots=null。`text`、`session`、`auth_context` 是内部值，客户端无需改成新信封；兼容用例可注入模拟算法响应验证 202 等缺项映射。

### 身份和调用边界

V1 采用受控本机单用户演练部署：三服务仅监听回环地址，服务端配置将专用实例绑定到一个主体及授权端点、查询策略。Streamlit 服务端和同一受信本机的 Excel 直调共用该主体，无需新增请求头；仅限受控单用户环境，禁止共享部署或代理转发。未配置主体、不可确定原查询获准或两端授权不足均拒绝；多用户接入须另行设计身份验证，不能以 sessionId 代替用户；无法确认本机 OS 用户隔离时不得开放入口。

编排按服务端主体和 session_id 隔离，先核对原查询，再通过内部服务凭据（Authorization Bearer，独立于模型凭据）关联算法侧预配的同一主体。该 Bearer 凭据唯一绑定一个主体及授权范围；算法只按凭据解析主体和授权范围，拒绝缺失、未知、歧义或与实例不符的凭据，正文和 `auth` 不能赋权；前置拒绝时模型、规则、换端和下游调用均为 0。两层均在生成后复核权限：结果偏离授权范围时清空结果与问题、撤销降级标志，保留实际 `modelStatus`，不暴露候选。旧内部调用方须补服务凭据；测试使用内存主体表、假凭据和可注入模型传输桩。

### 状态字典

HTTP 200 表示完成协议处理，响应整数 `statusCode` 即内部 business_status；100–205 为流程码，禁止用它们计算模型成功。

| statusCode | 1.3 语义 | V1 映射或保留行为 |
|---|---|---|
| 100 / 101 | 初始 / 切换新任务 | 清空旧条件，进入单轮分析，无独立结果态 |
| 200 | 阶段完成、继续场景流程 | 中间态，不能推断已生成问题 |
| 201 / 202 / 205 | 场景待补 / 缺属性 / 三级场景待补 | 保留 clarification 协议形状，V1 仅测适配、不续接 |
| 203 | 已生成问题，待用户确认 | normal 或 degraded_candidate，均不执行提交 |
| 204 | 修改查询 | 续接入口，无独立终态 |
| 400 | 非法或不支持的输入 | error，INVALID_INPUT；入口状态 200–205 的 V1 续接请求显式返回业务 400，不偷偷重跑新任务 |
| 403 | 无权限 | rejected，FORBIDDEN |
| 500 | 处理故障 | error，模型分类码或 INTERNAL |

非法字段、空输入、别名冲突、未知状态码均返回业务 400。JSON 损坏、方法错误、媒体类型错误分别用 HTTP 400/405/415、业务 400。内部服务凭据无效用 HTTP 401、业务 403，编排对外转为业务 403。模型 401 不转换成客户端 HTTP 401。对外业务错误/拒绝统一用 HTTP 200 承载 `statusCode` 400/403/500；仅协议错误和网关传输错误使用 4xx/5xx。编排等不到算法结果时 HTTP 504，算法响应损坏时 HTTP 502，均业务 500、INTERNAL，模型状态未知用 null，严禁推断模型未调用或成功；仅这两种传输故障允许 `modelStatus=null`。

### 两层响应与旧读取路径

以下为四个独立合成夹具用例（A 成功、A 遇 401、B 遇 401、A 无权限），展示同一组脱敏夹具在两个 POST 上的完整预期。requestId 按调用替换，算法返回的字段编排原样透传。旧键 sessionId、statusCode、analysisResult、三层 scene、intermediateResult、isNewTask、questions、thirdSceneConfidence 分别对应同名下划线键；未分类用空串，置信度为 0–1 或 null；无有效会话编号的协议错误用空串，未进入新任务时 isNewTask=false。新增键按同一大小写规则映射，如 resultType → result_type、candidateOnly → candidate_only。无追问时 clarification 使用下列固定值；追问时 needed=true、question 为提示、missingSlots 为缺项、preservedSlots 为已有条件，results 和 questions 为空，analysisResult 为提示。

**normal**

```json
{
  "sessionId": "s1",
  "requestId": "r1",
  "statusCode": 203,
  "analysisResult": "查询昨天从甲地流向乙地的流出流量",
  "primaryScene": "",
  "secondaryScene": "",
  "thirdScene": "",
  "thirdSceneConfidence": null,
  "isNewTask": true,
  "intermediateResult": {"attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "missingAttributes": [], "keywords": []},
  "questions": ["查询昨天从甲地流向乙地的流出流量"],
  "resultType": "normal",
  "modelStatus": "succeeded",
  "modelError": null,
  "degraded": false,
  "candidateOnly": false,
  "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}},
  "results": [{"standardQuestion": "查询昨天从甲地流向乙地的流出流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "outflow", "localType": null, "remoteType": null}, "scenario": {"level1": null, "level2": null, "level3": null}, "attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}],
  "error": null
}
```

**degraded_candidate**

```json
{
  "sessionId": "s1",
  "requestId": "r2",
  "statusCode": 203,
  "analysisResult": "模型不可用，已降级（待确认候选）",
  "primaryScene": "",
  "secondaryScene": "",
  "thirdScene": "",
  "thirdSceneConfidence": null,
  "isNewTask": true,
  "intermediateResult": {"attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}, "missingAttributes": [], "keywords": []},
  "questions": ["模型不可用，已降级（待确认候选）：查询昨天从甲地流向乙地的流出流量"],
  "resultType": "degraded_candidate",
  "modelStatus": "failed",
  "modelError": "auth_failed",
  "degraded": true,
  "candidateOnly": true,
  "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}},
  "results": [{"standardQuestion": "查询昨天从甲地流向乙地的流出流量", "physicalFlow": {"from": "甲地", "to": "乙地"}, "view": {"local": "甲地", "remote": "乙地", "direction": "outflow", "localType": null, "remoteType": null}, "scenario": {"level1": null, "level2": null, "level3": null}, "attributes": {"时间": "昨天", "本端": "甲地", "对端": "乙地", "流向": "流出", "数据类型": "流量"}}],
  "error": null
}
```

**error**

```json
{
  "sessionId": "s1",
  "requestId": "r3",
  "statusCode": 500,
  "analysisResult": "模型鉴权失败",
  "primaryScene": "",
  "secondaryScene": "",
  "thirdScene": "",
  "thirdSceneConfidence": null,
  "isNewTask": true,
  "intermediateResult": {"attributes": {}, "missingAttributes": [], "keywords": []},
  "questions": [],
  "resultType": "error",
  "modelStatus": "failed",
  "modelError": "auth_failed",
  "degraded": false,
  "candidateOnly": false,
  "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}},
  "results": [],
  "error": {"code": "MODEL_AUTH_FAILED", "message": "模型鉴权失败"}
}
```

**rejected**

```json
{
  "sessionId": "s1",
  "requestId": "r4",
  "statusCode": 403,
  "analysisResult": "权限不足",
  "primaryScene": "",
  "secondaryScene": "",
  "thirdScene": "",
  "thirdSceneConfidence": null,
  "isNewTask": false,
  "intermediateResult": {"attributes": {}, "missingAttributes": [], "keywords": []},
  "questions": [],
  "resultType": "rejected",
  "modelStatus": "not_called",
  "modelError": null,
  "degraded": false,
  "candidateOnly": false,
  "clarification": {"needed": false, "question": null, "missingSlots": [], "preservedSlots": {}},
  "results": [],
  "error": {"code": "FORBIDDEN", "message": "权限不足"}
}
```

- 旧 Excel 客户端转键后读取 `status_code`、`intermediate_result.attributes` 和 `questions[0]`，无问题时回退 `analysis_result`；单项属性与 `results[0].attributes` 相同。降级时在旧文本前加只读提示，防止只看字符串误判；旧客户端不能据此判模型成功，新评测以 `modelStatus` 为准；错误/拒绝的回退文本仅作提示。旧脚本会把降级 203 判成功、遇 403/500 可能重发，因此旧 Excel 仅验证正常单值读取路径；故障注入、批量停发与 DEC-04 计数由本功能自动化测试及后续升级客户端验证。
- 后续多项时 `results` 与 `questions` 同序完整返回。编排对未声明 `X-ChatBI-Results: list` 的旧客户端改回业务 400、`error.code=MULTI_RESULT_UNSUPPORTED`、提示“请使用支持多结果的客户端”，清空问题、属性及结果，保留实际 `modelStatus`；新 Streamlit 页面与升级 Excel 声明列表头。升级 Excel 按方向展开全部项再比较，禁止取首项代表整条；协商仅在编排对外边界处理，算法可完整返回列表（V1 兼容测试用注入的双项响应验证）。
- 算法内模型适配器逐次记录结果：未调用为 `not_called`，至少一次且全部返回有效结构为 `succeeded`，任一次失败即 `failed`，停止新调用、取首个失败类别、丢弃部分输出，不自动重试或换模型，仅 `failed` 填写 `modelError`。权限优先：前置拒绝为 `not_called`；生成后复核拒绝保留实际 `modelStatus`，清空结果并撤销降级标志。
- 仅 `failed` 且获准时，由算法规则模块独立解析原输入。完整匹配“时间＋源地到目的地的流出流量”且时间、两端和方向唯一时，按“查询{时间}从{源地}流向{目的地}的流出流量”生成一条规则候选。夹具 A 为首问，夹具 B 为“昨天从甲地流向乙地的流量”，B 两端获准但不匹配该模板；模拟模型故障时 A 有候选、B 无候选；禁止复用模型半成品。候选出现时 `degraded` 与 `candidateOnly` 同为 true、`error=null`；无候选时返回 `error` 对象，`analysisResult` 同 `message`。所有文案固定，不拼接异常。
- 模型故障分类：

| 模型桩事件 | modelError | 无候选 error.code | message / 降级原因 |
|---|---|---|---|
| 401 | auth_failed | MODEL_AUTH_FAILED | 模型鉴权失败 |
| 超时异常 | timeout | MODEL_TIMEOUT | 模型请求超时 |
| 5xx | upstream_5xx | MODEL_UPSTREAM_5XX | 模型服务异常 |
| 其他异常或响应结构损坏 | unavailable | MODEL_UNAVAILABLE | 模型不可用 |
| 非模型错误 | null | INVALID_INPUT / FORBIDDEN / INTERNAL | 输入无效 / 权限不足 / 服务异常 |

## AC 矩阵

| AC / 故事 | 归属 | 输入及通过标准 | 不通过判据 |
|---|---|---|---|
| AC-1 / Story-1 | V1 | 夹具 A 加成功模型桩，三服务同一 requestId；页面展示编号、正常、模型成功、昨天、甲地→乙地、流出流量，标准问题精确等于 normal 样例，旧页面/Excel 读取器可读单值、属性与错误回退。执行兼容用例：旧首问及驼峰等价版重放，两层规范化后完整 JSON 对比（动态编号除外且核对透传）；模拟 202 验证缺项映射；双项响应验证 `X-ChatBI-Results: list` 与旧端显式报错；非法输入、别名冲突、协议错误校验状态字典和零模型调用；健康检查核对两种布尔值；伪造 ALL、缺身份、非授权端点、无内部凭据分别验证前置拒绝且模型/规则/换端/下游零调用；交错不同主体同编号、同主体不同编号无串扰 | 漏条件、反向、追问、跳过算法、旧键读取失败、静默截断二项或越权放行 |
| AC-2 / Story-2 | V1 | 夹具 A 逐项注入 401、超时、5xx 与“先成功后 401”；两层均匹配降级样例及对应原因；页面显示“模型不可用，已降级（待确认候选）”、原因、只读候选和重试提示，无提交控件或提交动作；`model_success=false`，提交调用数为 0；不自动重试、不切换凭据或模型；业务 203 不掩盖模型失败 | 用 203 推断模型成功、展示成正常结果、出现提交按钮、自动重试或替换凭据 |
| AC-3 / Story-2 | V1 | 成功模型桩仅将时间属性改成“前天”，标准问题仍为“昨天”；单条测试记录服务返回、模型成功、字段匹配、最终语义依次为 true、true、false、true；保留样本并单独记录字段差异，不归为模型失败或降级 | 丢弃差异、报鉴权失败、标为降级，或以字段匹配代替最终语义判断 |
| AC-4 / Story-3 | V1 | 夹具 B 逐项注入 401、超时、5xx 及结构损坏；两层匹配 error 样例与故障分类表；页面显示请求编号与对应脱敏提示，结果为空；响应、页面和日志中均无密钥、样本原文、堆栈或私有路径 | 空白页、伪造标准问题、残留前次候选，或泄露敏感信息 |
| AC-5 / Story-4 | V4 | “查甲地到乙地的流量”只追问时间，保留甲、乙和甲→乙；答“昨天”生成完整问题，改“前天”仅更新时间；换对象、指标、业务类型或显式新查询均重置；交错测试同用户不同会话、不同用户同会话编号；`clarification` 携带 missingSlots 与 preservedSlots | 默认时间、补问丢参、反向、重复追问、跨会话串扰或“查丙地峰值”带入甲→乙 |
| AC-6 / Story-5 | V3/V5 | 两端授权，“昨天甲地和乙地之间的流量”返回两项，甲→乙流出、乙→甲流入，不合并；改问“昨天甲地到乙地的流量”仅一项甲→乙；旧端未声明列表头时显式报错 | 合计、遗漏任一方向、单向扩为双向或静默截断 |
| AC-7 / Story-6 | V3/V5 | 仅乙地权限且获准，甲→乙改写成“昨天乙地从甲地流入的流量”；physicalFlow 仍为甲→乙，view 为乙本端、甲对端、流入；不同端点类型验证两端类型及业务归属随端点移动 | 物理方向反转、只换地名或类型错配 |
| AC-8 / Story-6 | V3/V5 | 无任一端权限或原查询未获准时返回 rejected、权限不足，视角转换次数为 0，结果数为 0；伪造端点权限或候选泄露不通过 | 经换端放行、信任伪造端点权限或泄露候选 |

**AC-1 兼容与安全用例（V1 必须自动断言）**：上述旧负载/驼峰重放、旧读取器、模拟 202、双项列表协商、非法输入/别名冲突/协议错误、健康检查布尔值、前置权限与凭据拒绝、会话隔离均需覆盖。V1 仅使用合成标注测试单条记录：服务返回看 HTTP 200 且业务 203 有结果，模型成功仅看 `modelStatus=succeeded`，场景与属性逐字段比对，最终语义单独按时间、端点、方向与指标核对。批量首条鉴权失败停发与双口径报表归后续批量评测迭代；真实模型验收需另行授权与凭据，不得用自动化桩结果冒充。

### 测试用例与分层映射

| 用例组 | 重点 | 建议落点 |
|---|---|---|
| 模型适配器 | 成功、401、超时、5xx、结构损坏、未知异常、调用次数与顺序、无重试/无静默换模型、异常脱敏 | `tests/test_chatbi_model.py` |
| 规则候选 | 夹具 A 生成固定候选、夹具 B 无候选、权限拒绝不触发生成、复用模型半成品即失败 | `tests/test_chatbi_rules.py` |
| 请求/响应契约 | 蛇形/驼峰别名与冲突、默认值、状态字典、HTTP/业务码、四态样例两层深比较、健康检查、列表协商 | `tests/test_chatbi_contract.py` |
| 编排与身份 | 主体/会话隔离、内部 Bearer 唯一绑定主体与拒绝分支、前置拒绝零调用、生成后越权清理、协议错误映射 | `tests/test_chatbi_orchestrator.py` |
| 算法流程 | normal/degraded/error/rejected 路径、先成功后失败汇总、状态透传不被覆盖、夹具 A/B 行为 | `tests/test_chatbi_algorithm.py` |
| 页面 | 四态可见差异与完整文案、降级只读无提交控件、请求编号、旧结果清空 | `tests/test_chatbi_ui.py` |
| 单条评测与脱敏 | 四项指标独立记录、日志白名单、哨兵密钥/原文/路径扫描响应/页面/日志、调用计数 | `tests/test_chatbi_eval.py` |

## 五维 Verification Plan

1. **Surface** 对照路由、请求别名、状态字典及四份响应快照。两层契约测试除动态编号外逐字段深比较，编号另验透传；旧消费者读取断言与页面验收分开。
2. **Run** 在 `tests/test_chatbi_*.py` 中替换模型传输层，依次返回结构化成功、401、抛超时、503、损坏 JSON，记录调用顺序及次数；执行 `uv run --frozen python -m pytest -q tests/test_chatbi_*.py`，再执行 `npm run verify`（`typecheck`、`lint`、`build`、`test` 全量），任一失败不得交付。自动化测试阻断外网，不读取真实模型密钥。
3. **Drive** 启动监听回环地址的三个本地服务，通过 Streamlit 页面或 AppTest 浏览器逐次提交夹具 A、B，切换模型桩及主体权限，核对四态文本、无提交控件、旧结果清空；另模拟算法超时、坏响应和内部凭据失败。真实模型联调须另行授权并单独记录脱敏证据，模拟证据不得替代。
4. **Observe** 拦截全部出站请求并统计下游桩调用，给视角转换入口加计数桩（未接入时验证无换端路径和视角输出）；捕获日志及标准流，应用日志仅允许 requestId、statusCode、resultType、modelStatus、modelError、elapsedMs、errorCode；向异常注入假密钥、原文和路径哨兵，扫描日志、页面结果区及响应，命中任一或堆栈即失败。在 [05-evidence.md](05-evidence.md) 分列 SHA、环境、AC、命令、结果、脱敏计数、收据和未运行项。
5. **Isolate** 每例重建主体表、会话、缓存和调用计数，阻断外网，隔离模拟与真实配置；凭据、原始日志、样本和本机路径不得进仓或回帖。运行态、工具副本与 `.loopx/` 保持本地忽略，不提交到公开仓库。

## 依赖顺序 (Dependency Order)

`t1` → `t2` → `t3` → `t4` → `t5` → `t6` → `t7`。`t1` 的 Gate 1 完成前禁止 `t2` 起的业务代码实现；Story-1 提供完整链路，Story-2、Story-3 共用故障注入；Story-4–6 不阻塞 V1，归属后续迭代。仓库 `main` 为唯一基线，参考实现分支不参与本 Feature。真实模型验收与批量评测迭代只阻塞对应真实证据/批量验收，不阻塞契约或模拟测试。

## 任务清单 (Tasks)

- [ ] 【负责人】t1: 核对本契约、注册 `basic-chat-goal`、确认 Draft PR/分支/工作区条件并亲自完成 Gate 1 审批锁定；执行方不得代签。
- [ ] 【开发】t2: 获 Gate 1 授权后按 Allowed Write Scope 提交可复现失败测试，覆盖 AC-1~AC-4、1.3 兼容、身份与协议错误用例。
- [ ] 【开发】t3: 实现模型适配器、规则候选与算法服务（Flask 8002），通过模型适配器/规则/算法单测。
- [ ] 【开发】t4: 实现编排服务（Flask 8001：请求适配、身份/权限、状态透传、健康检查和对外错误码），通过契约与编排测试。
- [ ] 【开发】t5: 实现 Streamlit 页面（8501）四态展示、降级只读态、请求编号与旧结果清理，通过页面测试。
- [ ] 【开发】t6: 完成单条评测四指标、调用计数、日志白名单与哨兵泄露测试，回填 `05-evidence.md` 并运行 `npm run verify`。
- [ ] 【负责人/评审】t7: 复核最终 SHA、自动检查与反例证据，由负责人按 `single_owner` 模式亲自完成 Gate 2 发布授权与合入归档；不得绕过分支保护或代签。
