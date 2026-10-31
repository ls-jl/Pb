# Stock GPU Load Qualification

2026-10-30, initial parent `27d012d`; native retirement fix `43eee19`.
The defined stock GPU qualification is complete for the measured Orange/Y02
and bound normal cohort. This is not universal kernel or whole-browser release
qualification.
This extends the [retained-browser PM results](CHROMIUM_BROWSER_RETAINED_PM_STATUS.md)
with explicitly admitted, native-supervisor-owned load tests. It does not
replace the normal cohort/source report or claim physical scanline atomicity.

## Admission And Measurement

- Only measured Orange `MEB0400008900794` and Y02 `MEA2300009007113` are admitted.
  Fresh test8450, scoped Mali, the normal paired `f7c960b7...` cohort, real
  GPU startup and owned resource return remain mandatory.
- Performance, fifteen-minute soak and physical-scroll scopes are separate
  from PM, reset, fault, media and intrusive tracing. The exact package URL,
  flags and bounded lifetime must match the workload before device IO.
- Native fixture deployment retains the performance iframe instead of
  accidentally overwriting its allowlist with only the rotation page.
- Successful performance uses real orderly Home before terminal owner proof;
  failure cannot become a successful completion merely because cleanup ran.
- Full active process sampling, KMS completed-commit intervals, final retained
  image pixels and scoped maps are distinct observations. RAF or one successful
  shader is not substituted for presented-frame or resource evidence.
- Y02's physical-scroll geometry is explicitly `936x280`, toolbar44, content
  `936x236`; its coordinates are not borrowed from another SKU. Physical-scroll
  integration and sustained soak results are recorded below.

## First Bounded Trials

Each listed load performs three20-second dense DOM rounds in native and
portrait layout, plus the ordinary four-direction geometry/input/GPU checks.
All listed receipts have `restored=true`, no CPU retry, passing final image
samples and orderly native resource return. Numbers are observed ranges,
not a claim that every pixel/every active frame was checked.

| Case | Native KMS fps / P95 ms | Portrait KMS fps / P95 ms | Peak PSS+SwapPss MiB |
| --- | --- | --- | ---: |
| Y02 preliminary candidate | 29.46-29.55 / 67.15-67.17 | 29.48-29.72 / 50.44-50.46 | 343.01 |
| Y02 restored baseline | 29.60-29.78 / 67.14-67.16 | 29.54-29.65 / 50.45-50.46 | 347.30 |
| Orange preliminary candidate | 29.12-29.22 / 68.08-68.10 | 29.23-29.48 / 51.14-51.17 | 345.33 |

The native P95 above50ms is retained, not hidden by average fps. Y02's baseline
has the same tail; this does not establish a new latency improvement.

Private receipt directories under `/srv/wpe-build/chromium-pen/logs/`:

| Directory | Receipt SHA256 |
| --- | --- |
| `normal-y02-performance-heavy-20261030-a` | `91ee89dd080c1a2007adf7edd94253b95ccf35adf12f0207ed5a662fd71d5bfc` |
| `baseline-y02-performance-heavy-20261030-a` | `fd942dfd4e08d90e49600e6a6acc36c922b578f79e41792ba53b6edf5c4ced8f` |
| `normal-orange-performance-heavy-20261030-a` | `35d5b6bde311606bde1afe1e442f2f418b22bb0b4d0d5d0d848ff13a4757b6a6` |

## Corrected Assembly And Comparison Boundary

The preliminary `b16a8199ebe6c4d5` assembly accidentally omitted the existing
`--mpp-encoder` argument. Those GPU-only, no-media results remain evidence for
their exact package, **not** full-feature equivalence or a strict single-variable
comparison. No user's default package was replaced. Its canonical AMR is
`packages/miniapp-gpu-performance-20261030-a`, SHA256
`2ce538e5593569261c7e78b523f31514a91e440d078db7a1159e1bef7a4d136e`.

