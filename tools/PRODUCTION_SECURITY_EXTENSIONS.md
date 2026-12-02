# Production Security, Session Swap And Extensions

Implementation baseline: `dev@6861819`, 2026-12-03. Keep the application ID,
version, existing data and firmware unchanged. This is not release acceptance.

## Batches

- [x] Recheck four-device namespace/seccomp prerequisites.
- [x] Implement opt-in diagnostic UID isolation and actual process evidence.
- [ ] Separate privileged host ownership from nonroot browser ownership without
      weakening existing private-file and peer-credential checks.
- [x] Implement an application-private 1 GiB swap owner and wire normal supervisor
      exit and update-release checks; validate the native owner on all four pens.
- [ ] Qualify the assembled ordinary runtime's swap UI/status and restart matrix.
- [x] Implement managed local CRX3/ZIP/directory preparation, permission
      confirmation, stable identity, upgrades and native uninstall.
- [x] Exercise core MV3 and nonroot browser processes on all four pens in CPU
      headless mode, with fresh disposable data and verified cleanup.
- [ ] Validate extension runtime/UI/Profile/Guest behavior and ordinary CPU/GPU,
      media, keyboard, Home and update handoff on all four devices.

## Confirmed Boundaries

The reviewed original kernel configuration disables namespaces, seccomp and
zsmalloc. Earlier Orange/Y07 syscall tests rejected both namespace and seccomp
primitives; current read-only checks find no zram device on any of the four
pens. Retest actual primitives before reporting current sandbox support. Do not
describe a UID drop or a successful no_new_privs call as a Chromium sandbox.

Temporary swap belongs under the application's existing private work directory,
not /tmp or the firmware swap directory. Never alter system swap, fstab,
swappiness, accounts, kernel, boot or device tree. Only delete an inactive file
after matching its owned inode. Failed swapoff retains the file and records the
failure for the next startup. Normal browser exit must first stop consumers;
update installation must not proceed while temporary swap cleanup is pending.

Zram is optional: keep an existing system configuration, but do not add new
kernel modules for it in this batch. Native code and engine changes retain their
existing single-source/patch-series arrangement. Focused tests certify their
exercised paths, not unbuilt binaries or hardware behavior.

## Native Checks, 2026-12-03

Fresh source-built probes pass ARM64 and actual glibc 2.31 provider checks.
Orange, Y02, Y02-1 and Y07 all reject nonroot user namespaces, privileged
PID/network namespaces and seccomp filter installation with EINVAL(22).
Removing --no-sandbox cannot supply these missing kernel primitives.

On all four, the production SessionSwap owner creates and activates its 1 GiB
file inside an isolated application-data test directory, successfully swapoffs
and removes it, and preserves the original system swap inventory and MiniApp /
boot identity. No application is installed, no user data is edited, and helpers
and test directories are removed. This does not measure memory savings or prove
cleanup under system-wide swap exhaustion.

The owner uses a private inode-bound lease and flock, including a lease FD
inherited by privileged swap commands. A timed-out command prevents reuse;
failed swapoff retains the active file. It uses neither swapoff -a nor global
swappiness changes. Supervisor integration starts preparation off-thread,
reuses it across in-process restart generations, and refuses OTA release when
cleanup fails. Exit-72 host restarts currently clean and recreate the swap;
cross-supervisor lease reuse remains part of the pending lifecycle integration.

A matching private torn `status.new` is recovered under the owner lock rather
than permanently suppressing later status updates. The recovery regression
passes ASan/UBSan; the changed supervisor also compiles for ARM64 and its actual
imports resolve against the glibc 2.31 target providers.

Production ownership/recovery tests and actual-supervisor startup and memory
containment tests pass ASan/UBSan. Device observations and source/binary receipts
remain outside Git under `/srv/Pb-build/Pb/builds/security-swap-20261203`.
The normal browser binary and installed AMRs are unchanged by these probe runs.

## Local Extension Implementation

Managed installation now uses preparation and explicit confirmation before
activation. The native implementation uses upstream CRX3 signature verification,
streamed bounded ZIP extraction, a private Profile snapshot and a one-use token.
Limits are 4096 entries and 64 MiB expanded content; links, special files,
duplicate paths and traversal are rejected. Confirmation rehashes the snapshot.
Updates retain the installed identity and require a newer version; old code is
kept until the next Profile startup for safe retirement. Startup cleanup keeps
all registered paths, including disabled extensions and invalid manifests.

The internal Extensions page includes local file/folder selection, permission
confirmation, update and cancel. Leaving the page, switching Profile, Home or
shutdown invalidates pending work. Uninstall uses the upstream registrar and
storage deletion, then removes owned managed code; developer source folders are
not deleted. Stores, account integration and online extension updates are not
implemented. Existing supported MV3 APIs remain unchanged.

Validation so far:

