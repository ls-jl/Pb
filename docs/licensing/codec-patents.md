# Pb 音视频编解码专利核查

核查日期：2026-12-13。范围：可单独下载的 ARM64 浏览器 AMR，不销售词典笔、不经营视频分发服务的情形。
若有预装、商业授权、捆绑销售、境外分发或自营转码服务，须分别核对。本文记录证据与待确认项，不是授权证书。

## 实际交付路径

[本包机器核验记录](codec-scope-ae73728f.json)可在仓库根复核：

```sh
python3 -B scripts/audit_codec_scope.py "$AMR" "$CHROMIUM_SRC/third_party/ffmpeg"
```

工具只读本地文件，针对带 direct MPP 和编码库的普通包。逐项比较实际引擎与两份 MPP
库字节、清单、引擎构建的 FFmpeg 证据、受固定哈希约束的 config_components.h 与
codec_list.c。结果仅适用于对应 SHA256，既非发布签名也不取代完整构建验证。
FFmpeg 注册 15 个解码器，包括 H.264、AAC、MP3，无 HEVC 解码器，无编码器。
这不代表整个应用没有编码器：OpenH264、WebRTC 和 MPP 不受这张 FFmpeg 注册表控制。

[上一次独立重建及对象映射](intermediates-3e75a927.md)是代码证据，另核对
1.2.1 普通包 SHA256 `ae73728ffc969d5aee4747930a00882a271cb971ffdc31ffb6c5b03c5a28d2e5`
的 runtime 清单：引擎未剥离 SHA256 `103ea224612b478405b00b227e124732cd13ac7c2fdec8277901a79787c2ba23`，
`mpp_backend=direct`，带 MPP 编码输入，`mpp_hevc=false`。
[构建参数](../../chromium/args.gn)的 proprietary_codecs 和 Chrome branding 是功能开关，不是许可。
区分直接对象、静态库抽取成员和网站实际能够调用的功能。下列资料不说明每个对象都在运行，也不证明任何特定专利有效或被实施。

| 优先级 | 证据 | 需要解决的问题 |
|---|---|---|
| 高：AVC/H.264 | FFmpeg h264dec；OpenH264 的编码器及源码对象；[MPP 解码](../../chromium/media/pen_mpp.cc)与[编码](../../chromium/encoder/pen_mpp_encoder.cc) | 分别核对软件解码、WebRTC 编码与调用已售硬件。关闭 GPU 合成不能去掉这些实现。 |
| 高：AAC | FFmpeg aacdec、aacdec_float、aacps、aacsbr 等 | 按随应用交付的解码功能询问，不要套用仅分发音频内容的条款。对象名不能单独证明支持所有 AAC Profile。 |
| 有条件：HEVC/H.265 | 普通包关闭 MPP HEVC；存在 H.265 码流转换与 MPP HEVC Main 分支 | 不宣称已提供 HEVC 播放，也不称安装包完全无 HEVC 代码。询问不可用分支如何认定。 |
| 开放实现 | libvpx、libaom、dav1d、libopus 均有实际抽取成员；另有 WebRTC 编解码封装 | 保存各自授权文本，复核授予人、必要权利要求、互惠及终止条款；区分应用与 OEM 硬件。 |
| 较低：MP3 | FFmpeg mpegaudiodec 与 MP3 解封装 | 记录历史许可计划的范围，不把计划结束推定为所有国家、所有实现均无专利。 |

## 许可依据和边界

