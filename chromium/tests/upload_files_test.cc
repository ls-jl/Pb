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
  fs::create_directories(root / "Favorite/sub/inner");
  std::ofstream(root / "Favorite/sub/inner/c.txt") << "deeper";
  std::ofstream(root / "Favorite/sub/.hidden") << "explicit folder includes hidden files";
  std::ofstream(root / "Favorite/sub/inner/\xe4\xb8\xad\xe6\x96\x87.txt") << "unicode";
  fs::create_symlink(root / "outside.txt",root / "Favorite/sub/linked-file");
  fs::create_directory_symlink(root,root / "Favorite/sub/linked-directory");
  fs::create_hard_link(root / "outside.txt",root / "Favorite/sub/hard-link");
  assert(!mkfifo((root / "Favorite/sub/pipe").c_str(),0600));
  const auto folder = ScanFolder("sub",nullptr,favorite);
  assert(folder.ok && folder.error == FolderError::kNone && folder.directory.path == "sub");
  assert(folder.files.size() == 4 && folder.skipped == 4 && RevalidateFolder(folder,nullptr,favorite));
  assert(folder.files.front().path == "sub/.hidden");
  assert(folder.files[1].path == "sub/b.txt" && folder.files[2].path == "sub/inner/c.txt");
  assert(ScanFolder("",nullptr,favorite).ok);
  fs::create_directory(root / "Favorite/empty");
  const auto empty = ScanFolder("empty",nullptr,favorite);
  assert(empty.ok && empty.files.empty() && !RevalidateFolder(empty,nullptr,favorite));
  for (const auto& path : {"..", "../", "/", "sub/..", "sub//", "escape", "sub/../../"})
    assert(!ScanFolder(path,nullptr,favorite).ok);
  std::atomic_bool cancelled{true};
  const auto stopped = ScanFolder("sub",&cancelled,favorite);
  assert(!stopped.ok && stopped.error == FolderError::kCancelled && stopped.files.empty());
  assert(!RevalidateFolder(folder,&cancelled,favorite));
  auto wrong = folder;
  wrong.files.front().path = "outside.txt";
  assert(!RevalidateFolder(wrong,nullptr,favorite));
  std::ofstream(root / "Favorite/sub/b.txt",std::ios::app) << "changed after review";
  assert(!RevalidateFolder(folder,nullptr,favorite));
  fs::create_directories(root / "Favorite/deep");
  auto deep = root / "Favorite/deep";
  for (size_t i = 0; i < kMaxFolderDepth + 1; ++i) { deep /= "child"; fs::create_directory(deep); }
  const auto excessive = ScanFolder("deep",nullptr,favorite);
  assert(!excessive.ok && excessive.error == FolderError::kLimit && excessive.files.empty());
  fs::create_directory(root / "Favorite/many");
  for (size_t i = 0; i <= kMaxFolderEntries; ++i)
    std::ofstream(root / "Favorite/many" / std::to_string(i)) << "small";
  const auto many = ScanFolder("many",nullptr,favorite);
  assert(!many.ok && many.error == FolderError::kLimit && many.files.empty());
  const auto fresh_folder = ScanFolder("sub",nullptr,favorite);
  assert(fresh_folder.ok && RevalidateFolder(fresh_folder,nullptr,favorite));
  fs::rename(root / "Favorite/sub",root / "old-sub");
  fs::create_directory_symlink(root / "old-sub",root / "Favorite/sub");
  assert(!Revalidate(nested,favorite));
  assert(!RevalidateFolder(fresh_folder,nullptr,favorite));
  assert(!ScanFolder("sub",nullptr,favorite).ok);
  fs::remove_all(root);
}
