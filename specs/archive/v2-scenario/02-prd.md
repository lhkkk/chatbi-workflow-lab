# Lean PRD: v2-scenario

- **Status**: DRAFT (Pending Human Approval)
- **Feature**: `v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`

## 1. 核心目标与用户旅程

面向流量分析人员：提交自然语言问题后，系统按一级、二级、三级给出可核对的业务场景分类，明确命中时直接展示、存在歧义时仅追问必要信息并保留已知条件、未知或出错时给出脱敏提示，权限不足时直接拒绝。

面向评测人员：按层级分别核对**预期结果字段**与**实际结果字段**，保留父子一致性、模型状态与降级标志，区分模型故障与业务分类偏差。

## 2. 已确认事实与待确认业务口径

### 2.1 已确认事实（可核对，不臆造）

| 编号 | 事实 | 依据 |
|---|---|---|
| F1 | 链路为 Streamlit 8501 → 编排 8001 `POST /task/process` → 算法 8002 `POST /algorithm/analyze`，保留 `GET /task/health`；不执行 SQL、不连生产库、不提交下游 | `specs/archive/basic-chat/04-contract.md` |
| F2 | 响应保留 `primaryScene`、`secondaryScene`、`thirdScene`、`thirdSceneConfidence`、`statusCode`、`resultType`、`modelStatus`、`modelError`、`degraded`、`candidateOnly`、`clarification`、`results[].scenario`；V1 场景字段为空串/`null` | `specs/archive/basic-chat/04-contract.md`、`src/workflow_lab/chatbi_protocol.py` |
| F3 | `DEC-04`：模型失败且有规则候选时 `degraded_candidate`（只读、不自动提交、不计模型成功）；无候选时脱敏 `error`；业务 203 不代表模型成功 | SHIY-4 DEC-04、V1 契约 |
| F4 | V1 受控本机单用户边界：内服 Bearer 唯一绑定主体与授权端点，正文 `auth` 不赋权；前置拒绝 `modelStatus=not_called` 且模型/规则/换端零调用 | `specs/archive/basic-chat/04-contract.md` |
| F5 | 参考分支存在三级映射 `SCENE_MAPPING`：一级 3 类、二级按一级收敛、三级按二级收敛（全表见 04-contract.md 第 2 节） | `reference/chatbi-1.3:baseline/service/scene_classification_service.py`、`third_scene_classification_service.py` |
| F6 | 参考分支一级关键词优先级：`ANOMALY_KEYWORDS`（含 pcdn/拉流/被拉流/访问域名/域名数）最高；`top20客户+终端用户+占比` → 流量成分分析；`COMPOSITION_KEYWORDS`（占比/成分/结构/组成/终端用户，结算详情/结算数据除外）次之；其余按 `FLOW_KEYWORDS` 归入流量流向分析 | `reference/chatbi-1.3:baseline/service/primary_scene_classification.py` |
| F7 | 参考分支三级候选阈值 `threshold=0.5`，`DEFAULT_THIRD_SCENES` 含 12 个候选；明确命中 `confidence>=0.8` 提示“已确认您关注的是{chosen}场景，请提供相关参数继续分析。”，`[0.5,0.8)` 提示“初步判断您可能关注{chosen}场景，请确认或提供更多详细信息。”；未命中 `code=205` 并提示“无法精确判断三级场景。请确认您是否关注以下之一：{', '.join(valid_third_scenes)}？”（英文逗号+空格分隔）；二级缺项补问文案为“请补充本端信息。”/“请补充对端信息。”/“请补充具体的IP地址。”/“请补充具体的网段信息。”（网段 201 仅在端点无数字、无 `REGION_KEYWORDS` 地域豁免且无 `NON_IP_DETAIL_TERMS` 时确定性触发；如“外省网段”因 `外省 ∈ REGION_KEYWORDS` 豁免返回 200，其“请补充具体的网段信息。”来自提示词特殊规则而非 `_completeness_check`）；**参考分支不存在“无法精确判断一级场景…”文案** | `reference/chatbi-1.3:baseline/service/third_scene_classification_service.py`、`scene_classification_service.py` |
| F8 | 参考 `third_scene_classification_service.py` 返回 `code = 203 if chosen else 205`（三级未命中/映射验证失败为 205）；参考 `scene_classification_service.py:_completeness_check` 缺本端/对端返回 201，缺具体 IP/网段的 201 仅在端点无数字且无 `REGION_KEYWORDS`/`NON_IP_DETAIL_TERMS` 豁免时确定性触发（如“外省网段”因 `外省 ∈ REGION_KEYWORDS` 返回 200，对应 201 提示来自提示词特殊规则而非该函数）；V1 契约状态码字典含 `100/101/200/201/202/203/204/205/400/403/500`，其中 `201` 场景待补、`202` 缺属性、`205` 三级场景待补，V1 仅测适配不续接 | `reference/chatbi-1.3`、`specs/archive/basic-chat/04-contract.md` |

