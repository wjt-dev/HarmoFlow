# 参与 HarmoFlow

欢迎提供可以独立复现的问题。请写明 Windows、Python 和浏览器版本，从哪一页开始、操作了什么、期望什么、实际看到什么。涉及原生编译时，也请附 SDK 和 CLI 版本。

先用 [演练](README.md#启动演练) 复现。公开问题请使用 `org.example` 下的虚构包名和合成文案。不要上传真实签名包、Profile、证书、密钥、账户 ID、审核原文、用户目录或未经检查的日志。涉及敏感信息时先私下与维护者联系。

## 修改和复验

- 页面在 `workbench/ui/src`，共享契约在 `workbench/ui/shared`。改页面后，在 Windows 11 使用 Node.js 24 和 npm 11 重新构建。提交时同时核对源码与 `dist` 的差异。
- 资料校验、预览和历史分别见 `workbench/materials.py`、`workbench/store.py` 和 `workbench/vault.py`。演练的种子和本机复核在 `workbench/corrections.py`。
- 变更依赖时，请同步锁文件、[依赖清单](workbench/DEPENDENCIES.md)、第三方声明和随包许可。不要提交 `node_modules`、本机日志或生成的 `.pyz`。

```powershell
Push-Location workbench/ui
npm.cmd ci --ignore-scripts --no-audit --no-fund
npm.cmd run build
Pop-Location
python -I -B -X utf8 build.py
python -I -B -X utf8 tests/check_local.py
```

按 [复验方法](docs/verification.md) 核实本次改动影响的路径。提交说明里请区分浏览器实测、静态检查和仍需真实设备或官方账号才能确认的部分。改动涉及外部操作时，应先说明授权对象、作用范围、重复请求和超时会怎么处理。
