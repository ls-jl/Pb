# CHERRY Display Stability Work

Status: candidate implemented; physical-panel acceptance remains unresolved.
Branch: `fix/cherry-display-stability`, forked from `dev@1bc1606`.

Latest integration, 2026-12-08: the qualified 4.19 heap now enables unchanged
packaged g29 with the stock Mali kernel driver in ordinary startup. The cleaned
ordinary package passed the automated CHERRY GPU/CPU/GPU, native-scroll,
WebGL and exit-ownership checks. Ineffective transparent composition-guard
and forced-above stacking experiments were removed. See
[the dated GPU integration results](CHROMIUM_CHERRY_GPU_STATUS.md#cleanup-and-dev-integration-acceptance-2026-12-08)
for the retained AMR and evidence. This does not promote earlier parent/flip
experiments or turn framebuffer captures into optical/endurance acceptance.
The historical observations below remain unchanged.

## Rollback Baseline

- App ID and version stay `8001237796221269` / `1.1.4`.
- Ordinary AMR:
  `/srv/Pb-build/Pb/builds/portal-1.1.4-20261207/packages/miniapp-n1gt6g9j/8001237796221269.1_1_4.amr`
- SHA256:
  `0d6260b1bf0205a328f561b4419ce34de7e353044ba9812cce7f72a0595f9cd0`.
- Preserve user data, known-good GPU provider, original firmware, kernel, boot,
  device tree and system libraries. Operate CHERRY only.

## Evidence To Resolve

The user confirmed white/black flashes while a page was static or scrolling,
not only during transitions. Earlier sampled plane pixels and ordering were
correct; they did not measure final emitted light. The flip-event comparison
and parent-compositor v3 experiment have no completed optical acceptance.
Do not mark either as a successful fix just because its protocol or snapshots
passed. See `CHROMIUM_CHERRY_PLANE_FILM_STATUS.md` and
`CHROMIUM_PARENT_COMPOSITOR_STATUS.md`.

## Stages

1. Freeze the baseline and retain exact source/build/archive identities.
2. Reproduce using one controlled colored page, native scrolling and no pixel
   readback during the first observation windows. Separate CPU/GPU, display
   revocation, commit/completion and producer-buffer lifetime evidence.
3. Compare the unchanged direct KMS path with the existing fenced DMA-BUF
   parent-compositor path, using the same current engine and driver bytes.
   Keep the system compositor as sole KMS submitter in the latter comparison.
4. Fix only demonstrated ownership, synchronization, scheduling or surface
   integration defects. Keep experimental policy isolated until accepted;
   no model-name fallback, permanent firmware change or silent CPU switch.
5. Validate static output, scrolling, keyboard, hot rotation, fullscreen,
   system takeover and cleanup. Correlate physical-panel observation with
   session-bound evidence. Record unavailable observations as pending.

Keep implementation and acceptance commits separate and individually
revertible. Do not merge dev/main, push, publish or increase the version as a
side effect of this goal. Restore the baseline ordinary package after an
unaccepted comparison and remove only this task's processes/tools/resources.

## First Comparison And Source Repair

Goal remains active. No physical flicker acceptance or ordinary-path promotion
has been recorded. Only CHERRY was installed or operated.

Baseline 1.1.4 direct output and a source-bound parent v3 build used the same
dark colored page. Each completed 30 seconds without page repaint, 15 seconds
of animation and 30 seconds of real evdev scrolling before any frame readback.
The direct path had system Esmart0 plus owned Smart0; the parent path had only
system Esmart0. Neither modified the DRM mode or GPU provider.

The parent baseline presented/released all 2,091 submissions, with zero
discarded feedback. Page-RAF proxy rates were 44.9/34.6 fps animated/scrolling
for direct output and 39.4/30.9 for parent output. Parent scroll P95 was 65.9 ms
versus direct 49.5 ms. These are single provisional software windows, not
optical FPS, input latency or a performance pass.

Commit `8898e0e` adds a full XRGB opaque region and a separate empty input
region to the experimental child surface. Missing surface/region allocations
now stop setup before submitting invalid objects or an infinite input region.
Five targeted policy, actual-region-function, wire and producer-lifecycle
checks passed, including ASan/UBSan and the real host Wayland event boundary.
The native module and runtime were rebuilt and passed ARM64, actual CHERRY
provider ABI, notices, dependency and source-bound AMR checks. Engine/driver/
renderer/KO bytes were independently compared with the parent baseline.

The region candidate presented/released all 8,928 submissions with zero
discarded feedback and two imports; the longer count includes an observation
wait. System Esmart0 remained the sole active plane. Static animation stayed
about 39.2 fps; no speed improvement is accepted. Its scroll callback sampler
duplicated a pending RAF chain across measurement phases, so its apparent
63 fps and P95 are invalid. The independent scene counter advanced 955 frames
in 30.25 s (about 31.6/s). Historical samples remain unchanged; an appended
validity report rejects the callback metrics. The harness now binds each
measurement chain to an epoch, retains raw intervals and cross-checks scene
frame counts; a deterministic stale-callback regression passed.

One attempt had an unavailable host HTTP fixture and was excluded. Subsequent
fixtures use an actor-owned child, ephemeral port and signal-sender records,
not a shared long-lived port. The 180-second optical handoff received no
confirmation. No sensor values, frame receipts or physical results were faked.

Both completed variants restored the exact ordinary 1.1.4 rollback AMR.
Critical user-data hashes, MiniApp host and boot stayed unchanged. Owned
processes, child surface, session IPC, forward, temporary tools and fixtures
were removed. Kernel tracing/instances were unavailable; none were enabled
and no kernel, boot, DT or system-library change was made.

Private evidence roots:

- `/srv/Pb-build/Pb/builds/cherry-display-stability-20261207`
- `/srv/Pb-build/Pb/builds/cherry-display-regions-20261207`

## Functional Follow-up On The Region Candidate

The same sealed region-candidate archive (`3cdbf6960303ca5f50d2a4f90f6797f82eca515196baa8d9aa94a878f3440305`)
completed separate GPU and explicit-CPU follow-ups. No engine, driver or display
mode was changed between those tests.

- GPU used the real stock r25 / ANGLE Mali-G52 renderer. Nine hot orientation
  states (`0,1,2,3,0,3,2,1,0`) preserved the webpage document and WebGL2 context;
  no GL error or context loss was reported. Fullscreen entered and exited on
  that document. Native keyboard opening and local H.264 video frames passed.
  All 873 submitted frames were presented and released; discarded feedback and
  GEM errors were zero.
- Explicit CPU reported `cpu-off`, not GPU fallback. The same nine directions,
  real fullscreen transitions, native keyboard and local H.264 frames passed.
  All 1,065 submitted frames were presented and released, with no discarded
  feedback or GEM error. This is not a software-WebGL or audio acceptance.
- The video fixture contained only video. Its short transition windows had
  69 decoded / 21 dropped frames on GPU and 73 / 6 on CPU. Those include
  fullscreen and capture transitions, so neither is a steady playback or
  decoder-performance result. No acoustic or hardware-decoder claim follows.
- Each follow-up restored the exact ordinary `0d6260b1bf...` AMR and original
  power timeout, left critical user-data hashes, host PID and boot unchanged,
  and removed its child surface, worker, IPC and temporary tools.

Evidence is in `checks/functional-gpu/` and `checks/functional-cpu/` under the
region-candidate build root. Software screenshots and completion feedback do
not close the physical-panel observation gap. The synchronized observation
request is awaiting a user-ready response; no missed window is counted.

## System-Panel Boundary

The native opening gesture produced `PEN_FOCUS_PANEL` with a zero display
grant. The webpage's trusted `mousedown` and `click` counters stayed at their
positive-control values while the system panel was open. CHERRY delivered
mouse events for this control; `touchstart` and `pointerdown` were zero, so
the first touch-only harness attempt was invalid and is not a no-leak pass.
The parent surface drained every submission on exit, with no discard or GEM
release error, and the system Esmart0 remained the only active plane.

Recovery is **not accepted**. Neither the attempted upward gesture nor the
subsequent observed-bar tap produced the expected clear lease during that
session. A later standalone bar-tap comparison was already on system Home
before the tap; its identical before/after screenshots do not establish a
panel-close method. No focus/visibility fact was fabricated and no permission
rule was loosened. These failed/partial cases are retained in
`checks/takeover*`; each restored the ordinary package and preserved data,
host and boot. Do not infer that returning from the system panel has passed.

## Recovery Follow-up

An explicit 180 ms bottom flick was subsequently tested on both the unchanged
direct path and the region candidate. Both actually closed the panel, restored
the clear lease and accepted the next native webpage button click. Trusted
mouse/click counters did not advance during opening or closing. The earlier
unsuccessful slow/tap attempts are retained, not relabelled as passing runs.

A bounded read-only numeric probe verified native size 800x254, backing surface
800x480 and position (0,113). The system panel changed from showing at y=0 to
hidden at y=-254. No focus, panel or grant field was written by the probe. Its
locally verified firmware offsets are not new production admission rules.
The parent follow-up presented/released all 396 frames with zero discard or
GEM error, including detach/recovery; its ordinary-package restore and actual
orderly exit receipt passed. Evidence: `checks/takeover-inspection-parent-v3/`.

The direct control's front-end recovery evidence passed, but its final exit
receipt is unavailable: a prematurely started follow-up retired the disposable
work directory during restore. That follow-up was cancelled before installer
submission; its uploaded temporary AMR was later hash-checked and removed.
It is not a completed test or installation. The final ordinary package,
user-data hashes, process/IPC cleanup and original timeout were rechecked after
the properly serialized parent follow-up. Future inspection actors share a
device lock. No user Profile was retired.

One inspection attempt started behind an already-open system panel and is
invalid for startup/display acceptance. The firmware `send_event` route also
did not establish panel dismissal and is not used as a replacement for native
browser input. The accepted pair used the configured evdev injector.

## Actual Atomic Arguments

Commit `3f37c03` adds an optional, bounded DRM atomic decoder and actual-parser
ASan/UBSan regression. It extends a private static ARM64 build of pinned strace
4.20, preserves upstream licensing and never enters the browser runtime.
Pinned-source patch replay and the executed tool's SHA256 were recorded.
The real CHERRY negative-ioctl fixture verified decoding and object limits;
it is explicitly not GPU/scanout evidence. Stock strace and system files were
not replaced.

An eight-second, separate direct-output diagnostic then attached to the stock
and private Weston main threads. It forced one stock compositor capture to
schedule a host repaint; those pixels were discarded. Ptrace and the capture
make this unsuitable for timing or optical acceptance.

| Submitter | Atomic calls | Successful | Objects |
| --- | ---: | ---: | --- |
| Stock Weston | 9 | 9 | Esmart0 51, CRTC 65, connector 173 |
| Private Weston | 241 | 240 | Smart0 66 only |

One private call had no observed return at trace end and remains unknown, not
a fabricated success/error. Argument decoding had zero bounded-read failures.
No stock atomic request in this window rewrote Smart0. Thus the simple claim
that the system directly resets that plane every frame is **not supported**.
The candidate still removes independent KMS writers, but this trace does not
prove that shared-CRTC timing causes the user's physical flashes. Evidence:
`checks/atomic-direct/` and `atomic-decoder/build-json.json` in the region root.
Both traced processes were explicitly checked detached and running afterward;
the ordinary package and original data/timeout were restored.

## Fresh Native Implementation Follow-up

The next user report again confirmed physical flashing. Inspection of the
then-running session found independent Smart0 output, not the parent trial:
the actual executable came from slot `a`, while Falcon's registry selected
the ordinary package in slot `b`. This is evidence of an unresolved direct-path
failure, not a negative physical result for a different candidate. It also
means that an installer success or registry entry alone cannot identify the
code currently executing in a cached application container.

Commit `6e4da37` adds the diagnostic native status identity `regions-2` without
changing GPU provider, pixel format, placement or display-grant policy. The
five targeted parent policy/region/wire/lifecycle tests passed, including the
actual native-function ASan/UBSan tests. The source-bound native rebuild passed
the actual CHERRY firmware-provider ABI check and packaging gates; the engine,
driver and platform runtime were reused only after source/fingerprint checks.

Fresh-container inspection exposed a second harness issue: Falcon rewrites
installed ELF metadata. Its native module has a private RUNPATH, a generated
SONAME and relocated dynamic tables, so whole-file SHA256 cannot equal the AMR
payload. Two handoffs stopped at this overly strict observational comparison;
they are failed handoffs, not candidate display failures. A separate bounded
ELF comparison now verifies unchanged code/data/relocations and symbol semantics,
with only the exact installed private library directory and generated SONAME
allowed as metadata changes. Mutations to code, data, relocations, RUNPATH and
SONAME were rejected. This comparison does not replace the AMR or source gates.
Both original and installed hashes are retained rather than reported as equal.

The completed fresh observation then established all of the following before
requesting physical feedback:

- The executing browser path matched the registered installation slot.
- The newly mapped module's device/inode was different from previous images;
  its compiled payload matched the sealed archive, and its live status reported
  `regions-2` for the current session.
- Parent output selected plane zero; system Esmart0 was the sole active KMS
  plane. Stock Mali r25, GPU rendering and the physical mode were unchanged.
- The window ran for about 602 seconds: 30 seconds initially static, 60 seconds
  with 52 native alternating swipes, then a static hold. No framebuffer readback
  was used in that window. All 1,982 submitted frames were presented and released;
  discarded feedback and GEM errors were zero.

No synchronized physical response arrived before the bounded window ended.
Therefore **this is not a no-flicker pass**. A missed observation is not a new
driver failure either; the original flashing report remains open.

The previously used trial directory contained user browsing state and was
preserved by atomic rename before this run, then restored to the same inode.
The exact ordinary `0d6260b1bf...` AMR, ordinary engine and launch contract were
restored. Critical ordinary data hashes, MiniApp PID, boot and power timeout
were checked again. Owned processes, parent surface, forward and the temporary
fixed-target container-close helper were removed. The helper only closed Pb
after its browser processes had exited; it did not restart MiniApp or change
firmware. Other devices were not operated.

Private evidence: `cherry-display-identity-20261207/checks/physical-parent-sdk-verified/`
under the existing build root, plus `checks/sdk-module-equivalence.json`.

## Remaining Acceptance

### User GPU-Off Cross-check, 2026-12-08

The user reported that disabling browser GPU acceleration made the flashing
and whole-picture twitching mostly disappear, with uneven frame intervals and
some remaining sluggishness. A read-only, session/PID-birth-bound observation
confirmed `cpu-off` (not GPU startup fallback), Chromium `--disable-gpu`, the
software GPU process's `--use-gl=disabled`, and private Weston `--use-pixman`.
Those processes had no Mali mappings. Stock Weston still mapped its GL renderer
and Mali. Active-mode rate was 60,662 mHz and the 60 Hz preference remained on;
this is not evidence that the webpage reaches 60 fps.

This is the strongest current lead toward the application GPU branch, but the
setting changes Chromium rendering, private Weston rendering and buffer
allocation together. It does not isolate an ANGLE/Viz error from private
Weston GL, GBM allocation, DMA-BUF reuse or acquire/release synchronization.
The settings change also restarted the session; a matched restart control is
still needed before attributing every improvement solely to the rendering mode.
No mode was switched back, no input was injected and no package was installed
for this observation. A stale GPU-owner-route file from an older session was
excluded rather than attributed to the current software session.

Software frame-time variation is a separate unmeasured issue. No CPU saturation,
P95, fixed-30-fps or smoothness claim follows from this observation. The existing
sync-file peer's actual FD-marshaling/order/cancel/limit/reentrancy/disconnect
ASan/UBSan tests and assembly opt-in tests passed on the host; no CHERRY
sync-file hardware trial has yet run. Preserve the user's current software
setting and new browsing data. The older renamed trial Profile must not be
silently restored over these newer user changes.

### Lease Snapshot Build And Internal Capture Follow-up

Commit `244c62e` rebuilt both native readers, passed the eight parent/capability/
snapshot tests and actual backend/input callback ASan/UBSan regressions, and
produced a source-bound diagnostic AMR after ARM64/actual CHERRY provider ABI,
105 engine-patch replay, dependency and license checks. The engine and Mali
provider were not rebuilt or changed. The ordinary package was not promoted.

Its separate 180-second static-grid window had no animation or scripted scroll.
It submitted/presented/released nine frames with no GEM error or discard. All
3,739 native lease checks passed: no future/stale rejection or native lease
withdrawal was counted. Zero-copy feedback was zero, and sampled output remained
on Esmart0. The 306 backend hide requests are an aggregate that includes startup
and shutdown; they must not be labelled 306 visible glitches. The backend log
remained clear through the observation, then recorded Home withdrawal. No
physical response for this exact static window has arrived yet.

A separate, explicitly intrusive stock-compositor capture took 16 actual
browser images of the same fixed document. Adjacent comparison found **three
transitions**, not 15 independent faults: the page's cyan top border was at
y=53, then y=35 for frames 6-10, then y=53 again. The capsule/address area also
changed. This is an 18-pixel picture displacement in the captured composition,
but input exclusivity is not established. It may represent logical toolbar/
page-head changes, older-state frame replay or an intervention; no cause or
physical no-flicker result is accepted from these PNGs. A clarification about
concurrent operation is pending. The attempted numeric `/proc/pid/mem` sampler
was unavailable and is recorded as unknown, not stable geometry.

The capture session stopped its parent worker and released all 36 submissions.
During restore, a different session appeared using the same trial directory;
its source is unknown. Directory deletion failed with `Directory not empty`,
and the original saved trial directory has **not** yet been renamed back. Both
are retained; no live replacement is allowed. The ordinary AMR registration was
restored and the ordinary-data hash check passed, but final cleanup is partial:
the new session was not stopped and the fixed-target helper remains pending
removal. The final old-session exit receipt is unavailable. Do not claim a full
cleanup pass or interrupt the new session without resolving coordination.

Evidence is under `cherry-display-lease-20261207/checks/physical-lease-snapshot/`
and `checks/capture-fixed/`. Superseded expanded diagnostic cache bytes were
checked against retained sealed AMRs before retirement; the original differing
runtime manifest was preserved byte-for-byte in a separate retirement record.
Source, ordinary rollback, notices and test evidence were retained. No old
manifest was edited to impersonate a rebuild.

### Renderer-Only Candidate Still Fails Physical Observation

The user also reported flashing on `stack-above-3`, then reported both flashing
and occasional picture twitching on `renderer-guard-4`. The latter reply was
followed by verification of the same live browser PID/birth and native marker.
These are physical failures, not missing feedback or accepted repairs.
The user further clarified that the capsule and webpage move together, making
whole-picture presentation/geometry or withdrawal/recovery the next focus,
not an ordinary webpage-only scroll or layout change.

For the guard candidate, sampled active planes stayed on Esmart0 through static
and 50 native alternating swipes. Sampled IRQ rates peaked at about 61/s, with
no new `POST_BUF_EMPTY` timestamp. All 4,053 submissions were presented/released;
GEM errors, discards and zero-copy presentation feedback were zero. Therefore
removing overlay promotion and the observed IRQ storm is **not sufficient** to
explain or fix all physical flashes/twitches. Successful DMA-BUF retirement
receipts still do not certify emitted pixels.

The host observation actor ended with status 143 before its normal finally
completed; its cause is unknown. Cleanup was resumed for its exact native
session, restored the ordinary AMR and original trial directory, and checked
ordinary data, native resources and forwards. A subsequently started PenChat
owned an ARGB Smart0 view through stock Weston. It began after this observation
window and was not stopped; that unrelated plane is not a Pb cleanup failure.

An independent code audit found a real lease-snapshot race in both readers:
`display_refresh()` sampled time before reading a newly published lease, and
the native parent additionally rounded its validation clock to milliseconds.
Both now validate with a clock sampled after the read; the parent retains full
nanosecond precision. The 300 ms timeout and all session/order/foreground checks
are unchanged. Deterministic tests execute the actual production callbacks;
both compiled old versions fail the new renewal-during-read case, while the
fixed implementations pass. Parent counters now distinguish checks, rejections,
future/expired timestamps, actual lease withdrawals and backend hide requests,
without per-frame file writes.

A separate five-second read-only live comparison recorded 4,544 valid samples
and **zero** old-clock false rejections. This short sample does not establish
that the race caused the user's flashing. The fix is independently justified;
the remaining physical failure still needs correlation with the new counters,
buffer reuse and actual picture movement. The next fixed-grid observation must
not confuse intentionally animated bars or scripted scroll reversal with an
unexpected full-frame displacement.

### Hardware Overlay Promotion And Output Error

The `stack-above-3` trial was source-verified on CHERRY and passed system-panel
withdrawal/recovery with no webpage input leak. All 2,091 submissions were
presented and released, without discarded feedback or GEM error. Its optical
request has no result yet; it is not a physical pass.

A live DRM summary exposed an important limitation of the earlier reasoning:
the stock compositor promoted the child to **Smart1**, alongside Esmart0.
Thus a single KMS owner does not imply renderer-only composition. A startup
snapshot showing only the primary plane cannot certify the entire window.
The kernel also reported repeated `POST_BUF_EMPTY irq err at vp0`, with about
800,000 callbacks suppressed in reported five-second periods. This is a real
output-path error and a stronger lead than successful presentation receipts,
but the causal connection to the physical flashes still needs a controlled
comparison. No IRQ mask, clock, kernel or display-mode setting was changed.

After the browser exited, two bounded samples with no browser process showed
only Esmart0 and no new VOP interrupts; the last error timestamp stopped
advancing. The attempted active-window lease helper ended without a usable
summary, so it does not establish that display leases were uninterrupted.
Its remaining binary caused the normal cleanup's empty-directory check to
fail. Recovery first verified the exact stopped session and orderly receipt,
removed that owned binary, restored the preserved user directory to the same
inode, and removed the helper app. A fresh ordinary-package/data/host/boot/
plane/forward audit passed. All failures and the recovery are retained under
`cherry-display-stackabove-20261207/checks/physical-stackabove/`.

The next diagnostic candidate adds a tiny, immutable transparent SHM child
above the browser surface to require renderer composition. Its extent exceeds
the device's queried cursor limits, avoiding a cursor-plane substitution.
Weston 8's renderer-overlap rule supplies the rationale; firmware behavior must
still be measured, not inferred from upstream source. Source reference:
https://wayland.freedesktop.org/releases/weston-8.0.0.tar.xz
This does not read or copy browser pixels, change GPU/format, or disable planes
globally. The child has empty input/opaque regions, follows its parent's mapping
and lease withdrawal, and is destroyed on exit. It remains trial-only.
Acceptance must sample active planes throughout rendering and reject a new
overlay promotion or output-error storm rather than accepting a startup-only
snapshot. Physical and performance acceptance remain separate.

The subsequent answer to that exact `regions-2` observation request was
**still flashing**. It arrived after the bounded window and ordinary restore;
retain it as the user's retrospective physical failure for that candidate,
not as an observation with an independently measured timestamp. The previous
no-response record remains unchanged. Parent composition alone has therefore
not demonstrated a fix and must not be promoted on successful frame receipts.

The next isolated trial changes only subsurface stacking: above the Falcon
parent instead of below, with implementation identity `stack-above-3`.
Geometry, GPU, pixel format, fences, ownership and display leases are unchanged.
This tests whether a host repaint covers the child through the hole; it is a
hypothesis, not an established cause. System-panel withdrawal/recovery must
still pass before any ordinary-package integration.

The user reports that the parent candidate still flashes. No no-flicker result
is accepted. Do not rerun unchanged observations and count missing feedback as
success. Further comparisons must identify the actual running native
implementation and session before static/scroll windows, not the restored
ordinary package.

Remaining: establish whether this candidate actually eliminates emitted-light
flashes, assess its measured nested-render cost, and only then integrate the
selected ordinary path by actual platform capability. The experimental backend
remains gated; other devices keep their existing defaults. The goal is not
complete, and screenshots, KMS arguments or successful releases cannot close
this physical observation gap.