- [中国专利法第十一条及第四十二条](https://www.cnipa.gov.cn/art/2020/11/23/art_97_155167.html)涉及生产经营目的、实施行为和期限。免费、开源、称作项目均不能单独决定结论。按制造、分发和使用地核实专利族、有效状态、相关权利要求与实际行为。AGPL、作者另行授权、Mali 链接例外均不能替未授权的第三方授予编解码专利。
- [Via LA AVC](https://www.via-la.com/licensing-programs/avc-h-264/)有按年计量、特定类别前十万单位零费率及关联实体限制。不是无合同自动豁免，不能直接等同于下载量。[Cisco FAQ](https://www.openh264.org/faq.html)区分 Cisco 分发的二进制与自行从源码构建。Pb 的 OpenH264 属后者；即使另换二进制，也要单独看 FFmpeg 和 MPP。
- [Via LA AAC](https://www.via-la.com/licensing-programs/aac/)区分终端编码器、解码器与已编码比特流。免费软件如何计量、采用哪些 Profile 及已有硬件授权是否覆盖，仍需书面答复。
- [HEVC Advance FAQ](https://accessadvance.com/faq/)提到下载软件及例外；[VCL Advance](https://accessadvance.com/licensing-programs/vcl-advance/)承接原 Via LA HEVC/VVC 计划。分别核实适用范围，不将两个计划视为自动互相覆盖。
- [WebM 授权](https://www.webmproject.org/license/additional/)和 [VP8 码流授权](https://www.webmproject.org/license/bitstream/)有特定授予范围。[AOMedia 1.0](https://aomedia.org/license/patent-license/)涉及必要权利要求、互惠、文本随附和终止；源码交付还应按 1.2.1 核对实现根目录。保留 libvpx、libaom 的 PATENTS 和 dav1d 的 doc/PATENTS。另有 Sisvel [VP9](https://www.sisvel.com/licensing-programmes/audio-and-video-coding-decoding/video-coding-platform/) 与 [AV1](https://www.sisvel.com/licensing-programmes/audio-and-video-coding-decoding/video-coding-platform-av1/)计划；存在计划不等于独立浏览器应付费。
- [Opus 授权及披露](https://opus-codec.org/license/)与 [Vectis 计划声明](https://www.vectis.com/media/vectis-ip-launches-patent-pool-for-the-opus-codec)分开看。后者宣布面向硬件而非独立应用，预装或捆绑时复核。保留 COPYING 及 LICENSE_PLEASE_READ.txt。
- [Fraunhofer IIS](https://www.iis.fraunhofer.de/en/ff/amm/consumer-electronics/mp3.html)说明的是特定 Technicolor/Fraunhofer MP3 计划在 2017 年终止，不是对所有实现的保证。

## 优先取得的书面答复

### P1：独立软件

AVC 官网的前十万单位档位针对列明的产品分类，关联集团仅一个法律实体可用。
不把视频运营方的内容计费档套给浏览器。按 [Cisco 二进制条款第 1 至 4 项](https://www.openh264.org/BINARY_LICENSE.txt)，
不能把自行构建或预先合入 AMR 的模块改名来获得代付；另行采用 Cisco 模块还须满足单独下载、
用户控制及声明展示条件。当前版本不作 Cisco 代付声明。

[AAC FAQ](https://www.via-la.com/licensing-programs/aac/) 的初始费用、PC 软件、申报、
声道及试用问答需合并阅读：一般新签一次性初始费为 15,000 美元；员工不超过 15 人且年
总收入低于 100 万美元的小实体为 1,000 美元。不是年度最低费，也不是免后续费用。
个人身份、免费分发是否适用均待确认；PC 软件分类需另获批准，30 天试用条款面向已获许可方。
按[单位费率表](https://www.via-la.com/aac-license-fees-structures/)不能直接以下载数估算。
不要按设备扬声器数量推断声道分类，须区分解码后仅下混和实际多声道输出能力。

### P2：设备和软件组合

本包 MPP 为 [Rockchip MPP b29e4b79](https://github.com/rockchip-linux/mpp/tree/b29e4b798d28a5d0709bff87479d17f247645bc8)。
仅对适用 [Apache 2.0 第 3 条](../../chromium/licenses/mpp-Apache-2.0.txt)的部分，贡献者的专利授予
限定于其可许可且贡献本身或与提交时作品组合必然实施的权利要求。不能推导覆盖所有标准必要专利。
其他 Rockchip 固件的许可文件不能作为该 MPP 的授权凭证。硬件可能已获许可不等于软件未获许可，
也不等于自带 FFmpeg 和 OpenH264 已获覆盖。按具体产品、许可方和地区分别留证。

### 待询证

见[可发送的分项询证稿](codec-inquiries.md)。以下未取得书面确认，不作已签约或无须许可的声明。

1. 向 AVC、AAC 计划分别给出发布主体、地区、预计每年新增设备与重复更新、免费独立 AMR、非预装、是否收费或有广告。询问是否要签约、计量单位、免费档、申报以及适用的最终用户告知文本。不要凭零费率先写“已获许可”。
2. 向设备或芯片供应方询问指定 SKU 的编解码授权是否涵盖后装应用使用硬件、随包 MPP 和自带软件实现。保存书面覆盖范围；不能用 ARM 图形驱动 EULA 替代。
3. 对公开镜像、二次分发及修改后的独立构建单独评估。若条款要求限制下游权利，先复核与 [AGPL 第 11、12 条](../../LICENSE)的相容性，不通过首次启动条款把分发方义务转给用户。
4. 若需不带特定实现的版本，另做编译配置，复查实际对象、归档抽取、运行库与媒体能力。隐藏设置、禁用硬解或改文件名均不是移除实现。此轮未裁减功能、未申请授权、未发布。
