# home-assistant-shenzhen-qianhai-power

深圳前海供电的非官方 Home Assistant 自定义集成。按结算户号查询月度账单、累计已出账用电量和欠费情况。

## 为什么写这个集成

我住的前海片区由前海供电提供供电服务，账单由前海供电出具，南方电网直供户的查询方式无法用于我的账户。我找了一圈，没找到适用于这个账户的 Home Assistant 集成，就自己写了一个，方便在 HA 里查看用电和缴费情况。

## 支持范围

| 供电服务 | 业务域名 | 支持状态 |
| --- | --- | --- |
| 前海供电 | `qhp.qianhaipower.com` | 已实现并用本人账户验证月度账单查询 |
| 招商供电 | `wx.qianhaipower.com` | 流程看起来相似，因我没有招商供电户号，暂未测试或接入 |

如果你是招商供电用户，愿意协助验证，欢迎在 GitHub 提交 Issue 与我联系。请先说明你能使用的查询功能，户号、Cookie、bindingNo 和抓包资料请留在本机，可一起约定由你本地运行测试并反馈脱敏结果。确认流程可行后，我会更新代码。

## 安装和升级

1. 从 GitHub 下载本项目并解压。
2. 将其中的 `custom_components/shenzhen_qianhai_power` 复制到 Home Assistant 的 `/config/custom_components/`。
3. 重启 Home Assistant，在 **设置 → 设备与服务 → 添加集成** 搜索「前海供电」。
4. 填写结算户号、Cookie、bindingNo，再选择累积用电量的起算年和月。

依赖由 Home Assistant 安装。包内附带本地品牌图片，Home Assistant 2026.3 或更新版本可显示。图片来源和权利说明见 [第三方权利与许可声明](NOTICE.md)。

升级时用新版的集成目录覆盖原目录，然后重启 HA。集成域名为 `shenzhen_qianhai_power`，当前版本为 `1.0.0`。

## 首次安装或换会话时获取配置值

在微信里从前海供电公众号打开月度账单。使用你自己的成功账单请求，从 `rcvblList` 中读取配置值。

| 配置 | 来源 |
| --- | --- |
| 结算户号 | 请求体 `settleAcctNo` 解码后的值 |
| Cookie | 请求头 `Cookie` 的完整值，包含 `JSESSIONID` 和 `openId` |
| bindingNo | 同一条请求的 `bindingNo` 请求头 |
| 起算年和月 | 首次配置时选择，包含该月份 |

前海供电短信中 10 位数的用户编号是用户户号。此集成的配置表单需要账单接口的结算户号。

### 在 Mac 上抓取自己的账单请求

安装 `uv` 后，在本项目目录运行：

```sh
umask 077
mkdir -p private
uv run --no-project --python 3.13 --with mitmproxy==12.3.1 mitmweb \
  --mode local --web-host 127.0.0.1 \
  --set 'save_stream_filter=~m POST & ~u /wechatWeb/wx/serviceInvoke' \
  -w "private/qhp-$(date +%Y%m%d-%H%M%S).flows"
```

