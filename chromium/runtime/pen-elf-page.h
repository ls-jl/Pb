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
#pragma once

#include <cstdint>
#include <elf.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace pen {
inline bool elfPageCompatible(int fd, uint64_t page) {
  Elf64_Ehdr header{};
  struct stat file{};
  if (!page || (page & (page - 1)) || fstat(fd, &file) || !S_ISREG(file.st_mode) ||
      pread(fd, &header, sizeof(header), 0) != sizeof(header) ||
      header.e_ident[EI_MAG0] != ELFMAG0 || header.e_ident[EI_MAG1] != ELFMAG1 ||
      header.e_ident[EI_MAG2] != ELFMAG2 || header.e_ident[EI_MAG3] != ELFMAG3 ||
      header.e_ident[EI_CLASS] != ELFCLASS64 || header.e_ident[EI_DATA] != ELFDATA2LSB ||
      header.e_machine != EM_AARCH64 || header.e_type != ET_DYN ||
      header.e_phentsize != sizeof(Elf64_Phdr) || !header.e_phnum || header.e_phnum > 128 ||
      header.e_phoff > uint64_t(file.st_size) ||
      uint64_t(file.st_size) - header.e_phoff < uint64_t(header.e_phnum) * sizeof(Elf64_Phdr)) return false;

  bool load = false;
  for (unsigned i = 0; i < header.e_phnum; ++i) {
    Elf64_Phdr ph{};
    if (pread(fd, &ph, sizeof(ph), header.e_phoff + i * sizeof(ph)) != sizeof(ph)) return false;
    if (ph.p_type != PT_LOAD) continue;
    if ((ph.p_vaddr & (page - 1)) != (ph.p_offset & (page - 1)) ||
        ph.p_offset > uint64_t(file.st_size) || ph.p_filesz > uint64_t(file.st_size) - ph.p_offset ||
        ph.p_filesz > ph.p_memsz) return false;
    load = true;
  }
  return load;
}
}  // namespace pen
