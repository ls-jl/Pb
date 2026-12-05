# 按 Profile 配置代理

本项是 dev 源码的新能力，尚未包含在已经公开的旧安装包中。

## 使用

入口为「设置 → 网络与代理」，也可在地址栏打开 `chromium://settings/proxy`。

- 跟随系统：默认值，保留 Chromium 从系统获得的代理配置。
- 直接连接：不使用系统代理。
- 手动代理：先填写服务器地址，再选择手动代理。

地址示例：

```text
http://localhost:7890
http://192.168.1.2:8080
https://proxy.example.com:443
socks5://127.0.0.1:1080
socks5://[::1]:1080
```

支持本机、局域网、公网 IP 和域名；未填写端口时，HTTP / HTTPS / SOCKS5
分别使用 80 / 443 / 1080。这里只配置一个代理，不支持 PAC、账号密码、
代理列表或自定义绕过规则。服务器地址不能含用户信息、路径、查询或片段。

非 localhost / loopback 的 HTTP 和 SOCKS5 在启用前确认未加密风险，
设置页也持续显示警告。HTTPS 代理使用 TLS 连接到代理服务器并校验证书，
因此提示代理信任风险，而不是错误地称它没有加密。
HTTP 代理也能通过 CONNECT 访问 HTTPS 网站；网站 TLS 并未被关闭。

配置按 Profile 保存，访客只保存在当前会话内。保存后用于新请求，不自动
重载页面或取消正在传输的任务。已建立的连接可能继续使用原有路径。
代理失败不自动切换直连；可手动选择「直接连接」恢复访问。

## 范围

- 网页、扩展的普通网络请求和网页下载使用当前 BrowserContext 的网络分区配置。
- 浏览器内扩展商店、商店包下载、更新和诊断上传共享路由配置，但仍使用
  隔离的 Cookie、认证和缓存上下文；现有网络地址白名单不变。
- 启动页宿主网络、系统应用、WebRTC / UDP 不受此配置控制，不是系统 VPN。
- SOCKS5 使用 Chromium 已有实现，不增加依赖，只代理 TCP，不支持 SOCKS5 认证。
- 发往本机的目标请求保留 Chromium 的隐式 bypass；这是目标地址规则，
  不妨碍把代理服务器设成 localhost。

代理协议及上述边界对照
[Chromium 原生代理说明](https://chromium.googlesource.com/chromium/src/+/main/net/docs/proxy.md)。
实际构建 API 以仓库锁定的 Chromium revision 为准。

## 实现与验证

`pen_proxy_endpoint.h` 验证结构化地址；`ProfileProxyConfig` 持有 Profile 路由，
向已有和新建的 NetworkContext 提交配置，并接收系统代理变化。
配置损坏的手动模式不会被转换成直接连接。设置保存与风险确认串行化，
迟到的确认不能应用到已离开的页面或新会话。日志不打印服务器地址。

定向主机回归：`python3 chromium/tests/test_proxy.py`。其中地址及偏好使用
实际 GLib / 生产实现，状态机和确认回调使用生产代码与显式模拟的
Mojo / Views / 网络容器边界；不能替代真实代理传输或实机验收。
新许可输入绑定位于 `chromium/licenses/engine-metadata-d309-profile-proxy.json`，
历史清单保持不变，没有新增第三方库或改写上游许可决定。

本批不升版本、不自动打包安装，也未以主机测试宣称 HTTP、HTTPS、SOCKS5
在词典笔上已完成端到端验收。
