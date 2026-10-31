# ALSA Capture Recovery And Hardware Period Negotiation

2026-10-20, based on browser repository `c1cd343`. Follow-up to
`CHROMIUM_REAL_SOURCE_SEND_STATUS.md`. This changes Chromium Linux ALSA input,
not GPU, WebRTC codecs, keyboard, display geometry, system scheduler or WPE.
Current scope is CPU/VPU X7; other-SKU/GPU/sustained/acoustic gates stay separate.

## Reproduced Failure And Production Patch

Pinned M150 `alsa_input.cc` SHA256
`d7bee28a91bd8763f47a44ea113e561ad88adb76037ee36e3f3317d5e4d8ad14`,
header `5cbbd7edf47fac7da2105fb495d1ba486dc2ae601a572645906bb5ba9d94dccb`,
utility `9f0f7d1ba0198ba056a87f39af1206ea0f3918672343d98ac5612d63ff869cf5`.
The original real-method control reports three stale batch reads after XRUN,
including two attempts to recover EAGAIN. The new regression expectation aborts
on the original body; this is retained separately from candidate success.

`0360-alsa-capture-fresh-read-batches.patch` is the sole engine-edit source:

- EAGAIN/EINTR are deferred without reset/recovery. Failure, empty/short read or
  lost availability invalidates the old batch and resets an overdue schedule to
  a fresh half-packet deadline. Successful normal batches/catch-up remain intact.
- EPIPE recovers/restarts capture once, then re-queries availability. A valid
  packet is still delivered if its subsequent delay query fails, but no further
  stale batch is consumed. Short-read dropping is preserved, not claimed fixed.
- ESTRPIPE performs one resume attempt per scheduled task, not ALSA recover's
  internal sleep/retry loop. Unsupported resume falls back to checked prepare/
  start. Fatal read/recovery/start errors quiesce the read loop before notifying
  the client; this is not a new global Close/Stop error-deduplication contract.
- Eight input packets decouple scheduler-stall headroom from application packet
  size. The synthetic480-frame/48kHz case requests80ms instead of the old40ms
  minimum. This is not this X7's actual stream: it uses1024-frame packets and
  requests170664us of ring capacity. Application packet size, sample rate and
  initial read-delay formula are unchanged; actual hardware parameters are
  recorded separately below, not inferred from these requests. They are not
  end-to-end latency measurements.
- Capture with an explicit period first uses the existing custom ALSA parameter
  path. The default helper previously ignored this period and selected its own
  from total ring latency. Unsupported custom negotiation explicitly logs and
  falls back to that helper. Playback's default path remains unchanged.
- Hardware-rounded buffer/period sizes now reach software-parameter setup by
  reference, rather than passing the original unrounded sizes. No mixer level,
  system scheduler or playback-latency policy is changed.
- Integer microseconds are rounded back to the nearest frame, not truncated a
  second time. Period is constrained before buffer size: the X7 driver rejects
  arbitrary buffer refinement without a period constraint. This is measured by
  a no-start/no-read parameter probe, not inferred from a successful fallback.

Actual-method ASan/UBSan tests extract Open, Start, Recover, ScheduleRead and
ReadAudio with original BSD notices, not a second implementation. ALSA, clock,
task runner and sinks are instrumented. Twenty cases cover transient/availability/
post-read errors, XRUN fresh progress, delayed resume, failed prepare/start,
permanent failure, partial/zero reads, normal batches and stopped queued tasks.
They verify80ms ring/10ms packet requests and the unchanged15ms first deadline
in that synthetic configuration. Five additional cases execute actual
OpenDevice/SetParams bodies with mocked hardware boundaries: explicit capture
negotiation/rounded software sizes, unchanged playback, legacy fallback, failed
fallback and missing device. Original-source controls reproduce both ignored
capture periods and stale software sizes, and fail the repaired expectations.
Five further cases execute ConfigureHwParams itself with instrumented ALSA calls,
covering period-first constraints/rounded results, wrong rate, impossible period,
commit failure and allocation cleanup. This does not execute a real sound driver
or Chromium's complete thread runtime
inside a sanitizer. Missing local source is explicitly skipped without download.

