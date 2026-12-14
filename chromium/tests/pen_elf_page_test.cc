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
#include "../runtime/pen-elf-page.h"

#include <cassert>
#include <cstdlib>
#include <cstring>

int main() {
  char path[] = "/tmp/pen-elf-page-XXXXXX";
  const int fd = mkstemp(path);
  assert(fd >= 0);
  assert(!unlink(path));
  assert(!ftruncate(fd, 0x30000));

  Elf64_Ehdr header{};
  std::memcpy(header.e_ident, ELFMAG, SELFMAG);
  header.e_ident[EI_CLASS] = ELFCLASS64;
  header.e_ident[EI_DATA] = ELFDATA2LSB;
  header.e_type = ET_DYN;
  header.e_machine = EM_AARCH64;
  header.e_phoff = sizeof(header);
  header.e_phentsize = sizeof(Elf64_Phdr);
  header.e_phnum = 1;
  assert(pwrite(fd, &header, sizeof(header), 0) == sizeof(header));

  Elf64_Phdr load{};
  load.p_type = PT_LOAD;
  load.p_offset = 0x10000;
  load.p_vaddr = 0x18000;
  load.p_filesz = load.p_memsz = 0x1000;
  assert(pwrite(fd, &load, sizeof(load), header.e_phoff) == sizeof(load));
  assert(pen::elfPageCompatible(fd, 4096));
  assert(pen::elfPageCompatible(fd, 16384));
  assert(!pen::elfPageCompatible(fd, 65536));
  assert(!pen::elfPageCompatible(fd, 0));

  load.p_vaddr = 0x20000;
  assert(pwrite(fd, &load, sizeof(load), header.e_phoff) == sizeof(load));
  assert(pen::elfPageCompatible(fd, 65536));
  assert(!ftruncate(fd, sizeof(header)));
  assert(!pen::elfPageCompatible(fd, 4096));
  close(fd);
}
