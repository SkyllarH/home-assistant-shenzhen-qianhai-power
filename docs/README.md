# 前海供电使用方法

[返回项目 README](../README.md)

## 安装与更新

**前海供电 1.3.1 及更新版本仅支持 Home Assistant Core 2026.11.0 及更新版本，通过内置 Marketplace 安装和更新。** 当前通过自定义仓库安装。加入公开目录后，才可直接搜索「前海供电」。

[![在 Home Assistant Marketplace 打开前海供电](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=SkyllarH&repository=home-assistant-shenzhen-qianhai-power&category=integration)

1. 以管理员身份打开 **设置 → Marketplace → 从链接添加**。
2. 首次添加自定义仓库时，按 HA 的提示在 GitHub 授权 Marketplace 读取公开仓库。
3. 输入 `https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power`。如果 HA 要求选择类型，选择「集成」。
4. 打开仓库页面，核对待安装版本后点击「安装」。按 HA 提示重启。

通过 Marketplace 安装后，可在 **设置 → 更新** 查看新版和更新说明。安装更新后，按 HA 提示重启。已手动安装的用户，切换前请先备份 HA，保留现有集成配置。手动安装原位接管的步骤将在实测后补充。

Marketplace 管理集成和品牌图片。账单卡片是原生 Markdown 卡片配置，按下文添加到仪表盘。图片来源和权利说明见 [第三方权利与许可声明](../NOTICE.md)。

## 配置

### 添加结算户号

先按下面的步骤获取结算户号、Cookie 和 bindingNo。安装集成后，在 **设置 → 设备与服务 → 添加集成** 搜索「前海供电」，依次填写结算户号、Cookie 和 bindingNo，再到下方的「账单统计设置」选择起算年份、月份和补查明细期数。

[![打开 Home Assistant 并配置前海供电](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=shenzhen_qianhai_power)

有多个前海供电结算户号时，可以为每个户号分别添加一个配置条目。每个条目使用对应户号的会话。

### 获取配置值

在微信里从前海供电公众号打开月度账单。使用自己的成功账单请求，从 `rcvblList` 中读取配置值。

| 配置 | 来源 |
| --- | --- |
| 结算户号 | 请求体 `settleAcctNo` 解码后的 8 位数字，保留开头的零 |
| Cookie | 请求头 `Cookie` 的完整值，包含 `JSESSIONID` 和 `openId` |
| bindingNo | 同一条请求的 `bindingNo` 请求头 |
| 起算年和月 | 首次配置时选择，包含该月份 |
| 账单明细期数 | 默认最近 3 期，可以选择 1 至 12 期 |

**请填写 8 位结算户号。** 短信里的 10 位用户编号是另一项资料，表单使用的是账单请求里的 `settleAcctNo`。

**请把 Cookie 整段复制到 HA**，包括字段名、等号和中间的分号。格式如下，`X` 代表请求中的实际值。

```text
JSESSIONID=XXXXXX; openId=XXXXXXXXXX
```

集成仍处在早期阶段，`JSESSIONID` 和 `openId` 的有效期还没有确认。安装并验证查询成功后，如果没有需要，建议暂时避免在微信里反复登录公众号查账单，以免新会话使 HA 正在使用的会话失效。这个影响尚未确认。需要查账时可继续使用官方渠道。如果 HA 提示重新认证，请从同一条新的成功请求重新取得完整 Cookie 和 bindingNo。

#### 在 iOS 和 macOS 上用 Surge

1. 在运行微信的 iPhone 或 Mac 上打开 Surge，启动代理并开启「捕获流量」或「HTTP 捕获」。在 Mac 上确认微信的请求经过 Surge。如果只能看到主机名，按 Surge 手册配置并信任 HTTPS 解密证书，把解密范围限定为 `qhp.qianhaipower.com`。[Surge HTTP 捕获](https://manual.nssurge.com/tools/http-capture.html) · [Surge HTTPS 解密](https://manual.nssurge.com/http/mitm.html)
2. 在同一台设备上打开微信，从「前海供电」公众号进入月度账单，查询最近一期，等账单加载完成。
3. 回到 Surge，打开「最近请求」，查找主机为 `qhp.qianhaipower.com`、路径为 `/wechatWeb/wx/serviceInvoke` 的 `POST` 请求。同一路径可能有多条记录。选择请求头 `hyServiceName` 为 `rcvblList`，且响应正文业务码为 `0` 的那条。
4. 从这条请求的请求头复制完整的 `Cookie` 和 `bindingNo`，从请求体复制 `settleAcctNo` 并在本机做 Base64 解码。只复制字段值，保留 Cookie 中的分号。iOS 和 macOS 都可在「快捷指令」里使用「获取剪贴板 → Base64 编码（切换为解码）→ 显示结果」来解码结算户号。
5. 首次安装时，在 HA 的「添加集成」中填写这三个值。更新会话时用「重新认证」，修改结算户号时用「重新配置」。完成后关闭为这次查询开启的捕获及 HTTPS 解密。会话和抓包请留在本机。

#### 其他抓包软件

也可以自行尝试其他抓包软件。只要能从**同一条成功的 `rcvblList` 请求**获取完整的 `Cookie`、`bindingNo` 和可解码的 `settleAcctNo`，就可以填写 HA 配置。

mitmproxy 是第三方工具。我在 Mac 上测试过这套方式，当时能正常取值，但不保证适用于其他环境。已有 mitmproxy 的 `.flows` 文件时，可以试用仓库附带的 [提取脚本](../tools/qhp_session.py)。[mitmproxy 文档](https://docs.mitmproxy.org/stable/)

### 修改配置或更新微信会话

在 **设置 → 设备与服务 → 前海供电** 的配置条目菜单中选择「重新配置」，可以调整统计起算年月、补查账单明细期数和微信会话。Cookie 和 bindingNo 留空会沿用原来的值。变更结算户号时，填写对应户号的会话。

HA 提示需要重新认证时，在微信公众号重新打开账单并获取新会话，再到 HA 的「重新认证」填写 Cookie 和 bindingNo。

## 在 Home Assistant 中查看数据

设备页默认每 6 小时更新一次，可按「刷新账单」立即查询。常用实体及数据来源如下。

| 实体 | 显示内容 |
| --- | --- |
| 最近出账账期 | 最近已出账的月份。属性包含逐月账单汇总、阶梯计费和已查询的往期明细。 |
| 最近一期账单用电量、账单电费、账单滞纳金 | 最近已出账的用电量、电费和滞纳金。 |
| 待缴金额、缴费状态 | 账户当前待缴金额和缴费状态。未缴清时，缴费状态属性会显示支付宝缴费链接。 |
| 最近抄表日期 | 最近一期账单的抄表日期。属性可查看上次及本次读数和倍率。 |
| 累积用电量 | 从配置的起算年月起，已获取账单的累计用电量。 |
| 结算户号、上次刷新时间 | 当前配置的结算户号和最近一次成功查询时间。 |

### 设备概览卡片

安装或更新到前海供电 1.3.2 后，刷新 HA 页面。打开 **编辑仪表盘 → 添加卡片**，选择 **前海供电 · Qianhai Power**。卡片会自动识别单个账户，多账户可以在卡片编辑器里选择。概览包括近期账单、待缴金额、近六期用电趋势和刷新按钮。

### 历史账单卡片

安装新版集成并重启 HA 后，在仪表盘添加「手动」卡片，粘贴 [账单卡片 YAML](../dashboards/qianhai-power-bills.yaml)。卡片会自动寻找「最近出账账期」实体。配置了多个前海供电账户时，从卡片列出的实体 ID 中选一个，填到模板第一条 `set source` 中。卡片显示逐月用电、电费、滞纳金和已查到的阶梯及抄表明细。请把完整 YAML 粘贴到卡片的代码编辑器里，保留 `content: |` 下的缩进。

在集成菜单的「重新配置」中可调整「补查账单明细期数」，默认 3 期，可选 1 至 12 期。已查到的往期明细保存在 HA 本地，最近一期每次刷新都会复查。暂时查不到明细的账期仍会显示账单汇总。

### 能源面板补录往期用电

升级并重启 HA 后，集成会将起算年月以来已获取的账单写入 Recorder 的「前海供电 账期用电量」长期统计。每期用电记在账期当月 1 日（北京时间）。查看往期用电时，在能源面板选对应的整月。月度账单只能提供按账期结算的总量。

1. 到「设置 → 仪表盘 → 能源 → 电网」添加或编辑电网用电来源，选择「前海供电 账期用电量（自 YYYY-MM）」。
2. 如果该户号已添加「累积用电量」实体作为来源，用新的统计来源替换它，避免重复计量。更换起算年月或结算户号后，选择当前配置对应的统计来源。
3. 如果暂时找不到来源，打开「上次刷新时间」实体查看 `billing_statistics_status`。`submitted` 表示已交给 Recorder，可以在「开发者工具 → 统计」用 `billing_statistic_id` 核对。 `waiting` 表示暂无可导入的账期，`error` 表示会在下次刷新重试。

「累积用电量」实体继续显示账单累计值，可保留在普通仪表盘。

## 常见问题

### Marketplace 搜不到「前海供电」

项目目前通过自定义仓库分发。在 Marketplace 使用「从链接添加」，输入本项目的 GitHub 地址。首次添加时按提示连接 GitHub。

### 为什么 Marketplace 安装前显示占位图？

目前前海供电通过自定义仓库分发。Marketplace 的安装前品牌预览由 Home Assistant 的品牌 CDN 提供，CDN 从公开目录中已收录集成的最新 Release 同步图片。安装后，HA 会读取集成随附的本地品牌图片。[Marketplace 品牌图片说明](https://contributors.home-assistant.io/marketplace/guides/integrations/#brand-images)

### 为什么实时用电或本月每天的用电没有显示？

集成读取的是已出账账单。账单期间的总用电量可以补录到能源面板，查看时请切换到对应整月。账单接口提供的是账期总量，无法从中还原每天或每小时的用电。

### 为什么有账单汇总，但没有某期的抄表或阶梯明细？

集成默认补查最近 3 期，可在「重新配置」调整。汇总和明细分别查询，明细暂时失败时仍会显示账单汇总。

## 数据如何流转

1. 你在 HA 中填写结算户号及微信会话，集成保存到你的 HA 实例。
2. 自动或手动刷新时，集成通过 HTTPS 直接向前海供电获取账单汇总和明细。
3. HA 在本地汇总账单、显示实体和账单卡片，并把按账期计算的用电量提交给你配置的 Recorder 数据库。

**集成不会向开发者上传数据。** 提交问题前请移除户号、会话和账单个人信息。详见 [隐私与数据存储](../README.md#隐私与数据存储)。
