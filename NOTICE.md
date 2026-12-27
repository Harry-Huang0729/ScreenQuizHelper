# 第三方依赖与非官方声明

## 非官方声明

本项目为独立的个人非官方工具，与豆包（北京春田知韵科技有限公司）、DeepSeek（杭州深度求索人工智能基础技术研究有限公司）及文中列出的其他 AI 服务提供方**不存在任何隶属、授权、合作或背书关系**。文中出现的平台名称与网址仅用于说明兼容性，所有商标与品牌标识归各自权利人所有；本项目不使用任何第三方 Logo。

## 依赖清单

运行依赖：

- PySide6-Essentials 6.x — LGPL-3.0（Qt 库） / Apache-2.0（部分工具模块）
- Playwright 1.x — Apache-2.0
- Pillow 11+ — HPND（历史许可，见 Pillow LICENSE）

构建依赖：

- PyInstaller 6.x — GPLv2+ with bootloader exception
- pyinstaller-hooks-contrib — Apache-2.0

如你分发包含 Qt 的二进制文件（例如 PyInstaller 打包的 exe），须遵守 LGPL-3.0 与 GPLv3 的相关要求：显著声明使用了 LGPL 库、随附许可证文本、提供 Qt 库对应源码及允许用户替换/重新链接的方式。详见 GNU LGPL-3.0 与 GPLv3 许可证原文。