- Actual facade and extracted production menu controls pass ASan/UBSan,
  including targeted cancellation, malformed tokens, late replies and teardown.
- The actual package preparer with real pinned Chromium ZIP, CRX3 and crypto
  passes seven host cases and UBSan, including valid signatures, corruption,
  limits, traversal, source links, staging aliases and retired-code cleanup.
- Package ASan is **not passed**: the available prebuilt host dependency set's
  PartitionAlloc reservations conflict with ASan shadow memory before main.
  A sanitizer-compatible host dependency build is still needed for that check.
- Actual Chromium ARM64 code generation passes for the package preparer,
  extension system and both changed UI translation units.
- Permission confirmation reads the complete required permission set, including
  content-script hosts, not just active explicit hosts. The real PermissionSet
  regression and existing optional-grant tests pass (seven cases).
- Guest retirement and extension startup-order regressions pass. A complete
  new browser link, device extension activation, persistence and screenshots
  remain pending; these source tests do not certify them.

Full upstream sandbox and nonroot broker separation are still pending. The
four-device kernel result above is a hard prerequisite failure, not a completed
sandbox. Keep development risk labels and existing publication checks intact.

## Build And Repository Status Before Cache Retirement

At this checkpoint no new engine link, runtime or AMR had been produced. The
build filesystem had about 20.04 GiB available, only roughly 35 MiB above the
existing 20 GiB reserve. Later rebuilt candidates are recorded below. The guard
was not lowered and old receipts were not relabeled as new builds.

`npm test` has not completed end to end. It first exposed two stale boundary
fixtures (promise registration and the mandatory update verifier), now fixed
with targeted passing tests. Use the existing build virtual environment for
pyelftools, not the system Python. The resumed run then found the update-window
fixture missing the newly added install-cancel boundary; that fixture now passes
ASan/UBSan and asserts cancellation on restart. Remaining suite execution and
new engine/runtime device acceptance are not reported as passed.

## Continuation: Cache Retirement And UID Experiment

Confirmed unused retired compiler products and byte-identical generated copies
were removed from the old migration output, with per-file hashes and retained
counterparts recorded outside Git. Actual free-space gain was 3,348,176,896
bytes. All AMRs, rollback packages, canonical sources, active overlay layers and
test records were preserved. Cleanup indexes are in the preceding native-check
directory (`cache-cleanup-applied.json` and `retired-duplicates.json`).

An explicit diagnostics-only `--pen-process-uid` path now performs an irreversible
credential drop before browser initialization. It requires a single thread,
clears supplementary groups, effective/permitted/inheritable/ambient/bounding
capabilities, locks out new privileges and preserves an existing parent-death
guard. Failures terminate initialization instead of continuing privileged.
Descendant processes inherit the UID. The host and privileged supervisor are
not changed by this mechanism; it is not namespace/seccomp sandbox acceptance.

All four pens pass the source-built identity probe, including inability to
recover root and inability to enter a root-private directory. The parent stays
root, no account database is changed, and temporary helpers are removed. The
checks and binary fingerprints are in
`/srv/Pb-build/Pb/builds/security-extensions-20261203/identity-device-checks.json`.

The headless extension operator has a separate opt-in nonroot experiment using
only fresh owned test directories, with real `/proc` UID/GID/capability evidence
required for browser processes. This experiment is not enabled by the ordinary
supervisor. Existing Profile ownership, host/IME messages, audio/capture device
access and OTA authorization still require production broker integration;
ordinary applications must not be described as nonroot yet. Real browser and
extension observations remain pending until the rebuilt candidate is exercised.

The incremental engine build uses an isolated source overlay and detached
project snapshot under the same new build directory. A later snapshot update
must wait for the current Ninja to stop. No old build receipt is rewritten.

## Rebuilt UID Candidate And Device Continuation

The rebuilt engine at `dev@adb9377` passes the 87-patch replay, the production
dependency gate (12267 targets), AArch64 checks and actual glibc 2.31 provider
resolution. Unstripped engine SHA256:
`b8d1ec2c024b33f41651bab09b8809e8ece89e5ddb7e82527b3c55a11dc9d9b2`.
The notices audit covers 280 components and 288 notice files; no test library
dependency was added. JSAPI, helpers and the source-bound runtime were rebuilt
or revalidated without relaxing their input checks.

The firmware restricts `/dev/null` and usually `/dev/urandom` to root. UID-only
probe success did not expose these browser startup failures. The new runtime
reuses only an inherited readable character device `(1,3)` for null stdin and
delegates a read-only kernel urandom `(1,9)` descriptor through Content's child
mapping. It does not chmod system nodes, retain group zero, substitute entropy
or fall back to root after a failed credential drop. Zygote mapping applies the
normal embedder descriptor offset without changing the native sandbox socket.
The actual patched FD selection, one-time entropy adoption, duplicate rejection
and zygote mapping blocks pass ASan/UBSan. Native browser failures from preceding
candidates are retained separately; they are not counted as successful runs.

