// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Host startup fixture only: make absence of the real heap deterministic.
#include <cerrno>
#include <cstring>
#include <sys/stat.h>
extern "C" int __real_lstat(const char*,struct stat*);
extern "C" int __wrap_lstat(const char* path,struct stat* info) {
  if(!std::strcmp(path,"/dev/dma_heap/system")) {errno=ENOENT;return -1;}
  return __real_lstat(path,info);
}