Final test `diagnostics/alsa-fixed-methods-20261020-g/receipt.json` SHA256:
`dea40c6bb74c79d3c1263b65a97da4c56fa2f1cb19526959592f80c63eb3971b`.
It binds compiler, runner, harness and extracted inputs, and verifies unchanged
inputs. Patch SHA256:
`d37e2e2a6b0af032763bff76620f1697187d8dec9fc035f607c89a946e19751a`.

## Staged Evidence, Not Relabeled

First candidate `f3203f43079d...` has fresh-batch recovery but the old ring:

- Trial a fails at an owned `/proc/.../fd` observation; it remains failed/
  restored=true. Encoder output121 and orderly shutdown appear in its log.
  The exact failed descriptor output was not saved, so a specific race cause is
  not asserted from that receipt alone.
- The observer now retries at most three times only for verified live same-birth/
  executable FD-entry ENOENT churn. Permission/unknown errors, directory loss,
  PID reuse, stopped owners and persistent churn fail. It never treats unknown
  listings as zero FDs. Tests cover these refusal/limit cases; retries are counted.
- Trial b passes the real source path but retains one recovered XRUN and explicit
  audio stability=false. It is not relabeled as the final fix.

Ring-only intermediate `a150d9daae5d...` is built/packaged but not installed.
Intermediate `2102a16cf7b5...` additionally covers post-read availability failures.
Its real-source trial c passes with zero observed read warnings, but hardware
period2048/buffer8192 at48kHz reveals that the default helper selected twice the
requested1024-frame period, or42.667ms. This candidate is not promoted as
latency-preserving.

The later old-ring `alsa-period-control-meb-20261020-a` records period768/
buffer3072 (16ms/64ms) and a recovered XRUN. It then fails on a genuine host
authority-loss revocation at observed_age_us500629; both tracks end and cleanup
passes. It is not counted as a successful end-to-end control and the authority
freshness guard is not weakened to pass this audio test.

Intermediate `c58c4811844c...` adds explicit hardware-period negotiation, but
its two passing short sends still record period2048/buffer8192: custom buffer
setup returns EINVAL and the explicit default fallback is used. They prove the
bounded media path/log health, not repaired period or latency.

The no-start/no-read probe then reproduces the precise driver constraint:
buffer8191/period1023 fails buffer-first and succeeds period-first, while the
frame-aligned8192/1024 succeeds in either order. Original1024-frame packet
duration was truncated through integer microseconds to1023 on conversion back.
The probe closes every PCM, leaves MIC OFF, saves no audio and changes no mixer.
Receipt `diagnostics/alsa-hardware-params-20261020-a.json` SHA256:
`cc93456eef76ff82ad239e8cd78d23e24c05a6387ffdcde23e6c3ae9f6fbe02a`.
Final negotiation fixes both rounding and ordering; all candidates remain
distinct immutable artifacts, not reassigned hardware acceptance.

## Build And Isolation

Local `/srv/wpe-build`, six compile jobs/one link. Patch replay matches38 tracked
patches and the production dependency gate passes11027 targets. Full ARM64 link,
runtime ABI/closure/manifest checks pass. The first assembly refuses stale default
platform-stage input; the retry explicitly selects the already measured
`platform-capture-owner-20261019`, not a rewritten manifest or unrelated rebuild.

Compared with the old28bd7bffbc6c runtime, the c58c manifest's only payload-file
hash change is `pen_browser`. Platform, embedder, direct MPP/encoder, capture
policy, HEVC/CPU-output/cacheable settings are unchanged. Helper toolchains
compare equal after only output-path substitution. JSAPI087983f91f0b is reused.
No FPS/JIT/site-isolation, microphone volume or system swap setting is changed.

| Intermediate negotiation artifact | SHA256 |
| --- | --- |
| Engine `c58c4811844c...` | `c58c4811844cb4a57a26fd41d00c3f6fa8cbb099c9a9ad38dd062f77f6e4d84c` |
| Runtime manifest | `146a558d3e53fefd16a4360624eb43a2fbeaf60380f38da2ed3adf5c26a0586a` |
| Ordinary CPU AMR `packages/miniapp-lrdn_hkv` | `35f7f200227b81d131a4e916ae161ce6d295908dce7a40d99a5d436ff40d3777` |

