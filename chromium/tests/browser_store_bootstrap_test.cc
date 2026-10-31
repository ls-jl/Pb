#include "pen_browser_store.h"

#include <cassert>
#include <cerrno>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <sqlite3.h>
#include <sys/stat.h>
#include <unistd.h>

namespace fs = std::filesystem;
namespace {
int sync_failure_at = 0;
int sync_count = 0;
}
extern "C" int __real_fsync(int);
extern "C" int __wrap_fsync(int descriptor) {
  if (++sync_count == sync_failure_at) { errno = EIO; return -1; }
  return __real_fsync(descriptor);
}
namespace {
enum class Fault { kNone, kDenySchema, kExitInSchema, kCollision, kSymlink };
Fault fault = Fault::kNone;
bool fired = false;
fs::path destination;

std::string Bytes(const fs::path& path) {
  std::ifstream file(path, std::ios::binary);
  assert(file.good());
  return std::string(std::istreambuf_iterator<char>(file), {});
}
void Write(const fs::path& path, const char* value) {
  std::ofstream file(path, std::ios::binary);
  file << value;
  file.close();
  assert(file.good());
  assert(chmod(path.c_str(), 0600) == 0);
}
void PrivateDirectory(const fs::path& path) {
  assert(fs::create_directory(path));
  assert(chmod(path.c_str(), 0700) == 0);
}
void CheckPrivate(const fs::path& path) {
  struct stat info;
  assert(lstat(path.c_str(), &info) == 0 && S_ISREG(info.st_mode));
  assert((info.st_mode & 0777) == 0600 && info.st_nlink == 1);
}
int Authorize(void* context, int action, const char* first, const char*, const char*, const char*) {
  if (fault == Fault::kNone || fired || !first) return SQLITE_OK;
  const auto* filename = sqlite3_db_filename(static_cast<sqlite3*>(context), "main");
  const bool schema = action == SQLITE_CREATE_TABLE && std::strcmp(first, "profiles") == 0;
  const bool migration = action == SQLITE_PRAGMA && std::strcmp(first, "user_version") == 0 &&
      filename && std::string(filename).ends_with(".migration");
  if (!schema && !migration) return SQLITE_OK;
  fired = true;
  if (fault == Fault::kDenySchema) return SQLITE_DENY;
  if (fault == Fault::kExitInSchema) _exit(86);  // No SQLite/destructor cleanup.
  assert(!fs::exists(destination));
  if (fault == Fault::kCollision) Write(destination, "preserve competing destination");
  else fs::create_symlink(destination.parent_path() / "outside", destination);
  return SQLITE_OK;
}
int Configure(sqlite3* database, char**, const sqlite3_api_routines*) {
  int code = sqlite3_exec(database, "PRAGMA locking_mode=EXCLUSIVE", nullptr, nullptr, nullptr);
  if (code != SQLITE_OK) return code;
  return sqlite3_set_authorizer(database, Authorize, database);
}
std::map<std::string, std::string> Stages(const fs::path& directory) {
  std::map<std::string, std::string> stages;
  for (const auto& entry : fs::directory_iterator(directory)) {
    const auto name = entry.path().filename().string();
    if (name.starts_with("browser.sqlite3.initializing-")) {
      CheckPrivate(entry.path());
      stages.emplace(name, Bytes(entry.path()));
    }
  }
  return stages;
}
void OpenFresh(const fs::path& directory) {
  pen::BrowserStore store;
  assert(store.Open(directory.string(), ""));
  pen::BrowserSnapshot state;
  assert(store.Load(false, &state) && state.profile.is_default && state.tabs.empty());
  CheckPrivate(directory / "browser.sqlite3");
}
}  // namespace

