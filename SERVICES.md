<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Pb services · Pb 在线服务

[许可说明](LICENSING.zh-CN.md) · [Licensing](LICENSING.md) · [品牌 / Trademarks](TRADEMARKS.md)

## 给使用者

当前实现的接收方、触发时机、Cookie／代理边界和退出行为见
[在线请求与隐私审计](docs/privacy/network-audit.md)。浏览器条款 1.1 需重新确认。
不同意仍可使用离线元素周期表。未启用 Chromium 沙箱的版本缺少网页进程隔离保护，
只应访问可信内容。含专有驱动的安装包仅适用于采用 Arm 授权 Mali GPU 的设备，CPU 回退也不例外。

默认在本机保留最近最多 2 MiB 运行日志，可停止记录或清空。自动上传诊断默认关闭，
需另行授权；手动反馈每次确认。公告、自动检查更新、更新服务器异常报告和网络登录检测
默认开启，分别可关闭，不依赖诊断授权。总开关可暂停自动联网，不是离线模式。
服务器可见来源 IP。网络登录检测通常使用 HTTP 直连；配置手动代理时，检测默认关闭，
也可选择跟随代理或绕过代理直连。
启动页自动诊断在代理生效、代理状态不明或暂停自动联网时停止。手动发送需再次确认，
不跟随浏览器代理，可能直连或采用固件环境代理；
不要将浏览器代理误认为整个应用所有网络请求的代理。


软件许可解决的是你对代码享有什么权利。更新检查、安装包下载、源码托管、诊断接收和
技术支持由实际服务提供方运营。获得源码、安装包或单独代码授权，不表示获得托管空间、
上传权限、发布渠道、服务凭据、技术支持、可用性承诺或未来更新。

- **查版本和更新：** 在提供该功能的 Pb 版本中，打开“菜单 → 设置 → 关于 → 更新”。
  使用第三方修改版时，请先确认发布方和更新来源。详情见[项目说明](README.md)。
- **查源码：** 从实际分发者提供的版本入口核对源码和声明。可参考[逐版本交付索引](chromium/source-delivery/README.md)。
  上报诊断、签署 CLA 或购买服务都不是取得按许可应提供的源码的前提。
- **发送诊断：** 先核对接收方、数据范围和用途；不愿发送时不要确认上传。请勿在公开
  讨论中粘贴日志、设备标识或凭据。本页不代替具体版本的隐私告知或用户选择。

## 给分发者和服务运营者

发布分支前，请检查更新目录、下载地址、诊断接收端和支持入口。为自己的版本配置有权
使用的服务，或关闭无权使用的可选接入。向用户说明由谁接收什么数据、为何接收以及如何
选择。保留适用许可要求的源码获取途径和声明。

公开下载入口可以按其提供的用途使用，但不代表项目同意代管第三方构建、承担分支流量、
接收其诊断或提供服务等级保证。需要项目另行提供服务时，请从[公开联系入口](https://github.com/ls-jl)
询问，另行与运营方确认范围、期限、费用、数据处理和退出安排。第三方服务适用各自的条款。

本政策不限制按 AGPL 自行托管、运行或分发软件，也不免除任何一方的源码提供义务。
修改版支持网络远程交互时，请特别核对 [AGPL 第 13 条](LICENSES/AGPL-3.0-only.txt)。
服务变更或停止不撤销已有的软件许可。

## For users

Browser terms 1.1 require a new decision. Declining leaves the offline periodic table available.
Without the Chromium sandbox, web processes lack that layer of isolation. Use trusted sites only.
Packages containing the proprietary driver require an Arm-licensed Mali GPU even on CPU fallback.

Local logging keeps up to 2 MiB by default. You can stop logging or clear the logs.
Automatic diagnostic uploads are off by default and require separate consent. Manual feedback
requires confirmation each time. Announcements, automatic update checks, update server error
reports and network sign-in checks default to on independently of diagnostics. Each has its own
switch. The master pause stops automatic requests, not web browsing. Servers see the source IP.
With a manual proxy, HTTP sign-in checks default to off; you can choose to follow or bypass
the proxy. Automatic launcher reports pause when a proxy is active, its state is unknown or
optional connections are paused. Manual uploads require confirmation and may connect directly
or use the firmware environment proxy instead of the browser proxy.

Software licenses govern rights in code. Update checks, package downloads,
source hosting, diagnostics and support have operators. Obtaining source, a
package or a separate code license does not buy hosting, upload or publishing
access, credentials, support, uptime or future updates.

- **Version and updates:** In Pb versions with this feature, use Menu →
  Settings → About → Update. Check the publisher and update source on forks.
  See the [project guide](README.md).
- **Source:** Check the actual distributor's version-specific source and
  notices. See the [delivery index](chromium/source-delivery/README.md).
  Sending diagnostics, signing a CLA or buying a service is not a condition
  of access to source owed under a license.
- **Diagnostics:** Check the recipient, data and purpose before confirming
  any upload. Decline if you do not wish to send it. Keep logs, device IDs
  and credentials off public channels. This policy does not replace the
  specific version's privacy notice or user choices.

## For distributors and operators

Review update feeds, download locations, diagnostic receivers and support
contacts before distributing a fork. Configure services you are entitled to
use or disable optional integrations you cannot use. Explain who receives
what data, why and how users choose. Preserve required access to source
and notices.

Use public download links for their stated purpose. Publishing a link does
not imply an agreement to host third-party builds, carry fork traffic, receive
its diagnostics or provide a service level. Ask the [public contact](https://github.com/ls-jl)
about separate arrangements with the operator for scope, term, fees, data
handling and exit. Third-party services have their own terms.

This policy does not restrict AGPL self-hosting, running or redistribution
or excuse anyone's source obligations. Check [AGPL section 13](LICENSES/AGPL-3.0-only.txt)
for modified versions supporting remote network interaction. Changing or
ending a service does not revoke existing software licenses.
