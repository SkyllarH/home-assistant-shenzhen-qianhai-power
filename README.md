# Home Assistant 前海供电集成

这是一个面向深圳前海供电用户的非官方 Home Assistant 集成。它通过你已有的微信账单会话查询月度账单和欠费状态，并把已出账的用电量补录到 HA 能源面板。版本变更见 [CHANGELOG.md](CHANGELOG.md)。

## 安装与使用

**1.3.1 及更新版本仅支持 Home Assistant Core 2026.11.0 及更新版本。** 当前请通过 Marketplace 从链接添加自定义仓库。

[![在 Home Assistant Marketplace 打开前海供电](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=SkyllarH&repository=home-assistant-shenzhen-qianhai-power&category=integration)

**[查看使用方法](docs/README.md)**，包括安装、配置与续期、实体说明、账单卡片和常见问题。

## 为什么写这个集成

我住的前海片区由前海供电提供供电服务，账单由前海供电出具，南方电网直供户的查询方式无法用于我的账户。我找了一圈，没找到适用于这个账户的 Home Assistant 集成，就自己写了一个，方便在 HA 里查看用电和缴费情况。

## 支持范围

| 供电服务 | 业务域名 | 支持状态 |
| --- | --- | --- |
| 前海供电 | `qhp.qianhaipower.com` | 已实现并用本人账户验证月度账单查询 |
| 招商供电 | `wx.qianhaipower.com` | 流程看起来相似，因我没有招商供电户号，暂未测试或接入 |

如果你是招商供电用户，愿意协助验证，欢迎在 GitHub 提交 Issue 与我联系。请先说明你能使用的查询功能，户号、Cookie、bindingNo 和抓包资料请留在本机，可一起约定由你本地运行测试并反馈脱敏结果。确认流程可行后，我会更新代码。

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