Runtime: `runtimes/pen-cpu-m150-c58c4811844c-3b54c955`. The private CPU package
contains no Mali/KO/disputed decoder. It is separate app8450, not WPE8449.

## Final Negotiated Build

`runtimes/pen-cpu-m150-c31b01bbc3ce-3b54c955` includes the final period-first/
nearest-frame fix. Replay38, production dependencies11027, full ARM64 link and
runtime ABI/closure validation pass. The stripped runtime binary differs from
the unstripped build output; both identities are explicit:

| Artifact | SHA256 |
| --- | --- |
| Unstripped engine | `c31b01bbc3ce88523f48b484c401fb520a9daa3edcf7cfa02ab806e7fa4ff543` |
| Packaged engine | `7c05a57fe7abc41503d8f9d532622c2a8680f46aa7d2f2e57de54ea8311d6223` |
| Runtime manifest | `81e3cabca7da9bf7340ac0fc493823459264d10489e39fccefa6fbd017dcf08b` |
| Ordinary AMR `packages/miniapp-n6ekwl49` | `4fbadc2ea5ef5c2277cb0ce7659c9164736760c8857b6c468550041a1ea2eeca` |
| Package receipt | `def249457b2b6904a677604e59ec8db63e7cf8533e40a347ff5ee09453f42018` |

The final old/new manifest comparison again permits only `pen_browser` payload
change. Helper commands match after exact output-directory normalization;
embedder, platform, capture policy and native media inputs/settings match.
`diagnostics/alsa-runtime-comparison-20261020-c.json` SHA256:
`91a81e957723cad0725b5f9f20b58d2ec1e53750988901ccc6ca81599a06c988`.
No runtime metadata is hand-edited to imitate a successful rebuild.

## Actual X7 Results

Two separately installed fresh ordinary CPU8450 packages on X7
`MEB0400008900794` pass real camera/PDM -> native MPP H264/Opus -> independent
host Chrome receive/decode. No Pen CDP, browser readback lease, generated tone/
canvas source, raw recording or insecure-origin exception is used. Both runs
physically open consent and finish through native Stop followed by Home.

Both negotiate stereo S16/48kHz, period1024 and buffer8192; neither logs custom
setup fallback, XRUN, failed recovery, fatal read or dropped short read. Period
is21.333ms, not the intermediate42.667ms; the old-ring control's actual period
was16ms. Do not claim unchanged physical latency versus that older control or
infer measured end-to-end latency from these parameters. The application packet
and32ms initial polling formula remain unchanged. The physical ring occupies
32768bytes versus the old12288bytes, not a large browser memory budget.

| Final ordinary trial | a | b |
| --- | ---: | ---: |
| Host decoded H264 frames at verification | 189 | 177 |
| Host decoded audio frames | 625664 | 600064 |
| Sender media time at native Stop, seconds | 18.015 | 17.217 |
| Home cleanup, seconds | 0.335 | 0.342 |
| Peak sampled owned PSS+SwapPss, KiB | 257168 | 255701 |
| FD observation retries | 0 | 0 |

Both also require actual encoder-library/MPP-FD binding, progress beyond120
native encoded frames, changing received camera-frame checksums, eight echoed
DataChannel messages and nonzero decoded PCM progress. These thresholds do not
certify acoustic correctness, synchronization, sustained FPS or absence of all
short gaps. `audio_input_stability_accepted` in the collector is explicitly
scoped to observed read-log health, not whole-browser/audio-quality acceptance.

Private receipts:

- `diagnostics/alsa-negotiated-send-meb-20261020-a/receipt.json`:
  `19b0d11702a25aa2f82134b863b1f15e8394eb8b9f336c9935dda4e1cb58792a`.
- `diagnostics/alsa-negotiated-send-meb-20261020-b/receipt.json`:
  `b6b8e7de5f2009ad8c9cdb88ae3f847f5f25b12bfa68f2c48fe2d68b3847a779`.

