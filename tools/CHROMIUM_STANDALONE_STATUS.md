# Standalone Chromium Source Status

Date: 2026-10-31. Starting revision: `619ee079271eb5ce29e3b6e5b4613c0ff2cd34d2`.

## Separation Follow-up: 2026-11-01

The current source has no external symlinks or active imports from the old
`web_browser` tree. The GPU candidate was also checked with a Python audit hook
that rejects opens into the old project and removed backend/runtime trees:
621 Python file-open events completed without such a read. This checks the
Python candidate verifier, not arbitrary subprocess file access or hardware.
The stock source-kit mapping reads the sealed source kit and this repository.

The standalone gate now inspects code added by unified patches, including
multi-file patches. It previously exempted whole `.patch/.diff` files, allowing
an upstream patch to restore a legacy source/runtime dependency unnoticed.
Deleted lines, context, documentation and original notices remain reference
material; executable added lines and legacy destinations are checked.

`scripts/build-env.sh` now binds `PROJECT_ROOT` to its own checkout. An inherited
root from another project fails before build/setup actions; canonical aliases
of the same checkout remain valid. SDK, toolchain and output overrides remain
independent. The regression includes an existing foreign checkout, a missing
root and a same-checkout symlink without touching the foreign directories.

Remaining separation work is explicit rather than a blanket text replacement:

- `chromium/gpu_owner_inputs.py::_stock_source_inputs` still admits a fixed
  historical source-root hash and an enumerated 84-file mapping. It no longer
  opens that root, but a future KO build from this repository needs its own
  paired link/helper receipts, source kit and qualified cohort. Do not remove
  the identity checks or rewrite the historical receipts to admit it.
- `scripts/prepare_sdk.sh` still carries the former broad dependency list,
  including libsoup, Enchant and WOFF development packages. No current active
  build reference to those package names was found. Split the SDK package list
  by Chromium/platform/media requirements and prove a fresh SDK build before
  removing packages; the existing shared SDK is not pruned by this audit.
- `chromium/assemble_runtime.py` and several native helper builders still
  contain fixed SDK/toolchain/Weston locations although environment overrides
  are documented. These are shared build inputs, not reads of WPE source.
  Complete their path configuration separately, retaining recorded compiler
  arguments and input fingerprints rather than relabeling old artifacts.
- `scripts/build_gpu_helpers.sh`, `scripts/stage_gpu_runtime.sh` and
  `chromium/mali_inputs.py` need a source/compiler receipt for the staged EGL,
  GLES and GBM facades. The present GPU-stage descriptor binds payload and
  notices; it does not prove which facade source produced those ELF bytes.
  Preserve vendor-driver pins while adding a separate project-helper build
  receipt. A source-tree snapshot alone cannot supply that missing evidence.
- WPE source-companion links, original MIT attribution, rejection tests,
  process-conflict checks and app 8449 isolation are deliberate references.
  Replacing their text or moving the shared `/srv/wpe-build` root does not
  improve source independence and could lose provenance or user-data guards.

### Audit Repair Validation

Three GPT-6.1-sol/high workers implemented the ten audited source fixes:
home/session validation and menu return, launch URL/exit handling and DRM
connection status, evdev resynchronization, MPP encoding levels, and build/launch
input binding. The current contract is v2 with JSAPI build receipt schema 2;
separately compiled MPP implementations are checked against their source
receipts too. The encoder is ABI 2 / SONAME `.so.2` and requires rebuilding
both the library and embedder; historical ABI 1 receipts are not rewritten.

The complete `scripts/check_repo.sh` command list passed in segments. During
integration, old test assumptions about ABI rejection order, source-read
allowlists and first-presentation state were corrected and rerun. The final
C++11 fixture cleanup uses POSIX calls, retaining the JSAPI language standard.
Shared native ASan/UBSan and the standalone policy passed; conditional external
source tests retain their skips. Six changed Chromium translation units passed
syntax checking with the real pinned GN flags/headers, including the encoder.
This is not a linked ARM64 engine or an executed real-GURL test target.