### 2.2 待确认业务口径（未获负责人确认前不视为同意）

| 编号 | 待决定项 | 推荐方案 | 影响 |
|---|---|---|---|
| P1 | V2 是否原样采纳参考 `SCENE_MAPPING`（不新增分类、不把 `DEFAULT_THIRD_SCENES` 直接并入映射） | 是；`DEFAULT_THIRD_SCENES` 仅作歧义候选取值提示 | 决定三层合法集合与父子一致性校验基准 |
| P2 | 三级阈值/歧义带与状态码是否沿用参考值，或改严 | **沿用参考**：`threshold=0.5`，`>=0.8` 明确、`[0.5,0.8)` 待确认命中（如 0.5 仍算 chosen、code 203）、`<0.5` 歧义用 `205` 补问；缺端点/IP/网段用 `201`；补问文案沿用参考英文逗号+空格格式。若负责人要求改为 `>=0.8` 才命中且 `202` 澄清三级歧义，属**偏离 V1/1.3 的新口径**，须同步改写 `L1-EX-02`、`AMB-01` 等用例预期并评估旧客户端兼容 | 决定明确命中与歧义补问的判定边界；本轮全部用例按“沿用参考”编写，避免自相矛盾 |
| P3 | 一级无 F6 关键词命中时是否允许参考实现的默认“流量流向分析”，还是保守补问 | 保守：无明确一级证据 → `202` 补问列出一级候选；**此为偏离参考默认回落的新口径**，参考文案中无对应一级补问句，需确认新文案与状态码 | 决定 `UNK-01` 的预期字段与偏离记录 |
| P4 | 父子不一致（如一级=流量流向分析、三级=终端用户）是 400 映射冲突还是触发 205 补问 | 400 `INVALID_SCENE_MAPPING`，清空场景与结果，不计模型成功 | 决定父子一致性反例断言 |
| P5 | 自动化验收是否仅使用确定性规则/分类器桩，不接真实模型 | 是；真实模型与 41 条样本由 SHIY-5 另行处理 | 决定可复现性与门禁边界 |
| P6 | 降级候选上的三层场景是否可填充、权限拒绝时是否清空场景字段 | 降级候选可填规则校验通过的父子链并标 `candidateOnly=true`、`thirdSceneConfidence=null`；拒绝时清空场景与结果、保留实际 `modelStatus` | 决定降级与权限边界用例 |
| P7 | 顶层 `primaryScene/secondaryScene/thirdScene` 与 `results[].scenario`、`intermediateResult.attributes` 是否同源一致，澄清路径是否清空尚未确认的二级/三级半截链 | 是；两视图逐字段一致，澄清路径 `results=[]`、`thirdScene=""` 且已知条件仅由 `clarification.preservedSlots` 与 `intermediateResult.attributes` 承载；参考二级默认 `地域流量分析` 与 `IP流量分析` 在澄清路径保留，三级清空属 P7 新口径 | 决定预期/实际字段核对方式与澄清链清理口径 |
| P8 | V1 归档冻结快照 `tests/test_chatbi_contract.py` 对夹具 A/B 断言场景字段为空，是否允许后续同输入填充场景时调整既有测试 | 本轮 V2 定义**实现层兼容机制**（独立可注入的 V2 场景填充适配器，仅在适配器返回父子校验通过的三元组时覆盖场景；未注入/空载荷保持 V1 空场景语义与快照）+ **输入隔离**（会填充场景的用例避开 V1 夹具 A/B），既有 V1 快照与测试一字不动；若负责人要求同输入改变输出，须单列既有测试调整范围并另行授权 | 决定 V1 回归兼容与既有测试修改边界 |

## 3. 承重假设矩阵

- **假设 1**：V1 归档契约与 `main 9d2e04e` 保持稳定，V2 仅增量扩展场景字段填充与歧义路径。
- **假设 2**：负责人 Gate 1 只批准规格与合成验收口径，不支持冻结前业务编码。
- **假设 3**：公开仓库只包含虚构地点（甲地/乙地/丙地）、RFC 5737 文档网段与合成组织名；任何真实样本、密钥、路径、原始日志不进入仓库或回帖。

## 4. 非目标

- 不执行 SQL、不连生产库、不提交下游、不展示虚构流量数值。
- 不实现 V3 属性抽取与权限视角转换、V4 多轮会话恢复、V5 标准问题生成、V6 批量评测。
- 不调用真实模型、不使用 41 条真实样本、不修改 V1 归档记录、不修改 `reference/chatbi-1.3` 与审批配置。
