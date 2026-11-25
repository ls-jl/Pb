/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#pragma once
#include <cstring>
#include <sys/stat.h>

inline int firmwareFixtureStat(const char* path, struct stat* out, bool different_alias = false) {
    const bool alias = !std::strcmp(path, "/verified/libfalcon.so");
    if (!alias && std::strcmp(path, "/usr/lib/libfalcon.so")) return -1;
    *out = {};
    out->st_mode = S_IFREG | 0755;
    out->st_dev = 7;
    out->st_ino = alias && different_alias ? 43 : 42;
    return 0;
}
