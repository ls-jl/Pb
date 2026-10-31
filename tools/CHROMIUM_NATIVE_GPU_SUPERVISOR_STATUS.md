# Native GPU Supervisor Integration

2026-10-28. This batch connects the separately tested native ownership worker to
the native supervisor and explicit stock-kernel development packaging. It does
not complete fault recovery, suspend/endurance, all media/input adaptation,
corresponding-source delivery or public-release/security acceptance.

## Lifecycle Contract

- New GPU Pen Browser assemblies declare `gpu-owner-protocol=native-v1` and
  execute `libexec/pen-gpu-owner` directly with root, workdir, session and
  generation. They contain no `gpu-session.sh`, `gpu-runtime.sh` or `run.sh`.
  Unmarked sealed rollback runtimes retain their old existing-device-only
  helper path; a marked runtime cannot silently fall back to it.
- Ready ACK must match the current session, generation, waitable child PID and
  published profile. A stale/malformed ACK never admits a GPU browser.
- After browser/compositor resource return, the supervisor sends `stop`; failed
  consumer cleanup sends `retain`. It waits for the real owner/group exit and
  matching `released` ACK. The old TERM/5s/KILL cleanup is never applied to a
  native module owner. Pending kernel operations remain pending, with bounded
  diagnostics, rather than being reported terminal or enabling CPU retry.
- CPU startup retry and a new73/75 generation require actual owned-resource
  return. A missing ACK, nonzero owner exit or retained state blocks restart.
  JSAPI's existing fenced Chromium stop remains asynchronous; no generic
  legacy process cleanup or worker executable whitelist was added.
- SIGCHLD is reset to its waitable default in the supervisor and spawned
  children. A host test first reproduces inherited SIG_IGN producing code127
  and unproven release; the fix preserves real wait status and child identity.

## Explicit Stock Development Payload

`assemble_runtime.py --stock-gpu-link LINK --stock-gpu-helper HELPER` validates
the paired receipts, unchanged recorded link inputs, pinned AArch64 ET_REL
module/note hashes, GPL metadata and natural stock vermagic. It stages only the
three measured modules and `stock-owned-development-v1` admission marker.
No module byte, CRC, vermagic or kernel/boot/DT file is rewritten.

The worker still checks each live board/boot/platform, module permission,
ownership, nonce and retained file descriptor before loading. Y07's existing
driver is borrowed, never replaced or unloaded. CPU distributions forbid the
worker, admission markers, Mali and KO payload. Stock-module AMRs currently
require explicit bounded development diagnostics. Hardware fault-path and
public-release flags remain false; a development receipt is not a license grant
or complete GPL corresponding-source bundle.

## Artifacts

- Runtime:
  `/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a74ab166226c84ed`.
- AMR:
  `/srv/wpe-build/chromium-pen/packages/miniapp-ri0e9xrn/8001779591038450.1_0_0.amr`.
  SHA256 `8dec3278e6ce39e87bbf241b91c43e9c7a5e8b6fbaf46c18e9cfcf35a42a7cde`.
- Packaged manifest SHA256:
  `0bd87e44d6f3a439e9d775bde2242e94d8e5d28cdc1c51e47ef1032247d26b2a`.
- Supervisor SHA256:
  `99afdacbee936014fd7140ce0ad8fa3e0576285923aa11a225fe633cdf7aa0ea`.
- Worker retains the previously tested bytes:
  `169f51b8af4ebb36e308c1bfde9a7dedebf4917a12a2a9f7882dc8e0330a6773`.
- Chromium retains the previous actual ELF:
  `0d7f7892ade189b271c5a7e74c7176524bbc19c2697a640a384ea32bd11b4643`.
  No engine, media adapter, driver or platform source is rebuilt without cause.

Assembly first refuses the stale default platform-stage with no protocol
generation. The explicit verified `platform-acquire-fences-final2-20261025-cs`
is used instead, without editing its receipt. A second attempt stops at the
20GiB reserve gate before staging. Twenty-eight old test packages (3,252,320,495
logical bytes) are copied to the home archive filesystem, every file/known
node_modules link verified, and original paths retained as links. No archive,
SDK, source or rollback is deleted. The relocation receipt is
`/srv/wpe-build/chromium-pen/logs/native-owner-space-20261028.json`.

The first AMR's595,342,868 bytes of identical expanded runtime/native copies are
then verified against its sealed archive and pruned. The AMR is retained;
`native-owner-package-staging-cleanup-20261028.json` records the bounded cleanup.
The final package's595,340,756 identical expanded bytes are likewise pruned;
the `-b.json` cleanup receipt and final AMR remain intact.

## Actual Y02 Path Failure And Fix

The first new-package Y02 trial exits before worker admission: HaasUI publishes
`.../8450//data//browser/chromium`, while the worker deliberately requires a
canonical workdir. No owner lock/journal, module or Mali node is created. The
supervisor now resolves only the owner argument with `realpath`; JSAPI/browser
process and IPC identities keep their original framework path. The worker's
strict directory, session and ownership checks are not relaxed.

