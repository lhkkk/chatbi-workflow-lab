# basic-chat V1 验证与评审材料

**本地工程检查通过，LoopX 交付检查受阻，尚未通过 Gate 2。** 本文记录模拟验证，不构成发布授权。

- 分支为 `feature/basic-chat`，基线为 `main`，Goal 为 `basic-chat-goal`。
- [负责人授权](https://github.com/lhkkk/chatbi-workflow-lab/pull/3#issuecomment-7986756961) 绑定规格 `cc202d5`。冻结指纹为 `d165b2dcdd31afb7373384134bb2a2543390c1c3fc7ac3aea99008b36a034951`。
- `dc4c283` 仅记录 Gate 1。`gate verify contract basic-chat` 和 `gate verify decisions basic-chat` 通过。README 中的草稿描述早于冻结，授权状态以门禁记录为准。
- 代码及测试版本为 `3eaa47871d3b406ad74b29281368fea8790252fe`。本文单独提交，评审时用 `git diff 3eaa478..HEAD --stat` 核对后续差异，并在 PR 实际 HEAD 复跑。工作树内不保留服务进程。

## 复验步骤

本地环境为 macOS、Python 3.13.5、uv 0.10.2、Flask 3.1.3、Streamlit 1.69.0。依赖按锁文件安装，测试不需要模型账号。

```sh
uv sync --frozen
uv lock --check
uv run --frozen python -m pytest -q tests/test_chatbi_*.py
npm run verify
```

| 顺序 | 结果与复核重点 |
|---|---|
| t2 · 2b152a1 | 在该提交运行 `uv run --frozen python -m pytest -q tests/test_chatbi_contract.py`，收集阶段缺少 chatbi_algorithm。后续实现后重跑通过 |
| t3 · 6702a4a | 模型适配、规则候选和算法权限单测通过。先成功后失败丢弃部分输出，失败后不再调用 |
| t4 · 5e2ed67 | 两层按冻结样例深比较。覆盖身份、状态码、健康检查、别名冲突、会话隔离、列表协商和注入的 202 映射 |
| t5 · cef1685 | AppTest 驱动 Streamlit，经真实回环 HTTP 访问两个 Flask 临时端口。逐次核对正常、只读降级、无候选错误、权限拒绝，切换后不残留旧结果 |
| t6 · 10faa9d、3eaa478 | 验证四指标、两层错误快照、列表顺序和编号串扰。V1 共 33 项通过。全量 mypy 检查 12 个文件，Ruff 通过，wheel 构建成功，pytest 36 项通过，含原有 3 项 |

## AC 与反例

1. **AC-1 / REQ-CHAT-01**　`test_chatbi_contract.py` 验证首问两种命名、时间和方向、旧单值读取、业务与 HTTP 状态分离。缺失、未知、歧义和不匹配凭据拒绝。伪造权限不生效，生成后越权清空结果。算法超时、坏响应及跨会话编号分别验证 504、502 和安全清空。旧 Excel 仅模拟正常字段读取，未运行旧脚本。
2. **AC-2 / REQ-CHAT-02**　`test_chatbi_algorithm.py` 和契约测试注入 401、超时、503、无效结构及未知异常。A 返回 203 只读候选，保留失败类别。`test_chatbi_ui.py` 的四次页面请求只产生 4 次编排、3 次算法和 3 次模型桩调用，未获准请求未进入算法。下游调用 0，无提交控件，无换端实现。
3. **AC-3**　成功桩仅改时间属性，标准问题不变。服务返回、模型成功、字段匹配、语义匹配分别为真、真、假、真。语义比较限定于合成模板。
4. **AC-4**　B 无规则候选，按失败类别返回安全提示，结果为空。页面联调核对 7 条应用事件的字段白名单和请求编号。异常注入的假密钥、路径、原文及堆栈在受检日志和标准流中命中 0 次，页面与响应按固定文案断言。

## 本机演练

仅限可确认 OS 用户隔离的专用本机。无法确认时不要启动。三个终端须使用同一受控环境。设置 `CHATBI_ISOLATED=1`、非空 `CHATBI_SUBJECT`、`CHATBI_ENDPOINTS=甲地,乙地`，为两个 Flask 进程安全注入同一随机内部 `CHATBI_TOKEN`。不要在命令行或仓库写入令牌。设置 `CHATBI_SIMULATE=1` 启用合成成功桩，默认不调用模型。外部模型保持关闭。按下列顺序分别运行，每个进程用 Ctrl+C 停止。

```sh
uv run --frozen python -m workflow_lab.chatbi_algorithm
uv run --frozen python -m workflow_lab.chatbi_orchestrator
uv run --frozen streamlit run src/workflow_lab/chatbi_web.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

输入“昨天甲地到乙地的流出流量”核对标准问题。当前只识别契约 A/B 两类句式和今天、昨天、前天，未获准或无法判定权限时拒绝。不同故障用测试注入。未运行真实模型、真实样本、批量评测或人工浏览器验收。AppTest 不证明部署机器已隔离，不覆盖 V2–V6。

## t7 交接与阻塞

- `bin/loopx-flow check --goal-id basic-chat-goal` 按整条分支拒绝 README.md。`git diff --name-only origin/main...cc202d5` 可确认它早于 Gate 1。`git diff --name-only dc4c283..HEAD` 可复核本轮开发范围。冻结契约禁止修改 README 或 LoopX 配置。
- `loopx change-quality verify --goal-id basic-chat-goal --format json` 显示 disabled，无严格收据。`bin/loopx-flow pre-review --base origin/main --json` 的 L0 通过，L1 缺 typecheck-all 回执。工程测试不能替代门禁收据。
- 请负责人单独处理冻结前的 README 差异（例如单独审合该文档变更后同步基线），并启用本 Goal 的 change-quality。若改契约则需重新授权。随后重跑检查及预审，按最新 SHA 交独立技术评审，负责人另行决定 Gate 2。未执行发布授权或合入。
