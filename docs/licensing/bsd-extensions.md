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
# 扩展实现与测试夹具的许可范围

承接 [99 份快照](bsd-snapshots.json) 的 held.extension 和 held.fixture，基准 b2db9dd6。
[逐项清单](bsd-extensions.json) 记录原文件哈希和处置；混合文件的行号以改前正文为准，
commit 是该行最后变动，不是作者身份或整份代码权利的证明。旧清单、旧副本和依赖条款不变。

| 范围 | files 整文件 | mixed 局部 | held 原样 |
|---|---:|---:|---:|
| 扩展与访客 | 3 | 5 | 12 |
| 测试及运行器 | 6 | 11 | 0 |

## 核验方法

核对旧项目与三次导入记录、后续提交和生产接口配套测试。在上一批比较范围上扩展至
extensions、components/sync、chrome/test、testing/gtest、chrome/browser/browsing_data、
components/services/storage、components/services/data_decoder 和 ui/base/clipboard。
对 Chromium d3091a19 的 21425 个文件按 9 词窗口比较，沿用前次的类型前缀归一化。
匹配可指向接口、惯用参数或代码复用，未命中也不等于原创。

## files

* request：pen_extensions.cc/.h 的本地协议、操作码、Profile/Guest 上下文、递增请求号、
  挂起和单次回调调度，与 d2aaf7d8、f08d4867、0b52cf89 的本地安装、目录和商店改动对应。
  头文件与上游 ExtensionService 的共同词串为禁止复制、赋值的惯用声明。
* guest：pen_guest_directory.h 仅接受内存文件系统，创建项目专用的随机访客目录并按作用域释放。
* quota、ephemeral、request-tests：针对本地非云同步配额、访客记录隔离与旧句柄、扩展请求重入和
  取消编写的三个单测。只覆盖测试源码本身；不包含 GTest、Chromium 存储实现和生成的 schema。
* runner：三个 run_pen_*_tests.py 的本项目宿主编译、对象选择、临时目录与执行编排。
  与 chrome/test 中脚本重合处是 argparse 入口。调用或编译到的第三方源码不在声明内。

## mixed

保留原 BSD 文件头，仅在列出的位置标注 Pb 原创增量，不给整份文件添加双授权 SPDX 或 REUSE 映射。

* 权限提示：警告条目、总量限制和笔屏提示框布局。访客存储：删除时清空共享记录、不让旧句柄复活。
  浏览器客户端：逻辑标签身份的发布及去重。额外 API：项目选择的开放范围。标签 API：异步请求归属复核。
  不覆盖 Chromium 的 ValueStore、Feature、WebContentsObserver、tabs 参数或其公共接口。
* 面板、清理、偏好、渲染回执与退出夹具：仅限标明的本地场景矩阵和断言。main 标签不是整个 main；
  所有 .inc、运行时抽取的生产方法、模拟的上游接口及测试输入均排除。
* 键盘：边缘触点、菜单、反向拖柄和放大镜用例及三个几何输出字段。PenChat 布局和生产方法均排除。
* 更新：仅限所列目录边界、取消、通道、访客清理和异常去重测试，以及请求队列的 Add / Take；
  不含 XmlParser、传输适配、Retry-After、GTest 或其他第三方代码。

## held

10 份接口声明、Content 转发层和同步存储适配保留原文。未将接口签名或以已有 API 组合的代码
认定为 Pb 独占实现。此次无文件命中上一批引擎许可 profile 的固定 source_files，不修改历史 profile。
