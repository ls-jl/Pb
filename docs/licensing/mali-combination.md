# Mali 用户态驱动与 Pb 的组合审计

**2026-12-13 结论：暂不按 AGPL 路径分发这份 GPU AMR。** 驱动及已知通知与固定输入一致，但适用产品、用途和组合授权尚未证实。不能从「允许有条件再分发」推出「允许按 AGPL 分发组合」。这是针对该包的风险判断，不是对所有动态链接的法律定性。

对象：`8001237796221269.1_2_1.amr`，1.2.1，源码 `07dbb437`，SHA-256 `87d057a5e485bab97bf9451a7979d40b1c5803c4c3d6c9c77ce7f700961ccc25`。下文源码行号取该提交，包内路径相对 `assets/browser-runtime/`。[证据及哈希](mali-combination.json)对应旧包，不代表当前工作树、设备实测或新版验收。清单为 `gpu-private`、`packaged_mali=true`、`release_accepted=false`；配套 `third-party-source-index.json` 也要求复核组合。

## ARM 授权逐项核对

依据 [ARM LES-PRE-20769 原件](../../licenses/mali/END_USER_LICENCE_AGREEMENT.txt)（SP 1.0，2015-11-25；[固定上游全文](https://raw.githubusercontent.com/JeffyCN/mirrors/bf621d15f009509557d6b28f81427651695cac20/END_USER_LICENCE_AGREEMENT.txt)）。[上游版权清单](https://raw.githubusercontent.com/JeffyCN/mirrors/bf621d15f009509557d6b28f81427651695cac20/debian/copyright)将 `lib/* data/*` 列为 CLOSED；工具等的 GPL-2+ 不延伸到驱动。此 EULA 也不是包内 5 个内核模块的许可。

| 条款（本地原件行号） | 条件与本包状态 |
|---|---|
| 前言、定义、§1.1(i)（7–36） | 安装、使用或复制表示接受；许可非独占、不可转让、可撤销。使用、复制仅为运行、设计或开发专用于 ARM 授权制造的 Mali 产品的 Applications。**待证**：主体接受、目标型号授权链及应用用途；型号名、探测成功、能回退 CPU 均不能单独证明。 |
| §1.1(ii)（38–40） | 受 §1.2 约束，可分发完整 Software，或随符合定义的 Applications 一并或集成分发全部或部分。**有条件**：本包带一个完整原样 ELF，不等于已证明是定义中的全部 Software（还可能含数据、固件、文档）；随应用路径仍需证明上述资格。未见普遍修改、再许可或驱动源码授权。 |
| §1.2(i)–(iii)、§2 通知（42–48、61–68） | **已核**：23,511,808 字节的 `gpu/mali/lib/libmali.so.1` 与[固定 g29p1 输入](../../licenses/mali/source.json)同哈希；`share/licenses/mali/` 中 EULA、上游版权文件与原件逐字节一致，包根 `assets/pb-legal/texts/` 也有两份对应文本；`WRAPPERS-LICENSE.txt` 是 Pb 的 LICENSE。**未核**：供应链是否另附通知；不得用 ARM 或其许可方名称、标识、商标营销应用，须另查宣传渠道。 |
| §2 其余限制（52–59、70–87） | 可测试，但性能等结果不得被用于贬损或以 ARM 合理判断可能损害其声誉的方式使用。逆向、反编译、反汇编受限，保留适用法允许范围，欧洲提供的副本另有纠错限制。软件和 Output（含衍生结果）不得用于专利覆盖分析、规避其相关知识产权或指定专利修改、延续等。**未审实际行为**。 |
| §§3–8（89–194） | 无支持义务、按现状、限责及美国政府用户限制。违约可书面通知立即终止，也可提前 30 天书面无因终止；届时停用并销毁所有副本和相关材料，§§2–8 存续。英格兰法，变更须书面；按要求查报安装，审计须提前 7 天通知并预约；另有英、欧、美出口与制裁要求。**待核**：合同状态、审计响应及目的地、接收人、最终用途和必要许可。 |

## 谁加载了什么

逐项读取 ZIP 的 1,714 个成员，识别 90 个 ELF（含 5 个 `.ko`）。以下区分动态表事实与源码指定的加载路径；未运行目标程序。入口是原生 supervisor，包内唯一的 `.sh` 是 GPU launcher，不能拿诊断用 `run.sh` 推断本包。

- **直接依赖共 4 个。** `gpu/mali/lib/` 下的 `libEGL.so.1`、`libGLESv2.so.2`、`libgbm.so.1` 和 `libexec/pen-gpu-probe` 都有 `DT_NEEDED libmali.so.1`。[构建参数](../../chromium/mali_inputs.py#L93)与包内 `helper-build.json` 均显示强制保留依赖。前三个是[接口转接库](../../chromium/gpu/mali-api-wrapper.c)，[探针](../../chromium/runtime/pen-gpu-probe.c#L78)实际调用 GBM、EGL、GLES；[owner](../../chromium/runtime/pen-gpu-owner.cc#L700)为探针优先搜索 `gpu/mali/lib:lib` 并预加载兼容层，owner 本身不直接链接驱动。
- **浏览器分进程。** `pen_browser` 直接需要 `libgbm.so.1`，不是 `libmali.so.1`。[普通环境](../../chromium/runtime/pen-supervisor.cc#L968)用 `lib/`，该目录同名三库均无直接 Mali 依赖。[加速配置](../../chromium/runtime/pen-supervisor.cc#L1307)选 ANGLE/GLES；[launcher](../../chromium/runtime/gpu-launcher.sh#L10)仅接受 GPU 子进程，随包路径依次为运行时根、`gpu/mali/lib`、`lib`，预加载兼容层。故同一程序在此路径可经 GBM 转接库引入驱动。根目录无版本号的 ANGLE 两库不是上述转接库。
- **Weston 加速路径。** [supervisor](../../chromium/runtime/pen-supervisor.cc#L1218)为其预加载兼容层和驱动。Weston 主 ELF 无直接 Mali 依赖；[映射的 pen-backend](../../chromium/runtime/pen-supervisor.cc#L988) 需要 GBM，[GL 模式](../../chromium/platform/pen-backend.c#L1509)加载需要 EGL/GLES 的 `gl-renderer.so`。`drm-backend.so` 也需要 GBM，存在不等于本次启用。
- **同进程查符号。** [兼容层](../../chromium/gpu/mali-gbm-compat.c#L184)与 [pen-backend 的输出同步代码](../../chromium/platform/pen-output-fence.h#L26)都点名 `libmali.so.1`，以 [RTLD_NOLOAD](https://man7.org/linux/man-pages/man3/dlopen.3.html) 查已加载对象，再用 `dlsym` 取 GBM 或 EGL/GL 函数；这两处不是首次加载。兼容层另用 `RTLD_NEXT` 转发。没有直接依赖项不等于没有调用。

## AGPL 判断与处置

旧包打包提交 `07dbb437` 中根许可的 `AGPL-3.0-only OR LicenseRef-Pb-Alternative` 只适用于有权授权的 Pb 原创部分。未见覆盖本组合的独立书面授权，该版本未附平台例外。后续源码的 [Mali 链接例外](../../LICENSES/Pb-Mali-Linking-Exception-1.0.txt) 不改变旧包审查结论。以下依据 [GNU AGPLv3 原文](https://www.gnu.org/licenses/agpl-3.0.html)（[项目原件](../../LICENSES/AGPL-3.0-only.txt)，[OSI 全文](https://opensource.org/license/agpl-3.0)，[SPDX 版本](https://spdx.org/licenses/AGPL-3.0-only.html)）。

**不能仅按同介质汇编处理。** §5 允许分离、独立、非扩展且未组成更大程序的作品集合，集合也不得额外限制用户权利。通用接口、多进程和可替换实现值得考虑，但探针直链、专设转接库、同进程预加载及按名取符号说明存在专门配合；仅分目录、分进程或动态链接均不足以定性。须逐个程序复核。

**系统库未证实。** §1 要求同时满足：随特定系统主要组件（如内核或窗口系统）的通常包装提供但不属于该组件；且仅用于让作品配合该组件，或实现有公开源码实现的标准接口。自选固定版随应用交付不能证明第一项；EGL/GLES 名称不能替代 GBM、专用符号及实际用途的逐项论证。§6 对可分离系统库的处理不授予 ARM 分发权。

**若属同一受保护组合且不适用排除**，§§1、5(c)、6 要求整体按 AGPL 授权并依规定交付对应源码，可能包括专门依赖的共享库、接口和构建安装脚本；符合 §6 的用户产品交付条件时还须提供安装信息。配套材料证明了部分源码匹配，未证明能交付驱动对应源码或授予修改、再分发权。保留通知或限制宣传本身不必然冲突（§7）；不能以 EULA 的用途等限制约束接收人行使 AGPL 权利，也不能单方删除 ARM 条件（§§7、10）。不能同时履约则不传递该组合（§12）。未向他人传递的使用与交付有别（§§0、2）；若修改版支持远程网络交互，另核 §13 的显著免费源码提供义务。§13 的 GPLv3 组合许可不包括此专有驱动。

1. **优先核验独立 CPU 包。** 关闭 GPU、启动失败转 CPU 都未移除本包驱动。按 [cpu-clean 策略](../../chromium/runtime_policy.py#L148)另行审查成品无驱动、转接库、预加载链、探针、GPU launcher、模块或隐藏副本，并复查保留的通用图形依赖、源码和通知。本次无 CPU 成品结论。
2. **固件路径须另证。** 探针失败或[特定重试](../../chromium/runtime/pen-supervisor.cc#L1478)可转到[限定的 g13/r25 栈](../../chromium/runtime/pen-firmware-mali.h#L49)，要求 4 KiB 页和文件匹配，预加载系统库并保留 Pb 兼容层。现有 launcher 仍检查随包驱动，固件回退不是纯系统方案。未来须移除随包副本及强制依赖，核对固件自身许可、通常交付方式和接口证据，不能套用本包 EULA。
3. **保留 GPU 时**，可改用授权相容且可交付对应源码的实现；否则先补齐产品、供应链、使用及营销证据，取得所需权利人的书面权限并复核组合。Pb 单方授权不覆盖 ARM 或第三方。内核、Falcon/HaasUI 和其他交付审查仍独立进行。

## 复核

Linux 上运行 `python3 -B scripts/test_mali_combination.py`；历史实包用 `python3 -B scripts/audit_mali_combination.py AMR路径 配套目录`（需 Git、zstd、GNU readelf 及该提交）。只读比对 12 个 Mali 绑定文件、13 个关联文件、18 个源码样本、选定 SONAME 关系及两处按名查询标记，不验证全部对应源码、实际符号绑定或法律资格。
