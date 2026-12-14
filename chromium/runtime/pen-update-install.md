<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Native Update Install Handoff

The following contract describes the legacy CLI/helper backend. The independent
Falcon in-process bridge is documented in
[`CHROMIUM_UPDATE_BRIDGE_STATUS.md`](../../tools/CHROMIUM_UPDATE_BRIDGE_STATUS.md).
Its capability and resource receipts never populate either legacy cohort.

This helper owns no supervisor exit policy. The parent alone interprets normal
exit 71 as `update_install`; 72..76 remain unchanged. Never call `Run` inside the
shared MiniApp process. Run the private copied executable, once, as a separately
owned and reaped child. There is no production test-mode, path override, shell,
uninstall, reboot, module removal, process-kill fallback, or retry.

## Verified Download Boundary

For an ordinary Chromium session, the download controller retains the AMR and
writes `verified.v1.json` beside it in the private per-URL download directory.
The record binds the browser session and generation, channel, current and
target versions, application identity, archive size/hash and launch-contract
hash. It authorizes neither shutdown nor installation. A new transfer for
that URL invalidates the old record before it can replace the candidate.
Receipt storage failure keeps the archive and prevents the install callback.

There is no Falcon launcher integration in this batch. The supervisor rejects
code 71 without an admitted handoff and does not use it as a CPU retry request.
The legacy one-shot helper below is not invoked by the Chromium download UI.

## Parent API

- UI/native bridge: include `pen-update-native-adapter.h` and call
  `PenUpdateGetInstallCapabilityV1(&result, sizeof(result))`. Return 0 means the
  inspection completed, not that installation is available. Require ABI 1 and
  `available == 1`; otherwise show a localized `reason`/`missing_contracts`, keep
  the verified download, and do not request exit 71. This C POD boundary avoids
  linking Chromium libc++ types to the native libstdc++ API. The wrapper is
  already implemented in `pen-update-install.cc`/the native API archive.
- Native libstdc++ code may call `CheckInstallCapability()` for the same compiled
  check and `CheckInstallAdmission(job)` to recheck a prepared native snapshot.
  Neither writes files, runs the CLI, or admits evidence from job/environment
  data. `CheckInstallExit(state)` accepts only normal exit 71, no Home cancellation
  and all five native release acknowledgements. It does not commit or spawn.
- On the native IO worker, fill `Job` from native session state and the parent's
  verified ZIP: current/target stable `MAJOR.MINOR.PATCH`, fresh lowercase-hex
  32-character job/session IDs, entire AMR SHA-256/size, framework PID/start ticks,
  complete browser/supervisor/GPU/Weston consumer identities, and **every** expanded
  regular ZIP file as `Payload{path,size,sha256}`. No symlinks or duplicate paths.
- Call `PrepareIntent(workdir, job, amr_fd, helper_fd)`. It fills the native slot,
  inode and expanded identity fields and returns the immutable intent SHA-256.
  The workdir is the native absolute `data/browser/chromium` directory, owned
  0700. Nothing outside its new `updates/<job>` is written by preparation.
- Spawn `updates/<job>/pen-update-install` with argv
  `{helper, workdir, job.job_id, job.session, intent_sha256}` and **only**
  `PATH=/usr/bin:/bin`, `HOME=/`, `LANG=C`, `LC_ALL=C`; clear inherited FDs except
  stdio. In particular clear loader, Mali, Weston and replaced-runtime variables
  **before exec**, not merely in the child's main function.
- Before running the child, after normal supervisor exit 71, call
  `CommitAfterTeardown(workdir, job, digest, ReleaseFlags)` with all five native
  acknowledgements true, including no-owned-resource cases. Missing process
  identities or guessed release flags are not proof. It commits `update_install`
  only when consumers are gone. Preparation itself leaves `helper_ready`.
- Call `CancelOnHome(workdir, job, digest)` on native Home/cancel. It compares the
  exact job/session/epoch, increments the epoch and cancels both records. False
  means cancellation was **not acknowledged** (including contention or stale
  session); handle/retry that explicitly. It never cancels a newer job.
  Feed explicit user intent here, not the expected leave notification from the
  helper-owned registry-HOME transition or orderly exit-71 teardown.

