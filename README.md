# 北京科技大学宿舍电量提醒

**宿舍剩余电量低于 10 度时，微信会收到一条提醒。** 程序在你自己的 GitHub 仓库里定时运行，电脑关机也能用。你不需要安装 Python、租服务器或把账号交给项目作者。

[用这个模板创建自己的仓库](https://github.com/ForgetSafety38/ustb-dorm-power-reminder/generate) · [运行模式](#运行模式) · [故障排查](#故障排查) · [隐私和费用](#隐私和费用)

> [!IMPORTANT]
> 这是同学维护的非官方工具。只查询你本人获准使用的宿舍电表。程序不代缴电费，不需要校园卡密码、微信密码、学号或验证码。电量和缴费结果以学校系统为准。

## 开始前

准备一个能登录的 [GitHub 账号](https://github.com/signup)、自己的宿舍电表号，以及能接收提醒的微信。建议在电脑浏览器上操作，手机用来比对电量和收微信。

| 你要做的事 | 做完后应该看到什么 |
| --- | --- |
| 1. 确认电表号，领取微信推送密钥 | 一个数字电表号和一串以 `SCT` 开头的密钥 |
| 2. 用模板创建自己的私有仓库 | 页面左上角是你自己的 GitHub 用户名 |
| 3. 保存两项 Secret | 仓库设置里能看到两个名称，值不会再次显示 |
| 4. 测试微信并核对电量 | 手机收到测试消息和一条包含电量的核对消息 |
| 5. 打开定时检查 | Actions 中出现由 Schedule 触发且成功完成的记录 |

**默认不开启自动查询。** 完成第 5 步后，才会按计划检查。只复制代码或点 Star 不会让你收到微信。

## 第 1 步　准备电表号和微信推送密钥

### 确认自己的电表号

1. 进入微信小程序「北科大校园卡」→「个人中心」→「电费充值」。也可以从「北科大智慧校园」公众号 →「校园卡」→「个人中心」进入。[学校官方操作说明](https://info.ustb.edu.cn/xxfw/xykfw/dfwfcz/index.htm)
2. 选择自己的楼栋和房间，查看房间详情或已有购电记录。若页面列出了电表号，请完整复制，包括开头的 0。**无需为测试付费。**
3. 如果页面只显示房间或余额，请向楼管或学校负责宿舍用电的老师确认该宿舍对应的数字电表号。有多个电表时，先确认要监控哪一个。
4. 记下学校页面显示的**剩余度数（kWh）**，稍后在微信核对。房间号、学号、订单号和以元计的余额都不能代替电表号。

学校查询结果不含宿舍名称。即使查询成功，也要核实电表归属。请勿尝试其他房间的号码。

### 领取 Server酱 Turbo 的 SendKey

1. 打开 [Server酱 Turbo 官网](https://sct.ftqq.com/)，用接收提醒的微信扫码登录，按页面提示关注或绑定服务号。
2. 在控制台确认默认推送通道为你本人的微信服务号。若配置了群机器人或其他转发通道，请先检查接收人，核对消息会包含具体电量。
3. 打开「Key 与在线测试」，点击「复制 SendKey」。复制完整的 `SCT` 开头的字符串，不要复制整个网址。此项目使用 Turbo 版，暂不支持小写 `sctp` 开头的 Max 密钥。

遇到困难可以对照 [获取 SendKey 图文说明](https://sct.ftqq.com/docs/getting-started/sendkey/) 和 [微信服务号设置](https://sct.ftqq.com/docs/channels/service-account/)。

## 第 2 步　创建自己的仓库

1. 登录 GitHub，点 [Use this template → Create a new repository](https://github.com/ForgetSafety38/ustb-dorm-power-reminder/generate)。如果你正在看别人复制的版本，请回到[原项目主页](https://github.com/ForgetSafety38/ustb-dorm-power-reminder)使用模板。
2. **Owner** 选择你自己的账号。**Repository name** 可以填 `my-dorm-reminder`，避免在名称或描述中写楼号、房间号或姓名。
3. **Visibility** 建议选择 **Private**，保留其余默认选项，点击 **Create repository**。等几秒，直到首页列出 `monitor.py` 和 `.github/workflows`。
4. 确认左上角显示的是 `你的用户名/my-dorm-reminder`。此后的所有设置都在这个副本内完成。你可以给它加一个浏览器书签。

若显示「Actions 未启用」，先查看工作流文件，确认是本项目的代码，再按页面提示启用。没有必要给工作流开通写入仓库的权限。模板副本独立运行，后续上游更新不会自动同步。[GitHub 模板使用说明](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template)

## 第 3 步　保存两项 Secret

在**自己的仓库**顶部点 **Settings**。窗口较窄时可在右侧的 **…** 菜单里找。左侧选 **Secrets and variables → Actions**，停留在 **Secrets** 标签页。

点击 **New repository secret**，分别创建下面两项。每次填完 **Name** 和 **Secret** 后点 **Add secret**，共操作两次。

| Name（请原样复制） | Secret（只填值） |
| --- | --- |
| `USTB_AMMETER_NUMBER` | 第 1 步确认的数字电表号，保留前导 0 |
| `SERVERCHAN_SENDKEY` | 第 1 步复制的完整 Turbo SendKey |

填值时不用加引号、等号或变量名。返回 **Repository secrets** 区域能看到两行名称即可。GitHub 保存后会隐藏值，如填错可点对应的编辑按钮，重新输入完整值。

> [!WARNING]
> 两个值都放在 **Secrets** 中。不要写进 Variables、代码、README、Issue 或公开截图。谁能改动你的工作流，谁就可能让它读取密钥，请谨慎授予仓库写权限。

## 第 4 步　发测试消息并核对电量

每次手动运行都按同一条路径操作。

1. 点击仓库顶部 **Actions**，在左侧点 **宿舍电量提醒**。在所有运行记录的汇总页上可能看不到运行按钮。
2. 点右上方 **Run workflow**，分支保留默认值（一般为 `main`），在 **运行模式** 中选下面指定的模式，再点绿色的 **Run workflow**。
3. 等待记录出现，必要时刷新页面。点最新的一条记录 → **monitor** → **执行所选操作** 查看结果。绿色对勾代表这个步骤已完成，灰色跳过和红色失败都不代表查询成功。

**先选 `test-wechat`**。它只发一条测试微信，不查电表。请拿出手机，确认实际收到「宿舍电量提醒测试」。若没有收到，先按文末排查推送通道。

**再选 `verify`**。在北京时间 00:20 至 23:20 前操作。程序会将当前剩余度数发到你的默认推送通道。打开学校电费页面核对同一块表的读数。数据刷新有延迟时可以稍后再核对一次。若差距明显，请先确认电表归属，暂缓开启自动查询。

**最后选 `check`**。这是一次正式检查。例如还剩 12 度时不会发微信，首次查到 9.8 度时会提醒。等于 10 度时不会提醒。前面的 `verify` 只用于核对，不会替你消耗本轮低电量提醒。

## 第 5 步　打开定时检查

回到 **Settings → Secrets and variables → Actions**，这次切换到 **Variables** 标签页。

1. 点 **New repository variable**。
2. **Name** 填 `MONITOR_ENABLED`，**Value** 填 `true`，然后点 **Add variable**。这里只放开关。
3. 在 **Actions → 宿舍电量提醒** 查看后续由 **Schedule** 触发的运行。找到成功的记录，打开 **monitor → 执行所选操作**，看到「正式检查完成」即表示自动检查已经执行。即使电量充足，也可以这样确认是否在工作。

计划在每小时第 7 分和第 37 分运行。实际查询窗口按北京时间计算，从 00:20 起到 23:20 前，其他时间跳过。GitHub 繁忙时可能延迟或漏跑。不要等到接近断电才核对余额。

**暂停和恢复**　把 `MONITOR_ENABLED` 改成 `false` 可以暂停后续定时检查，手动测试仍然可用。改回 `true` 即可恢复。若想完全停止，进入工作流页面，点右上角 **… → Disable workflow**。需要时再点 **Enable workflow**。

**换宿舍或换表**　先暂停，待已启动的任务结束后更新电表号。依次运行 `verify`、`reset-state`、`check`，确认无误再恢复定时检查。每个仓库只监控一块电表。

## 运行模式

| 模式 | 查询学校 | 微信 | 适用场景 |
| --- | --- | --- | --- |
| `self-test` | 否 | 否 | 离线自检。只用模拟数据，不能验证真实配置 |
| `test-wechat` | 否 | 发送测试消息 | 确认手机能收到推送 |
| `query-only` | 是 | 不发 | 仅验证能否查到有效读数，不显示具体数值 |
| `verify` | 是 | 发送本次读数 | 和学校页面核对电表，或手动查一次电量 |
| `check` | 是，在时段内 | 按条件提醒 | 正式检查，定时任务也使用这一模式 |
| `reset-state` | 否 | 不发 | 重置防重复标记、失败次数和当日计数，可能让下一次检查重新提醒 |

只有 `check` 和 `reset-state` 会更新提醒状态。推送代码、测试或工作流文件触发的运行仅执行离线自检。

### 提醒规则

- **一次低电量只提醒一次。** 例如依次查到 12、9、8、30、7 度，正常情况下只在 9 和 7 度时推送。充值后要成功查到至少 10 度，才会重新允许下一轮低电量提醒。
- **查不到电量时不会当作零度。** 连续 3 次正式查询失败后单独提醒一次，成功查询后清零。查询失败的任务仍然显示红色，便于检查问题。
- **推送失败后下次再判断。** 每个北京时间自然日最多成功提交 4 条正式提醒，包含失败告警。手动测试和核对消息另外消耗服务商额度。推送接口接受请求并不保证微信送达。

## 故障排查

| 现象 | 建议按顺序检查 |
| --- | --- |
| 没有 Settings 或 Run workflow | 检查是否在自己的仓库、是否登录、是否选中了左侧具体工作流。手动运行要有写入权限，并使用默认分支 |
| 只有灰色 Skipped | 确认 `MONITOR_ENABLED` 建在 **Variables**，值为 `true`。手动运行时确认分支。若只是某几个步骤变灰，检查是否符合所选模式 |
| 绿色对勾但没收到微信 | 看运行模式和日志。离线自检、只查询、已提醒过、电量充足或当前处于暂停时段都可能不发微信。用 `test-wechat` 单独测试 |
| 微信收不到测试消息 | 在 Server酱控制台检查默认通道、推送记录和剩余额度，在微信里找「服务号」及免打扰设置。必要时更新密钥。[官方排查指南](https://sct.ftqq.com/docs/getting-started/faq/) |
| 查询失败或电量不对 | 核对数字电表号、前导 0、查询时段和学校页面。学校服务或网络也可能临时不可用。持续异常时先暂停，不要反复高频重试 |
| 一直没有自动运行 | 先手动运行 `check`，确认工作流已启用、开关拼写正确、账号 Actions 额度充足。公开仓库连续 60 天无仓库活动，定时任务可能被自动停用，需重新启用 |
| 充值后再次低电量却未提醒 | 可能未在两次低电量之间查到恢复值。先用 `verify` 确认，确需重置时运行一次 `reset-state`，再运行 `check` |
| 收到重复提醒 | 确认没有同时运行两个副本。缓存被清理、推送后任务中断或手动重置都可能让标记失效 |

## 隐私和费用

- 学校现有查询接口使用 **HTTP 明文传输**。程序只向固定学校地址提交电表号，拒绝重定向。链路上的读数和电表号可能被看到或篡改。若无法接受，请使用学校官方渠道。
- 微信推送通过 HTTPS 交给 Server酱。核对消息和低电量消息会包含读数，不发送电表号。默认日志不输出密钥、电表号、读数或原始响应。运行时间、成功与否和部分错误仍会出现在 Actions 中。
- 工作流只申请仓库内容读取权限，不向 Git 提交用电数据。Actions 缓存只保留提醒标记、连续失败次数、计数日期与当日次数，不保存读数、宿舍号、电表号或 SendKey。缓存不是保密存储，且可能失效。使用私有副本可以减少信息暴露。[缓存访问和清理规则](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)
- 公开仓库使用 GitHub 标准托管运行器的计算时间免费。私有仓库与账号其他项目共享套餐内的计算额度。Server酱另有推送额度。请查看 [GitHub 计费规则](https://docs.github.com/en/billing/concepts/product-billing/github-actions)、[定时运行限制](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 和自己的服务商控制台。
- 如果 SendKey 已经泄露，立即在 Server酱重置，再更新仓库 Secret。反馈问题时只描述运行模式、错误提示和大致时间。请遮住个人信息，避免上传完整日志。

## 开发与许可

使用 Python 3.12 标准库。在项目根目录执行 `python -m unittest -v` 即可离线测试，无需设置真实凭据。查询和提醒逻辑在 [monitor.py](monitor.py)，定时计划与运行权限在 [monitor.yml](.github/workflows/monitor.yml)，测试见 [test_monitor.py](test_monitor.py)。

电表查询协议参考了 [USTB Wifi Tools 公开实现](https://github.com/CakeAL/ustb-wifi-tools/blob/main/src-tauri/src/requests.rs)。本项目独立实现，遵循 [MIT 许可证](LICENSE)。请遵守学校及相关平台的使用规定。
