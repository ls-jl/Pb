# Chromium 采集、编解码与驱动适配目标

更新日期：2026-10-19。此目标扩展此前完整浏览器适配，不以最小 Content 壳、
单个硬件探针或编译成功替代最终浏览器验收。持续目标已重新设置为 active。

本文件中的“当前事实”和“尚未”保留目标建立时的基线。后续实现及精确验收范围见
[原生采集授权](CHROMIUM_CAPTURE_AUTHORITY_STATUS.md)、
[原生 H.264 编码](CHROMIUM_NATIVE_VEA_STATUS.md)、
[HEVC 浏览器](CHROMIUM_HEVC_BROWSER_STATUS.md)、
[独立 HEVC WebRTC](CHROMIUM_HEVC_RTC_STATUS.md) 与
[HEVC 显示顺序](CHROMIUM_HEVC_POC_STATUS.md)。这些分项记录不代表完整目标或公开交付通过。

## 源码与参考路径

| 用途 | 已核实路径及基线 |
| --- | --- |
| 浏览器主项目 | `/home/ls-jl/dictpen/miniapp-projects/web_browser` |
| 指定 Linux 内核 | `/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`，Git `acdf68dc443a7c9a68be769abc6cf4d85617f283` |
| 旧内核构建输出，仅作参考 | `/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160`，不可继续沿用其中旧绝对路径 |
| 摄像头参考工程 | `/home/ls-jl/dictpen/miniapp-projects/Camera` |
| 录音参考工程 | `/home/ls-jl/dictpen/miniapp-projects/recorder` |
| 新构建和测试产物 | `/srv/wpe-build`，默认编译6任务、链接1任务 |

指定内核不是 Android SDK 内核树；其 Android-common 血缘或 CONFIG_ANDROID
仍须如实记录。原内核及两个参考工程只读，不原地修改，不清其改动和产物。
Camera 尚无可用 HEAD，recorder 不是 Git 仓库，不能杜撰 revision。

首次参考文件 SHA256：

| 文件，相对参考工程 | SHA256 |
| --- | --- |
| Camera `jsapi/src/capture.cpp` | `561a919bdb621c07bb5cb55171376af72c480ea30936092619dedd960327ac4c` |
| Camera `jsapi/src/codec.cpp` | `4385b0fbe6a0cbb399f445fc2a3549c3f68abde1c1af8e4603da2b553146b44a` |
| Camera `jsapi/src/hardware_activation.cpp` | `4b24df2150b7de144d2c07e9e403c561a1e2ff59a84782ca49e4c8d18671c99f` |
| recorder `jsapi/src/media.cpp` | `c8b41873c56679c33c5ae48fbcaca8a5d154ac576d9fa57eed67b670473c9344` |
| recorder `jsapi/src/paths.h` | `229de67ac01b31e1bcf1da2dd44e298bfe0f30756b63dd014bcd881711bd53b8` |
| recorder `jsapi/src/mixer.cpp` | `5336543ec49e827d8c73ae1e93b66e29dc463229c08355c4d5937fdcd9cc8927` |

这些哈希用于定位参考实现，不赋予复制/再许可权。公开交付前必须逐文件确认来源、
权利和依赖授权，不能把旁边有一个 OpenH264 许可证视为整个 Camera 工程的许可。

## 当前事实与目标变化

- Camera 的 `capture.cpp` 使用 V4L2 单/多平面、mmap、QBUF/DQBUF 和显式释放；
  默认偏好 video30/video29 只是该工程的设备经验，不能硬编码为浏览器通用规则。
- Camera 的 `codec.cpp` 目前明确初始化 AVC 编码/解码；未找到其 HEVC 编码验收。
  `hardware_activation.cpp` 包含换装 rk_vcodec 的事务，不能直接照搬为自动卸载
  任意系统驱动的策略，也不能仅凭内核版本判断匹配。
- recorder 使用 ALSA、固件 capture 路由和系统 speaker/Master。参考其设备探测、
  路由和生命周期，不把系统 ffmpeg、固定增益或全局 mixer 修改盲目带入浏览器。
- 浏览器现有 `chromium/media/pen_mpp.*` 只承诺 H.264 8-bit progressive NV12 解码；
  H.265、硬件编码及真实采集尚未完成，不能用 H.264 播放结果替代。
- 旧 `0180-pen-deny-local-capture.patch`、启动参数和权限回调仍然拒绝采集。
  新目标改为**按网页来源明确授权后允许采集**；此前 receive-only 是历史验收范围，
  不是新目标的完成条件。实现权限和设备生命周期前不直接删除安全门控。
- Mali 负责图形合成/WebGL；MPP/VPU 负责实际视频编解码，分别报告真实工作路径。

## 分阶段实施

1. **能力与授权清单**：读取每台设备的 SoC/DT、内核 Build ID/config、模块、
   V4L2/media topology、ALSA PCM、MPP 支持项和占用；先不 STREAMON、录音或换模块。
   建立来源/revision/patch/config/toolchain/ELF/许可证清单，先排除不明二进制。
2. **原生采集与权限**：接入 Chromium 原生设备枚举、V4L2 和 AudioManager/ALSA，
   不以 JS value setter、MiniApp 截图或 ffmpeg 子进程伪装 getUserMedia。
   增加来源可识别的原生授权/拒绝 UI、使用中提示、停止和撤销；遵守安全上下文、
   iframe 权限策略与原生 frame/session 身份。Guest 不持久保存授权。
   Home、权限撤销、目标销毁和采集异常必须关闭本次 tracks/FD/PCM 并恢复自有路由。
   不抢系统相机、不关闭其他录音程序、不静默后台采集。
