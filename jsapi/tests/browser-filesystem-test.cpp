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
#include "BrowserFilesystem.h"

#include <cassert>
#include <cstdlib>
#include <fstream>
#include <limits.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

int main()
{
    const char* temporaryBase = std::getenv("TMPDIR");
    if (!temporaryBase || !temporaryBase[0])
        temporaryBase = "/tmp";
    char resolvedBase[PATH_MAX];
    assert(realpath(temporaryBase, resolvedBase));
    std::string rootPattern = std::string(resolvedBase) + "/wpe-jsapi-fs-XXXXXX";
    std::vector<char> rootTemplate(rootPattern.begin(), rootPattern.end());
    rootTemplate.push_back('\0');
    char* root = mkdtemp(rootTemplate.data());
    assert(root);
    assert(chmod(root, 0751) == 0);

    std::string leaf = std::string(root) + "/browser/keyboard";
    std::string error;
    assert(browser::filesystem::ensureDirectoryTree(leaf, 0700, &error));

    struct stat status;
    assert(lstat(root, &status) == 0);
    assert((status.st_mode & 0777) == 0751);
    assert(lstat(leaf.c_str(), &status) == 0);
    assert((status.st_mode & 0777) == 0700);

    std::string link = std::string(root) + "/link";
    assert(symlink("/tmp", link.c_str()) == 0);
    assert(!browser::filesystem::ensureDirectoryTree(link + "/child", 0700, &error));

    std::string browserRoot = std::string(root) + "/browser";
    assert(browser::filesystem::readDisplayMode(browserRoot) == "native");
    assert(browser::filesystem::writeDisplayMode(browserRoot, "rotate90", &error));
    assert(browser::filesystem::readDisplayMode(browserRoot) == "rotate90");
    assert(lstat((browserRoot + "/display-mode").c_str(), &status) == 0);
    assert((status.st_mode & 0777) == 0600);
    assert(!browser::filesystem::writeDisplayMode(browserRoot, "rotate45", &error));
    assert(browser::filesystem::readDisplayMode(browserRoot) == "rotate90");

    {
        std::ofstream invalid((browserRoot + "/display-mode").c_str(),
            std::ios::out | std::ios::trunc);
        invalid << "invalid\n";
    }
    assert(browser::filesystem::readDisplayMode(browserRoot) == "native");

    unlink(link.c_str());
    unlink((browserRoot + "/display-mode").c_str());
    rmdir(leaf.c_str());
    rmdir((std::string(root) + "/browser").c_str());
    rmdir(root);
    return 0;
}
