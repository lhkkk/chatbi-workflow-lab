# ChatBI Workflow Lab

公开练习项目。仅使用虚构地点和合成问题，演练从需求评审到分支合入的过程。请勿上传真实问题、模型密钥、日志或工作区配置。

## 在本地检查

使用 Python 3.11 以上版本、uv 和 npm。无需模型账号。

```sh
uv sync --frozen
npm run typecheck
npm run lint
npm run build
npm test
```

## 评审方法

1. 在特性分支上提出验收样例，创建草稿 PR，列出修改范围与验证方法。
2. 多人或多个智能体可以协作开发和评审。负责人核对规格和提交版本，亲自批准 Gate 1 后开始功能开发。
3. 实现后复查最新提交、自动检查和反例。由其他成员或智能体做技术评审，负责人核对结果并亲自批准 Gate 2 后再合入。

Four Gates 运行类型检查、静态检查、构建和测试。Proof Freshness 在当前提交上重新运行测试，核对提交、目录树和样例输出。自动检查不能代替人工批准。

## LoopX Workflow 接入

在仓库根目录使用 Bash、Git、Node.js >= 22.22.3、已登录的 gh 和 LoopX CLI（本次验证为 2.3.0）。先完成上面的 uv 同步。首次使用 Codex 时，在对应的 Codex 环境安装技能。

```sh
loopx workflow-skills --install
loopx slash-commands --install --surface codex
bin/loopx-flow setup
bin/loopx-flow doctor
npm run verify
```

setup 将上游工具检出到忽略的 `.local-tools/loopx-workflow`，校验固定提交 `24b1870` 并补齐本地目录。已有工具版本不符或跟踪文件有修改时会停止。只从受信任的本地检出运行。setup 不改 Git 钩子。若需本地提交保护，将工具的 `scripts/git-hooks/pre-commit` 接入当前工作树的钩子链，保留已有钩子。

doctor 检查环境和 main 保护。另行核对授权模式为 `single_owner`（同一负责人可以参与开发并授权发布，无第二人强制把关）、分支保护检查通过，并查看警告。verify 运行四项工程检查。两者都不能替代 Feature 的契约校验或负责人授权。仅在已有获授权的特性和登记 Goal 时，运行 `bin/loopx-flow status --next <feature> --format json` 核对目标、分支和漂移。运行态和工具副本留在本地。