Local run logs are `/tmp/chromium-sol-fixes-final-20261101.log`,
`/tmp/chromium-sol-fixes-remainder-20261101.log`,
`/tmp/chromium-sol-fixes-tail-20261101.log` and
`/tmp/chromium-sol-fixes-final-checks-20261101.log`. Earlier segment failures
remain visible; the final log covers the successful shared/C++11/policy tail,
not an uninterrupted full `npm test` run. Targeted repaired tests passed
separately. No AMR, installed binary, device data or device state was changed.

## Source Boundary

- Removed the WPE engine/backend, WebKit/GStreamer build recipes and optional
  legacy-runtime validation. Production is Chromium with the native supervisor.
- Moved the CPU DMA-BUF guard, gesture implementation/tests and Mali ABI helpers
  into Chromium-owned directories. Original bytes were checked before neutral
  naming; provenance and original hashes are in `chromium/shared/source-origins.json`.
- Removed WPE startup, runtime validation and environment branches from MiniApp
  and JSAPI. Missing engine selects Chromium; an explicit WPE engine fails.
- Removed automatic/manual WPE database import and sibling-app discovery.
  Existing Chromium data, schema, appId and directories remain unchanged.
- Device trial admission now requires the `chromium-standalone-v2` contract bound
  to the current production source inventory, completed engine/JSAPI build
  receipts and actual archived payloads. Missing contracts and obsolete import options fail before
  device launch; historical inspection does not promote an archived package.
- GPU inputs now require explicit `--gpu-stage`, with pinned driver, original
  notices and ABI verification. Helpers are `pen-gpu-probe` and
  `libpen-mali-gbm-compat.so`. Kernel inputs retain their separate source gates.
- Shared SDKs/upstream checkouts remain external inputs, not dependencies on the
  old project. Native outputs use `CHROMIUM_NATIVE_BUILD_ROOT`; the existing
  `CHROMIUM_BUILD_ROOT` remains the distinct Chromium host-tools/cache root.

## Host Evidence

- The final exported source directory without Git or the original project
  completed `npm test` with exit 0, including launch-contract regressions,
  real native state machines and shared ASan/UBSan tests. The final receipt
  records 2,059 source files; the export-only marker is not a repository file.
  Optional external-source/artifact cases retain their explicit skips.
- Independently verified 19 upstream notices/pins without byte changes.
- Actual file-access traces checked 6,659 fixture/compiler opens, 1,398
  incremental JSAPI build opens and 1,238 launch-contract regression opens
  without accesses to the old project/deleted trees.
  Leak checking was disabled only for the ptrace observation because LSan does
  not support ptrace; the separate sanitizer runs retain normal leak checking.
- `npm ci` installed the pinned dependencies in this repository. The Falcon
  checker returned zero but reports its existing optional `cnpm` recommendation;
  that result is not AMR build acceptance.
- JSAPI, cooperative platform and GPU helpers rebuilt as AArch64. ABI checks
  passed against the existing GLIBC/GLIBCXX ceilings. Mali staging and positive
  licensing/archive fixtures passed against the real pinned binary.
- Integration follow-up corrected the diagnostic taint guard to the actual
  native GPU-owner log and introduced artifact-bound launch admission after
  reproducing an old-package admission gap. The final full suite includes
  these changes; eight contract tests cover ten direct launch families and
  prove old packages fail before ADB. Standalone policy has 24 host tests.
- Media candidate caches now include the current project LICENSE hash and
  verify their actual license payload. Twelve regressions cover absent/stale
  identity and changed payloads; old sealed candidates are not rewritten.

