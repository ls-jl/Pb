# MPP Reordering, Pause And Source Transitions

## Production Repair

The old output watchdog treated every expected picture as stuck hardware after
ten seconds. Ordinary H.264 can instead retain a reorder tail awaiting a future
reference picture while playback is paused. The actual Schedule/Pump decision
is extracted into `pen_mpp_work.h`; its sanitizer regression fails with the old
decision and passes with the repair. This is a production helper, not a parallel
test-only state machine or a claim that the old binary failed on hardware.

- Reorder-only waits do not expire; after 250ms they poll at 33ms instead of 2ms.
- Low-delay pending output, blocked input and EOS drain retain the ten-second
  watchdog. Consumer backpressure and resolution negotiation are not charged
  as hardware stalls.
- New input and release from a full lease set start a fresh deadline. Active
  work replaces an older backoff timer immediately. No work stops the timer.
- Active playback and low-delay streams retain 2ms polling; no refresh-rate cap
  is changed. Corrupt-picture logs are bounded rather than emitted every frame.

## Reproducible Fixture And Failure

The controlled source is 30 seconds/900 frames, 1280x720 H.264 High; ffprobe
confirms has_b_frames=2. The collector checks that metadata and the file hash,
not just the filename. SHA256:
`b801e850924f81f7794d0afa0a15bfe5db71567d8cd2b4b6a0bc0b4820b96c9e`.

The first device attempt a passes its 11-second pause/resume but fails seek:
the old fixture server supplies no HTTP Range support. It remains failed.
The corrected allowlisted server supplies bounded single-range 206 responses,
416 for unsatisfiable ranges and correct HEAD/content-length behavior. Host
tests cover closed/open/suffix ranges, malformed/multiple/oversized input and
shutdown. It still serves only the two explicit fixture files.

Transitions require an explicit query flag, direct MPP, GPU/local media and
fresh 8450 data. Existing data is rejected before install/start. Test-page frame
callbacks are source-epoch-bound; an obsolete callback cannot inflate the new
source counter or rearm it. The fixture is never packaged in the AMR.

## Actual Final-Engine Evidence

`direct-mpp-browser-transitions-20261015-d`, first ARM64 X7/native only:

- 11.204s pause retains position/frame count; resume advances normally.
- Real partial-content GETs include bytes 10190848..10897375. Seek reaches
  28.587s, EOS reaches 30s, replay advances past 1s, source reload advances past
  1s under a new epoch.
- Native reset, flush and at least two decoder initializations are observed.
  After the final initialization, direct MPP logs advance through
  120/240/360/480/600/720; no native failure is logged.
- CDP still reports PenMppVideoDecoder/platform=true. The same owned GPU retains
  the direct helper, MPP and device FD throughout final samples; no old plugin.
- Ready 1.918s; orderly Home cleanup 0.956s. These are functional observations,
  not a pause-latency or comparative-performance benchmark.

Attempt b passes the intermediate scheduler; c passes the final scheduler before
fixture epoch strengthening. Attempt d is the authoritative final fixture run.

`direct-mpp-browser-watchdog-rtc-20261015-a`, same final engine/runtime:

- Both peers connected, eight messages each direction. H.264 decoded counter
  9 to 347, video callbacks 13 to 351, native MPP logs 120/240/360.
- Opus packets 24 to 1149 with continuing RMS/native PCM. No local device or
  display capture is granted; empty decoder-implementation stats stay redacted.
- Decoded and leased-scanout RGB samples equal source (33,150,243), error zero.
  This single sRGB sample does not certify broad/HDR color or physical tearing.
- Ready 1.927s, orderly Home 0.789s; minimum sampled MemAvailable 351220KiB.

## Build, Artifacts And Cleanup

Local six-job/one-link build, unchanged 21 engine patches, explicit overlay,
11021-target no-test-dependency gate, 85-ELF ARM64 ABI/closure and native launcher
checks pass. Full npm test includes production policy/core ASan/UBSan, bounded
HTTP and transition-fixture tests. This is not full Chromium ASan acceptance.
`npm run check` exits zero but reports its existing optional global cnpm
suggestion; no global package is installed and the environment check is not
described as clean.

- Runtime: `pen-m150-da89f8f27b6f-aaf2028c`.
- Unstripped engine SHA256:
  `da89f8f27b6f5708749c30bff4109a822315dc69e7cfa69abe8e87bec5e6f25f`.
- Stripped engine SHA256:
  `d11dcc4ee4a44cd686dc047b24d28f0ebcbdd5adb1174bb8c1bb20ea481b9576`.
- Transition AMR SHA256:
  `059a058a9ac93102641c4d656d1c67e85826ff0f320d5bedf4966a81f2fb277f`.
- RTC AMR SHA256:
  `db0e2ecf245f29ab342c6774f5fc976326da51b0076713e75f7eeb2c2e4aec0e`.
- Final served fixture SHA256:
  `c861b14717148391ed43506f41534a172c4854de91b6dc2605d3cf9311e1309d`.

Receipts, captures and immutable artifacts remain under the private build root.
Each trial removes its app/processes/forwards/server and owned modules, releases
plane 75 and restores stock MiniApp. Unsigned-module taint remains 4096 after
unload; separate normal-reboot recovery evidence records the clean kernel.
WPE/default packages and user data are unchanged. No run.sh or cloud-game time.
Recovery records a new boot ID, stock MiniApp 1820/birth 1311, taint zero,
no owned children/modules/app/forward, and unused plane 75. This is a restarted
stock process, not continuity of the pre-reboot MiniApp.

Eight generated asset trees from four sealed packages are byte-verified against
their hash-checked AMRs before pruning, reclaiming 2300272840 logical bytes.
`mpp-transitions-stage-prune-20261015.json` retains the explicit allowlist. AMRs,
canonical runtimes, sources and receipts are preserved.

## Remaining Gates

Subsequent first-SKU adaptive MSE and requested low-delay evidence, including a
real GPU reinitialization crash and its repair, is recorded in
[CHROMIUM_MPP_MSE_STATUS.md](CHROMIUM_MPP_MSE_STATUS.md). Repeated lifecycle/FD and
memory budgets, prolonged playback, other directions/SKU, CPU/VPU, comparative
performance and public release/security remain unaccepted. This experimental
backend is not promoted to the default, and the full adaptation goal stays active.