1. 按 mitmproxy 指南配置 Mac 上的 HTTPS 证书信任。在微信里从公众号进入前海供电，打开一次月度账单。[mitmproxy 证书指南](https://docs.mitmproxy.org/stable/concepts/certificates/)
2. 打开终端打印的 mitmweb 链接，在网页筛选框输入 `~hq "hyServiceName: rcvblList"`，选择响应业务码为 0 的账单请求。
3. 按 `Ctrl+C` 停止抓包。在项目目录运行以下命令，把输入文件名换成实际抓包文件。工具会从同一条成功的账单请求提取完整 Cookie、bindingNo 和可用的结算户号。

   ```sh
   uv run --no-project --python 3.13 --with mitmproxy==12.3.1 \
     python tools/qhp_session.py private/qhp-你的时间戳.flows private/session.json
   ```

4. 在本机打开 `private/session.json`，把 `cookie`、`bindingNo` 和 `settleAcctNo` 填到 HA 对应字段。工具只显示保存路径。会话文件和抓包请留在本机。更新会话时使用新的输出文件名。

### 提取命令常见问题

`qhp_session.py` 接收两个位置参数：原始抓包文件和要创建的 JSON 文件。需要指定两者，文件名中有空格时用引号括起来。比如在项目根目录：

```sh
uv run --no-project --python 3.13 --with mitmproxy==12.3.1 \
  python tools/qhp_session.py private/qhp-20261202-014342.flows private/session.json
```

看到「已保存会话」后，Mac 上可用 `open -t private/session.json` 打开文件。首次安装在「添加集成」中填写；已安装时，在「重新配置」中更新；HA 提示会话失效时，用「重新认证」更新 Cookie 和 bindingNo。同一结算户号可继续使用原值。

- **提示缺少 output**：补上第二个文件名。命令无需 `--capture`。
- **提示输出文件已存在**：换一个新文件名，例如 `private/session-new.json`。
- **提取失败**：检查抓包路径，再到 mitmweb 确认有业务码为 0 的 `rcvblList` 响应。仅成功申请票据时，需要继续打开月度账单页面。

## 使用

在集成的菜单中选择「重新配置」，可以修改结算户号、起算年月、Cookie 和 bindingNo。更换结算户号时请使用对应的会话。

设备页显示结算户号、本期用电量、本期电费、待缴金额、缴费状态、累积用电量、本期滞纳金和上次成功刷新时间。选择「刷新账单」可立即查询，默认每 6 小时刷新一次。未缴清时，可在缴费状态实体的属性中查看支付宝缴费链接。

「本期账期」实体的属性包含逐月账单汇总和最近一期的阶梯计费明细。阶梯用电占比按各档电量计算。打开「最近抄表日期」可查看最近一期返回的抄表日期、表计读数和倍率。明细查询暂时失败时，月度账单及欠费状态仍会更新。

### 能源面板补录往期用电

升级并重启 HA 后，集成会将起算年月以来已获取的账单写入 Recorder 的「前海供电 账期用电量」长期统计。每期用电记在账期当月 1 日（北京时间）。查看往期用电时，在能源面板选对应的整月。月度账单只能提供按账期结算的总量。

1. 到「设置 → 仪表盘 → 能源 → 电网」添加或编辑电网用电来源，选择「前海供电 账期用电量（自 YYYY-MM）」。
2. 如果该户号已添加「累积用电量」实体作为来源，用新的统计来源替换它，避免重复计量。更换起算年月或结算户号后，选择当前配置对应的统计来源。
3. 如果暂时找不到来源，打开「上次刷新时间」实体查看 `billing_statistics_status`。`submitted` 表示已交给 Recorder，可以在「开发者工具 → 统计」用 `billing_statistic_id` 核对。 `waiting` 表示暂无可导入的账期，`error` 表示会在下次刷新重试。

「累积用电量」实体继续显示账单累计值，可保留在普通仪表盘。

登录会话失效时，按 HA 的重新认证提示更新 Cookie 和 bindingNo。请勿将凭据、户号或原始抓包发到公开问题中。

## 反馈

提交问题时请提供 HA Core 版本、集成版本、复现步骤和脱敏后的错误日志。

## 使用范围与免责

本项目面向个人 Home Assistant 自建环境中的只读账单查询。请仅查询本人账户或已明确授权的账户，妥善保管 Cookie、bindingNo、户号、账单及备份，并遵守相关服务条款和适用法律。集成显示的账单与缴费状态仅供参考，实际金额、欠费、滞纳金、缴费结果及缴费期限以供电公司官方渠道为准。付款前请在官方渠道核实收款方和账单。

前海供电、微信及相关服务方可能调整接口、字段、登录和加密流程、会话有效期、访问限制或缴费链接，也可能暂停服务。此类变更可能使集成停止工作、需要重新认证，或造成查询延迟、重复、遗漏及统计偏差。项目维护者不承诺可用性、数据准确性或持续更新。

本软件按现状提供。使用者自行决定是否安装和使用，并承担相应风险。在适用法律允许的最大范围内，项目作者、贡献者和维护者不对因使用、无法使用、依赖集成结果或第三方服务变更而产生的损失承担责任，包括数据丢失、账户异常、缴费延误、滞纳金和费用争议。

## 开源许可与第三方权利

项目原创代码与文档采用 [MIT 许可证](LICENSE)。「面向个人使用」描述本项目的用途，MIT 许可权限按许可证原文执行。第三方服务、标识、材料与依赖的授权范围见 [第三方权利与许可声明](NOTICE.md)。
