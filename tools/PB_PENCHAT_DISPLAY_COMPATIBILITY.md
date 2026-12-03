# PenChat startup and cooperative display compatibility

Date: 2026-12-03. Branch: `dev`. Production changes end at `5adb510`.
App ID and version remain `8001237796221269` / `1.1.2`.

## Result and scope

The startup/display implementation is complete. Ordinary Y02 and Y07 passed
actual Chromium CPU/GPU output, native page input, system-panel arbitration
and one additional quarter-turn orientation. These results do not certify X6,
P5 or upper-plane rendering on hardware that was not available.

No release, push, public upload, main merge, firmware replacement, kernel
replacement, boot write, device-tree write or system-library modification was
performed. Only the two explicitly selected AArch64 devices were operated.

## Changes

- `pen-device-tree.h` shares bounded identity reading from proc and sysfs DT
  aliases. Unknown exact models no longer reject CPU startup. Identity is not
  GPU/KO, camera or microphone permission. PenChat reference, upstream license
  and adaptation provenance are retained in `chromium/licenses`.
- KMS selects underlay atomic, upper atomic, then upper legacy by actual
  primary format, CRTC compatibility, RGB formats, free-plane ownership and
  ordering capabilities. Atomic candidates use TEST_ONLY. Capability rejection
  permits another path; allocation/I/O faults are not hidden as unsupported.
  Only transient initialization failures receive the bounded 1.5-second retry.
- Upper output has a separate session/generation-bound display lease, renewed
  by the host before browser-ready. It requires known focus, closed system
  panels, usable power and no official-IME takeover; it expires after 300 ms.
  Touch readiness remains separate. Lower output does not poll this lease.
- Revocation withdraws only the owned upper plane. Existing touch groups are
  cancelled, and packets older than the restoration grant are rejected.
  Restoring display does not recreate the browser, document or GPU context.
- Legacy SetPlane acceptance is not buffer retirement. CRTC-vblank completion,
  per-submission cookies, FD ownership and bounded failure handling protect the
  previous scanout buffer. Failed withdrawal retains live backing storage.
- Hidden frames receive discarded presentation feedback, not successful
  first-frame receipts. The private feedback structure and discard functions
  are generated from the hash-verified Weston 10.0.1 source, preserving its
  copyright notice instead of maintaining a second ABI definition.
- Normal packages ignore private display presets. The temporary forced-path
  interface requires explicit, time-bounded diagnostics at both supervisor
  and backend entry points.

The current g29p1, KO admission/ownership, media policy, display calibration and
`evdev -> Weston -> Wayland -> Chromium` multitouch pipeline are unchanged.

## Host and build verification

Passed targeted production-code regressions:

- `test_platform_compat.sh`: DT aliases, token boundaries, unknown/conflicting
  identity and bounded input, under ASan/UBSan.
- `test_cooperative_kms.sh`: actual KMS implementation with a fake ioctl
  transport, atomic/legacy selection, ownership, timeout and retirement;
  separate tests use actual libdrm event dispatch.
- `test_display_backend.py`: actual backend callbacks under ASan/UBSan, with
  explicit mocked KMS/Weston boundaries and a live-scanout lifetime sentinel;
  bootstrap, revoke/restore, expiry, late renewals and failed withdrawal.
- `test_feedback_inputs.py`: generated upstream discard code under ASan/UBSan,
  discarded-resource destruction and stale source/protocol/header rejection.
- `test_platform_startup.py`, browser lifecycle tests, native supervisor
  refresh/cleanup tests, protocol-generation and compiler-input discovery tests.

Affected platform, JSAPI and native runtime components were rebuilt. The
unchanged engine was revalidated, including patch/overlay source binding.
AArch64, actual glibc 2.31 providers, dependency closure, license material and
AMR launch/source contracts passed. This was not a release-wide feature suite.

## Device results

