#include "pen_cookie_key.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>

int main() {
  char temporary[] = "/tmp/pen-key-XXXXXX";
  char* directory = mkdtemp(temporary);
  assert(directory);
  const std::string path = std::string(directory) + "/key";
  pen::CookieKey generated{}, loaded{}, other{};
  generated.fill(37);
  other.fill(91);
  assert(pen::LoadOrCreateCookieKey(path, generated, &loaded));
  assert(loaded == generated);
  assert(pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(loaded == generated);
  assert(chmod(path.c_str(), 0644) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(chmod(path.c_str(), 0600) == 0);
  const std::string linked = path + ".linked";
  assert(link(path.c_str(), linked.c_str()) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(unlink(linked.c_str()) == 0);
  const std::string symbolic = path + ".symlink";
  assert(symlink(path.c_str(), symbolic.c_str()) == 0);
  assert(!pen::LoadOrCreateCookieKey(symbolic, other, &loaded));
  assert(unlink(symbolic.c_str()) == 0);
  assert(truncate(path.c_str(), 3) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  struct stat info;
  assert(stat(path.c_str(), &info) == 0 && info.st_size == 3);
  assert(unlink(path.c_str()) == 0);
  assert(rmdir(directory) == 0);
  std::puts("Profile cookie key tests passed: persistence, permissions, malformed keys and links");
}
