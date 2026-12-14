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
#include "../platform/isolation/role-launch.h"
#include <cassert>
#include <set>

int main() {
  using namespace pen::isolation;
  const Assignment owner{51200,82};
  const Principal page{Role::Renderer,2};
  std::set<unsigned> used{owner.uid({Role::Browser,0})};
  for (Role role:{Role::Worker, Role::Renderer}) {
    for (unsigned i=0;i<Assignment::kSlots;++i) {
      unsigned uid=owner.uid({role,i});
      assert(uid && used.insert(uid).second);
    }
    assert(!owner.uid({role,Assignment::kSlots}));
  }
  assert(!owner.uid({Role::Browser,1}));
  assert(!(Assignment{51200,0}.uid(page)));
  assert(!(Assignment{59968,1}.uid(page)));
  assert(!(Assignment{UINT32_MAX,1}.uid(page)));
  char path[]="/tmp/pb-role-grant-XXXXXX";
  int writer=mkstemp(path);
  assert(writer>=3);
  int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
  struct stat st{};
  assert(fd>=3 && !fstat(fd,&st));
  ReadGrant grant{page,owner.first_uid,owner.generation,fd,st.st_dev,st.st_ino};
  assert(grant.Matches(owner,page));
  assert(!grant.Matches(owner,{Role::Renderer,1}));
  assert(!grant.Matches(owner,{Role::Worker,2}));
  assert(!grant.Matches({51200,81},page));
  assert(!grant.Matches({51400,82},page));
  auto other=grant;
  other.fd=writer;
  assert(!other.Matches(owner,page));
  other=grant;
  ++other.inode;
  assert(!other.Matches(owner,page));
  assert(!unlink(path));
  assert(!grant.Matches(owner,page));
  int replaced=open(path,O_CREAT|O_EXCL|O_RDONLY|O_CLOEXEC,0600);
  assert(replaced>=3 && dup2(replaced,fd)==fd);
  assert(!grant.Matches(owner,page));
  assert(!unlink(path));
  close(replaced);
  close(fd);
  close(writer);
}
