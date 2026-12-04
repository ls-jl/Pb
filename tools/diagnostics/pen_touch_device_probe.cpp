// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
