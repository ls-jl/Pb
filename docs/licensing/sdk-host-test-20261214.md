# SDK正常包安装与宿主测试（2026-12-14）

本次实际包的项目提交为 e4ee671b679074a64b7110491747329bcfb74961，版本1.2.1，
appId 8001237796221269。未发release、推送、修改main、升版本或改原厂系统。
AMR SHA256：6154353ab8ca89c7d617c4399022516014a932d6046ec305c9a7b86ed973eacf。

私有产物：
/srv/Pb-build/Pb/observations/sdk-abi-20261214/packages/8001237796221269.1_2_1.amr

## 清理与构建

两个较早runtime展开副本逐文件与保留原AMR核对；原始manifest以其runtime-package-source.json
核对。确认无活动映射/FD后删除展开目录，磁盘可用空间实际增加606851072字节。
源码、原AMR、回滚包、历史许可与源码交付材料保持不变。新包完成后删除本次743MiB临时
打包展开目录；不是清系统缓存或swapoff。详细清理索引在私人证据目录。

runtime沿用已验证引擎，按当前生产策略重新组装、检查和封存，没有修改旧manifest。
JSAPI独立重建并核验来源，89个ELF及ARM64/glibc依赖门禁通过，307组件/315许可文件纳入包。
本包不含日志上传token；诊断上传不可用，不作为公网日志验收或收集用户诊断的内测包。

## 实机结果

| 设备 | 安装数据哈希与inode | 新模块/当前会话GPU首帧 | 正常退出 |
|---|---|---|---|
| CHERRY | 一致 | 通过 | 通过 |
| Y07 | 一致 | 通过 | 通过 |
| 普通Y02 | 一致 | 通过 | 通过 |
| Orange | 一致 | 通过 | 通过 |
| Y02-1 | 离线未安装 | 未测 | 未测 |

首次呈现证据同时绑定session、generation、PID与birth；不使用仅存在的browser-ready旧文件。
四台均确认MiniApp宿主与boot身份不变、新安装JSAPI实际映射，正常Home后无本应用浏览器/
supervisor/Weston残留。测试工具清理、亮屏超时恢复。
CHERRY、Y02、Orange通过真实触摸滚动条款并同意进入；Y07使用既有同意记录。
SDK三个候选对象保留，不声称通过删除候选的对照测试或验证了全部C++ ABI。
CHERRY尝试DRM抓帧的helper失败，未绕过其检查；此项不算光学显示通过。
正常首帧回执不是WebGL像素、物理声音、无闪烁或完整浏览器回归的替代证据。

## 源码交付

本次实际执行source_delivery.py build，输出：
/home/ls-jl/dictpen/Pb-Delivery-sdk-abi-20261214/6154353ab8ca89c7d617c4399022516014a932d6046ec305c9a7b86ed973eacf/

实际AMR、应用launch源码、五个KO、4.19内核快照、SBOM checksum、目录SHA256SUMS、
离线索引的绑定与回读通过。既有完整Chromium/FFmpeg/LGPL外部源码与重链接材料尚未全部
绑定到本包；delivery_status仍为incomplete，不能称整包完整对应源码交付。
此次目录为私有交付验证，不是公开源码下载或二进制发布授权。
旧的磁盘阻塞报告保留为历史事实，本报告补充本次重试后的结果，不回写旧结论。

私人证据summary.json、devices/*/result.json、smoke/*/live.json和cleanup.json
保留实际结果，原厂库、设备数据哈希清单与截图不提交公开仓库。
