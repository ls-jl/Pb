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
#include <cstdint>
#include "../../jsapi/src/jsapi_browser/BrowserLaunchDiagnostics.h"
#include <cassert>
#include <cstdlib>

int main() {
    char temp[]="/tmp/pen-credential-fixture-XXXXXX";
    const std::string dir=mkdtemp(temp),file=dir+"/browser-log-upload.json",other=dir+"/other";
    int fd=open(other.c_str(),O_CREAT|O_EXCL|O_WRONLY,0600);
    assert(fd>=0 && write(fd,"test",4)==4 && !fchmod(fd,0644) && !close(fd));
    assert(!browser::secureLaunchCredential(dir));
    assert(!symlink(other.c_str(),file.c_str()) && !browser::secureLaunchCredential(dir));
    struct stat st{};assert(!stat(other.c_str(),&st) && (st.st_mode&0777)==0644);
    assert(!unlink(file.c_str()) && !link(other.c_str(),file.c_str()) && !browser::secureLaunchCredential(dir));
    assert(!unlink(other.c_str()) && browser::secureLaunchCredential(dir));
    assert(!stat(file.c_str(),&st) && (st.st_mode&0777)==0600);
    std::string contents;
    assert(browser::secureLaunchCredential(dir,&contents) && contents=="test");
    assert(!chmod(file.c_str(),0666) && !browser::secureLaunchCredential(dir));
    assert(!unlink(file.c_str()) && !rmdir(dir.c_str()));
}
