// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "miniapp-hole/session-directory.h"
#include <cassert>
#include <cstdlib>
#include <cstdio>
int main()
{
    char root[] = "/tmp/pen-probe-XXXXXX";
    assert(mkdtemp(root));
    const std::string prefix = std::string(root) + "/session-";
    const std::string base = prefix + "abc-123", directory = base + "/var", broker = std::string(root) + "/broker";
    assert(!mkdir(base.c_str(),0700) && !mkdir(directory.c_str(),0700));
    int fd = open(broker.c_str(),O_CREAT|O_EXCL|O_WRONLY,0600); assert(fd>=0);
    assert(write(fd,directory.data(),directory.size()) == static_cast<ssize_t>(directory.size())); close(fd);
    assert(penprobe::read_session_file(broker.c_str(),prefix) == directory);
    assert(!chmod(broker.c_str(),0644)); assert(penprobe::read_session_file(broker.c_str(),prefix).empty());
    assert(!chmod(broker.c_str(),0600));
    fd = open((directory+"/input-enabled").c_str(),O_CREAT|O_EXCL|O_WRONLY,0600); assert(fd>=0);
    assert(write(fd,"0",1)==1); close(fd);
    assert(penprobe::write_visible(directory,true));
    assert(!chmod(directory.c_str(),0755)); assert(!penprobe::write_visible(directory,false));
    assert(penprobe::read_session_file(broker.c_str(),prefix).empty());
    assert(!chmod(directory.c_str(),0700));
    assert(penprobe::write_visible(directory,false));
    const std::string link = std::string(root)+"/link";
    assert(!symlink(broker.c_str(),link.c_str()));
    assert(penprobe::read_session_file(link.c_str(),prefix).empty()); unlink(link.c_str());
    unlink((directory+"/input-enabled").c_str());
    assert(!symlink(broker.c_str(),(directory+"/input-enabled").c_str()));
    assert(!penprobe::write_visible(directory,true));
    unlink((directory+"/input-enabled").c_str()); unlink(broker.c_str());
    assert(!rmdir(directory.c_str()) && !rmdir(base.c_str()) && !rmdir(root));
    puts("Diagnostic session broker passed: path scope, private permissions and symlink refusal");
}
