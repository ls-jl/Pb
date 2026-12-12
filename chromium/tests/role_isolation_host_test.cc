// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
