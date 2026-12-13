# SDK 宿主ABI复核（2026-12-14）

四台在线设备已读回 libfalcon.so。原厂库仅在本地保存，不进入Git，不重分发。
脚本 scripts/audit_sdk_host_abi.py 对实际AArch64动态符号作比较。

| 设备 | Falcon SHA256前缀 | Iterator / Publisher / Types 提供的候选导出 |
|---|---|---|
| CHERRY | a78ed2cf | 9 / 20 / 3 |
| Y07 | 5a101788 | 9 / 21 / 3 |
| 普通Y02 | 91e23dce | 9 / 21 / 3 |
| Orange | 2baaeac4 | 9 / 21 / 3 |

SDK对象导出分别为48、72、23个符号；四套Falcon对这些候选的动态未定义请求交集均为0。
这不表示可删除：模板/弱符号可合并，dlsym、vtable布局、隐式初始化和回调消费者不由
未定义符号交集证明。当前结果也不能支持“可以直接改用Falcon提供全部候选接口”。
保留三个实现，本轮正常包不裁剪SDK，不改变符号可见性、不替换原厂库。

本地报告与原始库位于 /srv/Pb-build/Pb/observations/sdk-abi-20261214。
动态加载和页面测试另记，以包SHA256和宿主身份核对；单纯静态比较不写成已验证全部C++ ABI。
用户确认12文件是委托agent实现，未明确禁止引入外部代码，记录在
[来源说明](contributor-commissioning-20261214.json)。这不是“无外部代码”的确认，未改BSD文件头。
