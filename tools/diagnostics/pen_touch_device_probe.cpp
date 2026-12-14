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
// Read-only device-selection probe; no grab, event write or configuration change.
#include "../../jsapi/src/jsapi_browser/BrowserTouchDevice.h"
#include <cstdlib>
#include <iostream>
#include <string>
int main(int argc,char** argv) {
    if(argc!=8)return 2;
    browser::display::TouchCalibration value;
    int* fields[]={&value.width,&value.height,&value.rotation,&value.x,&value.y};
    for(int i=0;i<5;++i) {
        char* end=nullptr;const long number=std::strtol(argv[i+2],&end,10);
        if(!end || *end || number < -4096 || number > 4096)return 2;
        *fields[i]=static_cast<int>(number);
    }
    const auto selected=browser::display::resolveTouchDevice(argv[1],value,argv[7]);
    std::cout<<"source="<<selected.source<<"\nerror="<<selected.error<<"\npath="<<selected.path<<"\n";
    return selected.path.empty()?1:0;
}
