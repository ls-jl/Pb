// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_upload_files.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>

int main() {
  namespace fs = std::filesystem;
  using namespace pen::uploads;
  char pattern[] = "/tmp/pb-upload-files-XXXXXX";
  const fs::path root(mkdtemp(pattern));
  const auto favorite = (root / "Favorite").string();
  fs::create_directories(root / "Favorite/sub");
  std::ofstream(root / "Favorite/a.txt") << "test";
  std::ofstream(root / "outside.txt") << "private";
  std::ofstream(root / "Favorite/.hidden") << "hidden";
  fs::create_symlink(root / "outside.txt",root / "Favorite/link");
  fs::create_directory_symlink(root,root / "Favorite/escape");
  assert(!mkfifo((root / "Favorite/pipe").c_str(),0600));
  const auto list = List("",favorite);
  assert(list.ok && list.entries.size() == 2 && list.entries[0].directory);
  const auto file = list.entries[1];
  assert(file.path == "a.txt" && Revalidate(file,favorite));
  for (const auto& path : {"..", "../", "/", "sub/..", "sub//", "escape", "sub/../../"})
    assert(!List(path,favorite).ok);
  assert(List("sub",favorite).ok);
  auto changed = file;
  changed.path = "../outside.txt"; assert(!Revalidate(changed,favorite));
  changed.path = "/outside.txt"; assert(!Revalidate(changed,favorite));
  fs::rename(root / "Favorite/a.txt",root / "original.txt");
  std::ofstream(root / "Favorite/a.txt") << "test";
  assert(!Revalidate(file,favorite));
  const auto fresh = List("",favorite).entries.back();
  std::ofstream(root / "Favorite/a.txt",std::ios::app) << "changed";
  assert(!Revalidate(fresh,favorite));
  fs::remove(root / "Favorite/a.txt");
  fs::create_symlink(root / "outside.txt",root / "Favorite/a.txt");
  assert(!Revalidate(file,favorite));
  fs::rename(root / "Favorite",root / "old");
  fs::create_directory_symlink(root / "old",root / "Favorite");
  assert(!List("",favorite).ok && !Revalidate(file,favorite));
  fs::remove(root / "Favorite");
  fs::rename(root / "old",root / "Favorite");
  std::ofstream(root / "Favorite/sub/b.txt") << "nested";
  const auto nested = List("sub",favorite).entries.front();
  assert(Revalidate(nested,favorite));
  fs::rename(root / "Favorite/sub",root / "old-sub");
  fs::create_directory_symlink(root / "old-sub",root / "Favorite/sub");
  assert(!Revalidate(nested,favorite));
  fs::remove_all(root);
}