Evidence and logs are outside Git under
`/home/ls-jl/dictpen/chromium-artifact-archives/standalone-20261031-validation/`.
`final-source-export.json` records exact final tested source hashes and
`npm-test-final.log` records the successful full run. Earlier attempts retain
their own receipts/logs and are not relabeled. The original project's branch,
tracked differences and untracked source hashes remain unchanged.

## Build Space And Engine Recovery

The attempted engine build verified 55 Chromium patches, the pinned ANGLE and
WebRTC patches, and 148 Git dependency revisions. Before GN, the disk guard
returned 75: `insufficient_space_before_start`, with 21,409,185,792 free bytes
against the 20 GiB reserve (21,474,836,480 bytes). Ninja was not started.

With explicit approval, removed only 94 older test AMR files (10,751,594,919
bytes) after checking their receipt hashes. Their directories, source, receipts
and test records remain. Current packages, all rollback directories and archived
AMRs outside the build package directory were preserved. The current served
package hash remains `588b3f72cdcc5809d6ca9ad66f133dea9fa703a94d1500655b94bc015b0050e1`.
The cleanup plan and per-file result are retained with the validation evidence.

The single six-job retry completed GN, the 11,061-target production dependency
gate, incremental compilation, linking and source/build fingerprint validation.
The new AArch64 `pen_browser` SHA256 is
`fc8b6dd6b252b91d6c9f31ca6b162ada8c722fbee8e926e0406d27a94d73702f`;
its ABI check passed the GLIBC 2.36 / GLIBCXX 3.4.29 ceilings.
`logs/standalone-engine-retry.log` and `logs/engine-build.json` identify this
successful attempt separately from the earlier disk-guard failure.
The saved pre-change ELF and small build receipts remain in
`chromium-artifact-archives/standalone-pre-619ee07/`.

## Runtime And Package Results

Rebuilt the direct MPP decoder and matching encoder with current license
identity. Their sealed candidates are `build/direct-mpp-0ca6925844c47ab7/candidate`
and `build/mpp-encoder-d0aee132b1895510/candidate` under the Chromium build root.
The source/build-bound engine notice bundle contains 274 components and 282
original license files. CPU and GPU runtime assembly passed ABI, dependency
closure, engine/overlay, notice and manifest checks. Static closure is not
device codec or driver acceptance.

Three app 8450 packages were generated under
`/srv/wpe-build/chromium-pen/packages/`:

| Package Directory | Configuration | AMR SHA256 |
| --- | --- | --- |
| `standalone-20261031-cpu/miniapp-3opon1ab` | CPU/VPU, no GPU inputs | `2be2990b2c7ca53337986a87c822fb4bd0a77a4171872783358e0a328cbd7e80` |
| `standalone-20261031-gpu/miniapp-m6afn9o2` | Existing GPU device only | `67693293a4bb9ab10c28c24e31fcf6f5ef1beac0300f56c371a9e4bd570626d3` |
| `standalone-20261031-stock-gpu/miniapp-gocpxtje` | Normal stock-owned GPU cohort, 600-second diagnostics | `8e67db240f0373ca156980ad721b5e3d8b379c391d39b2fcecec4ea357a974a0` |

Each contains `8001779591038450.1_0_0.amr`, with its package receipt. All three
pass current-source launch-contract checks. Verified identical expanded runtime
copies were removed afterwards, saving another 1,667,283,780 logical bytes;
AMRs, source, licenses and receipts remain. Two concurrent cleanup attempts
were rejected by the cleanup lock without deleting anything; separate retry
receipts record the successful sequential cleanup. Existing HTTP delivery and
its served archive were not changed.

These are development artifacts, not public-release or hardware acceptance.
The stock-owned package is deliberately bounded and is not an ordinary release.

## Stock GPU Source Portability

The normal sealed cohort no longer opens historical repository source paths.
Admission first validates the unchanged pinned archive, manifest, complete source
closure and original receipts. An explicit 84-file map then requires equal
historical receipt, exported-file and current standalone-source hashes. All 27
other external input checks, absolute helper pairing, module bytes/build notes,
GPL/vermagic checks and scope restrictions remain. Editing local driver source
still invalidates stale KOs. No historical receipt or source pin was rewritten.