The corrected ordinary runtime is
`runtimes/pen-m150-e6fc82ad5800-979fdba2506bb9c4`. It restores the exact
`mpp-encoder-da635d51e7208592/candidate` inputs; the encoder manifest SHA256 is
`5c92762b6826c30625793351e9e902972077c17408a2f7db1498add02d1c219a`.
Compared with the archived65ee baseline, only `browser-supervisor` payload bytes
differ. Chromium, Weston, Mali, all three KO and encoder/decoder bytes match.
There is no PM/fault capability or rendering experiment in this ordinary build.
Its device/endurance acceptance is not inferred from the preliminary package.

The archived65ee runtime was restored on tmpfs, including two empty directories
omitted by ZIP, without modifying any payload/manifest bytes. Its original full
identity `65ee210818501637a990d811b0ea198e4cb60368697236fcafea3f48a28c8e86`
and88-ELF read-only verification pass. The restoration proof is
`/dev/shm/gpu-performance-baseline-20261030-a/restoration-proof.json`.
Current MiniApp UI/JSAPI are used consistently when repackaging both controls.

## Validation And Remaining Work

Independent review found no concrete admission/Home finding; it explicitly
noted the missing full-main failure-path fixture.16 admission tests,11 physical
geometry/gesture tests, full source-enabled `npm test` and `npm run check` pass.
Full log SHA256: `03c49dadbc8eaf6ed8ad6a3b4f325584f2947fa53e08305fe5972b6e663685c3`;
check log: `afd84dcdd3ee3e003e644b282faaaf8916f523d7e52d1abd90f11a7280a6c419`.

The later sections complete coherent-frame, fifteen-minute per-device GPU
load/resource plateau and final input/exit audits.
Y07 is not admitted to these GPU tests. No system kernel/boot/persistent DT,
WPE data, system swap policy or refresh rate is changed. Archived cache pruning
is hash/inventory verified; the20GiB build-disk reserve remains enforced.

## Complete-Package Controls

Both corrected-package controls pass with orderly Home and `restored=true`.
Each layout still has three20-second dense DOM rounds. The comparison uses
median completed-KMS fps and median P95, not the most favorable round.

| Device / Layout | Baseline fps | Complete Candidate fps | fps Change | P95 Change |
| --- | ---: | ---: | ---: | ---: |
| Orange native | 29.18 | 29.10 | -0.306% | -0.010% |
| Orange portrait | 29.48 | 29.61 | +0.461% | -0.025% |
| Y02 native | 29.65 | 29.58 | -0.266% | -0.005% |
| Y02 portrait | 29.61 | 29.48 | -0.441% | +0.019% |

Peak PSS+SwapPss across both layouts is345.38MiB on Orange and349.31MiB on
Y02; each memory comparison is also within5%. No memory reduction, optical
refresh or input-to-photon improvement is claimed. The existing native
P95 tail remains approximately67-68ms.

| Additional Receipt Directory | SHA256 |
| --- | --- |
| `normal-orange-performance-full-heavy-20261030-a` | `73c9ce40b47178765158b94abfd7b06b3424f6bf26acf7b447d49d6e4ea59fc6` |
| `normal-y02-performance-full-heavy-20261030-a` | `152fca2f2966c499eae29140db46b20b944d0e98edf389ac1470494ed8e36aec` |
| `baseline-orange-performance-heavy-20261030-a` | `bc4519da11fbe0579d6c34ea6f25ac5c45a7cd5b4387d86962f27c00b87971d1` |

Generated comparison `normal-stock-gpu-performance-comparison-20261030-a.json`
has SHA256 `bced410639d5701fec78d00c79995eee726688b89f9381ba371a36968de4c6c5`.
The canonical complete load AMR is `packages/miniapp-gpu-load-full-20261030-a`,
SHA256 `63742dcb02eedd1a248a47124d81a9137e8fe99814814f118a09b78a4ee1129f`.