The private offline diagnostic archive is
`/home/ls-jl/.cache/Pb-trials/nonroot-extensions-20261203/miniapp-95140jhy/8001237796221269.1_1_2.amr`.
SHA256: `558223d2d57a3c44cd40d4cba81f12992529cf648561c2b62f6ae3b4db5ae2c6`.
This is a bounded diagnostic artifact, not a user release or an ordinary
nonroot package. Its actual device checks use CPU headless Chromium and a native
loopback HTTP fixture, with no installation or original Profile modification.

Y02 completes the single-context MV3 trial with seven observed browser
processes running as UID/GID 58973, no supplementary groups, empty capability
sets and `NoNewPrivs=1`, before and after extension execution. Real content
scripts and workers exchange two origin-checked challenge proofs. Permission
denial without a gesture, local/sync storage separation, tab/window metadata,
isolated scripting, badge restoration and DNR block/unblock requests pass.
Its maximum sampled owned PSS plus SwapPss is 211702 KiB; this short CPU fixture
is not a normal-browser or game memory benchmark. Processes, mappings and the
owned test directory are cleaned up. The serial four-device matrix is complete
against the same archive:

| Device | Browser UID and core MV3 | Observed browser processes | Test storage access | Cleanup |
| --- | --- | --- | --- | --- |
| Y02 | Passed, single context only | 7 before and after | Direct | Passed |
| Y02-1 | Passed, single context only | 7 before and after | Direct | Passed |
| Orange | Passed, single context only | 7 before and after | Owned session bind | Passed |
| Y07 | Passed, single context only | 7 before and after | Owned session bind | Passed |

Orange and Y07 have `0700` storage ancestors, unlike the other two devices'
`0755`. Orange's initial UID trial could not read ICU data through that path.
The diagnostic parent now grants access only to its fresh owned payload through
a temporary `/run` bind, selected by actual ancestor permissions rather than
model. This changes neither the ancestor modes nor the original data tree.
Non-lazy unmount follows proven consumer retirement; failure retains the source
and reports cleanup pending. This mechanism is test-parent scaffolding, not yet
the ordinary supervisor's production data/IPC integration.

`extension-device-matrix-final.json` records the four successful single-context
runs; `device-cleanup-final.json` independently rechecks AArch64, unchanged boot
identities and ancestor modes, absence of test UID processes, source/alias
directories and mounts, and removal of the test forward. No existing application
was installed, stopped or given a different Profile. No original kernel, boot,
device tree, system library, device-node permission or user data was changed.

Current device and build receipts are under
`/srv/Pb-build/Pb/builds/security-nonroot-20261203`.
`focused-tests-entropy.json` records ten passing targeted runners; the later
two-case entropy/zygote regression is in `entropy-offset-tests.log`. A stale
toolbar fixture was corrected to assert local-install cancellation before
extension suspension; its 44 lifecycle cases and the 23-case embedder runner
pass. The 56-case operator/cleanup suite also passes, including private-ancestor
access, lost mount acknowledgement and busy-unmount retention. The full
`npm test` run stopped at that stale fixture before correction;
the remaining whole suite is not reported as completed.

Two superseded lab runtimes and four Falcon staging copies had engines exactly
matching retained AMR bytes. Only those duplicate engines were retired after
hash, ownership and active-file checks; their manifests, sources, notices,
receipts and AMRs remain. Retired runtime directories were moved out of the
candidate store rather than left as apparently runnable entries. This releases
another 373440512 bytes on the build filesystem and 746876928 bytes on /home.
The original cache retirement above remains a separate record.

## Remaining Production Ownership Work

The ordinary supervisor still launches the browser as root. The diagnostic UID
path is not default-enabled and does not prove native Views installation UI,
multiple-Profile/Guest isolation, hardware GPU/media, IME or OTA under that UID.
In particular, existing strict owner/peer checks have not been globally relaxed.

Production separation still requires these explicit ownership boundaries:

| Boundary | Remaining integration |
| --- | --- |
| Existing Profile and Cookie data | Controlled UID ownership migration or delegated storage, preserving the existing key and database on failure. |
| Host, Wayland and keyboard exchange | Separate root authority records from browser-writable state; authenticate the selected session/UID instead of treating shared ownership as authorization. |
| ALSA, BlueZ, camera, MPP and Mali | Grant only the required device capabilities through subsystem adapters, not a root D-Bus connection, group zero or globally writable nodes. |
| Readiness, shutdown and OTA | Bind browser-origin reports to the current child identity while keeping root release/install authority separate. |

Do not recursively chown a work directory containing root authority records.
Swap leases, module ownership and install authorization must remain outside any
browser-writable parent, even when their files are individually mode `0600`.

The original kernels' missing namespace/seccomp support remains unchanged.
Successful UID isolation must not be described as full Chromium sandboxing.
