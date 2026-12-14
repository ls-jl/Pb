// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "../runtime/pen-update-install.h"
#include "../runtime/pen-update-native-adapter.h"
#include <glib.h>
#include <json/json.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <sstream>
#include <map>

using namespace pen_update;
namespace {
void Save(const std::string& path, const std::string& text, mode_t mode = 0600) {
  int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, mode);
  assert(fd >= 0);
  assert(write(fd, text.data(), text.size()) == static_cast<ssize_t>(text.size()));
  assert(close(fd) == 0);
}
Json::Value Load(const std::string& path) {
  std::ifstream file(path); Json::Value v; file >> v; return v;
}
void SaveJson(const std::string& path, const Json::Value& v) {
  Save(path + ".tmp", Json::writeString(Json::StreamWriterBuilder(), v));
  assert(rename((path + ".tmp").c_str(), path.c_str()) == 0);
}
std::string Sha(const std::string& text) {
  gchar* digest = g_compute_checksum_for_data(G_CHECKSUM_SHA256,
      reinterpret_cast<const guchar*>(text.data()), text.size());
  std::string out(digest); g_free(digest); return out;
}
struct Fixture {
  std::string work, dir, hash;
  Job job;
  Fixture() {
    char tmp[] = "/tmp/pen-update-test-XXXXXX";
    char* path = mkdtemp(tmp); assert(path); work = path;
    job.job_id = std::string(32, 'a'); job.session = std::string(32, 'b');
    job.current = "1.2.3"; job.target = "1.2.4";
    job.size = 3; job.sha256 = Sha("abc"); job.home_epoch = 7;
    job.consumers = {{2147483646, 9}};
    Save(work + "/source.amr", "abc");
  }
  void StageJob() {
    int amr = open((work + "/source.amr").c_str(), O_RDONLY | O_CLOEXEC);
    int helper = open("/proc/self/exe", O_RDONLY | O_CLOEXEC);
    assert(amr >= 0 && helper >= 0);
    try { hash = Stage(work, job, amr, helper); }
    catch (...) { close(amr); close(helper); throw; }
    close(amr); close(helper);
    dir = work + "/updates/" + job.job_id;
  }
  void Change(const std::function<void(Json::Value&)>& mutate, bool active = true) {
    int lock = open((work + "/updates/" + kLockName).c_str(), O_RDWR | O_CLOEXEC);
    assert(lock >= 0 && flock(lock, LOCK_EX) == 0);
    auto c = Load(dir + "/" + kControlName); mutate(c);
    SaveJson(dir + "/" + kControlName, c);
    if (active) SaveJson(work + "/updates/" + kActiveName, c);
    assert(close(lock) == 0);
  }
  void Ready() { StageJob(); Change([](auto& c) { c["stage"] = "update_install"; }); }
  ~Fixture() {
    // No shell: remove only files created by this fixture, without traversing
    // symlink targets or touching any device/package installation directory.
    std::function<void(const std::string&)> remove = [&](const std::string& root) {
      std::vector<std::string> entries;
      GDir* d = g_dir_open(root.c_str(), 0, nullptr);
      if (d) {
        while (const char* name = g_dir_read_name(d)) entries.emplace_back(name);
        g_dir_close(d);
      }
      for (const auto& name : entries) {
        std::string path = root + "/" + name; struct stat s{};
        assert(lstat(path.c_str(), &s) == 0);
        if (S_ISDIR(s.st_mode)) remove(path); else assert(unlink(path.c_str()) == 0);
      }
      assert(rmdir(root.c_str()) == 0);
    };
    remove(work);
  }
};
struct Fake final : Platform {
  Fixture& f;
  bool admitted = true, released = true, installed = false, wrong_digest = false;
  bool fail_cli = false;
  std::string home = "1234567890";
  std::vector<std::vector<std::string>> calls;
  std::function<void()> on_home, on_install, on_release, on_post;
  explicit Fake(Fixture& fixture) : f(fixture) {}
  bool Admitted() override { return admitted; }
  bool Released(const Job&) override {
    if (on_release) on_release();
    return released;
  }
  std::string Home() override { return home; }
  Identity Installed() override {
    if (installed && on_post) on_post();
    return {kAppId, installed ? f.job.target : f.job.current,
            wrong_digest ? std::string(64, '0') : f.job.sha256, "a"};
  }
  bool Command(const std::vector<std::string>& args, int fd, unsigned timeout) override {
    assert(timeout > 0 && timeout <= 120000);
    calls.push_back(args);
    if (args[0] == "install") {
      assert(args.size() == 2 && args[1].find("/proc/" + std::to_string(getpid()) + "/fd/") == 0);
      assert(fd >= 0);
      int pins = open(args[1].c_str(), O_RDONLY | O_CLOEXEC); assert(pins >= 0);
      char bytes[4]{}; assert(read(pins, bytes, 4) == 3);
      assert(std::string(bytes, 3) == "abc"); close(pins);
      assert((fcntl(fd, F_GET_SEALS) & F_SEAL_WRITE) != 0);
      errno = 0; assert(pwrite(fd, "x", 1, 0) < 0 && errno == EPERM);
      installed = true;
      if (on_install) on_install();
    } else if (args[1] == home && on_home) on_home();
    return !fail_cli;
  }
  int RunJob() { return Run(f.work, f.job.job_id, f.job.session, f.hash, *this); }
};
void Mkdirs(const std::string& path) {
  assert(g_mkdir_with_parents(path.c_str(), 0700) == 0);
}
struct NativeFixture {
  Fixture f;
  Cohort cohort;
  NativePaths paths;
  std::string root = "/userdisk/secondary/miniapp/data/mini_app/pkg";
  std::string app;
  unsigned calls = 0;
  bool corrupt_target = false;
  explicit NativeFixture() {
    paths.prefix = f.work; paths.proc = f.work + "/proc";
    app = f.work + root + "/" + kAppId;
    Mkdirs(app + "/a/assets"); Mkdirs(f.work + "/etc/miniapp/resources");
    Mkdirs(paths.proc + "/123/fd"); Mkdirs(paths.proc + "/device-tree");
    Mkdirs(paths.proc + "/sys/kernel"); Mkdirs(f.work + "/bin");
    Save(paths.proc + "/device-tree/compatible", "fixture-board");
    Save(paths.proc + "/sys/kernel/osrelease", "fixture-kernel");
    Save(f.work + "/bin/miniapp_cli", "fixture-cli", 0700);
    cohort.evidence_sha256 = Sha("unit test only; not hardware evidence");
    cohort.cli_sha256 = Sha("fixture-cli");
    cohort.system_files.push_back({"/bin/miniapp_cli", 11, cohort.cli_sha256});
    cohort.hardware_sha256 = Sha("fixture-board\nfixture-kernel");
    cohort.package_root = root;
    cohort.inactive_slot_only = cohort.unlinks_old_inodes = true;
    cohort.distinct_library_sonames = cohort.synchronous_proc_fd_reader = true;
    std::ifstream exe("/proc/self/exe", std::ios::binary);
    std::string binary((std::istreambuf_iterator<char>(exe)), {});
    cohort.framework_sha256 = Sha(binary);
    assert(symlink("/proc/self/exe", (paths.proc + "/123/exe").c_str()) == 0);
    std::string stat = "123 (miniapp (fixture)) S";
    for (int field = 4; field <= 21; ++field) stat += " 0";
    stat += " 456 0\n"; Save(paths.proc + "/123/stat", stat);
    // A cached JSAPI map in the shared framework is allowed only after the
    // compiled A/B contract, framework hash and PID birth are all verified.
    Save(paths.proc + "/123/maps", "0-1 r-xp 0 0:0 1 " + root + "/" + kAppId + "/a/jsapi.so\n");
    f.job.framework = {123, 456};
    for (const auto& file : Files(f.job.target))
      f.job.payloads.push_back({file.first, file.second.size(), Sha(file.second)});
    Slot("a", f.job.current); Register("a", f.job.current);
    Json::Value home; home["PackageList"] = Json::Value(Json::arrayValue);
    Json::Value entry; entry["id"] = "1234567890"; entry["Category"] = "HOME"; entry["SystemApp"] = true;
    home["PackageList"].append(entry);
    SaveJson(f.work + "/etc/miniapp/resources/local_packages.json", home);
    paths.command = [&](const auto& args, int fd, unsigned timeout) {
      assert(timeout > 0); ++calls;
      if (args[0] == "install") {
        assert(fd >= 0 && (fcntl(fd, F_GET_SEALS) & F_SEAL_WRITE));
        Slot("b", f.job.target); Register("b", f.job.target);
        if (corrupt_target) Save(app + "/b/index.js", "tampered");
      } else assert(args == std::vector<std::string>({"start", calls == 1 ? "1234567890" : kAppId, "index"}));
      return true;
    };
  }
  std::map<std::string, std::string> Files(const std::string& version) {
    Json::Value manifest; manifest["appid"] = kAppId; manifest["version"] = version;
    Json::Value blob; blob["appId"] = kAppId; blob["version"] = version;
    return {{"manifest.json", Json::writeString(Json::StreamWriterBuilder(), manifest)},
            {"assets/browser-app.json", Json::writeString(Json::StreamWriterBuilder(), blob)},
            {"index.js", "fixture " + version}};
  }
  void Slot(const std::string& slot, const std::string& version) {
    Mkdirs(app + "/" + slot + "/assets");
    for (const auto& file : Files(version)) Save(app + "/" + slot + "/" + file.first, file.second);
  }
  void Register(const std::string& slot, const std::string& version) {
    Json::Value registry; registry["packages"] = Json::Value(Json::arrayValue);
    Json::Value entry; entry["appid"] = kAppId; entry["version"] = version;
    entry["installPath"] = root + "/" + kAppId + "/" + slot + "/";
    registry["packages"].append(entry); SaveJson(f.work + root + "/packages.json", registry);
  }
  void Prepare(NativePlatform& p) {
    p.Snapshot(f.job); f.StageJob();
    assert(CommitAfterTeardown(f.work, f.job, f.hash, {true, true, true, true, true}));
    f.job.release = {true, true, true, true, true}; p.Bind(f.job);
  }
};
int count = 0;
void Test(const char* name, const std::function<void()>& fn) {
  fn(); ++count; std::cout << "ok " << name << '\n';
}
void RejectStage(const std::function<void(Fixture&)>& mutate) {
  Fixture f; mutate(f); bool rejected = false;
  try { f.StageJob(); } catch (const std::exception&) { rejected = true; }
  assert(rejected);
}
NoReferencesCohort UnmappedPolicy(const NativeFixture& f) {
  NoReferencesCohort policy;
  static_cast<InstallIdentity&>(policy) = f.cohort;
  // Explicit host-boundary qualification only; never populates compiled policy.
  policy.synchronous_proc_fd_reader = true;
  policy.preserves_user_data = true;
  policy.serializes_install_and_launch = true;
  return policy;
}
void PrepareUnmapped(NativeFixture& f, NoReferencesPlatform& platform) {
  platform.Snapshot(f.f.job); f.f.StageJob();
  assert(CommitAfterTeardown(f.f.work, f.f.job, f.f.hash, {true, true, true, true, true}));
  f.f.job.release = {true, true, true, true, true}; platform.Bind(f.f.job);
}
}

