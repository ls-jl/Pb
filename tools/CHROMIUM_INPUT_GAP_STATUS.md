# Evdev Stream Gaps And Pending Toolbar Gestures

## Root Cause And Repair

An empty delivered-contact list is not an idle input pipeline. After the third
two-finger tap has lifted, the toolbar recognizer still owns a500ms quiet
candidate; admission and failed-gesture replay can also outlive raw contacts.
`pen_evdev_cancel()` only emitted CANCEL for delivered contacts. Consequently,
SYN_DROPPED during that quiet interval failed to invalidate the candidate.

`pen-evdev.c` now distinguishes normal contact cancellation from stream
invalidation. Explicit gaps, invalid slots, contact-ID wrap and rejected regions
send one mandatory upstream CANCEL even with no raw contacts. Active contacts
still receive only one cancel. Ordinary inactive coordinate noise/empty reports
remain harmless. Existing resynchronization reads current kernel MT slots and
suppresses held contacts until release; it does not replay unknown lost data.
No geometry, gesture threshold, event rate or renderer policy changes.

The diagnostic native reader logs at most four gaps/resynchronizations. The
ordinary event path tests the event code before calling diagnostic getenv;
it does not add per-MOVE logging or file IO.

## Deterministic Tests

The new actual decoder-to-gesture test fails against the old implementation:
the quiet candidate toggles after a dropped stream. The repaired code passes
SYN_DROPPED, invalid-slot and ID-wrap interruptions, inactive-noise acceptance
and exactly one active-contact cancel under ASan/UBSan. Existing real seat,
admission, edge, clock and authority tests continue to run; these host boundaries
are not whole-driver sanitization or physical scanout proof.

The private overrun helper's actual Linux pidfd watchdog is tested with normal
cleanup, a STOP issued after its deadline and a controller killed by SIGKILL.
All resume the original pinned process and reap owned children. Private-file
checks use one O_NOFOLLOW FD plus fstat, exact0600 ownership/size and content;
wrong argv/executable, non-MT devices and unsafe authority files are refused.

## Real Y07 Before And After, 2026-10-25

Directly writing SYN_DROPPED is not a valid fault injection: the supplied
non-Android5.10 input core does not pass that SYN code through input injection.
The explicit diagnostic instead creates a real evdev-client queue overrun:

1. Make three real two-finger taps on the owned local fixture.
2. Verify the final decoded UP and the exact app8450 Weston PID/birth/executable,
   session and input permission. Reject an expired quiet window.
3. Temporarily stop only that pinned Weston using pidfd. Emit4096 **inactive**
   MT-X coordinate frames, no tracking IDs/keys or input grab, then restore X
   and selected slot. A separate native reader must observe a real kernel
   SYN_DROPPED. MiniApp is never stopped, no plane/mode is changed.
4. Resume via normal cleanup and an independent watchdog. The helper rejects
   late/slow cases; the controller requires measured elapsed time<=150ms and
   fault completion before450ms after UP. The guardian keeps restoring until
   controller EOF, including a late STOP or controller failure; it does not
   exit once and risk a later stranded STOP.

The old package's `baseline-y07-v3` actually reproduces the defect: one observed
kernel drop,23522us helper elapsed,113879us UP age, restored axes/no contacts,
but content height changes1130->1210 from a stale toolbar toggle. It is a
**failed/restored** receipt, not acceptance.

The new `candidate-y07` has one observed drop,20213us helper elapsed and113658us
UP age. Native logs prove gap receipt and slot resynchronization. Content stays
568x1130; a subsequent trusted corner click works. Clean triples then hide and
show the toolbar normally, producing heights1210 and1130. It restores the host,
removes app8450/forward/owned helper processes and returns stock GPU to suspend.
These timings bound a diagnostic, not an input-latency or performance gain.

Two earlier preflight attempts remain failed/restored: the generic injector's
300ms settling delay consumed the fault window; the helper correctly refused
with zero frames. Only the explicit diagnostic now requests settle=0. Other
injection callers keep300ms. The later helper hardens FD/session checks without
changing the4096-frame stimulus; the exact baseline helper source and binary
are retained. Do not count the refused cases as real overruns.

## Build And Scope

The engine remains raw `f73b528f1678e416c17ff81374b92a8a4e13fabf1c1eee386f68e7565fff03a6`;
MPP, scoped licensed Mali and JSAPI are unchanged. Only the cooperative platform
is rebuilt. Final backend SHA256:
`fbe277ae6c567fd809deb412aa4853edaa3ed4bf2bfd91cb73f572b5dd02999a`.
GPU runtime: `pen-m150-f73b528f1678-d19ce4cbcc24b4b9`.
CPU control: `pen-cpu-m150-f73b528f1678-53b90ab4cf0544e4`.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/input-stream-cancel-20261025-cc/`.
The measured Y07 native-GPU overrun is not Orange GPU, other firmware, hardware
disconnect/reconnect, sustained input, cancel-coordinate semantics, full input
arbitration or public security acceptance. Device disconnect still cancels and
closes its configured reader; this batch adds no guessed fallback/reopen path.
`y07-ui-four` and `orange-ui-four` pass their actual four-direction Mali/CPU UI
subsets: retained DRM pixels/aspect, trusted corner clicks, two-contact replay,
native menu controls, themes/languages and rotation restarts. Both restore the
same MiniApp identity, unchanged crash counters/taint, no owned modules or app.
Y02 is now explicitly authorized too, but `y02-ui-four` is **failed/restored**:
its firmware scene/gesture adapter is unsupported, so no test touch is admitted.
Read-only comparison finds four changed implementation fingerprints despite
matching known symbol offsets. See the persistent [three-device matrix](ADB_DEVICE_MATRIX.md)
for measured calibration, evidence and the required independent Y02 follow-up.
This does not close whole-device input arbitration or second-firmware support.

Full `npm test` passed with the actual decoder/gesture and pidfd guardian tests;
the added Y02 oracle/cleanup tests also pass. `npm run check` exits0 with the
existing optional-cnpm recommendation and Node deprecation warning; it is not a
hardware or public-release gate. Both current sealed AMRs were hash-verified
before pruning only their identical expanded runtime/native staging copies
(about1.04GiB logical); archives, receipts, SDK, runtime and rollback remain.
WPE8449, user sites, original modules and system kernel/boot/DT remain untouched.
