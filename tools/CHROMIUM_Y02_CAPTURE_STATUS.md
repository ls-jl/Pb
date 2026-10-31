# Y02 System Camera And Microphone

## Boundary And Actual Defect

2026-10-25, based on `637df99`. Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/y02-capture-20261025-dh`.
This extends measured native-direction CPU capture compatibility; it does not
replace the goal's Mali, encoding, transmission or performance requirements.

The old combined-AV test selected framework gestures by ALSA card number.
Y02 and Y07 both use capture card1 but have different displays. Executing the
original nested function against Y02 produces `swipe 5 651 430 651 32 500`,
outside its measured0..279 X range. `center-baseline-red.log` preserves that
actual-method failure without sending the invalid gesture to hardware.

The actor now uses explicit measured framework paths, independent of audio
topology. Y02 opens at native `(468,1)->(468,190)` and closes from the measured
bottom handle `(468,278)->(468,100)`. Y07 retains its existing swipe; Orange's
firmware-event path remains unchanged. Unknown/changed geometry is refused.
These are diagnostic oracles, not production model-name detection.

## Admission And Browser Evidence

Serial `MEA2300009007113` is admitted only for isolated system joint-AV or the
previous HEVC test. Capture requires system discovery, one round, physical taps
and orderly stop. It excludes encoding, frame-capture, GPU and extra native
observer workloads. Session/executable/birth/state and idle measured evdev checks
remain mandatory. Only the two exact framework drag commands are added to its
tap-only admission; arbitrary swipes or shell suffixes remain rejected.

The unchanged engine is SHA256
`8095af39e369fc7b4ba63930bf3d14d570ec0d5431f7b46e89bf68e04c863d6e`.
Diagnostic app8450 AMR SHA256:
`849bc867d11dd7335c4c82fbdc83e453e9e77d83e582f628932bb416d7bb918f`.
It uses explicit GPU off and system-ask capture, with owned loopback fixtures.
No raw media is saved, preview-captured, recorded or transmitted.

Each of seven positive phases observes at least5 real960x720 video frames and
4800 audio frames at48kHz/stereo. Reported30fps is a source setting, not measured
sustained throughput. Native per-document Deny and ungestured retry precede Allow.

| Operation | Observed result |
| --- | --- |
| Stop audio only | Camera continues; PCM closes and MIC OFF |
| Stop video only | PDM callbacks continue; route stays owned |
| Native Stop | Both tracks end and native route closes |
| Measured control-center gesture | Both tracks revoke, then a fresh request works |
| Owned camera utility loss | Microphone survives and continues callbacks |
| Owned AudioService loss | Camera survives and continues frames |
| Home with both sources live | Orderly143 exit and cleanup in0.624seconds |

The control-center row proves revocation after the measured gesture, not a
separate positive covered-scene/pixel assertion in this AV actor. The prior
dedicated Y02 scene test retains that separate scope. Camera-service ownership
includes actual video30 FD, executable, group and PID birth. Device failures are
limited to this app's utilities, not firmware camera services.

Receipt SHA256:
`b914ee3b04cacbf8fa90057c854c8c7fea605a85e2b68f29727515df60d39e57`.
Reader/fixture hashes remain unchanged across the trial. No S_FMT, ISP control,
volume, kernel, module, WPE8449 or real user-data modification occurs.

## Cleanup And Open Gates

MiniApp216/birth89, boot identity and taint0 are preserved. Camera G_FMT is
unchanged; PCM is closed and MIC OFF; original playback volume matches. App8450,
owned browser/fixture processes, forwarding and browser plane are removed. The
short power-key helper restores the initial asleep state and is deleted.
Only sealed-AMR-identical expanded staging is pruned; the AMR and evidence stay.

Y02 has no usable Mali node or registered native encoder. This case does not
certify GPU, H264/H265 encoding, acoustic/image quality, remote sending, OOPIF,
all rotations, sustained performance, full IME or public release. Y07 remains
offline; actual current-Mali validation is still required, not substituted by
this CPU result. No engine rebuild is claimed for an observer-only change.

## Host Validation

Four new cases execute the actual gesture helper/nested actor, including card
renumbering, Y07 continuity and changed-geometry rejection. Five actual collector
preflight/tap cases also cover system-AV admission, excluded workloads, stale
owners/contacts, the two exact framework drags and rejection of arbitrary/suffixed
commands. The full `npm test` exits0 with `check_repo: all checks passed`, including
existing native ASan/UBSan tests and the existing three skipped cases.
This does not sanitize the whole browser or vendor code. `npm run check` exits0
with its existing optional `cnpm` recommendation and Node deprecation warnings.
Logs remain in the evidence root. No public-release acceptance flags are changed.
