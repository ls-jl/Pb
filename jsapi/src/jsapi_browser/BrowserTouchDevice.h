// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
