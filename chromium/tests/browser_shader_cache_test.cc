// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#include "pen_shader_cache.h"
#include "pen_browser_store.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <string>

namespace fs = std::filesystem;
static void MakeRoot(const fs::path& path) {
  fs::create_directories(path);
  assert(chmod(path.c_str(), 0700) == 0);
}
static void Private(const fs::path& path) {
  struct stat info;
  assert(lstat(path.c_str(), &info) == 0 && S_ISDIR(info.st_mode));
  assert(info.st_uid == geteuid() && (info.st_mode & 0777) == 0700);
}
static size_t Fds() {
  size_t count = 0;
  for ([[maybe_unused]] const auto& entry : fs::directory_iterator("/proc/self/fd")) ++count;
  return count;
}
static std::string Read(const fs::path& path) {
  std::ifstream stream(path);
  return std::string(std::istreambuf_iterator<char>(stream), {});
}
int main(int argc, char** argv) {
  assert(argc == 2);
  const fs::path root = argv[1];
  umask(0);
  MakeRoot(root);
  const auto database = root / "persistent";
  MakeRoot(database);
  pen::BrowserStore store;
  assert(store.Open(database.string(), ""));
  pen::BrowserSnapshot state;
  assert(store.Load(false, &state) && state.profile.id == 1);
  std::string first = "stale";
  assert(pen::PrepareShaderCacheRoot(database.string(), state.profile.id, false, &first));
  assert(first == (database / "profiles/p1/gpu-cache").string());
  for (const auto& path : {database / "profiles", database / "profiles/p1", fs::path(first)}) Private(path);
  for (const char* name : pen::kShaderCacheNames) Private(fs::path(first) / name);
  const auto marker = fs::path(first) / "GPUPersistentCache/retained";
  std::ofstream(marker) << "preserve compiled data";
  std::string again;
  assert(pen::PrepareShaderCacheRoot(database.string() + "/", 1, false, &again));
  assert(first == again && Read(marker) == "preserve compiled data");
  int64_t second_id = 0;
  assert(store.CreateProfile("SECOND", &second_id) && second_id == 2);
  assert(store.SetActiveProfile(second_id) && store.Load(false, &state));
  std::string second;
  assert(pen::PrepareShaderCacheRoot(database.string(), state.profile.id, false, &second));
  assert(second != first && second == (database / "profiles/p2/gpu-cache").string());
  assert(!fs::exists(fs::path(second) / "GPUPersistentCache/retained"));
  assert(store.Load(true, &state) && state.profile.id == 0);
  const auto absent = root / "guest-must-not-exist";
  std::string guest = "stale";
  assert(pen::PrepareShaderCacheRoot(absent.string(), state.profile.id, true, &guest));
  assert(guest.empty() && !fs::exists(absent));
  assert(!fs::exists(database / "profiles/guest"));
  for (int64_t invalid : {-1, 0}) {
    again = "stale";
    assert(!pen::PrepareShaderCacheRoot(database.string(), invalid, false, &again) && again.empty());
  }
  for (const auto& invalid : {std::string(), std::string("relative"), std::string("/"),
      database.string() + "/../persistent", database.string() + "/.", database.string() + std::string("\0tail", 5)}) {
    again = "stale";
    assert(!pen::PrepareShaderCacheRoot(invalid, 1, false, &again) && again.empty());
  }
  for (unsigned index = 0; index < pen::kShaderCacheNames.size(); ++index)
    assert(std::string(pen::ShaderCacheName(static_cast<pen::ShaderCacheKind>(index))) == pen::kShaderCacheNames[index]);
  assert(!pen::ShaderCacheName(static_cast<pen::ShaderCacheKind>(99)));

  const auto outside = root / "outside";
  fs::create_directory(outside);
  assert(chmod(outside.c_str(), 0755) == 0);
  std::ofstream(outside / "marker") << "do not follow symlinks";
  const std::array<fs::path, 7> links = {"profiles", "profiles/p1", "profiles/p1/gpu-cache",
      "profiles/p1/gpu-cache/ShaderCache", "profiles/p1/gpu-cache/GrShaderCache",
      "profiles/p1/gpu-cache/GraphiteDawnCache", "profiles/p1/gpu-cache/GPUPersistentCache"};
  unsigned index = 0;
  for (const auto& link : links) {
    const auto owned = root / ("symlink-" + std::to_string(index++));
    MakeRoot(owned);
    fs::create_directories((owned / link).parent_path());
    fs::create_directory_symlink(outside, owned / link);
    const size_t before = Fds();
    for (int iteration = 0; iteration < 32; ++iteration) {
      again = "stale";
      assert(!pen::PrepareShaderCacheRoot(owned.string(), 1, false, &again) && again.empty());
    }
    assert(Fds() == before && Read(outside / "marker") == "do not follow symlinks");
    struct stat info;
    assert(stat(outside.c_str(), &info) == 0 && (info.st_mode & 0777) == 0755);
  }
  const auto file_root = root / "file-conflict";
  MakeRoot(file_root);
  fs::create_directories(file_root / "profiles/p1");
  std::ofstream(file_root / "profiles/p1/gpu-cache") << "keep this file";
  assert(!pen::PrepareShaderCacheRoot(file_root.string(), 1, false, &again) && again.empty());
  assert(Read(file_root / "profiles/p1/gpu-cache") == "keep this file");
  const auto root_link = root / "root-link";
  fs::create_directory_symlink(database, root_link);
  assert(!pen::PrepareShaderCacheRoot(root_link.string(), 1, false, &again) && again.empty());
  const auto weak = root / "nonprivate";
  fs::create_directory(weak);
  assert(chmod(weak.c_str(), 0755) == 0);
  assert(!pen::PrepareShaderCacheRoot(weak.string(), 1, false, &again) && again.empty());
  assert(!fs::exists(weak / "profiles") && Read(marker) == "preserve compiled data");
}
