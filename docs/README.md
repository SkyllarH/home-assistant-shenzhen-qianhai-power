# 前海供电使用指南

[返回项目首页](../README.md)

- [安装与更新](#安装与更新)
- [账户配置](#账户配置)
- [账单与仪表盘](#账单与仪表盘)
- [能源面板](#能源面板)
- [排查问题](#排查问题)

## 安装与更新

当前发布版需要 **Home Assistant Core 2026.11.0 或更新版本**。

### 通过 Marketplace 安装

在 **设置 → Marketplace** 搜索「前海供电」。如果公开目录里没有搜索结果，选择 **从链接添加**，填写 `https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power`。如果界面要求选择类型，选「集成」。首次使用自定义仓库时，按 HA 提示连接 GitHub，再打开仓库页面安装并重启。

通过 Marketplace 安装后，从 **设置 → 更新** 检查新版。新 Release 可能要等下一次更新检查才会显示。

### 手动安装

1. 在 [GitHub 最新发布](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/releases/latest) 下载 **Source code (zip)** 并解压。
2. 将包内的 `custom_components/shenzhen_qianhai_power/` 整个目录复制到 HA 配置目录的 `custom_components/` 下。确认 `manifest.json` 位于 `custom_components/shenzhen_qianhai_power/manifest.json`。
3. 重启 HA，然后添加集成。手动更新时，下载新版本、替换同一个集成目录并重启。

如果要把现有的手动安装切换到 Marketplace，请先备份 HA。Marketplace 能否原位接管手动安装仍待验证。

## 账户配置

### 获取配置值

在微信里从对应供电公众号打开月度账单。以下凭据取自你有权访问的同一条成功账单请求。

| 字段 | 填写方式 |
| --- | --- |
| 结算户号 | 复制账单请求中的 8 位 `settleAcctNo`，保留开头的零。短信里的 10 位用户编号用于其他业务。 |
| Cookie | 复制完整的 `Cookie` 请求头值，包括 `JSESSIONID`、`openId`、等号及中间的分号。 |
| bindingNo | 复制同一条请求中的 `bindingNo` 请求头值。 |

Cookie 格式示例：

```text
JSESSIONID=XXXXXX; openId=XXXXXXXXXX
```

#### 使用 Surge（前海供电示例）

1. 在运行微信的 iPhone 或 Mac 上开启 Surge 的 HTTP 捕获，确认微信请求经过 Surge。[Surge HTTP 捕获文档](https://manual.nssurge.com/tools/http-capture.html)
2. 在同一台设备上从公众号打开月度账单，等待账单加载完成。
3. 在 Surge 的「最近请求」中筛选主机 `qhp.qianhaipower.com`、路径 `/wechatWeb/wx/serviceInvoke` 的 POST 请求。选择请求头 `hyServiceName` 为 `rcvblList` 且响应正文业务码为 `0` 的账单请求。
4. 从该请求复制三项配置值，然后关闭本次捕获。抓包和会话请留在本机。

使用其他工具时同样以成功的 `rcvblList` 账单请求为准。已有 mitmproxy 的 `.flows` 文件，可使用仓库附带的[本地字段提取工具](../tools/qhp_session.py)。

### 添加集成

前往 **设置 → 设备与服务 → 添加集成**，搜索「前海供电」。先选择对应的供电服务，再填入账户信息并设置以下选项。

- 招商供电用户选择「招商供电」。该入口已在一个家庭账户验证月账单、待缴金额、缴费状态和手动刷新，尚未验证所有账单明细。
- 升级前已配置的账户继续使用「前海供电」。供电服务在新增时选定，更换服务请另加条目，避免把已有会话发送给其他服务。

| 设置 | 行为 |
| --- | --- |
| 轮询间隔（小时） | 可选 1–24 小时，当前默认 1 小时。未保存自定义间隔的旧配置也使用该默认值。 |
| 起算年份和月份 | 从所选月份开始统计，包含该月。 |
| 补查账单明细期数 | 可选最近 1–12 期，默认 3 期。 |

[![打开 Home Assistant 并配置前海供电](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=shenzhen_qianhai_power)

同一户号在不同供电服务下可分别添加。多个结算户号也可分别添加。每个配置条目填写对应账户的会话。

### 调整轮询或更新微信会话

- **调整轮询或统计范围**　在 **设置 → 设备与服务 → 前海供电** 打开条目菜单，选择「重新配置」。Cookie 和 bindingNo 留空会沿用原值。切换结算户号时，填写对应账户的会话。
- **处理认证过期**　如果 Home Assistant 提示「重新认证」，从公众号重新打开账单并获取新的 Cookie 和 bindingNo，再按界面提示更新。
- **查看测试结果**　用设备页的「上次刷新时间」确认最后一次成功查询。需要比较轮询间隔时，可同时记录配置的间隔、登录时间和首次出现重新认证提示的时间。Cookie 有效期和每小时轮询能否延长会话仍在测试。

## 账单与仪表盘

在 **设置 → 设备与服务 → 前海供电** 打开设备页。点击「刷新账单」可立即发起查询，成功后「上次刷新时间」会更新。

| 实体 | 显示内容 |
| --- | --- |
| 最近出账账期 | 最新已出账月份。属性包含逐月汇总和已查询的账单明细。 |
| 最近一期账单用电量、账单电费、账单滞纳金 | 对应最新已出账月份的各项数据。 |
| 待缴金额、缴费状态 | 查询时的账户待缴情况。未缴清时，缴费状态属性可能提供支付宝缴费链接。 |
| 最近抄表日期 | 最近一期抄表日期。读数和倍率可在属性里查看。 |
| 累积用电量 | 自起算年月起已获取的账单电量之和。 |
| 结算户号、上次刷新时间 | 当前配置的户号和最近一次成功查询时间。 |

### 前海供电卡片

安装或更新后，重启 HA 并刷新浏览器。在 **编辑仪表盘 → 添加卡片** 中选「前海供电 · Qianhai Power」。单账户可自动识别，多账户可在卡片编辑器选择。

卡片显示当前待缴、最近一期电量和电费、累计用电量及最多六期的用电趋势。展开「最近一期账单明细」可查看总电量，以及各阶梯的电量、占比、单价和电费。阶梯明细暂缺时，卡片仍可展示账单汇总。

### 实机截图

![前海供电设备页，显示刷新按钮、账单传感器和活动记录](images/ha-device-page.png)

<img src="images/ha-billing-card.png" alt="前海供电卡片显示三期用电趋势及展开的阶梯账单" width="460">

## 能源面板

集成会把起算年月以来已获取的月度用电量提交给 Recorder。每期电量记在账期当月 1 日（北京时间），因此查看往期数据时请选对应的整月。

1. 在 **设置 → 仪表盘 → 能源 → 电网** 里添加或编辑电网用电来源，选择对应供电服务的「账期用电量（自 YYYY-MM）」。
2. 已把同一账户的「累积用电量」实体添加为能源来源时，请替换原来源，避免重复计量。更改起算年月或结算户号后，选择新配置对应的统计来源。
3. 来源未出现时，在「上次刷新时间」实体查看 `billing_statistics_status`。 `submitted` 表示已提交 Recorder，可用 `billing_statistic_id` 在「开发者工具 → 统计」确认。 `waiting` 表示暂无可导入的账期，`error` 表示提交失败，下次刷新会重试。

## 排查问题

| 现象 | 检查方式 |
| --- | --- |
| 添加集成时验证失败 | 先确认供电服务选择正确，再确认 8 位结算户号、完整 Cookie 和 bindingNo 都来自同一条成功账单请求。注意结算户号开头的零。 |
| 原本可查询，现在提示重新认证 | 按[更新微信会话](#调整轮询或更新微信会话)操作。轮询设置可以继续保留。 |
| Marketplace 安装前显示占位图 | 安装前的品牌预览由 Home Assistant 品牌 CDN 提供，安装后可使用随集成提供的本地品牌图片。 [品牌图片说明](https://contributors.home-assistant.io/marketplace/guides/integrations/#brand-images) |
| 账单汇总存在，抄表或阶梯明细缺失 | 汇总和明细分开查询。先检查「补查账单明细期数」，再手动刷新。 |
| 能源面板看不到实时或每日数据 | 供电月度账单提供账期总量，请选择对应整月查看。 |

仍有问题时，请附 HA Core 版本、集成版本、操作步骤和脱敏日志。 [提交 Issue](https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/issues) · [隐私与使用范围](../README.md#隐私与使用范围)
