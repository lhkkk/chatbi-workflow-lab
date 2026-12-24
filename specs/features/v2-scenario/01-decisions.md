# Architecture Decisions: v2-scenario

- **Status**: APPROVED BY HUMAN (lhkkk@2026-12-24 12:22:17)
- **Feature**: `v2-scenario`
- **LoopX Goal**: `v2-scenario-goal`

本文件记录 V2 规格阶段的架构取舍，接口字段以 [04-contract.md](04-contract.md) 草稿为准，待负责人按 `single_owner` 模式亲自完成 Gate 1 审批。

## 1. 三服务边界与 V1 复用

保持已归档 V1 契约的链路与职责，不新增服务、不执行 SQL、不连生产库、不自动提交下游：

| 服务 | 入口 | V2 职责增量 | 边界 |
|---|---|---|---|
| Streamlit 8501 | `src/workflow_lab/chatbi_web.py` | 展示一级/二级/三级场景与置信度、歧义补问、降级只读态 | 只调用编排；不决定权限、不提供提交入口 |
| Flask 编排 8001 | `POST /task/process`、`GET /task/health` | 透传三层场景字段与 `clarification`，保持旧键/新键大小写映射与会话隔离 | 服务端主体绑定唯一权威；不接受客户端自报权限；不用业务状态覆盖模型状态 |
| Flask 算法 8002 | `POST /algorithm/analyze` | 在模型成功或规则降级路径上输出父子一致的三层场景，判定明确命中/歧义/未知 | 内部 Bearer 唯一绑定主体；不读会话持久化；生成后复核权限 |

沿用 V1 响应信封：`primaryScene`、`secondaryScene`、`thirdScene`、`thirdSceneConfidence` 与 `results[].scenario.{level1,level2,level3}` 为同一分类结果的两个视图；`statusCode`、`resultType`、`modelStatus`、`modelError`、`degraded`、`candidateOnly`、`clarification`、`error` 语义保持 V1 定义。V1 中场景字段恒为空串/`null`，V2 在获 Gate 1 授权后才填充。

**状态码口径（与 V1/参考一致，不另造 202 三级歧义）**：参考 `third_scene_classification_service.py` 返回 `code = 203 if chosen else 205`，V1 字典中 `205` 即“三级场景待补”，`201` 为“场景待补”（缺端点/IP/网段），`202` 为“缺属性”；V2 三级歧义沿用 `205`、缺端点/网段沿用 `201`，不把三级歧义改为 `202`。仅 P3 一级无明确关键词的保守补问方案使用 `202`，属偏离参考默认回落 `流量流向分析` 的待负责人决定项，不作为已确认事实。

## 2. 分类依据的来源与权威性

- **已确认事实来源**：`reference/chatbi-1.3` 的 `baseline/service/primary_scene_classification.py`、`scene_classification_service.py`、`third_scene_classification_service.py` 与 `baseline/prompts/scene_prompt.toml` 提供现成的一/二/三级映射、关键词优先级、阈值与补问文案，作为 V2 规格的**候选基线**，详见 [04-contract.md](04-contract.md) 第 2 节。
- **只读参考边界**：上述分类映射来自参考分支，不等同于 V2 已冻结业务口径；是否原样采纳、置信度阈值与歧义文案均列为待决定项 P1–P8，不臆造新分类。
- **合成验收边界**：所有自动化验收用例仅使用虚构地点、RFC 5737 文档保留网段与合成组织名；以传输层/分类器桩替代模型，不调用真实模型、不读取 41 条真实样本与密钥。

## 3. 降级、权限与父子一致性不变量

- **DEC-04 不变**：模型失败但规则有候选时 `degraded=true`、`candidateOnly=true`、`modelStatus=failed`，业务 203 不掩盖模型失败、不计入模型成功、不自动提交下游；无候选时返回脱敏 `error`，不伪造三层场景。
- **权限优先**：前置拒绝时 `modelStatus=not_called`，模型、规则、分类与换端调用数均为 0；生成后复核结果偏离授权范围时清空场景字段与 `results`、撤销降级标志，保留实际 `modelStatus`。
- **父子一致性**：三级场景必须属于其二级场景在 `SCENE_MAPPING` 中的合法集合，二级必须属于一级下的合法集合；任一不满足视为映射冲突，不得输出半截分类链。

## 4. 测试与归档路径解耦

- V1 `tests/test_chatbi_contract.py:18` 读取 `specs/archive/basic-chat/04-contract.md`，这是 V1 归档契约的自身测试依赖，V2 不修改、不复用该路径。
- **V1 冻结快照兼容策略**：V1 归档快照 `normal`/`degraded_candidate` 使用夹具 A（`昨天甲地到乙地的流出流量`）并断言 `primaryScene=""`、`results[].scenario` 全 `null`。仅靠替换 V2 测试输入不足以保证 V1 测试在 V2 实现上仍绿（V1 `test_snapshots` 用夹具 A/B 调同一算法/编排），因此实现层另设**独立可注入的 V2 场景填充适配器**：仅当适配器返回父子映射校验通过的场景三元组时覆盖顶层与 `results[].scenario`，未注入或空载荷时保持 V1 空场景语义与状态码/结果快照；V1 测试不注入该适配器，四个 V1 快照逐字段保持通过。V2 所有会填充场景字段的用例另改用与 V1 夹具 A/B 不重合的合成输入；与夹具 A 同输入的用例仅限拒绝/非法输入路径，其预期与 V1 `denied`/`error`/`INVALID_INPUT` 快照一致。若负责人后续要求同输入下由 V2 填充场景而同步放宽 V1 快照，须单列为 P8 既有测试调整范围，不得在 V2 内静默篡改。
- 仓库 `.gitignore` 白名单仅允许 `specs/features/*/*.md` 跟踪，因此 V2 合成夹具以 JSON 代码块内嵌于 `specs/features/v2-scenario/04-contract.md`，不新增需改白名单的二进制/JSON 文件；V2 测试只从本特性契约文件读取夹具，保证干净检出可复现。

## 5. 范围限制

限定 V2：仅三级业务场景识别与相应验证计划。不提前实现 V3 属性抽取与权限视角转换、V4 多轮会话恢复、V5 标准问题生成、V6 批量评测与缺陷迭代；不修改 `reference/chatbi-1.3`、V1 归档文档、README、`loopx-workflow.config.json` 或分支保护配置。
