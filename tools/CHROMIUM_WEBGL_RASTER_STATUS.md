# Mixed WebGL And GPU Raster Screening

## Workload And Evidence Boundary

The opt-in rotation trial `--performance-webgl` measures a local 30Hz workload:
64 textured draws plus a changing Canvas2D HUD, a 16KiB deterministic texture,
three-second warmup and a bounded 20/60-second active window. It starts only
after native/process preflight, stops at its deadline and rejects context loss.
It is not Poki, game logic, physics, asset-streaming or real-game acceptance.

No synchronous WebGL finish/readback occurs during measurement. Afterward the
fixture redraws a known image, verifies a real GPU pixel and compares the same
top-left content coordinate with an explicitly retained DRM framebuffer. The
existing PSS+SwapPss 640MiB and MemAvailable 80MiB protective limits remain.
Ordinary scrolling, tracing and browser startup do not enable this workload.
Only the exact three fixture files are served, never other source/manifests.

The actual fixture/controller tests cover manual start, repeat refusal, fixed
workload/time, context loss, no active readback, final uniforms and top-left to
GL pixel conversion. Real collector tests cover full/edge sampling, GPU checks,
post-measurement pixels and client cleanup. The real CLI rejects invalid WebGL
combinations before ADB. No engine policy, driver, heap, JIT, isolation or refresh
setting is changed by this batch.

## Failures Retained

- `webgl-raster-off-native-20261016-a` fails the server's exact-file guard before
  installation. The new fixture tuple is now explicitly allowlisted and tested;
  arbitrary three/four-file sets remain refused.
- The b trial fails its stopped scanout oracle: GPU readback uses bottom-left
  coordinates while capture uses top-left, and the center sits on a checker
  boundary. Its adjacent orange/blue values are not proof of RGB-order failure.
  The fixture now publishes top-left coordinates away from boundaries, converts
  GL Y explicitly and computes the independent expected texel color. The same
  3/8-channel-value readback/scanout tolerances remain unchanged. Failed trials
  are not reused as performance passes.

## Retained-Engine A/B

The successful order is off-native, on-native, on-portrait, off-portrait, with
three full-sampling warm 20-second windows per case. Archives have identical
runtime file inventories except `browser-supervisor`; both engine hashes remain
`21396b7a8aa6bf9f96e069e9f9fa449a02854cf8873d369d173f980a3c2fc5e6`
unstripped / `161e539b58a35fc6018b9c030e0eefac3110d05f49cdca72a0efc0fd11a9c27e`
stripped. This deliberately isolates raster policy; the newer history repair
is not part of this A/B. Source fixture hashes match in all four cases.

| Median / Sampled Peak | Native Off | Native On | Portrait Off | Portrait On |
| --- | ---: | ---: | ---: | ---: |
| Page updates/s | 30.045 | 30.030 | 30.045 | 30.045 |
| Page interval P95 ms | 34.4 | 34.5 | 34.4 | 34.5 |
| KMS completions/s | 29.768 | 29.763 | 29.901 | 29.903 |
| KMS interval P95 ms | 51.068 | 51.130 | 51.013 | 51.113 |
| Stable PSS+SwapPss MiB | 270.735 | 272.532 | 270.318 | 270.263 |
| Peak PSS+SwapPss MiB | 276.312 | 277.972 | 275.749 | 275.871 |
| CPU one-core percent | 78.32 | 77.56 | 77.73 | 77.28 |

All observed five-percent regression gates pass. All twelve final retained
pixels match exactly, final GL error checks are zero, and actual Mali composition/WebGL and
GPU/Weston-only library scope are checked. SwapPss is zero; minimum sampled
MemAvailable stays above 300MiB. System headroom is not attributed engine saving;
PSS excludes unaccounted driver/kernel allocations. The approximately 51ms KMS
tail still exceeds an absolute 50ms goal; previous dense-page tails are not fixed.
Sequential warm runs are not thermal-controlled confidence intervals or cold
startup tests, and stopped pixels are not proof of all physical scanout frames.