The real host supervisor+worker test reproduces93 with repeated separators
before the fix and passes the required missing-node release path afterward.
The failed device attempt is retained under
`/srv/wpe-build/research/mali-g17/native-supervisor-y02-browser-20261028-a`.
Its conservative cleanup preserves the installed app when no terminal proof
exists. A subsequent explicit pre-admission cleanup verifies both installed ELF
hashes, no journal/lock or owner, unchanged complete module/platform/rail baseline
and MiniApp identity before removing only this fresh test app. Its
`pre-admission-cleanup.json` records the return. The observer now records a
retained-app result instead of throwing before it can save its failure receipt.

## Device Results

| Device | Current batch result |
| --- | --- |
| Y02 `MEA2300009007113` | Final native supervisor/worker GPU package passes four directions, real advancing Mali WebGL, scoped maps, retained DRM pixels/aspect, trusted corner clicks and two-finger replay; owned return verified. |
| Orange `MEB0400008900794` | Initially online/read-only clean; goes offline before the trial's uname. No installation or module operation; final package remains pending. Earlier external-parent browser/component evidence is not this integration test. |
| Y07 `7G12000010905426` | Online/system driver untouched; existing8450 package/data remains occupied. No replacement or new AMR browser trial without its pending backup/restore decision. Earlier native borrowed-driver component evidence remains separate. |

Y02 evidence:
`/srv/wpe-build/research/mali-g17/native-supervisor-y02-browser-20261028-b/receipt.json`.
SHA256 `8b3d2b745a889fd07da6b00199c14e15f8e91d973212b6c0f2ad5565eb9a187e`.
Outcome `verified-four-direction-native-gpu`, `restored=true`, guard verified,
four live native ownership records and a matching final complete/released ACK.
Actual module/note/sysfs identity, worker PID/birth and its neutral maps are
checked, not merely a profile string. Before/after boot, module/node/platform/DT,
taint and shared-rail consumer state match; no new recognized kernel faults.
MiniApp218/birth85 survives. The app, fixture, forward, owned processes and modules
are removed. Native/90/180/270 readiness observations are2.662/2.483/3.362/3.035s;
these functional diagnostic timings are not controlled performance acceptance.
The final return to native before Home is an additional startup/owned-return
cycle, not a fifth direction. Portrait retained scanout is also visually checked.

## Verification And Remaining Gates

Focused real-supervisor ASan/UBSan cases pass: current/stale ACKs, actual PID and
generation, delayed9s release, absent/wrong release, host stop while unready,
CPU retry gating, three owned75 generations, inherited SIGCHLD and mandatory
marked worker. The actual native worker and supervisor also run together on the
host's missing-node required path, publish/release their real private journal
and ACKs, and reap the child. These host cases do not load a kernel module.

Runtime distribution tests and the read-only native stock observer pass.
`npm run check` exits0 with the pre-existing cnpm advisory. The first full
`npm test` catches a cleanup regression: preserving native unresolved ownership
accidentally suppresses the old fixture-error uninstall. Restricting that
condition to native ownership fixes the existing real cleanup test. The next
full run exits0, but predates the final repeated-separator source fix in its
earlier native cases. A third full run on final sources also exits0 with
`check_repo: all checks passed`:
`/srv/wpe-build/chromium-pen/logs/native-owner-integration-npm-20261028-c.log`.
Native ASan/UBSan cases, the true two-process canonical-path regression and the
existing fixture cleanup test all pass. These do not imply hardware fault-path
or full-browser sanitizer acceptance.

Final `verify_runtime.py --read-only` passes architecture, ABI, dependency
closure, one-engine inventory and bound manifests. The source/test/AMR/Y02
receipt audit is `native-owner-integration-binding-20261028.json` in the same log
directory. It rechecks all current helper sources and thirteen supervisor ACK,
retry/restart/stop cases against the built source hash. Each observed direction
has61 advancing WebGL frames in its one-second diagnostic observation and Mali
only in the browser GPU/Weston roles; the worker's maps are separately neutral.
This is not a sustained FPS, input-latency or physical-tearing benchmark.

`native-owner-integration-device-audit-20261028.json` independently verifies Y02
has no candidate modules/Mali node/owned native processes and its test app is
absent. Y07 retains its occupied app, stock Mali node, taint0 and MiniApp273;
its GPU is suspended/utilisation0 with no owned native process. Orange remains
offline. The first failed Y02 nonce directory's eight files are additionally
hashed against known host payloads, checked for no live executable, and removed;
`pre-admission-remote-cleanup.json` preserves that cleanup separately.

Next: Orange's new native-owner browser trial after reconnect; Y07's new-package
regression only after preserving/authorizing its existing app/data; real
sleep/fault/endurance and controlled media/input regression; exact GPL source
delivery, userspace conditions and public security/performance gates. Do not
repeat unchanged standalone component probes or call the full adaptation done.

The later [resume/Home batch](CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md) fixes an
actual stopping/onShow race and passes Y02 ten normal Home restarts plus the new
frontend's four directions. Its physical sleep cases still fail on early wake
and an unclassified extra input record; they are not suspend acceptance.
