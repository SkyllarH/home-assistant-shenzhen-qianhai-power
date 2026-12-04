# Home Assistant 前海供电集成

> [!NOTE]
> 前海供电 Cookie 的有效期仍在测试中。目前默认每 1 小时轮询一次账单，待测试结果确认后会调整默认轮询间隔。

在 Home Assistant 查询前海供电账单、查看欠费和阶梯计费，并把已出账用电补录到能源面板。

## 实机预览

<p align="center">
  <img src="docs/images/ha-billing-card.png" alt="前海供电实机卡片，展示待缴金额、逐期用电和展开的阶梯账单明细" width="420">
</p>

*[查看设备页截图与操作步骤](docs/README.md#实机截图)*

## 为什么写这个集成

我住的前海片区由前海供电出账，南方电网直供用户的查账方式用不上。平时想核对哪一期用了多少电、还有没有待缴电费，我得打开微信公众号查账单。找不到适合这个户号的 HA 集成后，我就写了这一套，把账单、阶梯用电和欠费情况放到自己常看的仪表盘里，也能在能源面板回看往期用电。

## 安装与使用

> **版本要求** · 前海供电 1.3.1 及更新版本需要 **Home Assistant Core 2026.11.0 或更新版本**。以下三种安装方式适用同一版本要求。

1. **通过 Marketplace 公开目录（推荐，待收录）**

   收录后可在 **设置 → Marketplace** 直接搜索「前海供电」，并在 HA 的「更新」页面及时收到新版和修复提示。目前公开目录还搜不到本项目。
2. **通过 Marketplace 自定义仓库（当前可用）**

   在 **设置 → Marketplace → 从链接添加** 中填写本仓库地址，选择「集成」并安装。首次添加时，按 HA 提示连接 GitHub。
3. **下载源码手动安装（备用）**

   从 [GitHub Releases](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/releases/latest) 下载最新正式版的 **Source code (zip)**。解压后将 `custom_components/shenzhen_qianhai_power` 复制到 HA 配置目录的 `custom_components/`，再重启 HA。后续版本需手动更新。

[![在 Home Assistant Marketplace 打开前海供电自定义仓库](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=SkyllarH&repository=home-assistant-shenzhen-qianhai-power&category=integration)

[查看完整安装与更新步骤](docs/README.md#安装与更新) · [版本变更记录](CHANGELOG.md)

## 配置方法

安装后，到 **设置 → 设备与服务 → 添加集成** 搜索「前海供电」。先填同一条成功账单请求里的 **8 位结算户号、完整 Cookie 和 bindingNo**，再在「账单统计设置」里选择起算年、月份和明细期数。

**[查看使用方法](docs/README.md)** · [用 Surge 获取配置值](docs/README.md#获取配置值) · [添加仪表盘卡片](docs/README.md#前海供电卡片)

## 支持范围

| 供电服务 | 业务域名 | 支持状态 |
| --- | --- | --- |
| 前海供电 | `qhp.qianhaipower.com` | 已实现并用本人账户验证月度账单查询 |
| 招商供电 | `wx.qianhaipower.com` | 暂未接入，欢迎用户协助验证 |

招商供电用户如果愿意协助验证，可以在 GitHub Issue 说明可查询的账单功能。户号、Cookie、bindingNo 和抓包资料请留在本机，反馈时只提供脱敏结果。

## 隐私与数据存储

**前海供电集成不会向开发者上传任何数据。** 集成没有遥测、使用分析或自动日志上报功能，也没有开发者运营的数据接收服务器。

- **保存在你的 Home Assistant 中。** 结算户号和微信会话保存在你的 HA 配置中。查询得到的账单、缴费状态和抄表明细在你的 HA 实例内处理和显示。账单缓存和集成生成的用电统计分别保存在 HA 的本地存储和你配置的 Recorder 数据库中。
- **查询时直接连接前海供电。** 为获取账单，集成通过 HTTPS 向前海供电服务 `qhp.qianhaipower.com` 发送查询所需的结算户号和会话信息。
- **反馈时请先脱敏。** 提交 GitHub Issue 前，请去掉户号、Cookie、bindingNo 等敏感信息。抓包、会话文件和含有账单信息的截图请留在自己的设备上。

## 反馈

提交问题时请提供 HA Core 版本、集成版本、复现步骤和脱敏后的错误日志。[提交 GitHub Issue](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/issues)

## 使用范围与免责

本项目面向个人 Home Assistant 自建环境中的只读账单查询。请仅查询本人账户或已明确授权的账户，妥善保管 Cookie、bindingNo、户号、账单及备份，并遵守相关服务条款和适用法律。集成显示的账单与缴费状态仅供参考，实际金额、欠费、滞纳金、缴费结果及缴费期限以供电公司官方渠道为准。付款前请在官方渠道核实收款方和账单。

前海供电、微信及相关服务方可能调整接口、字段、登录和加密流程、会话有效期、访问限制或缴费链接，也可能暂停服务。此类变更可能使集成停止工作、需要重新认证，或造成查询延迟、重复、遗漏及统计偏差。项目维护者不承诺可用性、数据准确性或持续更新。

本软件按现状提供。使用者自行决定是否安装和使用，并承担相应风险。在适用法律允许的最大范围内，项目作者、贡献者和维护者不对因使用、无法使用、依赖集成结果或第三方服务变更而产生的损失承担责任，包括数据丢失、账户异常、缴费延误、滞纳金和费用争议。

## 开源许可与第三方权利

项目原创代码与文档采用 [MIT 许可证](LICENSE)。「面向个人使用」描述本项目的用途，MIT 许可权限按许可证原文执行。第三方服务、标识、材料与依赖的授权范围见 [第三方权利与许可声明](NOTICE.md)。
