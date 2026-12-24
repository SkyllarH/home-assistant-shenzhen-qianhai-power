# 前海供电 · Home Assistant 集成

> [!NOTE]
> 前海供电 Cookie 的有效期仍在测试中。目前默认每 1 小时轮询一次账单，待测试结果确认后会调整默认轮询间隔。

在 Home Assistant 查询前海供电月度账单、待缴金额和阶梯电费，也可以把已出账的用电量补录到能源面板。

[安装指南](docs/README.md#安装与更新) · [配置与使用](docs/README.md) · [最新发布](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/releases/latest) · [问题反馈](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/issues)

[![贡献者](https://img.shields.io/github/contributors/SkyllarH/home-assistant-shenzhen-qianhai-power?style=flat-square)](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/graphs/contributors)
[![Forks](https://img.shields.io/github/forks/SkyllarH/home-assistant-shenzhen-qianhai-power?style=flat-square)](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/forks)
[![Stars](https://img.shields.io/github/stars/SkyllarH/home-assistant-shenzhen-qianhai-power?style=flat-square)](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/stargazers)
[![开放问题](https://img.shields.io/github/issues/SkyllarH/home-assistant-shenzhen-qianhai-power?style=flat-square)](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/issues)
[![MIT 许可证](https://img.shields.io/github/license/SkyllarH/home-assistant-shenzhen-qianhai-power?style=flat-square)](LICENSE)
[![维护者 GitHub](https://img.shields.io/badge/GitHub-SkyllarH-181717?style=flat-square&logo=github)](https://github.com/SkyllarH)

## 目录

- [项目简介](#项目简介)
- [快速开始](#快速开始)
- [实机预览](#实机预览)
- [项目结构](#项目结构)
- [隐私与使用范围](#隐私与使用范围)
- [反馈与贡献](#反馈与贡献)
- [版本与许可](#版本与许可)

## 项目简介

这是由 [SkyllarH](https://github.com/SkyllarH) 维护的非官方集成，最初用来把需要在微信公众号查看的前海供电账单集中到家里的 Home Assistant。集成提供账单传感器、手动刷新按钮、可视化仪表盘卡片和按账期写入能源面板的用电统计。

| 供电服务 | 服务域名 | 支持情况 |
| --- | --- | --- |
| 前海供电 | `qhp.qianhaipower.com` | 已用维护者账户验证月度账单查询 |
| 招商供电 | `wx.qianhaipower.com` | 已有单户验证月度账单和手动刷新，欢迎更多用户反馈 |

数据按已出账的账期统计。日用电和实时功率需要其他数据来源。

## 快速开始

1. 确认 Home Assistant Core 为 **2026.11.0 或更新版本**。在 **设置 → Marketplace → 从链接添加** 中添加本仓库并安装。也可从正式 Release 下载源码并[手动安装](docs/README.md#手动安装)。
2. 从同一条成功的对应供电服务月度账单请求中取得 **8 位结算户号、完整 Cookie 和 bindingNo**。[查看字段说明](docs/README.md#获取配置值)。
3. 重启 Home Assistant 后，在 **设置 → 设备与服务 → 添加集成** 搜索「前海供电」。先选「前海供电」或「招商供电」，填入上述三项，再选择轮询间隔、统计起算年月和明细期数。
4. 在设备页点击「刷新账单」，检查「上次刷新时间」。需要图表时，可以[添加前海供电卡片](docs/README.md#前海供电卡片)。

[![在 Home Assistant Marketplace 打开前海供电仓库](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=SkyllarH&repository=home-assistant-shenzhen-qianhai-power&category=integration)

## 实机预览

<img src="docs/images/ha-billing-card.png" alt="前海供电卡片展示当前待缴金额、账期用电趋势和阶梯账单明细" width="420">

[查看设备页和卡片截图](docs/README.md#实机截图) · [配置能源面板](docs/README.md#能源面板)

## 项目结构

| 位置 | 职责 |
| --- | --- |
| [`custom_components/shenzhen_qianhai_power/`](custom_components/shenzhen_qianhai_power/) | Home Assistant Python 集成、中文和英文界面资源、品牌图片 |
| [`config_flow.py`](custom_components/shenzhen_qianhai_power/config_flow.py) | 添加账户、重新配置、重新认证 |
| [`api.py`](custom_components/shenzhen_qianhai_power/api.py) 与 [`coordinator.py`](custom_components/shenzhen_qianhai_power/coordinator.py) | 查询账单，由协调器为同一个账户统一调度刷新 |
| [`billing_statistics.py`](custom_components/shenzhen_qianhai_power/billing_statistics.py) | 把账期电量提交给 Home Assistant Recorder |
| [`www/`](custom_components/shenzhen_qianhai_power/www/) | 仪表盘卡片的 JavaScript 源码 |
| [`docs/`](docs/) 与 [`tools/`](tools/) | 分步使用指南、实机截图、会话字段提取工具 |

## 隐私与使用范围

结算户号和微信会话保存在自己的 Home Assistant 实例里。查询时，集成通过 HTTPS 直接连接所选供电服务。账单缓存存在 HA 本地存储，账期统计写入你配置的 Recorder 数据库。集成没有遥测或自动日志上报，也没有开发者运营的数据接收服务。

请仅查询本人或已获授权的账户，妥善保管凭据和备份。账单、待缴金额、滞纳金、缴费期限及缴费结果以供电公司的官方渠道为准，付款前请在官方渠道核对收款方和账单。第三方接口、登录流程或会话规则变化可能影响查询和统计。本软件按 [MIT 许可证](LICENSE) 原文所述按现状提供。

## 反馈与贡献

报告问题时，请附 Home Assistant Core 版本、集成版本、复现步骤和脱敏日志。遇到会话过期，也可以附上轮询间隔、最后成功查询时间和首次出现认证提示的时间。提交前请移除户号、Cookie、bindingNo 和账单个人信息，原始抓包请留在本机。[提交 Issue](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/issues)

欢迎通过 Pull Request 改进代码和文档。涉及配置、刷新或仪表盘的行为变更时，请附上验证方式。仓库通过 GitHub Actions 配置了 Marketplace 和 hassfest 检查。[查看工作流](.github/workflows/validate.yaml)

## 版本与许可

安装版本和发布说明见 [GitHub Releases](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/releases)，历次改动见 [CHANGELOG](CHANGELOG.md)。

项目原创代码和文档采用 [MIT 许可证](LICENSE)。品牌图片、第三方依赖与服务适用各自的许可和条款，详见 [第三方权利与许可声明](NOTICE.md)。

文档结构参考 [Best README Template](https://github.com/shaojintian/Best_README_template)。