## Active-Frame Diagnostic And Failed Controls

Y02 `normal-y02-coherent-frames-20261030-b` passes all four directions: six
fresh captured framebuffer samples per direction, all five frame/nonce markers
and25 scene probes agree, with one explicit next-RAF GPU readback and one
original WebGL2 context per diagnostic document. Source inputs are pinned before
the first helper import, copied into the private receipt directory and checked
again at completion. Receipt SHA256:
`0c78b1e16476c39a9fb797bdb2cc276d20709829c4b28a68b644170b8ffaedfb`.
This is sampled consistency, not every-pixel/every-frame or physical scanline
atomicity. Each direction takes approximately84-85 seconds including cleanup.

Earlier failures remain failures, with `restored=true`:

- Y02 coherent-frame `-a`: during a known pending navigation, DevTools returns
  an empty target URL while the frame tree already identifies the expected new
  URL/loader. The checker now waits only for that narrowly known transitional
  state; foreign/unknown documents and empty URLs after confirmation still fail.
- Orange coherent-frame `-a`: five coherent samples complete, but redundant
  full maps scans exhaust the60-second active budget before sample six. Cleanup
  also exceeds its90-second bound; outer native teardown still returns resources.
  No complete Orange coherent-frame acceptance is inferred. Observer IO is being
  reduced without increasing deadlines or retrying bad pixels.
- Initial host fixture tests fail until both Python deployment and the bounded
  C HTTP server explicitly allow only the new diagnostic filename. Real server
  ASan/UBSan tests pass after the change.
- One full regression is invalidated by editing its still-running shell script;
  an apparent nonexistent filename is not a missing repository source file.
  A later run executes all checks but fails its before/after source-freeze
  attestation during ongoing helper work. Neither is recorded as final frozen
  validation. Do not edit a running shell script; rerun after source freeze.

The canonical complete frame AMR is `packages/miniapp-gpu-frame-full-20261030-a`,
SHA256 `2f053694ec9098394382b9c5bff83327454a1e56d4de505f08bdda32ea53c9bb`.
No Chromium, kernel driver, GPU strategy or user data changes are made by these
diagnostic-controller corrections.

## Current Supervisor And Endurance