Fifteen candidate tests pass, including the real cohort under forbidden-original-
source open guards; 24 runtime-boundary tests also pass. The unported historical
diagnostic fault cohort fails explicitly before opening its retired source
inputs. Normal stock ownership is supported; diagnostic fault-cohort relocation
is not claimed.

Full `npm test` passed from both `build-source-export.json` (2,059 files) and
the final `release-source-export.json` (2,060 files). The final run includes the
portable-KO changes and ASan/UBSan tests; its log is `npm-test-release.log`.
`portable-ko-tests.log` retains the separate 15-case check. These are distinct
checkpoints, not relabeled test receipts. An additional real file-access trace
of that check passes the standalone gate with 17,154 dependency opens and no
retired-repository/deleted-tree dependency. The final source gate counts the
export-only marker as one extra file. Code matches the release snapshot;
subsequent README/status-only updates are recorded separately.
`packages.json` binds the final archive hashes and explicitly records hardware
acceptance as false.

## Hardware Pending

Y07 and Y02 are online and AArch64, but both retain app 8450 under their actual
secondary data roots. No package was installed or browser started for this
source cleanup. Fresh-install actors must not bypass their ownership/data-
preservation check. Use preserved or separately authorized test data before
device regression. Do not overwrite WPE app 8449, delete existing data, flash
kernels or consume cloud-game time. All build and test jobs from this batch
have finished; no owned device process, forward, plane or module was created.

## Build-Bound Follow-up: 2026-11-01

The earlier hardware-pending entry describes that earlier batch. This follow-up
rebuilds the corrected engine, JSAPI, evdev platform, direct MPP, ABI-2 encoder
and GPU helpers, and performs preserving updates of the existing app8450.
Neither app8449 nor its user data is changed.

Separation changes:

- SDK selection is centralized in `chromium/sdk_config.py`; media/native
  overrides and the matching Buildroot target are recorded. The SDK preparation
  dependency list no longer directly requests unused Soup/Enchant/WOFF and
  related old-engine packages. The existing shared SDK is not pruned or copied.
- The sealed KO cohort retains exact source/module/receipt pins. Historical
  repository keys are parsed lexically and mapped to the verified source kit;
  they are not filesystem dependencies. New source cohorts still require new
  builds, source export, pin review and hardware qualification.
- GPU helper receipts bind the compiler/linker, actual compile/link dependency
  files, source and five outputs. Assembly copies the qualified outputs instead
  of rebuilding the shim/probe behind the receipt. Historical vendor-only
  inspection remains separate from mandatory current-source package admission.
- Current package admission also binds the new shared SDK configuration in
  direct-MPP/encoder source inventories and requires the GPU helper receipt.

The first assembly failed at pen-shell linking because an explicit Buildroot
toolchain was paired with the Linux-GNU target. The target was corrected and a
regression fixture added. That incomplete stage was removed; its failure log is
retained separately. It was never packaged or installed.

### Built And Installed Artifacts

- Engine SHA256: `537f63ca0eee0d465e4c94ceb91489b591affc55991009dbadb25804e2bf6fbd`.
- JSAPI SHA256: `e84df4ddaa564d32d6d70fcdd1942c7f7173f4180b8a1e8a72f21ebc36d9156c`.
- Runtime: `runtimes/pen-m150-537f63ca0eee-1364f7a503c74f26` under the build root;
  88 AArch64 ELF files pass ABI and static dependency closure checks.
- AMR: `packages/standalone-fixes-20261101/miniapp-z78b5e2i/8001779591038450.1_0_0.amr`.
- AMR SHA256: `d00ab4e96c3b09a7821ec5d2eddcec87d5f5ae896e69911a1767a12e1c4d705c`.