| Check | Ordinary Y02 | Y07 |
| --- | --- | --- |
| Auto GPU: presented Chromium page and WebGL2 color quadrants | Pass | Pass |
| Scoped Mali process maps in GPU sessions | Pass | Pass |
| Explicit CPU: actual page, native click/scroll/multitouch | Pass | Pass |
| CPU session without Mali mappings | Pass, captured maps | Not independently sampled |
| System panel: no additional page DOWN; first new contact works | Pass | Pass |
| Auto GPU, extra quarter turn | Pass: 280x936 / 0 degrees | Pass: 1210x568 / 270 degrees |
| Owned plane release and module-inventory restoration | Pass | Pass |
| Forced upper atomic | Rejected: no upper ordering capacity | Rejected: no upper ordering capacity |
| Upper legacy hardware rendering | Not accepted; same ordering limit | Not accepted; same ordering limit |

Both actual primary planes have `zpos=3`. All RGB overlay zpos ranges end at
3. Production selection returns `ENOSPC`, stage `plane-order`, for both upper
presets. Raising or lowering Falcon primary/cursor was deliberately not used to
manufacture a successful upper test. The private forced upper-atomic browser
attempts therefore exited with startup error 93; they are retained as failed
attempts, not counted as actual upper output. The capability helper performs
read queries/TEST_ONLY and is not itself a browser-rendering acceptance.

Upper-plane hide/restore and legacy scanout retirement passed the host tests,
but physical upper-plane system-panel/official-IME coverage remains pending.
No X6/Melon or P5/P51 hardware acceptance is claimed.

The deterministic local-page RAF samples contain three five-second windows per
auto CPU/GPU orientation. GPU observations were about 59-60 fps, P95 about
16.9-17.0 ms. This is not heavy-game throughput or input-to-photon latency.
There is no matching pre-change performance baseline, so the 5% comparison gate
is not marked passed. DRM framebuffer capture and live scanout identity are
recorded separately from physical panel observation.

## Evidence and restoration

Private evidence root:
`/srv/Pb-build/Pb/builds/platform-compat-20261203`.

The temporary source-bound diagnostic AMR has SHA256:
`b9b920fa0800f4959bf947d49c4a386a475b6784fd5584800b36c8f70b1c5975`.
It has a 600-second diagnostic limit, isolated test data and no log-upload
credentials. It is not the normal user-delivery package.

`native-result.json`, `native-supplement-result.json`, per-case DRM captures and
driver-map evidence retain the exact tested sessions, geometry and package.
The supplemental result records real KMS property ranges and rotation checks.
Earlier attempt records remain unchanged, including a test-only false fault
match on the substring in `dt_unchanged` and the missing second launch-button
click. Neither was treated as a GPU/CPU product defect.

Both original AMRs are the independently verified archive with SHA256:
`9da0e9008611cfe024d9151cadc5a8ac08786f4517e6d642d8816564d4f6e204`.
Complete cold data backups remain private. Normal app startup appended to its
own journal even though browser content used isolated data. File-by-file
comparison identified only those journal changes; no Profile, Cookie or site
storage change. The new journal evidence is retained before restoring the old
journal. The final audit records package/data restoration and owned process,
forward, helper, IPC, module and plane cleanup.

Final cold-backup comparison: Y02 2,908 files and Y07 2,966 files, zero added,
missing or content-changed files in the original browser directory. Both
original packages, host PID/birth and boot ID match; owned processes/forwards
are gone, plane 75 is unbound, original module inventories match, and temporary
helper/IPC/test-data paths are absent. See `data-diff.json` and
`final-audit.json` for the final checks.

Historical per-case `restored=false` fields are initial placeholders, not the
final installation state. The first aggregate restoration check also rejected
the expected journal append. Use `journal-restoration.json`, the supplemental
installation results and `final-audit.json` for the final restoration outcome;
do not rewrite the earlier failed check to imply it originally passed.

Only sealed-AMR-identical expanded copies from this task were pruned for
space. Source, SDK, original AMRs, cold device backups, licenses, manifests and
test records were kept. No swapoff or system cache purge was used.
