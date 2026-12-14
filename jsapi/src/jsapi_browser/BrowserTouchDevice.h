// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#pragma once
#include <string>
namespace browser { namespace display {
struct TouchCalibration { int width=0,height=0,rotation=-1,x=0,y=0; };
struct TouchDeviceResult { std::string path,source,error; };
struct TouchDiscoveryRoots {
    std::string dev="/dev/input",sys="/sys/class/input",platform="/sys/devices/platform";
    std::string proc="/proc",drm="/sys/kernel/debug/dri";
};
// Missing configured nodes may use a unique integrated direct/Type-B device
// actually opened by the active panel's DRM master. Never scan/select first.
TouchDeviceResult resolveTouchDevice(const std::string& configured,const TouchCalibration&,
    const std::string& drmDevice,const TouchDiscoveryRoots& roots=TouchDiscoveryRoots());
} }