The same ordinary AMR separately passes two physical launcher/menu/global-IME/
power rounds: natural Confirm then natural Cancel with the owned unchanged
address. Startup ready1.275/1.249s; power shutdown0.788/0.768s, exit74. This does
not reassign prior Chinese/OOPIF/range/composition evidence to this engine.
`diagnostics/alsa-final-ordinary-ui-meb-20261020-a/receipt.json` SHA256:
`4e0ef3b78869be089bc0be3525d0715af0ccaa88c7d04c512a8d023c6bcfd818`.

An independent post-test audit checks unchanged MiniApp/CaptureFrame/rkaiq PID
births, closed PDM/MIC OFF, no encoder sessions or owned camera descriptors,
absent test app8450/browser/Weston/supervisor, removed signaling forwards/fixture
listeners and closed owned host receivers. Weston plane75 has no CRTC/FB;
MiniApp plane54 remains active. Crash count0 and kernel taint4096 are unchanged;
no Mali node or browser-loaded GPU module exists. WPE8449/user data are retained.
`diagnostics/alsa-final-independent-cleanup-20261020-a.json` SHA256:
`6800251714f9f393e66fce9a9cfdc8d9dcd42a68019e48aae45bf8285df7a174`.

The final frozen `npm test` passes, including the actual-source30-case sanitizer
test, media-observer tests and full repository gates. `npm run check` exits0 but
still recommends installing cnpm and reports the CLI's deprecated http_parser
use; it is not warning-free. AMR build has existing theme/native-module warnings.
No global npm installation is performed to silence those recommendations.

Remaining issues are explicit: the old control's foreground-authority timeout
needs its own scheduling investigation without weakening privacy revocation;
partial-read dropping remains upstream policy; sustained/acoustic tests and
Y07/Mali/rotated capture must be measured separately. Missing GPU nodes do not
authorize loading ABI-incompatible stock-kernel modules.

The subsequent `CHROMIUM_HOST_SCENE_DELIVERY_STATUS.md` separately reproduces and
repairs the extra-heartbeat publication delay, with new native-binary/cohort and
privacy/keyboard/exit evidence. The old failed control above is not relabeled,
and neither report claims immunity to all scheduler stalls or full acceptance.

## Verified Cache Reclamation

Build reserve was insufficient at about14GB. Forty older expanded Pen runtimes
are removed **only after** their complete file sets/bytes match retained AMRs
whose hashes match receipts. Current28bd,9b0f,9996 and741f families, all AMRs,
rollback/source/SDK/driver inputs and user data are preserved. Private per-file
kind/mode/link restoration inventories are saved. One393-file runtime is actually
restored with matching bytes/modes/links, then that owned duplicate is removed.

Logical duplicate bytes10038619823; actual free space14619176960 ->24697720832.
The20GiB build reserve is not lowered. Historical runtime paths may now require
restoration from their retained AMR; historical acceptance is not reassigned.

| Private diagnostic record | SHA256 |
| --- | --- |
| `retained-amr-runtime-prune-20261020-a.json` | `0c2abca5b821cc5083a9f3c87a4b47f03301b49830662d79387dd0b28e01c54e` |
| `retained-amr-runtime-restore-20261020-a/receipt.json` | `7aca11b4028f1f78afd489d9d0d423315b83d86edee95f533a50285e78b40dca` |

The later final rebuild also removes six duplicate generated runtime staging
trees from three intermediate package directories, after checking every file
against its retained, receipt-hash-verified AMR. Archives, package receipts and
canonical runtime directories remain. Per-file mode/inode/hash inventories are
saved; removed duplicate bytes1460082840. Receipt
`diagnostics/alsa-intermediate-staging-prune-20261020-a.json` SHA256:
`d90329896397a69baeac99e06ec661039f33a02d06f87d6aa178879fb1a1a6c0`.

All evidence lives under `/srv/wpe-build/chromium-pen/`, not the public repo.
Full objective remains active: no global acoustic/performance, second-SKU/GPU,
kernel hardware, IME range/composition or public license/sandbox promotion follows.
