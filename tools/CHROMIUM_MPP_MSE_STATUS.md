# Direct MPP Adaptive MediaSource And Low-Delay Repair

## Reproduced Failure And Production Fix

The first-SKU MSE trial found a real GPU-process crash in the previous
`da89f8f27b6f` engine. After direct NV12 negotiation, the decoder owns its
output frames and the unused common frame pool is released. On the next
configuration, `VideoDecoderPipeline::InitializeTask()` nevertheless tried to
bind a lookup into that pool, failing `CHECK(main_frame_pool_)`. Chromium then
continued with software decoding. Visible playback alone was not success.

Patch `0210-pen-mpp-reinitialize-owned-frames.patch` selects the original frame
directly for the actual `kPenMpp` decoder. Its lease retains the underlying MPP
resource. OOP and other decoder pool checks are unchanged. The patch also
forwards the requested low-delay flag to direct MPP rather than unconditionally
passing false. This does not force low-delay mode on every input: the caller
still chooses it. Both this MSE fixture and receive-only RTC request true.

The failed `direct-mpp-mse-20261015-b` receipt remains failed. It contains two
GPU CHECK exits and temporary software fallback. The collector's secondary
IndexError on a vanished `/proc/<pid>/stat` is replaced by an explicit process
identity failure. Missing/restarted GPU processes are not skipped for acceptance.

## Controlled Fixture

Generate outside the runtime, in a fresh directory:

```sh
python3 chromium/tests/generate_mse_fixture.py --output /srv/wpe-build/chromium-pen/fixtures-mse-<fresh>
```

Two synthetic twelve-second, 30fps H.264 High/level 3.1 fMP4 representations
contain B-frames and share a verified 90kHz track timescale:

| Representation | SHA256 |
| --- | --- |
| 1280x720 | `e115fbe0ad67f58da54c6149a10261689ba9a067dee7f24bf82d8b2599f6aa13` |
| 640x360 | `d05ab608e1eea94e30572364c7664f905f1b2eb9a75da17b68c3a7b71dac4671` |

The explicit `mse-seat.html?mse=1` page uses real MediaSource/SourceBuffer,
incremental fetch/append and offsets 0/12/24. It seeks across both
representations and backwards, reaches EOS, then creates a new MediaSource.
Callbacks and appends are source-epoch-bound. The ninety-second fixture never
enters the AMR. Its server permits exactly these three files, not a directory.

Attempt a failed a collector precision check: Chromium reports the endpoint as
35.999999 seconds. The corrected check permits at most one verified track tick
of rounding, not arbitrary missing content; shortened 35.99s data is rejected.
The attempt is not retroactively marked passed.

## First-SKU Final-Engine Evidence

`direct-mpp-mse-20261015-c`, ARM64 X7, native output, MiniApp active:

- All 9374779 expected bytes are appended in 1111 chunks. No manual MP4 parsing
  or timestamp rewrite is used.
- Observed frames change from 1280x720 to 640x360 at 13.598s, return to
  1280x720 at 25.599s, seek back to 2.514s and end at 35.999999s.
- Replacement MediaSource epoch 2 starts at 1.084s. A subsequent natural
  representation transition also succeeds. Native frame reports after the
  last reinitialization advance from 480 to 600; these are cumulative decoder
  counters, not 600 frames attributed to the final configuration.
- Five decoder-name events are all PenMppVideoDecoder. The same GPU PID 3056
  retains direct MPP libraries and `/dev/mpp_service` throughout every sampled
  phase; no legacy plugin, GPU crash or native failure is observed.
- Ready 1.581s, orderly Home cleanup 0.795s, minimum sampled MemAvailable
  310856KiB. Seek/startup drops exist; this is functional acceptance, not a
  zero-drop, leak, long-playback or comparative performance benchmark.

`direct-mpp-low-delay-rtc-20261015-a`, same engine and adapter:

- Actual native initialization logs `low_delay=1`; earlier RTC evidence with
  the previous pipeline logged zero and must not be cited as this validation.
- Both peers connect; eight DataChannel messages pass each direction. H.264
  decoded frames advance 9 to 354; native MPP reports 120/240/360. The owned
  GPU PID remains 1532 with its real MPP mapping/device.
- Opus packets advance 23 to 1173 with nonzero RMS and continuing native PCM.
  No physical microphone, camera or display capture is granted.
- Source, decoded and leased-scanout samples equal RGB (33,150,243), error zero.
  This is one sRGB color check, not broad/HDR or physical tearing acceptance.
- Ready 1.581s, orderly Home cleanup 0.964s, minimum sampled MemAvailable
  342304KiB. No decoder/GPU failure is recorded.

## Artifacts, Tests And Limits

- Runtime: `pen-m150-08419a184d04-aaf2028c`.
- Unstripped engine: `08419a184d04e64ccdb9666bf34f0f0485af42afbc6178884b16d0181b998e8d`.
- Stripped engine: `7bb9322c9738b23af999139c3ecd8b776565fda1eee6e0bea531b11cb1c47cd0`.
- MSE AMR: `8398ea93ab46d25da104b479799ba9818167ecaaf920fee397c1daf9ef0be46b`.
- RTC AMR: `28f080c9a0cf6eea5cb7f7467daf868ac7a649e1cfc8c3908da17416e0f7c3d5`.
- Served MSE HTML: `1215fa358d991b4e98785e2a05cd9b7d5b695f36db59f1d5efc8a626fccf4875`.

The local six-job/one-link build passes 22-patch replay, overlay verification,
the 11021-target no-test-dependency gate and 85-ELF ARM64 ABI/dependency checks.
Native launcher validation rejects run.sh and missing native executables.
`npm test` includes fixture serialization/epoch checks, exact byte accounting,
temporary software fallback and crash rejection, low-delay evidence, missing
process identity, and existing production core/policy ASan/UBSan tests. Those
mock/host tests do not substitute for the device evidence above or full
Chromium ASan. `npm run check` exits zero with the existing optional global
cnpm suggestion and Node deprecation notice; the environment is not called clean.

Each trial removes its test app, children, forwarding, fixture server and owned
modules, releases plane 75, and restores stock MiniApp. WPE/default packages,
user data and GPU/CPU selection defaults are unchanged. Native supervisor/spawn
remain the only startup path; no run.sh, live sites or cloud-game minutes.

`mpp-mse-recovery-20261015.json` records an ordinary reboot after ownership
cleanup: new boot ID, stock MiniApp 1828/birth 1304, taint zero, no owned
children/modules/test app/forward, and plane 75 unused. The pre-reboot stock
process survived the trials but not the reboot; process continuity is not
claimed across recovery. `mpp-mse-stage-prune-20261015.json` verifies six
generated asset trees against their sealed AMRs before pruning 1725205294
logical bytes. All AMRs, canonical runtimes, source and receipts are retained.

Ten-cycle open/seek/release resource observations and the corrected kernel
DMA-BUF naming are recorded in
[CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md](CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md).
They do not certify prolonged sessions or whole-browser restart leak budgets.

Other SKU/directions, CPU/VPU conversion, longer playback, broader MSE codecs
and failure recovery, performance budgets, licensing and public-release security
remain separate gates. Direct MPP stays explicit/private, not the default. The
full browser-adaptation goal is not complete.
