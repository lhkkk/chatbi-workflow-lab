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
| F7 | 参考分支三级候选阈值 `threshold=0.5`，`DEFAULT_THIRD_SCENES` 含 12 个候选；低置信度补问文案为“无法精确判断三级场景。请确认您是否关注以下之一：...？”；二级缺项补问文案为“请补充本端信息。”/“请补充对端信息。”/“请补充具体的IP地址。”/“请补充具体的网段信息。” | `reference/chatbi-1.3:baseline/service/third_scene_classification_service.py`、`scene_classification_service.py` |
| F8 | 参考分支状态码语义：201 场景待补、202 缺属性、203 已生成问题待确认、400 非法输入、403 无权限、500 处理故障；V1 契约已保留该字典 | `reference/chatbi-1.3`、`specs/archive/basic-chat/04-contract.md` |

### 2.2 待确认业务口径（未获负责人确认前不视为同意）

| 编号 | 待决定项 | 推荐方案 | 影响 |
|---|---|---|---|
| P1 | V2 是否原样采纳参考 `SCENE_MAPPING`（不新增分类、不把 `DEFAULT_THIRD_SCENES` 直接并入映射） | 是；`DEFAULT_THIRD_SCENES` 仅作歧义候选取值提示 | 决定三层合法集合与父子一致性校验基准 |
| P2 | 三级明确命中置信度阈值与歧义带、补问状态码（201/202/205）与文案是否沿用参考值 | 显式命中 `>=0.8`、待确认 `[0.5,0.8)`、歧义补问 `<0.5`；三级歧义用 202，缺端点/IP/网段用 201；文案沿用参考并统一由 `clarification.question` 输出 | 决定明确命中与歧义补问的判定边界 |
| P3 | 一级无关键词命中时是否允许参考实现的默认“流量流向分析”，还是进入补问/错误 | 保守：无明确一级证据 → 202 补问列出一级候选，不静默默认 | 决定未知输入的预期字段 |
| P4 | 父子不一致（如一级=流量流向分析、三级=终端用户）是 400 映射冲突还是触发补问 | 400 `INVALID_SCENE_MAPPING`，清空场景与结果，不计模型成功 | 决定父子一致性反例断言 |
| P5 | 自动化验收是否仅使用确定性规则/分类器桩，不接真实模型 | 是；真实模型与 41 条样本由 SHIY-5 另行处理 | 决定可复现性与门禁边界 |
| P6 | 降级候选上的三层场景是否可填充、权限拒绝时是否清空场景字段 | 降级候选可填规则校验通过的父子链并标 `candidateOnly=true`；拒绝时清空场景与结果、保留实际 `modelStatus` | 决定降级与权限边界用例 |
| P7 | 顶层 `primaryScene/secondaryScene/thirdScene` 与 `results[].scenario` 是否强制同源一致、是否同步 `intermediateResult.attributes` | 是；两视图逐字段一致，顶层顶层字段与 `results[0].scenario` 同源 | 决定预期/实际字段核对方式 |

## 3. 承重假设矩阵

- **假设 1**：V1 归档契约与 `main 9d2e04e` 保持稳定，V2 仅增量扩展场景字段填充与歧义路径。
- **假设 2**：负责人 Gate 1 只批准规格与合成验收口径，不支持冻结前业务编码。
- **假设 3**：公开仓库只包含虚构地点（甲地/乙地/丙地）、RFC 5737 文档网段与合成组织名；任何真实样本、密钥、路径、原始日志不进入仓库或回帖。

## 4. 非目标

- 不执行 SQL、不连生产库、不提交下游、不展示虚构流量数值。
- 不实现 V3 属性抽取与权限视角转换、V4 多轮会话恢复、V5 标准问题生成、V6 批量评测。
- 不调用真实模型、不使用 41 条真实样本、不修改 V1 归档记录、不修改 `reference/chatbi-1.3` 与审批配置。
