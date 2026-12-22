# ChatBI Workflow Lab

使用 ChatBI 1.3 的实际代码练习独立评审。输入自然语言流量问题，系统识别场景、抽取属性、追问缺少的信息并生成标准问题。它不执行 SQL，也不返回真实流量数值。

## 从本机运行

使用 Python 3.13 和 uv，在仓库根目录安装参考版本的独立依赖。

```sh
uv venv .venv-baseline --python 3.13
uv pip install --python .venv-baseline/bin/python -r baseline/requirements.txt
cd baseline
CHATBI_DISABLE_LLM=1 ../.venv-baseline/bin/python -m pytest -q test_baseline.py
```

分别在三个终端从仓库根目录执行以下三行，每行启动一个服务。

```sh
(cd baseline && ../.venv-baseline/bin/python main.py)
(cd baseline && ../.venv-baseline/bin/python backend_server.py)
(cd baseline && ../.venv-baseline/bin/python -m streamlit run web.py --server.address 127.0.0.1 --server.port 8501)
```

打开 http://127.0.0.1:8501，输入“昨天南京到上海的流出流量”。也可以先省略时间，观察追问。页面通过 8001 端口的 /task/process 调用 8002 端口的 /algorithm/analyze。健康检查为 GET /task/health。

## 数据与模型

- 仅供受信任的单用户本机验证。1.3 的客户端权限参数没有服务端身份认证保证，地域表也不完整。不要暴露到公网或用于生产授权。
- 默认只运行本地规则。显式设置 CHATBI_ENABLE_LLM=1 并由运行环境提供 QWEN_API_KEY、QWEN_MODEL 才启用外部模型。可选的 SiliconFlow 适配器独立读取 SILICONFLOW_API_KEY 和 SILICONFLOW_MODEL。CHATBI_DISABLE_LLM=1 优先。启用模型可能外发输入及上下文并产生费用。
- 工作簿放在仓库外。启动两层 Flask 服务后，在 baseline 目录运行下方命令，输入表默认使用“新版”工作表及“客户问题”列。输出和终端日志可能包含原文，不要上传。
- 旧版脚本不具备鉴权失败自动停批能力。先用单条检查，业务状态 203 不代表模型调用成功。未独立核验模型响应前，不能把输出计入真实模型基线。

```sh
../.venv-baseline/bin/python process_excel_questions.py --input-file /path/to/questions.xlsx --output-file /path/to/results.xlsx --process-count 1
```

## 与原版的差异

保留原版分类、属性抽取、补问、权限视角转换与问题改写实现。清理客户标识和网络示例，改用环境变量和回环地址，禁用默认业务日志。支持无凭据时跳过模型链初始化，修正客户端健康检查路径，补充广州至广东的地域映射并增加回归测试。该版本用于对照，尚未实现新产品的降级契约。

已知差异：离线问“昨天南京到上海的流量是多少”可能同时返回流入和流出。应另行验证方向推断，不能用生成成功替代语义验收。

## 研发流程

在根目录运行 uv sync --frozen 后，依次执行 npm run typecheck、npm run lint、npm run build、npm test。Four Gates 覆盖根目录工具包。Proof Freshness 另建独立环境，在当前提交上运行 baseline 的权限、Excel 客户端、Streamlit AppTest 和两层本机 HTTP 测试。CI 不接触真实数据或模型。

本分支是旧版代码导入，供独立评审。新功能从需求与契约开始，经独立审批人确认 Gate 1 后实现。Gate 2 核对最新版本、测试、独立评审与授权，之后再合入主干。
