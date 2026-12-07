# CHERRY Display Stability Work

Status: active investigation, not a completed display fix.
Branch: `fix/cherry-display-stability`, forked from `dev@1bc1606`.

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

Remaining: obtain a synchronized physical observation; finish system takeover
and recovery on the selected path; address the nested-render scheduling cost;
then integrate an accepted ordinary path by actual platform capability. The
experimental backend remains gated and the other four devices retain their
original ordinary output path.