All writers use `updates/session.lock`, not a per-job lock. `updates/active.json`
and the job's `control.json` contain equal `{jobId,session,intentSha256,stage,
homeEpoch,release}` records; mismatches fail closed. The immutable `intent.json`
contains the Job snapshot and helper digest. Records and AMR are 0600, directories
0700, executable 0700. Rename+fsync commits records; an exclusive attempt file
prevents replay. Private terminal `result.json` is never overwritten. Errors keep
the verified AMR. A crash between the two record renames is deliberately unsafe.

Home/cancel committed before `installing` prevents installation. After that
irreversible commit it suppresses relaunch, not an already-submitted framework
operation. The helper holds the session lock over the final index launch; that
launch is the relaunch decision's linearization point.

## Source-Qualified Cohort Gate

`pen-update-install-cohort.h` intentionally contains no accepted cohort. The real
`NativePlatform` is implemented and tested, but its default admission is closed.
Only reviewed source-qualified hardware acceptance may populate `CompiledCohort`:
framework/CLI hashes, full installer/loader implementation-file closure, evidence
digest, exact canonical package root, board-compatible/kernel digest, owned
module list, and proven inactive-slot, unlink-old-inodes, distinct-library-SONAME
and synchronous `/proc/<helper>/fd/N` reader/completion contracts. No job JSON,
environment, marker, old AMR or existing ordinary-update observation enables it.

Registry support is deliberately exact: `packages.json` has `packages` entries
with `appid`, `version`, and `installPath` selecting this app's `a/` or `b/`;
expanded `manifest.json` has `appid/version`, and `assets/browser-app.json` has
`appId/version` (`appid` also accepted). Unsupported firmware schemas fail closed.
The complete expanded file inventory, not a nonexistent installed AMR, determines
installed identity. Extra, missing, changed, linked or cross-slot-aliased files
are unsafe. A/B success must select the opposite slot and match the target tree.

Only the pinned shared MiniApp may retain package mappings, and only under that
qualified contract with disjoint slot inodes. All other mappings, descriptors,
working directories, unknown process observations, live consumers or owned
modules block. The helper never kills a foreign process or the shared framework.
Source qualification must also cover framework serialization against competing
installs and the CLI's completion semantics, not just its exit status.

## Separate No-Reference Path

`InstallSafety::kNoPackageReferences` selects a distinct `NoReferencesCohort` and
`NoReferencesPlatform`; it never fills or bypasses `CompiledCohort`'s A/B/SONAME
booleans. `CompiledNoReferencesCohort()` is also empty, so production admission
is closed for both paths. Its separate capability check is
`CheckNoReferencesInstallCapability()`.

This path still requires pinned implementation/hardware identities plus reviewed
reader completion, user-data preservation and install/launch serialization. The
last contract must prevent reopening the old package during the final-scan/install
window; merely observing two CLI calls in sequence is not such a guarantee.
The caller must still pass the current-source archive verifier before preparation.

After all native consumers/resources are released, it starts registry HOME and
then calls `NoPackageReferences` over the entire selected app tree, without a
framework/self/deleted-map/FD/cwd exemption, immediately before installation.
Unknown observations deny installation. The helper does not unload JSAPI code,
restart MiniApp, kill foreign readers, or waive the installed full-tree digest.
Unrecognized framework file renaming/ELF modification therefore still fails full
verification rather than silently ignoring libraries.

The immutable intent binds `safetyMode`. For this path preparation rejects a
workspace inside any known app tree: the copied helper and its open AMR/journal
would otherwise be package references themselves. The native host must supply
an owned canonical 0700 workspace outside those trees, not a JS-supplied path.
The helper starts with cwd `/` and closed inherited descriptors. A retained
shared MiniApp library stops the operation after HOME; no install is submitted.

## Read-Only Y02/Y07 Audit, 2026-11-02

Both devices remain AArch64. Only explicit-serial reads/pulls were performed;
no install, start/HOME, touch, module/driver operation, process kill or user-data
change was made. Current framework identities are Y02 PID224/start87 and Y07
PID273/start89. Their target registration is version1.0.0 in the external `a/`
slot. The shared MiniApp currently retains26/491 distinct target library paths,
including25/490 deleted paths respectively. This is a current reference blocker,
not a new claim that an unperformed HOME action will release them.

The physical package root is `/userdisk/secondary/miniapp/data/mini_app/pkg`, but
the registry is `/userdata/miniapp/data/mini_app/pkg/packages.json`. On Y07,
`/userdata/miniapp` is a symlink to `/systemdata/miniapp`; qualification must use
the actual canonical registry path. A compiled `registry_path` can explicitly
select a separately located registry; parent-component aliases and guessed roots
remain rejected. No observed device path has been populated into either cohort.

Live hashes (Y02, Y07 respectively):

- MiniApp: `2bb8b85ada7f84c1279be0f4d7edfdbc936d9130528bc3658f2c6430765ad6bb`,
  `676e7fdf580d919f0f49a7eae813cc9c51f884b80cf458a04632d2116da954ed`.
- CLI: `6a61082d6f5d83087321204c2bd7bccd288483ae38cb95c8c15bda924f8caf86`,
  `11b12fb059be5d0e901bb35cc4a7aee778f1cb54ae2717689fdd8f7de1a3071c`.
- Falcon: `91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58`,
  `5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26`.

The local stock Y07 Falcon matches its live hash. Its exported package-manager
and ELF-rewrite symbols are implementation leads, not reviewed source closure.
The inspected SDK/docs/backups did not provide matching package-manager source.
Both pulled CLI implementations contain the `install:`/`start:` response prefix;
Y02's install path at0x1680 prints the prefix then the HTTP JSON response. The
current strict executor accepts pure JSON only and therefore fails closed for
that output. Prefix compatibility was not broadened during this frozen batch.

Existing ordinary host installs establish that file-path CLI installation works;
they do not establish the memfd reader or concurrent self-update contract. The
installed-launcher fixture explicitly waits for slot convergence after CLI reply.
AMR uses `libs/libjsapi_browser_12345.so`, whereas installed mappings have an
additional suffix. Full verification needs an audited exact transform, not an
exclusion of these files.

The smallest next qualification receipt must bind each device's exact closure
and demonstrate: current-source1.0.1 archive acceptance; reader lifetime through
framework completion; precise installed payload/ELF transformation; unchanged
user data; and either the retained-framework A/B contract or the independent
zero-reference/exclusive-install window. Failed/no-reference observations must
stay failures. This batch delivers download/check plus explicit unsupported
automatic installation, not completed automatic update.

Supervisor integration remains parent-owned: classify normal71 as orderly in
the stop-status helper; exclude71 from the one-shot CPU fallback predicate;
emit `update_install` only after the native release fence; preserve72..76;
and let the external native parent commit/spawn only after reaping the supervisor
itself (which is in `Job.consumers`). Home/cancel wins. An exit code alone is not
a release receipt. The build-input manifest also needs to fingerprint the new
`pen-update-native-adapter.h` along with the existing installer headers.

The AMR submitted to the fixed `/bin/miniapp_cli` is a freshly hashed sealed memfd;
the helper retains it until synchronous completion and installed verification.
The CLI reply may be a JSON object or the exact matching `install:`/`start:`
line followed by a JSON object. Unrelated output, an unsuccessful child exit,
or a nonzero `ret` still fail. A successful reply is not installation evidence
without the installed-tree and identity checks below the command boundary.
CLI argv is passed directly with a neutral environment. An inherited seccomp
filter prevents CLI descendants from leaving the owned process group; cleanup
kills and reaps that group only, keeping the leader identity pinned until then.
Deadlines bound normal userspace waits. Uninterruptible kernel I/O can prevent
prompt SIGKILL/reaping and must not be represented as a confirmed installation.

## Build And Qualification

`python3 chromium/scripts/build_update_install.py` builds AArch64 helper +
`libpen-update-install.a` in a new directory. The manifest supplies API archive
link inputs/flags; no dynamic GLib, JsonCpp, C++ or Mali runtime is required.
Host tests use `--host-test`; ASan/UBSan uses `--host-test --sanitize` (non-PIE
host test binaries per repository policy; production stays PIE).

Each build retains relinkable objects, exact dependency/archive/header/compiler
fingerprints and verbatim dependency notices. Static GLib's corresponding-source
and relinking obligations still apply; local build/ABI tests are not public
release or device admission. No installation/device mutation is part of tests.
