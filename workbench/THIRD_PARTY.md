# HarmoFlow 工作台的复用与许可

本目录包含第三方开源代码的改编。原项目名称、许可及相应权利属于原作者。以下改动由 HarmoFlow 于 2026 年 12 月 29 日实施。

## Appkin

[固定版本](https://github.com/relithlab/appkin/tree/ef7707f86f09b7e1a305a0519696ce8d55c55a81) 使用 Apache License 2.0，全文保留在 licenses/Appkin-APACHE-2.0.txt。所核提交的根目录未提供单独的 NOTICE 文件。

| 上游文件 | Git blob |
| --- | --- |
| frontend/src/ProjectWorkspace.tsx | `6901ad5d26b36ce2a6438125cdf10a6d0a17d556` |
| frontend/src/BuildProgress.tsx | `07de0f63dc0126db36416108a81bdaeb5d5fa9ea` |
| frontend/src/HighLevelReview.tsx | `b80c6e2c6ec539a381b068ce721c5d6c278f207e` |
| frontend/src/BuildRepair.tsx | `52a28286c9647eac24520cc113a4937ba3b33848` |
| frontend/src/api.ts | `8b92ecdd9f150d479d314f91c2df8339317ecb3e` |
| shared/contracts.ts | `b2483518a408af8f894517325ff3d6b0b8303f03` |
| shared/build-progress.ts | `92368512d0185fe402ec7d7582b737413fd4f2f8` |

- ui/src/ProjectWorkspace.tsx 复用工作区选中、异步加载、旧响应保护、互斥执行和恢复流程。改为绑定原生项目版本、事件序号和本机持久队列。
- ui/src/HighLevelReview.tsx 抽取 InlineText 设计编辑器，改为中文、单击编辑。ui/src/BuildRepair.tsx 复用反馈输入表单，提交到新版本需求，和官方拒审隔离。
- ui/src/BuildProgress.tsx 和 ui/shared/build-progress.ts 复用计时、可访问步骤、里程碑归并逻辑，阶段改由原生引擎文件与设备事件驱动。
- ui/src/api.ts 和 ui/shared/contracts.ts 保留请求基础、Job、Project 与产物契约的通用部分。接入同源 CSRF、版本冲突、鸿蒙运行和发布证据，移除 Android、市场和 APK 专用路径。

## HMHarness

[固定版本](https://github.com/swsgbl/hmharness/tree/06493f72824d5f0d1897bb38836e969124724ded) 使用 MIT 许可。Copyright (c) 2026 hmharness contributors。全文保留在 licenses/HMHarness-MIT.txt。

| 上游文件 | Git blob |
| --- | --- |
| packages/web/src/page/sse.ts | `54b4a31ab3e95e7430ec4d425964184ee8ea5cf1` |

ui/src/events.ts 抽取重放事件去重与重连生命周期，改为本地 HttpOnly 会话、SQLite 序号和 React 清理函数。没有引入远程控制密钥、通用工具权限或第二套 Agent 后端。

## 随附运行库

表单选择器、单选和复选框复用 [Element Plus 2.14.10](https://github.com/element-plus/element-plus) 和 [Vue 3.5.48](https://github.com/vuejs/core) 的运行时，均采用 MIT 许可。鸿流通过 ElementField 在 React 组件内管理这些控件和焦点。打包程序逐项收集实际进入前端的依赖许可。

前端使用 React 19.2.4、React DOM 19.2.4、Scheduler（MIT）及 lucide-react 0.468.0（ISC 和包含的 MIT 部分）。完整版权与许可由 ui/build.mjs 从锁定依赖提取至打包的 licenses.txt。TypeScript 和 esbuild 仅在构建时使用。DevEco、Codex、AGC 和 HarmonyOS 工具的许可及账号由各提供方管理，未嵌入其凭据。

Harmony Ops v0.4.5 只用于核对发布流程。未复制其代码或移植默认问卷答案。其余候选工具的运行库也未引入。

## 本地发行范围

本地版为独立导出。Appkin 和 HMHarness 的上述改编保留来源注释。HarmoFlow 进一步调整了工作区导航、本地演练、调用确认与审核说明。原生工具和可选的 cryptography 由使用者单独安装，未打入发行文件。前端锁文件中的构建依赖及其传递依赖见 [依赖清单](DEPENDENCIES.md)。
