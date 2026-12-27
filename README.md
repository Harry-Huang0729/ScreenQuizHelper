# 截图搜题助手（ScreenQuizHelper）

Windows x64 后台截图搜题工具：全局快捷键框选屏幕 → 上传图片到你**自己登录**的 AI 网页对话版 → 答案/选项/解析以置顶浮窗显示，支持多来源交叉核对与本地临时题卡。

> **非官方声明**：本项目为个人非官方工具，与豆包、DeepSeek 及文中列出的其他 AI 服务提供方无隶属、授权或背书关系；所有商标与品牌标识归各自权利人所有。请遵守所使用平台的服务条款，仅供个人学习自查，勿用于考试作弊或任何违法违规用途。作者不对使用后果承担责任。

## 功能

- 自定义全局截图快捷键（`RegisterHotKey`，冲突或系统保留组合会明确提示）
- 全屏框选截图；框选期间自动隐藏结果浮窗，完成后恢复显示
- 可选 AI 来源：豆包、DeepSeek、联网搜索（DeepSeek 智能搜索，优先找现成题、未找到再 AI 作答）、腾讯元宝、通义千问 Qwen、Kimi、智谱清言、文心一言、讯飞星火
- 多选交叉核对：一致只显示一份并标注来源；不一致按答案归类去重，标明各答案来自谁
- 浮窗可勾选显示「答案 / 选项内容 / 解析」，置顶不抢焦点，支持拖动、收起、复制、终止任务
- 本地记录与答题卡（题号、时间、答案），退出自动清空，下次打开题号从 1 开始
- 后台托盘运行、可选开机自启、自定义单源/联网超时、CDP 连接已有浏览器

## 环境要求

- Windows 10 / 11（64 位），Google Chrome 或 Microsoft Edge
- 从源码运行：Python 3.10+（建议 3.13）
- 从源码打包：PyInstaller 6+（见 `requirements.txt`）
- 也可直接下载 Releases 中已打包好的 `截图搜题助手.exe`，无需安装 Python

## 快速开始

**使用 exe**：双击 `截图搜题助手.exe` 即可，程序常驻右下角系统托盘。

**从源码运行**：

```powershell
python -m pip install -r requirements.txt
python main.py
```

**自行打包 exe**：

```powershell
python build.py
```

产物位于 `dist/截图搜题助手.exe`。

首次使用：双击托盘图标打开「设置」→ 点「打开登录窗口」→ 在独立浏览器窗口中登录你要用的网站 → 关闭窗口（登录态仅保存在本机）。之后按快捷键（默认 `Ctrl + Alt + S`）框选题目即可，Esc / 右键取消框选。

## 隐私与数据

- 题目截图只发送给你在浏览器中自行登录的第三方 AI 网站；作者无服务器，不收集或中转题目与答案。
- 配置保存在 `%APPDATA%\ScreenQuizHelper\config.json`，浏览器登录态（含 Cookie）保存在 `%APPDATA%\ScreenQuizHelper\browser_profile`，临时记录 `history.json` 在退出应用时自动删除。
- 请勿把 `browser_profile`、`config.json`、`history.json` 或任何题目截图提交到公开仓库。

## 许可

本项目自有代码采用 [MIT License](LICENSE)；第三方依赖与许可见 [NOTICE.md](NOTICE.md)（PySide6 为 LGPL-3.0，若再分发打包后的二进制请遵守其许可要求）。

## 目录

| 文件 | 说明 |
|---|---|
| `main.py` | 程序入口、托盘、全局热键与流程调度 |
| `ui.py` | 设置面板、自绘高对比复选框、置顶结果浮窗、答题卡 |
| `ai_worker.py` | 常驻 Playwright 浏览器上下文与各站点适配 |
| `capture.py` | 全屏框选覆盖层 |
| `hotkey.py` | Win32 全局热键注册与冲突检测 |
| `parser.py` | 回答结构化、答案归一化与交叉核对 |
| `history.py` | 本地临时记录读写 |
| `config.py` | 配置、来源清单与默认参数 |
| `build.py` | PyInstaller 单文件打包脚本 |
| `selftest.py` | 浏览器环境自检（`--selftest`） |
| `docs/使用说明.txt` | 面向普通用户的操作说明 |