3. **MPP 编解码**：保留现有解码租约/背压，先实现硬件支持探测，再扩展 H.264、
   H.265 解码与编码接口及 Chromium 适配。分别验证 HTML/MSE、WebCodecs、
   MediaRecorder 和上游实际支持的 WebRTC 收发路径；不伪报 HEVC WebRTC 协商。
   区分 Annex-B/容器、profile/level、位深、色彩、stride、时间戳、EOS/reset。
   硬件没有某项能力时明确报告不支持或已验证的软件路径，不标成 GPU 硬编解码。
4. **驱动与多机型构建**：完成已有 Mali 资源生命周期修复，审计 rk_vcodec、
   RKVENC/RKVDEC、RGA、ISP/CIF/sensor、音频及 DT 依赖。只对必要变更产出真实
   源码 patch/config fragment；每项写明干净基线、顺序、原因、依赖和回滚。
   对未改动的驱动也记录来源/config，不制造空 patch 冒充适配。
5. **浏览器集成回归**：保留完整 UI、IME、Profile/Cookie、四方向、hole、
   scoped Mali、系统音量、72/73/74/75及首帧 ready。新增采集不得破坏原远端媒体。
6. **公开交付门禁**：通过真实浏览器和双机型测试、资源/性能/安全/许可审核后，
   才生成可公开的源码、补丁、构建说明和对应包；开发包不等同公开发布通过。

## “尽量通用 KO”的实际交付边界

优先复用已启用的系统驱动；区分 builtin、模块已加载、DT 禁用、资源缺失和硬件不存在。
交付按匹配 ABI/config/DT 构建的变体和同一套能力探测，不承诺单一 KO 跨全部厂商内核。
核对架构、vermagic、SMP/PREEMPT/MODVERSIONS、符号/CRC、相关结构布局、编译器、
时钟、电源、OPP、IOMMU和固件。缺少证明时拒绝加载，不 force-insmod、改引用计数、
操作未知寄存器或无条件重新绑定驱动。已在使用的系统模块绝不能当成本次模块卸载。

已有8个 g17 patch 仍是 source-only 候选；持续 regulator 释放失败、模块退出与
实际内核 ABI 门禁未过，不能把它们打成通用 KO。新目标不自动解除现有
`existing-device-only` 限制。后续只在匹配证据和修复验收通过后推进安全启用。
外部模块所需配置/构建信息和 Module.symvers 条件见
[Linux 5.10 外部模块构建说明](https://www.kernel.org/doc/html/v5.10/kbuild/modules.html)。

## 合规与可重现交付

- 每个修改文件保留原版权/SPDX，GPL 内核改动随对应源码、配置和可重放构建交付，
  不把仓库 MIT 或 syscall-note 扩展到所有驱动。
- MPP 等依赖按锁定版本逐文件审计；上游的
  [许可目录](https://github.com/rockchip-linux/mpp/tree/develop/LICENSES)
  不是所有来源不明厂商库的授权证明。排除争议 libv4l-rkmpp 实现。
- Mali 内核开源与用户态二进制授权分开。核对实际分发文件附带的 EULA、来源和条款，
  不因 KO 开源就宣称 libmali 开源；参考
  [Arm 用户态驱动说明](https://developer.arm.com/Downloads/-/Mali%20GPUs%20User-Space%20Binary%20Drivers)。
- 软件分发许可、固件/ISP tuning 授权及 H.264/H.265 专利风险分别登记；对 Apache
  专利条款的范围按[原文](https://github.com/rockchip-linux/mpp/blob/develop/LICENSES/Apache-2.0)
  核对，不把它等同所有第三方编解码专利许可。法域/发行方式相关问题不得作无条件保证。
- manifest 绑定源码、overlay、patch、工具链、实际参数、依赖、许可证和全部 ELF；
  源码产物、公开 CPU 包及 GPU 许可材料保持可审计。未经证明可分发的组件不上传公开仓库。
  无沙箱开发例外继续仅限开发，正式发布安全门禁不因此豁免。

## 验收与当前状态

先测试真实状态机和故障路径：授权前不打开采集设备、取消/超时/旧 frame 回复、
占用与断开、SYN/输入仲裁、camera/PCM 资源释放、编码背压与 flush、fence/DPB 生命周期、
驱动 probe/unwind/unload；独立 native 模块运行 ASan/UBSan。

ARM64 双 SKU 分别验证四方向、CPU/Mali、camera/mic、H.264/H.265实际能力、
本地录制/回放及独立主机 WebRTC 收发/音画同步，记录不支持项和错误。实验只用
独立 app8450/Profile、明确授权的有时限本地采集，不上传用户影像/声音，不进云游戏或抖音。
正常退出和失败都核对进程、plane、FD、PCM、模块所有权与 MiniApp 恢复。
还须满足原完整浏览器 UI/数据/IME/性能要求，未实测或离线机型不算完成。

本次仅完成目标设置、参考源码初读与路径/哈希登记；**尚未启用浏览器采集、实现
新编码器、部署新 KO 或通过公开发布审核**。MEB 在线，Y07 本次未在线；手机不部署。

后续第一批见 `CHROMIUM_MEDIA_DISCOVERY_STATUS.md`：只查询诊断程序、8项真实源码
ASan/UBSan测试及 MEB 实际元数据确认了多平面/stepwise 后端缺口，以及当前未暴露
RKVENC 的状态；这些证据不等同已完成采集或编码。小米6仍按手机排除部署。

随后 `CHROMIUM_NATIVE_CAPTURE_SMOKE_STATUS.md` 增加了 MEB 实际相机出帧与
限时 PDM/ALSA 采集、路由恢复证据。它只证明原生硬件链路前提，不替代浏览器
权限、多平面后端、音频通道路由、编码及第二机型的验收。
