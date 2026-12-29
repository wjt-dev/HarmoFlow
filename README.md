# 鸿流 · HarmoFlow

**在 Windows 上开发和测试鸿蒙原生应用，按版本准备上架资料。**

[下载 Windows 11 版](https://github.com/wjt-dev/HarmoFlow/releases/latest/download/HarmoFlow-Windows-11.zip) · [快速开始](#快速开始) · [环境配置](docs/windows.md)

## 为什么用鸿流

应用更新几轮后，DevEco 里的构建记录、文件夹里的截图和商店文案很容易对不上。鸿流按**包名和版本码**整理这些记录。收到审核意见，打开对应版本就能查到测试结果、待补资料和修改历史。

- **已有签名包**　直接导入 `.app`，验签后就能改文案、补资料，跳过代码生成和重新编译。
- **从零开发**　用自然语言描述需求，确认设计后生成 ArkTS 工程，由 DevEco 构建并在模拟器上运行。

![鸿流发布资料页，左侧编辑商店文案，右侧列出当前版本的待补项和历史记录](docs/images/02-materials.png)

## 核心功能

- **原生工程**　通过 Codex CLI 生成单页离线 ArkUI 应用。构建前先核对每一步操作和预期的界面变化。
- **构建与验收**　用 Hvigor 构建 Release，查看 CodeLinter 检查过的文件，按验收步骤回看模拟器截图。
- **签名包**　核对包名、版本、证书和发布 Profile。用 SHA-256 核对两份文件是否为同一个包。
- **发布资料**　点待补项直接定位字段，保存前逐项比较改动。草稿按 Windows 用户加密，可从历史记录恢复。

## 快速开始

准备好 **Windows 11、Python 3.11+ 和 Chrome 或 Edge**。解压运行包，在 `HarmoFlow` 文件夹打开 PowerShell。

```powershell
python -I -B -X utf8 HarmoFlow.pyz start --profile local --port 17891
```

打开 [工作台](http://127.0.0.1:17891/)，选择 **新建应用** 或 **发布已有应用**。从源码运行时，先执行 `python -I -B -X utf8 build.py`。验签和原生开发所需的工具见 [Windows 配置指南](docs/windows.md)。

### 启动演练

想先试试资料整改，在同一目录启动示例工作区。

```powershell
python -I -B -X utf8 HarmoFlow.pyz start --profile demo
```

打开 [演练工作台](http://127.0.0.1:17890/)，从审核意见跳到对应字段，改完后预览差异，再回到原版本复核。点击图片可查看大图。

| 定位审核意见 | 预览资料差异 | 复核修改结果 |
| --- | --- | --- |
| ![从模拟意见跳到一句话介绍](docs/images/01-review.png) | ![对比商店文案和审核操作说明](docs/images/03-preview.png) | ![查看同一版本修改前后的资料](docs/images/04-local-check.png) |

图中的审核意见来自[演练样例](workbench/example.json)。公开版尚未接入 AppGallery Connect（AGC），正式签名、上传和提审沿用你的发布流程。

停止服务时，把对应启动命令中的 `start` 换成 `stop`。

## 贡献与许可

[贡献指南](CONTRIBUTING.md) · [复验步骤](docs/verification.md) · [第三方代码与改动](workbench/THIRD_PARTY.md) · [依赖清单](workbench/DEPENDENCIES.md)

鸿流采用 [Apache-2.0](LICENSE)。工作区和进度组件改编自 [Appkin](https://github.com/relithlab/appkin)，事件重连逻辑改编自 [HMHarness](https://github.com/swsgbl/hmharness)。[第三方许可与署名](workbench/ui/dist/licenses.txt)
