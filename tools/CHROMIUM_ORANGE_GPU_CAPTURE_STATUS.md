# Orange Ordinary GPU Capture Screen, 2026-10-22

This advances the measured Orange admission/cleanup path, but **does not pass
GPU capture acceptance**. The actual native attempt stops at the unchanged
80MiB system headroom floor. Do not run four more directions in the same
low-headroom state or turn a protective stop into a successful media result.

## Scope And Changes

The existing ordinary X7 collector now admits GPU capture only with the explicit
same-boot Orange ownership receipt. Runtime policy must be existing-device-only
and the AMR must contain no KO. Existing modules are preserved, never loaded,
replaced or unloaded. The measured native/four-direction templates remain the
same; renderer-menu taps use the shared chrome geometry instead of native-only
literal points. Independent real GPU status and scoped maps are required.

Startup requires192MiB MemAvailable. During ready/input/capture RPCs, the shared
actual headroom parser samples at most once per0.5s and stops below80MiB;
malformed/missing counters fail closed. This is sampled protection, not a claim
that memory cannot fall between observations. The pressure guard is disarmed
before cleanup so it cannot prevent Home, owned stop or source release. CPU,
Y07 and independent-sender scopes are not silently broadened. The optional
`ordinary_capture_matrix.py --orange-gpu --cross-origin` requires the retained
receipt and has distinct GPU/taint/module/headroom result checks.

No production engine, native JSAPI, GPU driver, media protocol, memory policy,
refresh configuration or package changes. The reused ordinary AMR is
`2dea47d5da7a3c8df91855afe7a268cec057067c1482dfb7562dfaf4f63870d1`, engine
`d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`, backend
`3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7`.
Visibility stays direct; GPU is auto/scoped and capture system-ask. There is no
Pen CDP, browser capture endpoint, diagnostic deadline or baked-in test URL.
The loopback fixture/fresh database setup are external harness inputs. The
development sandbox exception is not public-release approval.

## Actual Failed Attempt

Only Orange `MEB0400008900794`, ARM64 stock5.10.160,960x266/native270 is operated.
Its same boot retains the original `bifrost_kbase/x7_gpu_dt_enable` pair and
taint4096. No kernel/boot/DTB modification or foreign app termination occurs.
The first native case observes:

- Actual `gpu/essential=1/hardware=1/compositing=enabled/mali=1`; scoped mappings
  cover the owned Browser, two Renderers, GPU, Weston, utilities and Zygotes.
- Parent PDM (`plughw:0,1`) produces159744 callback frames with native owner
  verification. Child microphone receives its own native Deny/preflight result.
- The next child camera request gets native consent. Logs show fixed960x720
  NV12 capture initialization with nine native buffers, **not** a completed
  camera-frame/lifecycle oracle or a hardware encode/decode test.
- The next sampled MemAvailable is42988KiB, below81920KiB. The real guard raises
  before completing that request's observation. The record stays
  `outcome=failed`, `capture_frame.completed=false`; only the first two request
  observations and first source-isolation step have completed.

The30 headroom samples prove this bounded observation, not a continuous peak
or allocation attribution. Prior
[stopped-host residency](CHROMIUM_HOST_MEMORY_RESIDENCY_STATUS.md) separates
large RKNPU mappings and anonymous/heap classes; it does not make those resources
safe to reclaim or prove which owner caused the current pressure. No GC, trim,
drop_caches, swap tuning, site-isolation/JIT weakening or lowered threshold is
used to manufacture a passing result.

## Evidence And Cleanup

Raw inputs, logs and receipt:
`/srv/wpe-build/chromium-pen/diagnostics/ordinary-orange-gpu-capture-native-20261022-a/`.
Receipt SHA256:
`512d99b51191c9096ff73bfa8b5ceb1f217391a72e3d66cd78ab5cc1e5a91cca`.
It records restored/owned_cleanup_complete/module_guard_verified, unchanged
MiniApp3045/birth1391209, crash counter0 and taint4096. Live sources are revoked
by Home cleanup; do not mislabel that event as a control-center test.

`orange-gpu-capture-final-audit-20261022-a.json` independently checks the original
host/boot/modules, idle suspended Mali, closed PCM/mic/camera sources, unchanged
camera format and absent app8450/owned processes. Continuous saved kernel-log
comparison finds no recognized OOM-kill line in that window; this is not a
universal absence-of-OOM claim. Audit SHA256:
`af8906d2fac2f82170443371dd3e8e7c747eefa99a756305d14f064ad63d5565`.
WPE8449 and user data remain untouched. Device staging is removed; retained host
evidence is under1MiB, without another runtime or AMR copy.

Host tests exercise real admission, four-mode archive preflight, the real
guard's sampling/low-memory stop and its actual cleanup-disarm assignment.
Matrix-validator cases reject CPU fallback, Mali leakage, changed taint,
unverified modules and low/unknown headroom. Full `npm test` passes, including
existing native ASan/UBSan, runtime and patch checks; log
`ordinary-orange-gpu-capture-tests-20261022-a.log` SHA256:
`fda960e51e19f8836432cb38860d08f8e1e7a6ea20a85ca61ec9eb8d8323164a`.
`npm run check` exits zero with existing optional cnpm/Node advisories.

The module outside `ordinary_package_trial.main` remains AST-identical to
`db836d3`, including shared archive/flag/readiness helpers imported by Y07.
`orange-capture-helper-equivalence-20261022-a.json` records that proof and
revalidates the four original Y07 receipts with the extended validator. Their
original hardware/source hashes are not rewritten or promoted into fresh tests.

## Next Gate

Following renewed user authorization, a separate low-cost ten-start ordinary
GPU lifecycle screen passes; see
[the fresh Orange receipt](CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md#renewed-orange-admission-2026-10-22).
It preserves the same boot/modules and does not repeat camera capture. Swap
remains exhausted, so it does not remove the media/headroom failure above.

The native Orange GPU capture case and four-direction GPU matrix remain
unaccepted. A clean, owner-approved baseline is needed before another attempt;
normal reboot was offered to the user, not performed. It would also remove the
temporary GPU modules, so old same-boot ownership cannot be reused afterward.
Do not restart foreign workloads or load mismatched replacement KOs to bypass
this condition. Other full-goal work remains active; this failed screen does
not certify wider media, performance, SDK IME or public release.
