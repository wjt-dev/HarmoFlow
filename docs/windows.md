# 在 Windows 11 上使用 HarmoFlow

## 只看工作台

系统要能运行 `python`，版本至少为 3.11。首次运行从 [README](../README.md#启动演练) 开始。`build.py` 用 Python 标准库把本地源码和随仓库提供的前端装成一个 `.pyz` 文件。它不会构建鸿蒙应用。

| 操作 | 命令 |
| --- | --- |
| 只检查打包输入 | `python -I -B -X utf8 build.py --dry-run` |
| 查启动地址和工作区，不启动 | `python -I -B -X utf8 HarmoFlow.pyz start --profile demo --dry-run` |
| 另开一份空白工作区 | `python -I -B -X utf8 HarmoFlow.pyz start --profile local --port 17891` |
| 停止这份工作区 | `python -I -B -X utf8 HarmoFlow.pyz stop --profile local --port 17891` |

启动器只监听 `127.0.0.1`，不会主动打开浏览器。把启动结果里的 `url` 复制到浏览器即可。端口被占用时，请给自己的实例换一个空闲端口，并在后续命令中使用同一端口。不要终止不属于这个工作区的程序。

`demo` 和 `demo-` 开头的配置名只供演练。演练没有任务工作线程，不能导入应用或连接模型。工作区名称由程序所在目录和配置名共同决定。换了目录看不到历史时，先核实原路径、配置名与 Windows 用户。端口只决定访问地址。

## 导入一个已有的签名包

1. 准备有权处理的正式 `.app` 文件。只支持一个 entry HAP、包含 Ark 字节码、没有请求额外权限的普通 Release 应用。
2. 在启动工作台的 Python 环境里安装 `cryptography`。建议使用单独的虚拟环境。当前验签代码依赖支持 UTC 证书时间属性的版本。可选依赖清单见 [requirements-import.txt](../requirements-import.txt)。
3. 把 `DEVECO_STUDIO_HOME` 设为 DevEco Studio 的实际安装目录，在同一 PowerShell 窗口启动日常工作区。
4. 打开「发布已有应用」，选择文件。先核对包名、版本码和摘要，再确认仅导入本机。上传到本地服务的包在确认后会存入该工作区。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-import.txt
$env:DEVECO_STUDIO_HOME = Read-Host "DevEco Studio 安装目录"
.\.venv\Scripts\python.exe -I -B -X utf8 HarmoFlow.pyz start --profile local --port 17891
```

[验签器](../workbench/incoming.py) 调用本机的 `verify-app` 和 `verify-profile`，再检查证书链、有效期、发布用途、包名以及证书公钥。工具摘要固定在 [verify_import.py](../workbench/verify_import.py)。如果本机版本不同，导入会停下。不要为了通过检查把未知文件的摘要写进去。

已导入的包只开放本机资料管理。相同包可找回记录，同一版本码对应不同制品时会拒绝覆盖。导入不要求你提供私钥。

## 可选的原生开发环境

只打算整理资料时，可以跳过这一节。

- 使用 Git、Node.js、DevEco Studio、API 26 SDK、相应的 x86_64 手机模拟器镜像，以及 `@deveco/deveco-cli` 的 `1.3.1-stable` 版本。`HARMOFLOW_CLI` 指向这个包内的 `dist\cli.js`。[工具检查](../native.py) 会核对版本和入口文件摘要。仓库未附带 SDK、镜像或厂商 CLI。
- 自行配置 Codex CLI 和可用的模型。工作台不会登录账号，也不会测试账户余额。执行工作台的设计或生成任务可能把你确认的需求和设计发送给模型服务，并产生费用。
- 如需启用，先停止原来的日常实例。确认环境变量后再启动，避免旧进程继续使用上次的配置。

```powershell
$env:DEVECO_STUDIO_HOME = Read-Host "DevEco Studio 安装目录"
$env:HARMOFLOW_CLI = Read-Host "DevEco CLI 的 dist\cli.js 完整路径"
$env:HARMOFLOW_ENABLE_CODEX = "1"
python -I -B -X utf8 HarmoFlow.pyz start --profile local --port 17891
```

在「模型与工具」填入可用的模型名或在新建应用时填写。版本会锁定所选模型。只保存需求时可留空，后续需要模型就新建版本并明确选择。工作台中的生成设计、生成和构建均需单独确认。静态检查会核对文件覆盖数量和引擎实际完成记录，模拟器验收会读取可见状态。生成范围为单页、离线、无额外权限的 ArkUI 应用。

在服务停止后执行 `Remove-Item Env:HARMOFLOW_ENABLE_CODEX`，再重新启动，即可取消本窗口的启用设置。命令行 `native` 是单独的开发入口，传入真实生成命令也可能调用模型。只检查参数时使用 `--dry-run`。

## 新建时怎么填

- **应用名称**是桌面上显示的名字，可以用中文，最多 30 个字。写需求时至少用 6 个字，说清用户做什么、界面要怎么变。
- **包名**用来识别应用。输入名称后会有推荐值。自己填过后，改应用名称也不会改动包名。想重新生成，点「使用推荐」。新建项目目前用小写英文、数字和下划线，以点分隔至少三段，总长 7–90 个字符。每段用字母开头，末尾不能是下划线。比如 `com.studio.notes`。本机检查重名，是否能在商店注册还要在平台核实。
- **版本名称**给用户看，鸿流生成工程时用三段数字，比如 `1.0.0`。**内部版本码**给系统区分安装包，范围为 1–2147483647，更新时必须更大。发布同一个应用请用「新建版本」，沿用原包名。

这里列的是鸿流生成器接受的格式。平台的完整规则见华为 [app.json5 配置文件](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-Guides/app-configuration-file/)。

## 保存和恢复

默认数据目录是 `%LOCALAPPDATA%\HarmoFlow-Local`。`studio-v1` 保存各工作区的数据、导入包和任务记录，`recovery-v1` 存放加密备份，`runs` 和 `staging` 用于本地原生项目。独立命令行运行可指定其他输出目录。

看到「已暂存」就可以切页。再打开同一版的发布资料，会接着显示上次没写完的内容。「撤销暂存」会回到最近保存的一份记录。

要保留这次修改，点「预览修改」，核对前后差异，再点「保存到本机」。在「历史与恢复」点「比较并恢复」，确认后会新建一份记录，旧记录保留。导出备份得到 `.hfd` 文件，恢复时请使用同一台电脑、同一 Windows 用户和相同的应用版本。换电脑或重装系统前请另存原始资料。

手机、邮箱和姓名在当前表单中可以直接查看和修改。投屏前请避开「联系方式」一节。预览只说明联系方式有变化，暂存、保存记录与备份仍由当前 Windows 账户加密保护。

服务重启时会把未完成的任务标为待核对，不会自动重发。若发生断电或中断，先查看任务日志和已有产物，再决定是否重试。