The build root is `/srv/wpe-build/chromium-pen`. The ordinary untimed package
uses the current `chromium-standalone-v2` launch contract and local keyboard;
no remote debugging or capture diagnostic is enabled. Engine notice discovery
records274 components and282 original files. These checks do not waive public
sandbox/licensing gates or qualify arbitrary kernel versions.

### Measured Device Results

| Device | Preserving install / physical index launch | Actual renderer | First presentation | Home cleanup |
| --- | --- | --- | --- | --- |
| Y07 `7G12000010905426` | Passed; data files unchanged before launch | GPU, native | 2.076s | Orderly; owned processes/plane returned |
| Y02 `MEA2300009007113` | Passed; data files unchanged before launch | GPU, saved rotate90 | 3.353s | Orderly; owned processes/plane/modules returned |

Both retain MiniApp PID/birth, boot and kernel-taint state and return to their
original display-off state. No unsupported-engine message appears. Evidence is
in `acceptance/standalone-fixes-y07-20261101` and
`acceptance/standalone-fixes-y02-20261101` under the build root. Orange is offline.

The separately compiled real Chromium GURL/SQLite executable passes151 checks
on each device in disposable data directories. Y07's native ABI-2 encoder probe
passes72 encoded/decoded frames, two rate changes and two lifecycle cycles.
Y02 returns `ENCODER_TEST_FAILED create`, with zero encoded frames, in both the
initial bounded trial and one diagnostic repeat. Its encoder hardware gate
remains open. The subsequent read-only `/proc/mpp_service/supports-device`
comparison reports RKVDEC/JPEGD only on Y02, versus an additional RKVENC on Y07;
Y02 exposes no encoder through this MPP service. No kernel/DT modification or
experimental encoder module is attempted. This limitation is not hidden by the
passing browser/GPU smoke. Temporary test processes/files are cleaned and module/boot
state is unchanged. Native probes are not browser WebRTC/media acceptance.

Full source regression completion is recorded separately below; the measured
smoke does not certify all rotations, natural keyboard input, media, performance
or long-running stability.

### Source Verification And Cleanup

The complete `scripts/check_repo.sh` checklist passes in segments, not as one
uninterrupted `npm test` invocation. The initial full attempts exposed old
synthetic GPU fixtures without isolated source snapshots or materialized helper
payloads. Those fixtures now preserve the real admission checks and use explicit
host-only isolated pins. No production validator was bypassed. The first piped
tail attempt also lost command bytes to a child's stdin; it was discarded and
the entire tail rerun using a shell command argument, not a command pipe.

The final coverage is: prefix through session-policy tests, the separately
rerun23-case ordinary-package suite, and the continuous173-to-end tail. That
tail passed functional/sanitizer tests and shell syntax, then the source scanner
flagged one unnecessary retired-environment prefix in the new SDK fixture.
After removing it, all14 SDK fixtures and the scanner pass:2124 files,0 errors.
The scanner's0 traced opens means this run is a source scan, not a filesystem
access trace. The real GPU-stage notice checks also pass all5 cases.
Optional external-artifact/hardware fixtures remain explicitly skipped where
their inputs are absent; source tests do not grant those hardware scopes.

Logs are retained under the build root's `logs/standalone-fixes-tests-prefix-*`,
`standalone-fixes-tests-ordinary-*`, `standalone-fixes-tests-tail-*`,
`standalone-fixes-sdk-final-*` and `standalone-fixes-policy-final-*`. Failed
attempts retain their actual outcomes rather than being relabelled successful.
`git diff --check` passes. No commit or push was made in this follow-up.

After installation, byte-for-byte verified expanded runtime/native-library
copies from this new package were pruned, freeing about586MiB. The AMR and its
receipt, qualified runtime, rollback artifacts, SDK and device data remain.
`logs/standalone-fixes-package-cleanup-20261101.json` records the unchanged AMR
hash and each removed duplicate tree. All workers/build jobs have finished.