Private receipts under `/srv/wpe-build/chromium-pen/logs`:

- `webgl-raster-off-native-20261016-c`
- `webgl-raster-on-both-20261016-a`
- `webgl-raster-off-portrait-20261016-a`
- `webgl-raster-analysis-20261016.json`

The analysis validates source/engine identity, actual raster feature, sampling,
pixel checks and completeness before calculating gates. Test AMR SHA256s:

- Off: `0221e9fb1940e657889a90fc4f2641650997b7e78848b288c40d955ff43c22f2`.
- On: `e47427edbc93535ea3853db8fbbb73f5833a567b3458a9b5b0e1e93f0238cf82`.

## Current-Engine Confirmation

`webgl-current-on-both-20261016-a` separately runs the same three native and
three portrait windows on the history-fixed `d14ca5f52376...` engine. Runtime
inventories differ from the retained raster-on runtime only in `pen_browser`;
fixture hashes and actual DPR=1 match. It also passes all four base rotation,
touch/marker and scoped-Mali checks, rather than borrowing old-engine results.

| Current Median / Sampled Peak | Native | Portrait |
| --- | ---: | ---: |
| Page updates/s | 30.041 | 30.045 |
| Page interval P95 ms | 34.5 | 34.5 |
| KMS completions/s | 29.747 | 29.770 |
| KMS interval P95 ms | 51.120 | 51.101 |
| Stable PSS+SwapPss MiB | 272.158 | 269.690 |
| Peak PSS+SwapPss MiB | 277.541 | 274.869 |
| CPU one-core percent | 77.38 | 77.45 |

All observed relative five-percent gates versus retained raster-on pass; all
six final scanout checks match exactly. SwapPss remains zero. Minimum system
headroom is 271.816/284.605MiB, lower than the earlier screen but uncontrolled;
it is not attributed engine growth or savings. No startup, sustained/game or
physical latency conclusion follows from this warm test. The independent
`webgl-current-analysis-20261016.json` validates identities, fixture/sampling
scope and pixels before comparing metrics.

Current GPU AMR SHA256:
`437f0b0e982ac5ddac32c802dbe114987436830d8cc5f3989bbb0816201d6f56`.
The rebuilt engine/source/ABI identities are in
`CHROMIUM_HISTORY_NAVIGATION_STATUS.md`; assembly verifies its actual overlay,
patch series and dependency closure, not a manually updated manifest.

## Cleanup And Remaining Scope

`webgl-raster-recovery-20261016.json` verifies no owned processes, plane75 FB,
modules, app8450, IPC or forwards before normal reboot, then stock MiniApp and
taint zero. Reboot is not used to conceal resource cleanup. The staging prune
removes twelve duplicate asset/library trees only after comparison with retained
AMRs: 1685260472 logical bytes, zero mismatches. This includes the separate IME
probe package, not only these two A/B packages. Source, SDK, canonical runtimes,
rollback packages and failed/passing raw evidence remain.

`webgl-current-recovery-20261016.json` independently records the later current
engine's same ownership cleanup before normal reboot and stock MiniApp/taint
zero afterward. Its four duplicate staging trees free another 591347536 logical
bytes after archive comparison, zero mismatches; the current AMR is retained.
Full `webgl-preview-delivery-npm-20261016.log` passes, including existing native
ASan/UBSan, actual fixture/collector tests and allowlist/preflight guards.
`npm run check` exits zero with its existing cnpm recommendation and Node
deprecation, not a warning-free environment check. No new engine rebuild is
claimed for these fixture changes; the current engine was built in the history
repair batch and assembled here without changing its configuration.

The new collector/fixtures are not packaged in production. WPE/default data are
untouched. Native game input, actual games, sustained stress, rich/textarea IME,
another SKU, physical latency and public-release/security/license gates remain
separate; this screen does not complete the full adaptation goal.
