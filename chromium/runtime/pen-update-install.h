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
#ifndef PEN_UPDATE_INSTALL_H_
#define PEN_UPDATE_INSTALL_H_
#include "../shared/pen-update-job.h"
#include <functional>

namespace pen_update {
// Stage copies both opened regular input FDs, hashes the private copy, writes
// immutable intent, and returns its digest. workdir must be owned 0700, reached
// without symlinks. Execute <workdir>/updates/<job>/pen-update-install with argv
// {helper, workdir, jobId, session, intentSha256}, neutral env and no inherited
// FDs except stdio. Spawn/reap ownership belongs to the native parent.
std::string Stage(const std::string& workdir, const Job&, int amr_fd,
                  int helper_fd);

struct Identity {
  std::string app_id, version, payload_sha256, slot;
};
struct InstallIdentity {
  // Compiled source-qualified acceptance, NOT an on-device marker or JS flag.
  std::string evidence_sha256, framework_sha256, cli_sha256, hardware_sha256;
  std::string package_root; // Exact canonical .../mini_app/pkg (no aliases).
  std::string registry_path; // Empty means package_root/packages.json (legacy).
  std::vector<Payload> system_files; // Canonical absolute installer/loader closure.
  std::vector<std::string> owned_modules;
};
struct Cohort : InstallIdentity {
  bool inactive_slot_only = false, unlinks_old_inodes = false;
  bool distinct_library_sonames = false, synchronous_proc_fd_reader = false;
};
// Separate qualification: no old-slot/SONAME exemptions. None of these fields
// can be supplied through a Job, environment variable or JS callback.
struct NoReferencesCohort : InstallIdentity {
  bool synchronous_proc_fd_reader = false;
  bool preserves_user_data = false;
  bool serializes_install_and_launch = false;
};
struct NativePaths {
  std::string prefix; // Empty in production; fixture filesystem root in tests.
  std::string proc = "/proc";
  std::string registry; // Fixed compiled canonical registry, or host fixture.
  std::function<bool(const std::vector<std::string>&, int, unsigned)> command;
};
class NativePlatform;
// No filesystem writes or CLI invocation. Call before preparing/tearing down a
// download. Empty compiled qualification returns cohort_not_source_qualified
// with the exact absent contracts. It cannot be enabled by environment/job data.
InstallAdmission CheckInstallCapability();
InstallAdmission CheckNoReferencesInstallCapability();
// Recheck the compiled cohort against a native PrepareIntent snapshot. This is
// admission only, not resource release; the helper rechecks again before install.
InstallAdmission CheckInstallAdmission(const Job&);
// Pure native exit fence; unrelated 72..76 are never update handoffs. Native
// parent must still CommitAfterTeardown AFTER the supervisor itself is reaped.
// This does not infer resource release from an exit code or spawn any process.
InstallAdmission CheckInstallExit(const InstallExitState&);
// Parent IO worker: snapshots current registration/payload/inodes, verifies the
// target inventory, then calls Stage. Default cohort is unqualified but allows
// preparing a verified, non-installable job. No device writes are performed.
std::string PrepareIntent(const std::string& workdir, Job&, int amr_fd,
                          int helper_fd);
bool CommitAfterTeardown(const std::string& workdir, const Job&,
                         const std::string& intent_sha256, ReleaseFlags);
bool CancelOnHome(const std::string& workdir, const Job&,
                  const std::string& intent_sha256);
// Boundary for qualified device observations; no JS-supplied release receipt
// can implement this contract. Production defaults deny admission. Tests inject
// these observations into the SAME Run path, never into the CLI entrypoint.
class Platform {
 public:
  virtual ~Platform() = default;
  virtual void Bind(const Job&) {}
  virtual bool Admitted() = 0;
  virtual bool Released(const Job&) = 0;
  virtual bool ReadyForHome(const Job& job) { return Released(job); }
  virtual std::string Home() = 0;  // Unique registry SystemApp=true Category=HOME.
  virtual Identity Installed() = 0; // Unique registered a/b + full expanded digest.
  virtual bool Command(const std::vector<std::string>& argv, int package_fd,
                       unsigned timeout_ms) = 0;
};
// Uses exactly the production observations/CLI implementation; paths/CLI IO can
// be injected by native tests, never by main(), environment or job JSON.
class NativePlatform final : public Platform {
 public:
  explicit NativePlatform(Cohort, NativePaths = {});
  void Bind(const Job&) override;
  InstallAdmission CheckAdmission();
  bool Admitted() override;
  bool Released(const Job&) override;
  std::string Home() override;
  Identity Installed() override;
  bool Command(const std::vector<std::string>&, int, unsigned) override;
  Identity Snapshot(Job&);
 private:
  Cohort cohort_;
  NativePaths paths_;
  Job job_;
};
class NoReferencesPlatform final : public Platform {
 public:
  explicit NoReferencesPlatform(NoReferencesCohort, NativePaths = {});
  void Bind(const Job&) override;
  InstallAdmission CheckAdmission();
  bool Admitted() override;
  bool ReadyForHome(const Job&) override;
  bool Released(const Job&) override;
  std::string Home() override;
  Identity Installed() override;
  bool Command(const std::vector<std::string>&, int, unsigned) override;
  Identity Snapshot(Job&);
 private:
  NoReferencesCohort cohort_;
  NativePaths paths_;
  Job job_;
};
// Returns 0 success, 1 private error/cancel. Never returns supervisor 71..76.
int Run(const std::string& workdir, const std::string& job_id,
        const std::string& session, const std::string& intent_sha256,
        Platform&);
// Actual fixed /bin/miniapp_cli executor; bounded process-group teardown/reap.
bool MiniappCommand(const std::vector<std::string>&, int package_fd,
                    unsigned timeout_ms);
// Low-level executor injection for native tests. The production entrypoint has
// no path override: it only opens /bin/miniapp_cli and passes that FD here.
bool ExecuteCliFd(int executable_fd, const std::vector<std::string>&,
                  unsigned timeout_ms);
bool ConsumersGone(const Job&); // /proc identities; never sends signals.
// proc_fd is an opened /proc directory (or fixture). Unknown/inaccessible process
// mappings/descriptors are unsafe. No process is killed to make this pass.
bool NoPackageReferences(int proc_fd, const std::vector<std::string>& roots);
}
#endif
