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
# Chromium BSD 快照追溯

以 2932eeac、上一批 held 中标为 snapshot 的 99 项为界。[逐文件记录](bsd-snapshots.json)
保留 Pb 引入提交、Git blob、改前 SHA256、可查的旧库起点和三种决定。旧版授权、历史审计和第三方条件不追溯更改。
这是项目来源审核，不是外部权利保证。

| 导入提交 | 范围 | 仅改 Pb 文件头 | 仅指定原创增量 | 保持原文 |
|---|---|---:|---:|---:|
| 964eaccc | 浏览器初始快照 | 19 | 10 | 12 |
| 47c59426 | Content、UI、服务 | 8 | 9 | 28 |
| 82ff1134 | 测试与诊断 | 1 | 0 | 12 |

## 如何复核

对照旧仓库 f6d34dd2 的 ls-tree 与 Pb 导入 blob。41 项同路径、40 项字节一致；
pen_window_menus.cc 只有原项目地址改为新仓库地址，不能据此改署名。旧库用 git log --diff-filter=A
追到新增提交，检查其父版的 chromium/embedder、chromium/tests、chromium/shared、jsapi/src、
wpe-drm 和 chromium/runtime。其余 58 项未取得同路径旧库提交，检查 Pb 导入前一版及其后变更，
不假定导入者就是作者。

按前次词序扫描规则对照固定 Chromium d3091a19 的 13866 份文件。包括当前版本、首次可查实现及旧库导入版。
额外比较 Content 媒体、Views 控件、WebApps、OSCrypt 等。接口签名、迭代器、文件标志等相同不能单独证明移植；
未命中也不证明原创。

## files：项目实现

- store：f494296 为独立浏览器引入 Profile、逻辑标签、导航、书签和访问记录。
  建表语句重合追到旧库 d74563c 的 wpe-drm/browser-profile-store.c，不含 SQLite 实现。
  4f99daf 的写队列关停预算测试直接使用项目数据库。
- prefs / ui：21de27d 的偏好、菜单、双语文案、胶囊及状态助手和 f494296 的笔屏几何。
  文案来自旧窗口；c3611f2 抽出的翻页偏移追到 21de27d 的两页六项菜单，非通用 Views 示例。
- exit：21de27d 的受控退出与会话文件；606e78a 的渲染回执发布及后来 d4fe7674 的呈现确认。
- dialog：87ed397 的弹窗状态、e0797dc 的采集提示；共同布局追到本项目早先的 WebDialog。
  不扩大到整份 WebDialog 或权限委托。
- camera：原生方向、控制器和偏移联合选择 Orange、Y02 镜像规则，不含相机驱动。
- ota：三段应用版本、AMR 与说明目录选择、分块续传检查点及 2 Mbit/s 同实体分源策略；
  核对 update_controller_test.cc 对应业务用例与 b72e7eff 等后续变更，不含 Chromium 网络实现。
- diagnostics：Pb 特有配置、授权代次、设备与服务器报告隔离的声明和对应单测。
  采集实现只列入 mixed，不因引用 gtest 而改动依赖本身。

## mixed：原 BSD 保留，仅指定位置内 Pb 原创增量双授权

原头不删，不使用文件级双授权 SPDX 或 REUSE 注解。symbols 指原文件的定义行和该行的 git blame 提交，
不是函数内每一行的作者认定。仅限所列位置的 Pb 原创业务增量，接口约定、签名、已有实现及第三方部分不变。
例如 pen_main.cc 只覆盖 21de27d 引入的退出码选择，不包括 Shell/ContentMain 入口。
其他限定点包括笔屏旋转、代理测试、键盘信箱、授权撤回、弹窗完成、延迟标签、扩展本地目录及访客释放、
诊断投递和 OTA 交接。原文与新增块分别由摘要固定，正文没有移动或重排。

## held：保留原 BSD

20 份扩展及访客适配、17 份测试夹具和运行脚本、7 份浏览器接口、5 份更新接口及目录解析、
3 份键盘接口。涉及上游扩展服务、接口声明、旧模板、PenChat 或提取式测试等边界，
未找到足够独立的授权范围。此分类不等于判定为 Chromium 原创。
