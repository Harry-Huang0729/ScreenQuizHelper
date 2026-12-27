# 截图搜题助手（ScreenQuizHelper）

Windows x64 后台截图搜题工具：全局快捷键框选屏幕 → 上传图片到你**自己登录**的 AI 网页对话版 → 答案/选项/解析以置顶浮窗显示，支持多来源交叉核对与本地临时题卡。

> **重要声明**：本项目为个人学习与个人使用的非官方客户端，**与豆包、DeepSeek 及文中列出的任何 AI 平台均无隶属、授权或背书关系**。公开使用前请务必阅读 [RISK_NOTICE.md](RISK_NOTICE.md)（合规与风险说明）。作者不对使用者因违反第三方平台条款或当地法律而产生的后果承担责任。

## 功能

- 自定义全局截图快捷键（`RegisterHotKey`，占用/系统保留组合会提示冲突）
- 全屏框选截图，框选期间自动隐藏结果浮窗，完成后恢复显示
- 可选 AI 来源：豆包、DeepSeek、联网搜索（DeepSeek 智能搜索，优先找现成题、未找到再 AI 作答）、腾讯元宝、通义千问 Qwen、Kimi、智谱清言、文心一言、讯飞星火
- 多选来源交叉核对：一致只显示一份并标注来源；不一致按答案归类去重，标明每个答案来自谁
- 浮窗可勾选显示「答案 / 选项内容 / 解析」，置顶、不抢输入焦点，支持拖动、收起、复制、终止任务
- 本地记录与答题卡（题号、时间、答案），退出自动清空，下次打开题号从 1 开始
- 后台托盘运行、可选开机自启、自定义单源/联网超时、CDP 连接已有浏览器

## 环境要求

- Windows 10 / 11（64 位）
- Google Chrome 或 Microsoft Edge
- 从源码运行：Python 3.10+（建议 3.13）、`pip install -r requirements.txt`
- 打包 exe：PyInstaller 6+（已列在 `requirements.txt`）

## 快速开始

1. 安装依赖：

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. 启动：

   ```powershell
   python main.py
   ```

3. 双击托盘图标打开设置 → 点「打开登录窗口（首次使用先登录所选网站）」→ 在打开的独立浏览器中登录你要用的网站 → 关闭该浏览器窗口（登录态保存在 `%APPDATA%\ScreenQuizHelper\browser_profile`，不进入 Git 仓库）。

4. 按快捷键（默认 `Ctrl + Alt + S`）框选题目即可。Esc / 右键取消框选。

### 打包为单文件 exe

```powershell
python build.py
```

产物在 `dist/截图搜题助手.exe`。**建议把 exe 放在 GitHub Releases 供下载，不要提交到 Git 仓库**（GitHub 单文件硬上限 100 MiB、网页上传上限 25 MiB，且二进制大文件会污染仓库历史）。

## 隐私与数据

- 题目截图只会发送给你在浏览器中**自行登录**的第三方 AI 网站；程序作者没有服务器，不会收集或中转你的题目与答案。
- 配置保存在 `%APPDATA%\ScreenQuizHelper\config.json`；浏览器登录态（含 Cookie）保存在 `%APPDATA%\ScreenQuizHelper\browser_profile`；临时搜题记录在 `%APPDATA%\ScreenQuizHelper\history.json`，退出应用自动删除。
- **请务必不要把 `browser_profile`、`config.json`、`history.json` 或任何截图提交到公开仓库。** 本项目 `.gitignore` 已排除常见敏感文件，提交前仍请自行检查。

## 合规与风险（上传前必读）

本工具通过浏览器自动化操作第三方 AI 网页对话并读取回答，可能触及这些平台用户协议中关于「禁止机器人 / 爬虫 / 其他自动设置抓取复制服务内容」的条款，存在**账号限流或封禁、平台投诉导致 GitHub 仓库下架**等风险。

本公开版本已移除原个人版本中的反自动化检测设置（`--disable-blink-features=AutomationControlled` 与 `navigator.webdriver` 隐藏），不提供任何绕过登录墙、付费墙、验证码或风控的能力。

若计划长期公开分发，更稳妥的做法是改用各平台官方开放 API（需申请 API Key 并按量付费）。完整规则核对、条款出处与开源许可义务见 **[RISK_NOTICE.md](RISK_NOTICE.md)**。

## 许可

- 本项目自有代码：[MIT License](LICENSE)
- 第三方依赖及其许可证：[NOTICE.md](NOTICE.md)（其中 PySide6 为 LGPL-3.0，分发二进制时须履行相应义务）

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
