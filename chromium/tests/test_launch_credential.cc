// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
    assert(browser::shouldStartBetaDiagnostics(true,true,"","open"));
    assert(browser::shouldStartBetaDiagnostics(true,true,"","start"));
    for(const auto& epoch:{"off","invalid","0123456789abcdef0123456789abcdef"})
        assert(!browser::shouldStartBetaDiagnostics(true,true,epoch,"open"));
    for(const auto& operation:{"status","disable","end","enable"})
        assert(!browser::shouldStartBetaDiagnostics(true,true,"",operation));
    assert(!browser::shouldStartBetaDiagnostics(false,true,"","open"));
    assert(!browser::shouldStartBetaDiagnostics(true,false,"","open"));
}
