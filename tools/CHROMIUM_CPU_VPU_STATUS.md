# CPU Composition With Direct MPP Shared-Memory Video

## Implementation And Opt-In Boundary

This candidate separates page composition from hardware video decoding. CPU
composition no longer has to imply software H.264 decoding. It remains an
explicit private experiment, not a promoted default or a public CPU package:

```sh
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative \
  --direct-mpp /srv/wpe-build/chromium-pen/build/direct-mpp-2bf16f4d437269ac/candidate \
  --mpp-cpu-output
```

Use the Python environment containing pyelftools. The sealed runtime records
`mpp_cpu_output=true` and a validated `mpp-cpu-output` marker. Only CPU display
mode selects `--pen-mpp-output=shm`; GPU mode retains the existing DMA-BUF path.
`CHROMIUM_MPP_MODE=off` still disables hardware video. Missing, malformed or
inconsistent capabilities fail validation. Existing runtimes without the marker
and the software-only `cpu-clean` distribution keep their previous behavior.

- The Renderer permits the external Mojo decoder without a GL factory only
  for the explicit Pen shared-memory mode. The GPU-process media service creates
  a SimpleVideoFrameConverter, not a Mailbox/GL converter, for actual direct MPP.
  This does not falsify GPU-compositing status or relax other decoder checks.
- Completed linear NV12 is read under paired DMA-BUF CPU START/END synchronization.
  Only visible Y/UV rows are copied; alignment, crop and allocation bounds are
  checked and destination padding is zeroed. Shared-memory VideoFrames own their
  region/mapping, retain native color/PTS, and do not use GPU mailbox-release
  tokens. No incomplete copy is published.
- The original WPE Linux CPU-access helper is consumed through an explicit shared
  overlay, not duplicated or modified. Its generic opaque callback context is
  null in production; a compiler-plugin exception is limited to that shared
  header. Raw-pointer checks elsewhere remain enabled.
- MPP's API, core candidate, four consumer leases and 24-buffer DPB are unchanged.
  No RGA library, new driver, memory policy, JIT change or refresh cap is added.

## Real First-SKU Functional Evidence

`direct-mpp-cpu-vpu-20261015-a/-b`, actual aarch64 X7, MiniApp active:

- CPU composition is `disabled_software`; all sampled processes have **no Mali
  mappings**. Only the process named GPU maps the direct MPP libraries and owns
  `/dev/mpp_service`; its name does not imply 3D GPU composition is active.
- Native logs select `output=shm`. CDP reports PenMppVideoDecoder/platform=true,
  native output advances through 120/240/360/480/600/720, and the webpage receives
  an actual NV12 VideoFrame rather than a GL-backed BGRX frame.
- The controlled 1280x720/30fps, thirty-second/900-frame H.264 High source has
  B-frames. SHA256: `a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
  Its moving header prevents a fully static picture; its center is known blue.
- Independent FFmpeg decode and the browser's copied NV12 sample both produce
  `[124,124,124,124,186,70]`. Browser RGB and leased scanout are (33,150,242),
  within one channel value of the fixture's (33,150,243). This is not broad/HDR
  color or physical tearing acceptance.
- Run a reports ready 1.106s and orderly Home 0.880s; b reports 1.115s/0.674s.
  Run a leaves kernel taint zero without loading a GPU module. All trials
  restore MiniApp and release owned children/plane/forwarding.

## Performance Is Not Accepted

The first run presents about 18.3 video callbacks/s over its observed media-time
window, with substantial drops. The second, instrumented run presents about
28.8 callbacks/s and 28.94 completed KMS commits/s. These are not equivalent
cold/warm conditions, three-repeat measurements or physical panel FPS. The
variation is unresolved; the first result is not discarded or reclassified.

The second run's two bounded snapshots show approximately 91.6% of one CPU core
in the decode/GPU process, 35.7% in Renderer and 17.2% in Weston. A GPU-process
ThreadPool thread accounts for about 60.1%; this generic name is **not a stack
diagnosis proving memcpy is the cause**. Target tick frequency is read from the
native capture statistics, not assumed. Missing/reused process/thread identities
are rejected or excluded explicitly. Sampling adds overhead and interval-ring
coverage is insufficient for a full-window P95 claim.

Next: instrument allocation/map/cache-sync/copy stages, compare the same source
against software decode in repeated equivalent conditions, and investigate the
pinned MPP allocator's explicit cacheable-output flag. RGA/copy pooling must be
chosen from measured costs, not speculative global toggles. Do not lower FPS,
shrink video resolution, clear system caches or promote this mode to hide drops.

## Same-Engine GPU Regression

`direct-mpp-cpu-regression-rtc-20261015-a` retains `output=dmabuf` and low_delay=1:
both peers connect, eight messages pass each direction, H.264 decoded frames
advance 9 to 347, callbacks 13 to 350, and Opus packets 23 to 1148. Native MPP
reports 120/240/360; source/decoded/scanout RGB error is zero. Ready/Home are
2.020s/0.870s. Local sources only; no physical/display capture is granted.

`direct-mpp-cpu-regression-mse-20261015-a` passes high/low/high/back, EOS and new
MediaSource. All five decoder-name events remain PenMppVideoDecoder; final
reinitialization advances 480 to 600. Ready/Home are 1.907s/0.873s. The earlier
ten-cycle evidence does not automatically transfer to this new engine.

## Build, Artifacts And Remaining Gates

Local six-job/one-link build, 23-patch replay, exact overlays, 11022-target
no-test-dependency gate, 85-ELF ARM64 ABI/closure and native-launcher checks pass.
Full npm test includes actual visible-copy/zero-padding and CPU-access sanitizer
tests, capability/mode rejection, loader scope, source epochs and process/thread
accounting. This is not full Chromium ASan. The first compile fails on a strict
span argument and the shared callback field's plugin rule; no failed binary is
deployed. The repaired build is the tested artifact.

- Runtime: `pen-m150-39ba462c0bd9-3fc83fd3`.
- Unstripped engine: `39ba462c0bd96dfc439d78ce6ae85ea35468b1832ca3ca39687351f7d6d7466c`.
- Stripped engine: `51d55d22a20e68696f967d0d5badf6e00dcd215565a262a3992fe0ea545a6815`.
- CPU AMR: `76ded379eb0fdbd597fd62ba090388f3d8d9f3e96fd1067b11293e40b0cc869a`.
- GPU RTC AMR: `61b772125bf3fc3b0c69f3245a7ee672e28feb09c9584308c13d5fdbcc1d5bd1`.
- GPU MSE AMR: `f6473d55ca20f633be6d6820b599b8a6d5064742fd0bfd5420a38f45e9fab0e4`.

`cpu-vpu-recovery-20261015.json` records normal post-GPU recovery, a new boot ID,
stock MiniApp 1829/birth 1313, taint zero and no owned children/modules/app/forward
or active plane 75. `cpu-vpu-stage-prune-20261015.json` verifies six asset copies
against sealed AMRs before reclaiming 1725214758 logical bytes. AMRs, canonical
runtimes, source and receipts remain intact. No run.sh, WPE replacement, user-data
cleanup, live-site test or cloud-game time is involved.

This private runtime still contains Mali files on disk, though the CPU trials do
not load them. Blob-free CPU/VPU packaging, CPU WebRTC/MSE/long-session tests,
allocator/failure coverage, other directions/SKU and comparative performance are
unfinished. License/security/public release and the full adaptation goal remain
unaccepted; defaults stay unchanged.
