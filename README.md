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
2. 由独立评审人核对规格和提交版本，通过 LoopX Workflow 的 Gate 1 后才开始功能开发。
3. 实现后复查最新提交、自动检查和反例。由独立评审人完成 GitHub 评审，再按 Gate 2 流程合入。

Four Gates 运行类型检查、静态检查、构建和测试。Proof Freshness 在当前提交上重新运行测试，核对提交、目录树和样例输出。自动检查不能代替人工批准。
