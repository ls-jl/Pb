# 编解码授权询证稿（未发送）

分别发给对应许可方；填实方括号字段，未知则写 unknown。仅提供公开技术说明和汇总量，
无需用户日志、终端标识、密钥或未公开的源码。按[实际构建](codec-scope-ae73728f.json)更新。
只有范围明确的书面答复或有效合同才能作为对应结论的依据，不能把单一专利池答复外推至池外。

## P1 共用背景

Subject: Licensing classification of a free standalone browser for ARM64 Linux

I maintain Pb, a separately downloadable browser for existing ARM64 Linux dictionary devices.
This enquiry concerns distribution of the application, not hardware sales or a video service.
The browser can play third-party web media and supports WebRTC. Please assess the application
binary separately from publication of source code and independent downstream builds.

Publisher and jurisdiction: [individual/entity, location]. Territories: [list].
Price, ads, donations, paid licensing and preinstallation: [actual arrangements].
Annual estimated new installations / upgrades / reinstalls: [separate figures or unknown].
Please identify the applicable agreement, territory, reporting unit, notice text and any
signature, reporting or payment obligations, including if no fee per unit is due.
Can an individual participate, and how should repeat downloads be counted without tracking users?

### 仅向 [Via LA AVC](https://www.via-la.com/licensing-programs/avc-h-264/) 追加

We compile the FFmpeg H.264 decoder and OpenH264 encoder from source. We do not rely on
Cisco's separately distributed binary. On supported devices the application can also use
the Rockchip hardware codec through a bundled MPP library. Which category and annual
allowance, if any, apply? Are alternative software and hardware paths counted together?
Does your answer depend on whether the device manufacturer already licenses AVC?

### 仅向 [Via LA AAC](https://www.via-la.com/licensing-programs/aac/) 追加

Our bundled FFmpeg build registers an AAC decoder but no AAC encoder. Please distinguish
AAC-LC, HE-AAC and any other profiles for which evidence of actual capability is needed.
What determines stereo versus multichannel classification for browser playback?
Is free distribution to existing devices covered by any exception or software category?
If an agreement is needed, please confirm initial fees, small-entity eligibility,
whether an alternative regional schedule applies and reporting of zero-price copies.

## P2 发给原厂或芯片供应方

请按 [设备型号、SoC、销售区域、固件版本] 分别确认：该设备的 AVC 编解码及 HEVC 解码许可，
是否覆盖用户自行安装的第三方浏览器调用其硬件？应用随附自行编译的 Rockchip MPP，
而非只调用原厂系统库，这是否影响覆盖范围？是否有可引用的授权范围说明、排除项、
最终用户声明要求和有效期限？请区分硬件调用与应用自带软件编解码器。

### 向 [Access Advance](https://accessadvance.com/faq/) 追加

The application does not enable its MPP HEVC path and does not register an FFmpeg HEVC decoder.
The bundled library includes HEVC-related code, and the browser includes bitstream handling.
Please distinguish this build from one enabling playback via existing hardware. Does any
downloadable software exception apply to either case under HEVC Advance or VCL Advance?
Please specify which programme and conditions your response covers.

## 回执记录

按实际回复分别留存：主体、计划、日期、适用地区、AMR SHA256、设备范围、软件或硬件路径、
许可是否需要、计量与费用、告知义务、再分发限制、证据位置及复审条件。合同与私人通信不提交到公开仓库。