The current ordinary runtime is
`runtimes/pen-m150-e6fc82ad5800-a4b0f7f6a9c1d051`, including the separately
documented [process-group retirement fix](CHROMIUM_GPU_PROCESS_GROUP_STATUS.md).
It preserves the full MPP encoder/decoder, normalf7 KO and engine inputs.
Canonical frame/soak/physical packages are under
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-qualification-20261030-census-fixed/`.
The sealed delivery inventory is `gpu-census-fixed-delivery-20261030-a.json`.

Orange coherent-frame `-b` remains failed with `restored=false`: pixels pass,
but automatic final resource retirement fails. A separately authenticated
reverse-order ordinary unload returns the baseline; it does not rewrite the
failure. New runtime Orange `-c` passes automatic four-direction/frame/exit
qualification, receipt SHA256
`ae74a7565c42fa0b319ebf63d4d40a63df5f5ecb0468c3e315d15e7718ea1e28`.

Y02 `normal-y02-gpu-soak-20261030-b` completes15 windows,900.114 seconds of
active WebGL workload. Completed-KMS output is29.992-30.010fps; window P95 is
50.450-50.465ms. Peak PSS+SwapPss is285662KiB and minimum system available
memory391196KiB. After the fixed two-window warm-up, released memory growth is
8120KiB; browser, renderer, Weston, supervisor and GPU retain their identities
and show zero FD/named-DMA descriptor growth. Four directions, final Home and
owned-module/power return pass. This bounded plateau is not proof of absence
of every leak or accounting for all kernel allocations.

The earlier Y02 soak `-a` completes only8 windows: actual display-off/onHide
ends the browser through the normal host-stop path. It remains failed,
`restored=true`, not a15-minute GPU acceptance or a GPU crash. The corrected
controller performs one trusted fixture click **between** windows, while no
measurement iframe is active. It changes no sleep policy or foreground state
and verifies the real input acknowledgement before starting each window.

Y02 physical-scroll `-a` fails before browser startup because Orange already
owns host forwarding port19381. No GPU operation is started. Its failed receipt
remains unchanged; the exact freshly installed package is separately verified
against the AMR and removed. Supplementary cleanup receipt SHA256:
`afe856a986f52a6c70793dcedcec977733f53ad9ce366608c001f21e650c2e6f`.
Run these controllers serially; an explicit device serial does not make a host
TCP port device-local. Later serial physical trials below both pass.

Orange `normal-orange-gpu-soak-20261030-a` independently passes15 complete
windows,900.144 active seconds, followed by all four directions and automatic
Home/module/power return. Completed-KMS fps is29.724-29.830; P95 is
51.122-51.146ms. Peak PSS+SwapPss is284511KiB, minimum available memory365824KiB
and released memory growth539KiB after fixed warm-up. All five core process
identities remain stable with zero FD/named-DMA descriptor growth. Receipt
SHA256: `19939670b90d9f28593ef7aa6cec3240908e2314d4c5d7049ed7c864d4213340`.
Y02's passing15-window receipt SHA256 is
`2c23b25b11bada40764306685bae9036875231940c56461ef98f430409a47f87`.
Both use the new ordinary supervisor/owner, reject CPU retry and preserve their
original boot/MiniApp identities. These bounded observations are not a claim
of60Hz optical output or all-site/game performance.

## Physical Input And Final Return

The latest ordinary runtime passes independent serially scheduled physical
trials. Each uses12 trusted evdev short swipes with fixed600ms cadence in the
dense page, no automatic JavaScript scrolling, full process samples and no
intrusive trace. All12 DOWN/MOVE/UP sequences complete without cancellation;
the final inertia settles before the image oracle. Both additionally pass
four-direction geometry/GPU checks, orderly Home and complete native return.

| Device / Receipt Directory | Scroll Range | Completed KMS fps / P95 ms | Touch MOVE Dispatch P95 ms |
| --- | ---: | --- | ---: |
| Orange `normal-orange-physical-scroll-20261030-a` | 697px | 36.820 / 51.108 | 41.2 |
| Y02 `normal-y02-physical-scroll-20261030-b` | 795px | 41.194 / 50.413 | 38.1 |

These are bounded diagnostic observations, not optical input-to-photon timing,
an all-page performance promise or a same-workload comparison with the30Hz
programmatic tests. Peak PSS+SwapPss is304.624MiB/307.081MiB respectively.
Receipt SHA256 values:

```text
Orange 10d70effb62cf1e385ccb9137650a456f8a8f6ebdbadb066defd34628e751118
Y02    8bbe45a30fdca3a1bfe4a75b6903e20cd993bfee5b387665e43160244a67557d
```

`gpu-qualified-final-device-census-20261030-a.json` independently checks no
owned browser/supervisor/GPU/Weston or diagnostic actor, no owned module/Mali
node, released plane75 and MiniApp-owned primary54. Both pens retain the same
boot, MiniApp PID/birth, DT/platform/power, PM and RTC state as the prior census.
The unrelated pre-existing Orange process remains untouched. Occupied Y07 is
read-only and unchanged; no forwards remain. Census SHA256:
`eeb1d0b5dc2b4c840d607234a69c1a2ddfc277ef1c9754a9b2c29ad109fd87cd`.

Read-only current-runtime verification passes88 AArch64 ELF, declared dependency
closure, source/manifest and ABI limits. Its log SHA256 is
`696170a3df883ec4d51256d652f0d71b98d148a7f166ca1c10bc5e63d39f22f1`.
Earlier failures remain preserved rather than renamed as passes.

## Frozen Validation And Qualification Boundary

Final source-enabled `npm test` exits0 in774.873 seconds. Both kernel source
environment variables resolve to the same verified non-Android tree; all21
controlled source hashes are identical before/after. This includes actual-source
native sanitizer tests, explicit normal/diagnostic artifact checks, frame and
input fixtures, runtime integrity, licensing and patch/overlay policy. Optional
backend/fixture skips are not hardware acceptance. Relevant records:

| Record | SHA256 |
| --- | --- |
| `gpu-qualified-regression-20261030-f.log` | `2bb622e8cd7fdc80b58100bd9c3a7b9c563c0c8b0f9a4b825bc77b202339e237` |
| `gpu-qualified-regression-20261030-f.json` | `0f23caa022cb0dc4d42ac24429a233fd2d17e4591af8b8e947e740d708811cae` |
| `gpu-qualified-final-check-20261030-a.log` | `a02764c26c9de31346e6ebe7511fb61f7407c57534b759e2e77c81bd06378e3e` |

`npm run check` exits0 with the existing CLI cnpm recommendation and Node
deprecation notices. It is not reported as warning-free. The failed frozen
`-d/-e` regressions remain: changed compiled owner source correctly rejects the
old sealed diagnostic fixture. Test-only historical source contexts now verify
exact Git blobs without executing historical Python. Separate live tests still
reject that old candidate and AMR. Independent focused review/tests pass56 cases
with no skips; metadata negatives also detect removed checks, not merely stale
source. Production admission, old manifests and artifact bytes are unchanged.

The source-bound ordinary normal cohort has now passed, independently on both
pens: cold native module startup, real EGL/GLES/GBM/DMA-BUF and scoped Chromium
GPU, four-direction geometry/touch, repeated display/Home, normal retained
kernel reset, GPU child recovery, retained-browser callbacks and actual deep
PM, coherent-frame sampling, sustained load, physical input and full return.
See the normal/PM reports for the separate older exact AMRs: graphics/KO inputs
match, but not every case used the same supervisor binary. Diagnostic fatal
safe retirement is not normal hard-fault same-context recovery.

No kernel image, boot, firmware, persistent DT or WPE/user data is replaced.
No paid game, Douyin session, frame-rate reduction or runtime CPU fallback is
used. This closes the two measured stock-driver gates, not absolute scanline
atomicity, arbitrary 5.10.160 compatibility, all heavy-page performance,
full media/browser migration or public sandbox/release qualification.

## Retained Delivery And Cache

Canonical sealed AMRs, package receipts and portable original-manifest bindings
remain in `gpu-qualification-20261030-census-fixed/{frame,soak,physical}` under
the delivery archive root above. Matching normal GPL source kit, patch series,
configuration, build records and Mali notices/provenance remain unchanged.
The live-device census is completed before host cache retirement.

After full validation, the unused expanded A4 runtime cache is retired only
after payload/manifest/seal comparison against the frame AMR and validation of
the current tree's identity/modes. Its418 payload files and projected packaged
manifest match;288495806 logical bytes including the original manifest are
retained by the AMR plus portable source binding. The exact tree
directory/file modes are additionally saved as
`gpu-qualified-runtime-tree-20261030-a.json`, SHA256
`79a43817bc28cb3931f43cc388b35b26c0cfe7b7a4c8828cfeeb6fc87335c4ea`.
Original manifest text stays in `frame/runtime-package-source.json`; directory
modes/empty directories must also be restored before identity verification.
Do not treat the retired expanded path as a currently installed runtime.

`gpu-qualified-cache-retirement-20261030-a.json` records reversible host-only
cache removal, not new hardware acceptance. Canonical files remain regular,
unchanged with0600 access; this is evidence privacy, not a new driver license
restriction. Host observation is limited to readable
processes; unlinking archived cache files does not revoke existing FDs/maps.
Build disk free space rises to21757829120 bytes, above20GiB; delivery storage
retains more than5GiB. No source/SDK/history/rollback archive is removed.