int main(int argc, char** argv) {
  assert(argc == 3);
  assert(sqlite3_auto_extension(reinterpret_cast<void (*)(void)>(Configure)) == SQLITE_OK);
  const std::string mode = argv[1];
  const fs::path root = argv[2];
  if (mode == "retry") { OpenFresh(root); return 0; }
  PrivateDirectory(root);
  if (mode == "crash") {
    fault = Fault::kExitInSchema;
    pen::BrowserStore store;
    store.Open(root.string(), "");
    return 1;  // The production schema must reach the actual crash hook.
  }
  assert(mode == "faults");
  {
    const auto directory = root / "failed-schema";
    fault = Fault::kDenySchema;
    {
      pen::BrowserStore store;
      assert(!store.Open(directory.string(), "") && store.error_code() == SQLITE_AUTH && fired);
    }
    assert(!fs::exists(directory / "browser.sqlite3"));
    const auto before = Stages(directory);
    assert(before.size() == 1);
    fault = Fault::kNone;
    OpenFresh(directory);
    assert(Stages(directory) == before);  // Preserve the failed attempt's evidence.
  }
  const auto source = root / "source";
  OpenFresh(source);
  const auto original = Bytes(source / "browser.sqlite3");
  for (bool import : {false, true}) {
    for (Fault collision : {Fault::kCollision, Fault::kSymlink}) {
      const auto directory = root / ((import ? "import-" : "fresh-") +
          std::to_string(static_cast<int>(collision)));
      PrivateDirectory(directory);
      destination = directory / "browser.sqlite3";
      Write(directory / "outside", "preserve external bytes");
      fault = collision;
      fired = false;
      {
        pen::BrowserStore store;
        assert(!store.Open(directory.string(), import ? (source / "browser.sqlite3").string() : ""));
        assert(fired && store.error_code() == SQLITE_CANTOPEN);
      }
      fault = Fault::kNone;
      assert(Bytes(directory / "outside") == "preserve external bytes");
      if (collision == Fault::kCollision) {
        assert(!fs::is_symlink(destination) && Bytes(destination) == "preserve competing destination");
      } else {
        assert(fs::is_symlink(destination));
        assert(fs::read_symlink(destination) == directory / "outside");
      }
      pen::BrowserStore retry;
      assert(!retry.Open(directory.string(), ""));
      if (!import) assert(Stages(directory).size() == 1);
      else CheckPrivate(directory / "browser.sqlite3.migration");
    }
  }
  assert(Bytes(source / "browser.sqlite3") == original);
  for (int failed_sync : {1, 2}) {
    const auto directory = root / ("sync-failure-" + std::to_string(failed_sync));
    sync_failure_at = failed_sync;
    sync_count = 0;
    {
      pen::BrowserStore store;
      assert(!store.Open(directory.string(), "") && store.error_code() == SQLITE_IOERR);
    }
    assert(sync_count == failed_sync);
    assert(fs::exists(directory / "browser.sqlite3") == (failed_sync == 2));
    const auto before = Stages(directory);
    assert(before.size() == (failed_sync == 1 ? 1u : 0u));
    sync_failure_at = 0;
    OpenFresh(directory);
    assert(Stages(directory) == before);
  }
  {
    const auto directory = root / "stage-limit";
    PrivateDirectory(directory);
    for (int index = 0; index < 8; ++index)
      Write(directory / ("browser.sqlite3.initializing-00000" + std::to_string(index)), "retained failure");
    const auto before = Stages(directory);
    pen::BrowserStore store;
    assert(!store.Open(directory.string(), ""));
    assert(store.error().find("initialize_stage_limit") != std::string::npos);
    assert(!fs::exists(directory / "browser.sqlite3") && Stages(directory) == before);
  }
  {
    const auto directory = root / "legacy-empty";
    PrivateDirectory(directory);
    Write(directory / "browser.sqlite3", "");
    pen::BrowserStore store;
    assert(!store.Open(directory.string(), ""));
    assert(store.error_code() == SQLITE_SCHEMA && Bytes(directory / "browser.sqlite3").empty());
  }
}
