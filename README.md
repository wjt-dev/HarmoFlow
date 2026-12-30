# 鸿流 · HarmoFlow

**一句话，从零生成面向鸿蒙应用商店的原生 App。**

[下载 Windows 11 版](https://github.com/wjt-dev/HarmoFlow/releases/latest/download/HarmoFlow-Windows-11.zip) · [快速开始](#快速开始) · [Agent 与模型](#agent-与模型接入)

> 做一个出门清单，列出钥匙、手机和耳机，点一下勾选，再点一次取消，顶部显示还有几件没带。

鸿流先给出界面设计和验收步骤。你确认后，它会生成 ArkTS 原生工程，自动编译打包、检查代码，再把 App 装进鸿蒙模拟器，按步骤验证操作结果。

## 为什么用鸿流

写代码用编码助手，打包用 DevEco，测功能还要打开模拟器。等到上架，又要从几次构建里找出对应的包和截图。鸿流把开发、构建、验收和上架准备串成一条流水线，按**包名和版本码**归档。

**写需求时就能定下验收标准。** 比如勾选「钥匙」后，剩余件数应从 3 变成 2，再点一次回到 3。构建完成后，可以逐步对照模拟器截图和预期结果。

![鸿流发布资料页，左侧编辑商店文案，右侧列出当前版本的待补项和历史记录](docs/images/02-materials.png)

## 从需求到上架准备

| 阶段 | 鸿流做什么 |
| --- | --- |
| 需求与设计 | 根据应用名和一句自然语言需求，列出页面控件、交互和预期结果，供你确认。 |
| 生成与构建 | 生成单页离线 ArkUI 应用，用 Hvigor 构建 Release，保留源码、HAP 和未签名的 `.app`。 |
| 测试与验收 | 检查 CodeLinter 实际覆盖的文件，在模拟器上按步骤操作，记录界面文字、截图和任务日志。 |
| 上架准备 | 按包名和版本码整理商店文案、隐私说明和审核资料。点缺项可直接定位，保存前能逐项对比修改。 |

**已经有签名包？** 选「发布已有应用」，直接导入 `.app`。核对包名、版本、证书和发布 Profile 后即可准备资料，跳过代码生成和编译。

当前公开版支持到上架准备。AppGallery Connect（AGC）尚未接入，正式签名、上传和提审沿用你的发布流程。

### Agent 与模型接入

编码 Agent 负责设计和生成源码，鸿流负责构建、验收和版本管理。扩展新 Agent 时，可以复用同一套鸿蒙工具链。

- **公开版 · Codex CLI**　在「模型与工具」里设置默认模型，也可以为每个新版本单独指定。已有版本保留原来的选择。
- **开发版 · OpenAI 兼容 API**　已用离线模拟验证连接配置、结构化输出和按版本锁定模型。实际厂商连接待验证。
- **计划适配的 Agent**　Claude Code、OpenCode、Antigravity、WorkBuddy 企业版（CodeBuddy CLI）、DeepSeek Harness（DSH）和 Qwen Code。

## 快速开始

准备好 **Windows 11、Python 3.11+ 和 Chrome 或 Edge**。[下载运行包](https://github.com/wjt-dev/HarmoFlow/releases/latest/download/HarmoFlow-Windows-11.zip) 后解压，在 `HarmoFlow` 目录打开 PowerShell。从源码启动时，先执行 `python -I -B -X utf8 build.py`。

1. 按[开发环境指南](docs/windows.md)配置 Codex CLI、DevEco 和模拟器，在同一窗口启动工作台。

   ```powershell
   python -I -B -X utf8 HarmoFlow.pyz start --profile local --port 17891
   ```

2. 打开[鸿流工作台](http://127.0.0.1:17891/)，点 **新建应用**。填入应用名、可用的模型名和一句需求，保存后点 **生成设计**。
3. 核对界面和验收步骤，点 **确认设计，进入构建**，再点 **生成、构建并验收**。任务结束后可以下载原生工程和应用包。

### 启动演练

只想先看看工作台？用下面的命令打开独立示例，无需配置模型或 SDK。

```powershell
python -I -B -X utf8 HarmoFlow.pyz start --profile demo
```

打开[演练工作台](http://127.0.0.1:17890/)，用「纸间清单」的[模拟审核意见](workbench/example.json)练习一次资料整改。点击图片可查看大图。

| 定位审核意见 | 预览资料差异 | 复核修改结果 |
| --- | --- | --- |
| ![从模拟意见跳到一句话介绍](docs/images/01-review.png) | ![对比商店文案和审核操作说明](docs/images/03-preview.png) | ![查看同一版本修改前后的资料](docs/images/04-local-check.png) |

停止服务时，把对应启动命令中的 `start` 换成 `stop`。

## 贡献与许可

[贡献指南](CONTRIBUTING.md) · [复验步骤](docs/verification.md) · [第三方代码与改动](workbench/THIRD_PARTY.md) · [依赖清单](workbench/DEPENDENCIES.md)

鸿流采用 [Apache-2.0](LICENSE)。工作区和进度组件改编自 [Appkin](https://github.com/relithlab/appkin)，事件重连逻辑改编自 [HMHarness](https://github.com/swsgbl/hmharness)。[第三方许可与署名](workbench/ui/dist/licenses.txt)
