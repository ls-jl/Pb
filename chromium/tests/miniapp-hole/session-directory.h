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
#ifndef PEN_PROBE_SESSION_DIRECTORY_H
#define PEN_PROBE_SESSION_DIRECTORY_H
#include <string>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
namespace penprobe {
inline std::string read_session_file(const char* broker, const std::string& prefix)
{
    int fd = open(broker, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    struct stat st;
    char value[256];
    ssize_t size = -1;
    if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
        (st.st_mode & 0777) == 0600 && st.st_size > 0 && st.st_size < 256)
        size = read(fd, value, sizeof(value));
    if (fd >= 0) close(fd);
    if (size < 1) return {};
    const std::string path(value, static_cast<size_t>(size));
    if (path.compare(0, prefix.size(), prefix) || path.size() < prefix.size() + 5 ||
        path.compare(path.size() - 4, 4, "/var")) return {};
    const std::string name = path.substr(prefix.size(), path.size() - prefix.size() - 4);
    if (name.find_first_not_of("0123456789abcdef-") != std::string::npos ||
        lstat(path.c_str(), &st) || !S_ISDIR(st.st_mode) || st.st_uid != geteuid() ||
        (st.st_mode & 0777) != 0700) return {};
    return path;
}
inline bool write_visible(const std::string& directory, bool visible)
{
    if (directory.empty()) return false;
    int dir = open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct stat st;
    bool valid = dir >= 0 && !fstat(dir, &st) && S_ISDIR(st.st_mode) &&
        st.st_uid == geteuid() && (st.st_mode & 0777) == 0700;
    int fd = valid ? openat(dir, "input-enabled", O_WRONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK) : -1;
    bool written = false;
    if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
        (st.st_mode & 0777) == 0600 && st.st_size == 1) {
        const char value = visible ? '1' : '0';
        written = pwrite(fd, &value, 1, 0) == 1;
    }
    if (fd >= 0) close(fd);
    if (dir >= 0) close(dir);
    return written;
}
}
#endif
