# 胶囊实现署名及许可纠正

2026-12-14，依据所有者对开发来源的说明和明确要求，仅处理 pen_capsule.h 与 capsule_test.cc。
两者在ea2b8a00同时新增，本地HTML交互原型随后迁移为Views使用的状态机和几何函数。
原型的96px收起距离、30%松手阈值、4px上移及(.22,1,.36,1)缓动参数与初版实现对应。
本地原型的Lucide、示例照片和旧图标均不是这两份C++算法/测试的移植来源。

将原模板Chromium Authors署名纠正为ls-jl，并标记项目既定双授权及Mali链接例外入口。
只修改前3行，函数、常量、布局及测试断言完全未变。精确文件与代码主体摘要见
[capsule-origin-20261214.json](capsule-origin-20261214.json)。

范围不包含pen_chrome_controls.cc、pen_window*、pen_ui_geometry.h、ScreenSafety、
Chromium Views库或任何外部素材。这些依赖及集成代码继续按各自许可和来源记录处理。
不因为使用标准库、Views接口或常规贝塞尔公式，倒推出整个调用者来自Chromium。

这是当前源码的署名与许可纠正，不撤销旧副本已取得的BSD权利，不回写历史审计、ELF、
AMR或6154353a源码材料。剩余10项继续保留现有BSD，不自动扩大作者单独授权。
后续正文修改会使本次精确哈希不匹配，应重新核对，不把本记录扩为永久无条件白名单。

旧engine-metadata-d309-legal121.json及全部旧ELF/AMR对应关系保留；新增
engine-metadata-d309-capsule-origin.json只更新胶囊头文件摘要，其他映射不变。
下次打包须重建并重新生成来源绑定，不能给旧引擎手改清单套用新声明。