int main(int argc, char** argv) {
  // Reexecuted through the real fixed-argv executor, not a shell or fake return.
  if (argc == 3 && (std::string(argv[1]) == "install" || std::string(argv[1]) == "start")) {
    const std::string mode = argv[2];
    if (mode == "prefixed") printf("%s:\n{\"ret\":0}\n", argv[1]);
    else if (mode == "prefixed-crlf") printf("%s:\r\n{\"ret\":0}\r\n", argv[1]);
    else if (mode == "wrong-prefix") puts("start:\n{\"ret\":0}");
    else if (mode == "unexpected-line") puts("warning\ninstall:\n{\"ret\":0}");
    else if (mode == "duplicate-prefix") puts("install:\ninstall:\n{\"ret\":0}");
    else if (mode == "prefixed-error") puts("install:\n{\"ret\":3}");
    else if (mode == "trailing-output") puts("install:\n{\"ret\":0}\nunexpected");
    else return 8;
    return 0;
  }
  if (argc > 1 && std::string(argv[1]).find("fixture-") == 0) {
    if (std::string(argv[1]) == "fixture-sleep") { sleep(30); return 0; }
    if (std::string(argv[1]) == "fixture-error") { puts("{\"ret\":1}"); return 0; }
    if (std::string(argv[1]) == "fixture-malformed") { puts("{\"ret\":0,\"ret\":0}"); return 0; }
    if (std::string(argv[1]) == "fixture-grandchild") {
      if (fork() == 0) { sleep(30); _exit(0); }
      puts("{\"ret\":0}"); return 0;
    }
    if (std::string(argv[1]) == "fixture-exit") { puts("{\"ret\":0}"); return 4; }
    if (std::string(argv[1]) == "fixture-escape") {
      errno = 0; if (setsid() != -1 || errno != EPERM) return 7;
      errno = 0; if (setpgid(0, getppid()) != -1 || errno != EPERM) return 7;
      puts("{\"ret\":0}"); return 0;
    }
    if (getenv("LD_LIBRARY_PATH") || getenv("LD_PRELOAD") || getenv("MALI_PLATFORM")) return 9;
    if (argc != 3 || std::string(argv[2]) != "a ; touch /should-never-exist") return 8;
    int n = open("/proc/self/fd", O_RDONLY | O_DIRECTORY); assert(n >= 0); close(n);
    puts("{\"ret\":0}"); return 0;
  }
  umask(0077);
  Test("CLI accepts only the matching firmware reply prefix", [] {
    int exe = open("/proc/self/exe", O_RDONLY | O_CLOEXEC); assert(exe >= 0);
    assert(ExecuteCliFd(exe, {"install", "prefixed"}, 5000));
    assert(ExecuteCliFd(exe, {"start", "prefixed-crlf"}, 5000));
    for (const auto& bad : {"wrong-prefix", "unexpected-line", "duplicate-prefix",
                            "prefixed-error", "trailing-output"})
      assert(!ExecuteCliFd(exe, {"install", bad}, 5000));
    close(exe);
  });
  Test("SHA256 known vector", [] { assert(Sha("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"); });
  Test("successful one shot", [] {
    Fixture f; f.Ready(); Fake p(f); assert(p.RunJob() == 0);
    assert(p.calls.size() == 3 && p.calls[0] == std::vector<std::string>({"start", p.home, "index"}));
    assert(p.calls[2] == std::vector<std::string>({"start", kAppId, "index"}));
    struct stat s{}; assert(stat((f.dir + "/verified.amr").c_str(), &s) == 0 && (s.st_mode & 0777) == 0600);
    assert(Load(f.dir + "/result.json")["status"] == "complete");
    assert(p.RunJob() == 1 && p.calls.size() == 3);
  });
  Test("semantic version rejects equality downgrade leading zeros suffix overflow", [] {
    for (const auto& target : {"1.2.3", "1.2.2", "01.2.4", "1.2.4-beta", "1.2.4+build", "1.2", "1.2.4294967296"})
      RejectStage([&](auto& f) { f.job.target = target; });
  });
  Test("semantic comparison is numeric", [] { Fixture f; f.job.target = "1.10.0"; f.Ready(); Fake p(f); assert(p.RunJob() == 0); });
  Test("source hash and size", [] {
    RejectStage([](auto& f) { f.job.sha256 = std::string(64, '0'); });
    RejectStage([](auto& f) { f.job.size = 4; });
  });
  Test("workdir symlink traversal rejected", [] {
    Fixture f; assert(symlink(f.work.c_str(), (f.work + "/alias").c_str()) == 0);
    int fd = open((f.work + "/source.amr").c_str(), O_RDONLY);
    bool fail = false; try { Stage(f.work + "/alias", f.job, fd, fd); } catch (...) { fail = true; }
    close(fd); assert(fail);
  });
  Test("unsafe workdir permissions", [] { RejectStage([](auto& f) { assert(chmod(f.work.c_str(), 0755) == 0); }); });
  Test("traversal job", [] { RejectStage([](auto& f) { f.job.job_id = "../escape"; }); });
  Test("production admission denied without commands and artifact preserved", [] {
    Fixture f; f.Ready(); Fake p(f); p.admitted = false;
    assert(p.RunJob() == 1 && p.calls.empty());
    assert(Load(f.dir + "/result.json")["error"] == "self_update_not_admitted");
    assert(access((f.dir + "/verified.amr").c_str(), R_OK) == 0);
    p.admitted = true; assert(p.RunJob() == 1 && p.calls.empty());
  });
  Test("production capability exposes absent source contracts before staging", [] {
    Fixture f;
    auto capability = CheckInstallCapability();
    assert(!capability.allowed && capability.reason == "cohort_not_source_qualified");
    assert(capability.missing == std::vector<std::string>({
        "evidence_sha256", "framework_sha256", "cli_sha256", "hardware_sha256",
        "package_root", "installer_loader_closure", "inactive_slot_only",
        "unlinks_old_inodes", "distinct_library_sonames", "synchronous_proc_fd_reader"}));
    assert(!CheckInstallAdmission(f.job).allowed);
    assert(access((f.work + "/updates").c_str(), F_OK) != 0 && errno == ENOENT);
    assert(access((f.work + "/source.amr").c_str(), R_OK) == 0);
  });
  Test("POD capability bridge reports actual compiled gate without crossing C++ ABI", [] {
    struct Buffer { PenUpdateInstallCapabilityV1 value; unsigned sentinel; } buffer{};
    buffer.sentinel = 0x12345678;
    assert(PenUpdateGetInstallCapabilityV1(nullptr, sizeof(buffer.value)) == -1);
    assert(PenUpdateGetInstallCapabilityV1(&buffer.value, sizeof(buffer.value) - 1) == -1);
    assert(PenUpdateGetInstallCapabilityV1(&buffer.value, sizeof(buffer)) == 0);
    assert(buffer.value.abi_version == 1 && buffer.value.struct_size == sizeof(buffer.value));
    assert(buffer.value.available == 0 && buffer.value.missing_contracts == ((1u << 10) - 1));
    assert(std::string(buffer.value.reason) == CheckInstallCapability().reason);
    assert(buffer.sentinel == 0x12345678);
  });
  Test("exit 71 requires normal status Home priority and all native release flags", [] {
    InstallExitState state;
    state.code = kInstallExitCode;
    assert(CheckInstallExit(state).reason == "supervisor_exit_not_normal");
    state.exited_normally = true;
    auto rejected = CheckInstallExit(state);
    assert(!rejected.allowed && rejected.reason == "teardown_not_complete" && rejected.missing.size() == 5);
    state.release = {true, true, true, true, true};
    auto accepted = CheckInstallExit(state);
    assert(accepted.allowed && accepted.reason.empty() && accepted.missing.empty());
    for (size_t field = 0; field != 5; ++field) {
      auto partial = state;
      bool* flags[] = {&partial.release.browser_group_gone, &partial.release.gpu_group_gone,
          &partial.release.weston_group_gone, &partial.release.owned_planes_released,
          &partial.release.owned_modules_released};
      *flags[field] = false;
      assert(!CheckInstallExit(partial).allowed && CheckInstallExit(partial).missing.size() == 1);
    }
    state.home_cancelled = true;
    assert(CheckInstallExit(state).reason == "update_cancelled_by_home");
    state.home_cancelled = false;
    for (int code : {0, 1, 72, 73, 74, 75, 76, 93, 124, 143}) {
      state.code = code;
      auto unrelated = CheckInstallExit(state);
      assert(!unrelated.allowed && unrelated.reason == "not_update_exit");
    }
  });
  Test("mutated artifact fails", [] { Fixture f; f.Ready(); Save(f.dir + "/verified.amr", "abd"); Fake p(f); assert(p.RunJob() == 1 && p.calls.empty()); });
  Test("terminal pre-attempt error cannot be replayed", [] {
    Fixture f; f.Ready(); Save(f.dir + "/result.json", "{\"status\":\"error\"}\n");
    Fake p(f); assert(p.RunJob() == 1 && p.calls.empty());
    assert(Load(f.dir + "/result.json")["status"] == "error");
  });
  Test("artifact symlink rejected", [] {
    Fixture f; f.Ready(); assert(unlink((f.dir + "/verified.amr").c_str()) == 0);
    assert(symlink((f.work + "/source.amr").c_str(), (f.dir + "/verified.amr").c_str()) == 0);
    Fake p(f); assert(p.RunJob() == 1 && p.calls.empty());
  });
  Test("artifact hardlink rejected", [] {
    Fixture f; f.Ready(); assert(link((f.dir + "/verified.amr").c_str(), (f.work + "/alias").c_str()) == 0);
    Fake p(f); assert(p.RunJob() == 1 && p.calls.empty());
  });
  Test("wrong immutable intent digest", [] { Fixture f; f.Ready(); Save(f.dir + "/intent.json", "{}"); Fake p(f); assert(p.RunJob() == 1 && p.calls.empty()); });
  Test("wrong native session", [] { Fixture f; f.Ready(); Fake p(f); assert(Run(f.work, f.job.job_id, std::string(32, 'c'), f.hash, p) == 1 && p.calls.empty()); });
  Test("helper_ready cannot install", [] { Fixture f; f.StageJob(); Fake p(f); assert(p.RunJob() == 1 && p.calls.empty()); });
  Test("cancelled control", [] { Fixture f; f.Ready(); f.Change([](auto& c) { c["stage"] = "cancelled"; }); Fake p(f); assert(p.RunJob() == 1 && p.calls.empty()); });
  Test("stale active job cannot install", [] {
    Fixture f; f.Ready(); auto c = Load(f.work + "/updates/active.json"); c["session"] = std::string(32, 'c');
    SaveJson(f.work + "/updates/active.json", c); Fake p(f); assert(p.RunJob() == 1 && p.calls.empty());
  });
  Test("cancel during release wait", [] {
    Fixture f; f.Ready(); Fake p(f); p.released = false;
    p.on_release = [&] { f.Change([](auto& c) { c["stage"] = "cancelled"; }); };
    assert(p.RunJob() == 1 && p.calls.empty());
  });
  Test("Home race after home start prevents install", [] {
    Fixture f; f.Ready(); Fake p(f);
    p.on_home = [&] { f.Change([](auto& c) { c["homeEpoch"] = Json::UInt64(8); }); };
    assert(p.RunJob() == 1 && p.calls.size() == 1);
  });
  Test("mutation during home prevents install", [] {
    Fixture f; f.Ready(); Fake p(f); p.on_home = [&] { Save(f.dir + "/verified.amr", "abd"); };
    assert(p.RunJob() == 1 && p.calls.size() == 1);
  });
  Test("cancel after install suppresses relaunch", [] {
    Fixture f; f.Ready(); Fake p(f);
    p.on_install = [&] { f.Change([](auto& c) { c["stage"] = "cancelled"; }); };
    assert(p.RunJob() == 1 && p.calls.size() == 2);
  });
  Test("wrong installed package identity prevents relaunch", [] {
    Fixture f; f.Ready(); Fake p(f); p.on_install = [&] { p.wrong_digest = true; };
    assert(p.RunJob() == 1 && p.calls.size() == 2);
  });
  Test("CLI failure preserves AMR", [] { Fixture f; f.Ready(); Fake p(f); p.fail_cli = true; assert(p.RunJob() == 1 && p.calls.size() == 1); assert(access((f.dir + "/verified.amr").c_str(), R_OK) == 0); });
  Test("invalid or own Home rejected", [] {
    for (const auto& home : {std::string(), std::string(kAppId), std::string("12;false")}) {
      Fixture f; f.Ready(); Fake p(f); p.home = home; assert(p.RunJob() == 1 && p.calls.empty());
    }
  });
  Test("live consumer is never killed", [] {
    Fixture f; f.job.consumers = {{static_cast<int>(getpid()), 1}};
    assert(!ConsumersGone(f.job)); assert(kill(getpid(), 0) == 0);
  });
  Test("real mapped package detected via injected proc inventory", [] {
    Fixture f; std::string pkg = f.work + "/pkg";
    assert(mkdir(pkg.c_str(), 0700) == 0); Save(pkg + "/library", std::string(4096, 'x'));
    int fd = open((pkg + "/library").c_str(), O_RDONLY); assert(fd >= 0);
    void* map = mmap(nullptr, 4096, PROT_READ, MAP_PRIVATE, fd, 0); assert(map != MAP_FAILED); close(fd);
    std::ifstream maps("/proc/self/maps"); std::string data((std::istreambuf_iterator<char>(maps)), {});
    std::string proc = f.work + "/proc";
    assert(mkdir(proc.c_str(), 0700) == 0 && mkdir((proc + "/123").c_str(), 0700) == 0);
    assert(mkdir((proc + "/123/fd").c_str(), 0700) == 0);
    Save(proc + "/123/maps", data);
    int proc_fd = open(proc.c_str(), O_RDONLY | O_DIRECTORY); assert(proc_fd >= 0);
    assert(!NoPackageReferences(proc_fd, {pkg}));
    assert(munmap(map, 4096) == 0);
    Save(proc + "/123/maps", ""); assert(NoPackageReferences(proc_fd, {pkg}));
    assert(symlink((pkg + "/library").c_str(), (proc + "/123/fd/7").c_str()) == 0);
    assert(!NoPackageReferences(proc_fd, {pkg}));
    assert(unlink((proc + "/123/fd/7").c_str()) == 0);
    Save(proc + "/123/maps", "0-1 r-xp 0 0:0 1 " + pkg + "/library (deleted)\n");
    assert(!NoPackageReferences(proc_fd, {pkg})); close(proc_fd);
  });
  Test("actual executor argv env response timeout descendants", [] {
    int exe = open("/proc/self/exe", O_RDONLY | O_CLOEXEC); assert(exe >= 0);
    setenv("MALI_PLATFORM", "must-not-reach-child", 1);
    assert(ExecuteCliFd(exe, {"fixture-ok", "a ; touch /should-never-exist"}, 5000));
    assert(!ExecuteCliFd(exe, {"fixture-error"}, 5000));
    assert(!ExecuteCliFd(exe, {"fixture-exit"}, 5000));
    assert(!ExecuteCliFd(exe, {"fixture-malformed"}, 5000));
    assert(!ExecuteCliFd(exe, {"fixture-sleep"}, 50));
    assert(ExecuteCliFd(exe, {"fixture-escape"}, 5000));
    pid_t unrelated = fork(); assert(unrelated >= 0);
    if (!unrelated) { sleep(30); _exit(0); }
    assert(ExecuteCliFd(exe, {"fixture-grandchild"}, 5000));
    assert(kill(unrelated, 0) == 0 && kill(unrelated, SIGKILL) == 0);
    int cleanup; assert(waitpid(unrelated, &cleanup, 0) == unrelated);
    int status; errno = 0; assert(waitpid(-1, &status, WNOHANG) == -1 && errno == ECHILD);
    unsetenv("MALI_PLATFORM"); close(exe);
  });
  Test("native control commits exact session and Home cancellation increments epoch", [] {
    Fixture f; f.StageJob(); Job stale = f.job; stale.session = std::string(32, 'd');
    ReleaseFlags released{true, true, true, true, true};
    assert(!CommitAfterTeardown(f.work, stale, f.hash, released));
    assert(!CommitAfterTeardown(f.work, f.job, f.hash, {}));
    assert(CommitAfterTeardown(f.work, f.job, f.hash, released));
    assert(!CancelOnHome(f.work, stale, f.hash));
    assert(CancelOnHome(f.work, f.job, f.hash));
    auto c = Load(f.dir + "/control.json");
    assert(c["stage"] == "cancelled" && c["homeEpoch"].asUInt64() == f.job.home_epoch + 1);
    assert(!CommitAfterTeardown(f.work, f.job, f.hash, released));
  });
  Test("real native Platform A/B registration expanded payload and cached framework", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); f.Prepare(p);
    assert(p.Admitted() && p.Released(f.f.job));
    assert(Run(f.f.work, f.f.job.job_id, f.f.job.session, f.f.hash, p) == 0 && f.calls == 3);
    assert(p.Installed().payload_sha256 == f.f.job.target_payload_sha256);
  });
  Test("native Platform cannot admit unqualified or mismatched cohorts", [] {
    NativeFixture f; NativePlatform snapshot(f.cohort, f.paths); f.Prepare(snapshot);
    NativePlatform none({}, f.paths); none.Bind(f.f.job); assert(!none.Admitted());
    auto wrong = f.cohort; wrong.framework_sha256 = Sha("wrong");
    NativePlatform mismatch(wrong, f.paths); mismatch.Bind(f.f.job); assert(!mismatch.Admitted());
    wrong = f.cohort; wrong.unlinks_old_inodes = false;
    NativePlatform inplace(wrong, f.paths); inplace.Bind(f.f.job); assert(!inplace.Admitted());
    Save(f.paths.proc + "/123/stat", "123 (miniapp) Z 0\n"); assert(!snapshot.Admitted());
  });
  Test("native admission reasons report the same real gate without CLI effects", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); p.Snapshot(f.f.job);
    assert(p.CheckAdmission().allowed && f.calls == 0);
    auto wrong = f.cohort; wrong.framework_sha256 = Sha("wrong");
    NativePlatform mismatch(wrong, f.paths); mismatch.Bind(f.f.job);
    assert(mismatch.CheckAdmission().reason == "cohort_binary_mismatch" && f.calls == 0);
    wrong = f.cohort; wrong.distinct_library_sonames = false;
    NativePlatform unqualified(wrong, f.paths); unqualified.Bind(f.f.job);
    auto missing = unqualified.CheckAdmission();
    assert(!missing.allowed && missing.reason == "cohort_not_source_qualified" &&
           missing.missing == std::vector<std::string>{"distinct_library_sonames"});
    wrong = f.cohort; wrong.system_files.push_back(wrong.system_files[0]);
    NativePlatform duplicate(wrong, f.paths); duplicate.Bind(f.f.job);
    assert(duplicate.CheckAdmission().missing == std::vector<std::string>{"installer_loader_closure"});
    // A source-qualified fixture is not a way to populate the production cohort.
    assert(!CheckInstallAdmission(f.f.job).allowed && !CheckInstallCapability().allowed);
  });
  Test("split registry root observed on firmware is not silently guessed", [] {
    NativeFixture f;
    Mkdirs(f.f.work + "/userdata/miniapp/data/mini_app/pkg");
    assert(rename((f.f.work + f.root + "/packages.json").c_str(),
        (f.f.work + "/userdata/miniapp/data/mini_app/pkg/packages.json").c_str()) == 0);
    NativePlatform p(f.cohort, f.paths);
    bool rejected = false;
    try { p.Snapshot(f.f.job); } catch (const std::exception&) { rejected = true; }
    assert(rejected && f.calls == 0);
    assert(access((f.app + "/a/index.js").c_str(), R_OK) == 0);
  });
  Test("native Platform rejects foreign retained mappings and cross slot hardlinks", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); f.Prepare(p);
    Mkdirs(f.paths.proc + "/124/fd");
    Save(f.paths.proc + "/124/maps", "0-1 r-xp 0 0:0 1 " + f.root + "/" + kAppId + "/a/index.js\n");
    assert(!p.Released(f.f.job));
    Save(f.paths.proc + "/124/maps", ""); assert(p.Released(f.f.job));
    Mkdirs(f.app + "/b");
    assert(link((f.app + "/a/index.js").c_str(), (f.app + "/b/index.js").c_str()) == 0);
    assert(!p.Released(f.f.job));
  });
  Test("native Platform rejects changed payload and duplicate registration", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); f.Prepare(p);
    Save(f.app + "/a/index.js", "changed"); assert(!p.Released(f.f.job));
    f.Slot("a", f.f.job.current);
    auto registry = Load(f.f.work + f.root + "/packages.json");
    registry["packages"].append(registry["packages"][0]);
    SaveJson(f.f.work + f.root + "/packages.json", registry);
    bool rejected = false; try { p.Installed(); } catch (...) { rejected = true; } assert(rejected);
  });
  Test("native Platform rejects wrong expanded installed bytes", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); f.Prepare(p); f.corrupt_target = true;
    assert(Run(f.f.work, f.f.job.job_id, f.f.job.session, f.f.hash, p) == 1 && f.calls == 2);
  });
  Test("native registry HOME is unique and boolean typed", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths);
    assert(p.Home() == "1234567890");
    std::string path = f.f.work + "/etc/miniapp/resources/local_packages.json";
    auto home = Load(path); home["PackageList"][0]["SystemApp"] = 1; SaveJson(path, home);
    bool rejected = false; try { p.Home(); } catch (...) { rejected = true; } assert(rejected);
    home["PackageList"][0]["SystemApp"] = true;
    auto other = home["PackageList"][0]; other["id"] = "9876543210";
    home["PackageList"].append(other); SaveJson(path, home);
    rejected = false; try { p.Home(); } catch (...) { rejected = true; } assert(rejected);
  });
  Test("native payload symlink and changed installer closure fail closed", [] {
    NativeFixture f; NativePlatform p(f.cohort, f.paths); f.Prepare(p);
    assert(unlink((f.app + "/a/index.js").c_str()) == 0);
    assert(symlink((f.f.work + "/source.amr").c_str(), (f.app + "/a/index.js").c_str()) == 0);
    assert(!p.Released(f.f.job));
    assert(unlink((f.app + "/a/index.js").c_str()) == 0); f.Slot("a", f.f.job.current);
    Save(f.f.work + "/bin/miniapp_cli", "replaced"); assert(!p.Admitted());
  });
  Test("unmapped branch goes HOME then scans all proc without framework exemption", [] {
    NativeFixture f; auto policy = UnmappedPolicy(f);
    auto command = f.paths.command;
    f.paths.command = [&](const auto& args, int fd, unsigned timeout) {
      if (args == std::vector<std::string>({"start", "1234567890", "index"}))
        Save(f.paths.proc + "/123/maps", "");
      return command(args, fd, timeout);
    };
    NoReferencesPlatform p(policy, f.paths); PrepareUnmapped(f, p);
    assert(p.Admitted() && p.ReadyForHome(f.f.job) && !p.Released(f.f.job));
    assert(Run(f.f.work, f.f.job.job_id, f.f.job.session, f.f.hash, p) == 0 && f.calls == 3);
    assert(!CheckNoReferencesInstallCapability().allowed && !CheckInstallAdmission(f.f.job).allowed);
  });
  Test("unmapped branch retained shared MiniApp maps stop after HOME never install", [] {
    NativeFixture f; NoReferencesPlatform p(UnmappedPolicy(f), f.paths); PrepareUnmapped(f, p);
    assert(Run(f.f.work, f.f.job.job_id, f.f.job.session, f.f.hash, p) == 1 && f.calls == 1);
    assert(Load(f.f.dir + "/result.json")["error"] == "package_references_present_or_release_unproven");
    assert(access((f.f.dir + "/verified.amr").c_str(), R_OK) == 0);
    assert(access((f.app + "/a/index.js").c_str(), R_OK) == 0);
  });
  Test("unmapped branch rejects deleted mappings FD cwd exe and unknown observations", [] {
    NativeFixture f; NoReferencesPlatform p(UnmappedPolicy(f), f.paths); PrepareUnmapped(f, p);
    Save(f.paths.proc + "/123/maps", "");
    assert(p.Released(f.f.job));
    const auto target = f.root + "/" + kAppId + "/a/index.js";
    Save(f.paths.proc + "/123/maps", "0-1 r-xp 0 0:0 1 " + target + " (deleted)\n");
    assert(!p.Released(f.f.job));
    Save(f.paths.proc + "/123/maps", "");
    for (const auto& link : {"fd/7", "cwd"}) {
      auto path = f.paths.proc + "/123/" + link;
      assert(symlink(target.c_str(), path.c_str()) == 0);
      assert(!p.Released(f.f.job)); assert(unlink(path.c_str()) == 0);
    }
    Mkdirs(f.paths.proc + "/124/fd"); Save(f.paths.proc + "/124/maps", "");
    assert(symlink(target.c_str(), (f.paths.proc + "/124/exe").c_str()) == 0);
    assert(!p.Released(f.f.job)); assert(unlink((f.paths.proc + "/124/exe").c_str()) == 0);
    assert(unlink((f.paths.proc + "/124/maps").c_str()) == 0);
    assert(mkdir((f.paths.proc + "/124/maps").c_str(), 0700) == 0);
    assert(!p.Released(f.f.job));
  });
  Test("unmapped branch has distinct data reader serialization qualification", [] {
    NativeFixture f; auto policy = UnmappedPolicy(f);
    NoReferencesPlatform p(policy, f.paths); PrepareUnmapped(f, p);
    NativePlatform retained(f.cohort, f.paths); retained.Bind(f.f.job);
    assert(!retained.Admitted());
    for (unsigned missing = 0; missing < 3; ++missing) {
      auto incomplete = policy;
      if (missing == 0) incomplete.synchronous_proc_fd_reader = false;
      if (missing == 1) incomplete.preserves_user_data = false;
      if (missing == 2) incomplete.serializes_install_and_launch = false;
      NoReferencesPlatform rejected(incomplete, f.paths); rejected.Bind(f.f.job);
      assert(!rejected.Admitted() && rejected.CheckAdmission().missing.size() == 1);
    }
    // All old A/B/SONAME booleans remain unused, not filled with fake evidence.
    assert(p.Admitted() && !CheckNoReferencesInstallCapability().allowed);
  });
  Test("unmapped workspace cannot live within the scanned application tree", [] {
    NativeFixture f; NoReferencesPlatform p(UnmappedPolicy(f), f.paths); p.Snapshot(f.f.job);
    Mkdirs(f.app + "/data/work");
    int amr = open((f.f.work + "/source.amr").c_str(), O_RDONLY | O_CLOEXEC);
    int helper = open("/proc/self/exe", O_RDONLY | O_CLOEXEC); assert(amr >= 0 && helper >= 0);
    bool rejected = false;
    // Stage sees real canonical host paths; map the fixture's device root to
    // that host path for this direct (non-NativePaths) ownership check.
    f.f.job.package_root = f.f.work + f.root;
    try { Stage(f.app + "/data/work", f.f.job, amr, helper); } catch (...) { rejected = true; }
    close(amr); close(helper); assert(rejected);
    assert(access((f.app + "/data/work/updates").c_str(), F_OK) != 0);
  });
  if (argc == 2) Test("copied production entrypoint denies unqualified install", [&] {
    Fixture f;
    int amr = open((f.work + "/source.amr").c_str(), O_RDONLY | O_CLOEXEC);
    int helper = open(argv[1], O_RDONLY | O_CLOEXEC); assert(amr >= 0 && helper >= 0);
    f.hash = Stage(f.work, f.job, amr, helper); close(amr); close(helper);
    f.dir = f.work + "/updates/" + f.job.job_id;
    assert(CommitAfterTeardown(f.work, f.job, f.hash, {true, true, true, true, true}));
    pid_t child = fork(); assert(child >= 0);
    if (child == 0) {
      char* env[] = {const_cast<char*>("PATH=/usr/bin:/bin"), const_cast<char*>("HOME=/"), nullptr};
      std::string exe = f.dir + "/pen-update-install";
      char* args[] = {const_cast<char*>(exe.c_str()), const_cast<char*>(f.work.c_str()),
                     const_cast<char*>(f.job.job_id.c_str()), const_cast<char*>(f.job.session.c_str()),
                     const_cast<char*>(f.hash.c_str()), nullptr};
      execve(exe.c_str(), args, env); _exit(127);
    }
    int status; assert(waitpid(child, &status, 0) == child);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 1);
    assert(Load(f.dir + "/result.json")["error"] == "self_update_not_admitted");
    assert(access((f.dir + "/verified.amr").c_str(), R_OK) == 0);
  });
  std::cout << count << " installer tests passed\n";
  return 0;
}
