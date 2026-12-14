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
