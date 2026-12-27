# 公开上传到 GitHub 的规则核查与风险评估

> 本文件为公开仓库前的合规自查记录，基于 2026-12-27 可查证的 GitHub 官方政策与相关平台公开用户协议整理，**不构成法律意见**。最终由仓库所有者自行决定是否发布。

## 一、结论（先看这里）

| 问题 | 结论 |
|---|---|
| GitHub 是否明文禁止上传这类客户端自动化代码？ | **没有明文禁止**，且本软件不含恶意代码、不窃取账号密码、不绕过付费墙/登录墙 |
| 有没有实质风险？ | **有，且不可忽视**：主要是第三方 AI 平台的用户协议与商标条款，可能导致使用者账号被封、仓库被投诉下架（DMCA / GitHub AUP） |
| 怎么降低风险？ | 本发布包已移除反自动化检测代码、清理相关措辞、不含任何凭据与预编译 exe；README 明确非官方与免责；建议长期公开分发时改用官方 API |

## 二、GitHub 侧规则

依据 GitHub《可接受使用政策》（AUP）与《服务条款》（ToS），与本项目相关的条款：

- **AUP §1 遵守法律**：使用服务须符合适用法律，包括版权、商标与出口管制法规。
- **AUP §3 知识产权、真实性和私人信息**：不得侵犯第三方知识产权/商标权，不得未经同意发布他人个人信息，不得冒充或虚假关联任何实体。
- **AUP §4 垃圾信息与不真实活动**：不得利用 GitHub 服务器进行过量自动化批量活动或把 GitHub 当作对其他平台实施滥用的跳板。
- **AUP §5 站点访问与安全**：不得使用 GitHub 服务器干扰或试图未经授权访问任何服务、账户或网络。
- **AUP §6 服务使用限制 / ToS §H API 条款**：不得绕过 GitHub 自身速率限制、不得共享令牌突破限流。
- **ToS §F DMCA**：权利人可以提交下架通知；重复侵权会导致账号终止。

**仓库与文件大小限制**（github.com）：

| 项目 | 数值 |
|---|---|
| 单个 Git 对象硬上限 | 100 MiB（超过被拒绝推送） |
| 通过网页浏览器添加文件 | ≤ 25 MiB |
| 推送大小强制上限 | 2 GB |
| 仓库磁盘占用建议 | < 1 GB（强烈建议 < 5 GB） |

因此：**不要把这个 ~90 MB 的预编译 exe 提交进仓库**。源码包本身仅几十 KB，完全安全；若需要提供 exe，请放在 GitHub Releases 资产中，不要把大二进制写进 Git 历史。

## 三、第三方 AI 平台条款（最主要的风险来源）

- **DeepSeek 用户协议 §3.5(3)**：禁止「以任何方式（包括但不限于通过任何机器人、爬虫、其他自动设置、设置镜像）来抓取、复制本服务及其所包含的任何内容等」；§8 规定平台可独立判断采取警示、限制功能、暂停/终止服务、禁止重新注册等措施，并可追究损失。
- **豆包用户协议（2026-09-17 生效）§2.8、§9.4**：未经事先明示书面授权，不得以改编、复制、传播、垂直搜索、爬虫、镜像或交易等方式访问或使用服务及其内容；§9.5 要求不得私自使用「豆包」等商标、LOGO、域名、网站名称等标识。
- 其他扩展站点（腾讯元宝、通义千问、Kimi、智谱清言、文心一言、讯飞星火）的用户协议通常也有类似的自动化/爬虫限制。

**本软件的工作方式**（用 Playwright 驱动用户自己已登录的浏览器，上传截图并读取页面上的回答）在实质上属于「通过自动设置操作服务并复制输出」，可能被平台认定为违反上述条款。风险包括：

1. 使用者个人账号被风控、限流、要求验证码甚至封禁；
2. 平台向 GitHub 提交 DMCA / 滥用投诉，导致公开仓库被下架、账号受限；
3. 若被用于考试作弊、批量刷题牟利或处理他人隐私内容，可能进一步触及法律法规或平台追责。

### 本公开版本已做的风险消减

个人本地版本曾包含两处用于隐藏自动化特征的设置；**公开包中已全部移除**：

- 删除 Chromium 启动参数 `--disable-blink-features=AutomationControlled`；
- 删除 `context.add_init_script("Object.defineProperty(navigator, 'webdriver', ...)")`；
- 清理注释中「降低机械感」等可能被解读为规避风控的措辞。

公开版本仍保留「用户自行登录 + 本地 Chrome/Edge 配置目录」的常规浏览器自动化方式，**不包含**绕过登录墙、付费墙、验证码、风控或逆向接口签名的代码。

## 四、开源许可与二进制分发义务

本项目自有代码采用 MIT License。依赖许可证大致如下（以各包自带 LICENSE 为准）：

| 依赖 | 许可证 | 分发注意 |
|---|---|---|
| PySide6-Essentials | LGPL-3.0 | 分发打包 exe 时须附 GPLv3 + LGPLv3 文本、显著声明、Qt 库源码与可重新链接材料（或让用户自行替换兼容的 Qt DLL） |
| Playwright | Apache-2.0 | 保留版权与许可声明 |
| Pillow | HPND | 保留版权与许可声明 |
| PyInstaller | GPLv2+（含 bootloader 例外） | 仅作构建工具，一般不随成品触发传染 |

**只发布源码不会触发 LGPL 的二进制分发义务**；如果你在 Releases 提供 PyInstaller 单文件 exe，Qt 被静态打进 exe，建议同时提供 `LICENSES/`（含 Qt 许可证文本与源码获取方式）和目标文件/重链接说明，或改用动态加载 Qt DLL 的方式。

## 五、上传前检查清单

- [ ] 不要把 `browser_profile/`、`config.json`、`history.json`、`*.png` 截图、`.venv/`、`build_tmp/`、`dist/` 上传（`.gitignore` 已排除）
- [ ] 不要在 README、代码或图片中使用任何 AI 平台的 Logo，也不要暗示官方合作
- [ ] 保留 README 与 RISK_NOTICE.md 中的非官方声明、风险提示与免责条款
- [ ] 不要在仓库中提交预编译 exe（改放 Releases）
- [ ] 若准备长期公开或商业化，优先改造成官方 API 版本（DeepSeek / 豆包开放平台，需 API Key 并按量付费）

## 六、参考来源（2026-12-27 核查）

- GitHub Acceptable Use Policies：https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies
- GitHub Terms of Service：https://github.com/tos/
- GitHub 仓库限制 / 大文件说明：https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits 、https://docs.github.com/en/articles/distributing-large-binaries
- GitHub 凭据安全：https://docs.github.com/en/rest/overview/keeping-your-api-credentials-secure
- DeepSeek 用户协议：https://platform.deepseek.com/downloads/DeepSeek%20User%20Agreement.html
- 豆包用户协议：http://doubao.com/legal/terms
- GNU LGPL v3 / FSF FAQ：https://www.gnu.org/licenses/lgpl-3.0.html
