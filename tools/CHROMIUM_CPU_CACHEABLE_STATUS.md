# Cacheable CPU/VPU Output: Three-Pair Comparison

## Policy And Safety Boundary

The direct adapter exposes optional `pen_mpp_set_output_cacheable()` without
changing ABI-v1 structures or existing entry signatures. The default remains
unchanged. It must be called before any accepted packet/allocation group;
reset does not allow changing an existing group's memory policy. Four consumer
leases and the separate 24-buffer DPB remain intact.

The explicit private assembly option `--mpp-cpu-cacheable` requires
`--mpp-cpu-output` and an adapter exporting the optional API. A sealed marker,
manifest and package field record the request. Native supervision passes it
only for CPU shared-memory output. GPU display mode and MPP-off never receive
the switch. Missing/unsupported API cannot silently satisfy the request.

An initial sanitizer run detects an out-of-range C++ enum value when storing
MPP's documented high-bit allocation flags. The repaired adapter uses a small
C bridge, preserves the C ABI and keeps enum sanitization enabled. The bridge
is not a public exported adapter symbol. Native candidate a98e81971eea1db9 is
not hardware-accepted or deployed; corrected candidate 25f47f5e5fcfab26 is used.
The vendor SDK itself is not claimed fully sanitizer-tested.

CPU reads still require paired DMA-BUF synchronization. Destination padding
remains zeroed, source leases remain valid through copying and immutable
VideoFrames own their shared mapping. No resolution, refresh, JIT, site isolation,
capture, driver, parser or input policy is reduced to obtain the result.

## Controlled Comparison

`cpu-vpu-cache-ab-20261015` runs three fresh-app off/on pairs in alternating order
on the first ARM64 X7/native direction, MiniApp active. Runtime inventory hashes
differ **only** by `mpp-cpu-cacheable`; engine, native supervisor, direct adapter,
MPP, resources and frontend source are identical. Both use verified tmpfs.

| Median | Off | On |
| --- | ---: | ---: |
| Visible readback/zero-fill ms | 14.615 | 3.196 |
| Total owned CPU, one-core % | 139.065 | 110.278 |
| Video callback FPS | 29.269 | 29.247 |
| Callback interval P95 ms | 51.4 | 50.9 |
| Max of two PSS+SwapPss snapshots, KiB | 223086 | 223499 |
| Native first-UI ready s | 1.069 | 1.124 |

Readback falls about 78%; total observed CPU falls about 21%. Relative FPS/P95,
snapshot memory and first-UI-ready gates pass their predetermined 5%/5%/5%/10%
thresholds. All six decoder/native-device checks and independently decoded
timestamped 46080-byte header comparisons pass with zero header error. No Mali
maps appear in any CPU-trial process, and MPP stays in the decode/GPU process.

Important limits:

- Callback timing is not physical panel FPS; the fixed first two seconds are
  excluded. The 2048-entry interval bound is checked, not silently truncated.
- **The absolute 50ms P95 goal is not proven**: the measured median is 50.9ms.
  Passing the relative experiment does not override that requirement.
- Two memory snapshots are not a continuous peak or allocator attribution.
  OS caches/frequency are not cleared or forced; this is not a cold-cache claim.
- The SDK request and its effects are measured, not a direct audit of every
  page-table cache attribute. The dynamic header checks cover reused pictures
  at the sampled timestamps, not every pixel of an entire long session.
- No game, heavy-page, other direction/SKU, CPU WebRTC/MSE or long-run capability
  is inferred. The experimental cache option stays opt-in, not a default promotion.

## GPU And Build Regression

`cacheable-gpu-rtc-20261015-a` uses the same corrected core and cache-capable
runtime with GPU preference on. Native initialization explicitly logs
`output=dmabuf cacheable_requested=0 low_delay=1`. H.264 decoded frames advance
10 to 356, native MPP 120/240/360, Opus packets 24 to 1174, and DataChannel
passes eight messages each direction. Source/decoded/scanout RGB error is zero.
Ready/Home are 1.932s/0.807s. Scoped Mali and orderly ownership cleanup pass.

The local six-job/one-link engine build and isolated official-API adapter build
are serialized by the shared lock; the first overlapping engine request exits
75 without starting a second Ninja, then proceeds only after the core job ends.
23-patch/overlay consistency, 11022-target dependency gate, 85-ELF ARM64 ABI/closure,
native launcher and full npm test pass. Own C/C++ adapter, allocation flags,
lifetime/fault and copy/synchronization policies run with ASan/UBSan; this is
not full Chromium/vendor-driver sanitizer acceptance. No run.sh is used.

## Artifacts And Cleanup

- Corrected direct core: `direct-mpp-25f47f5e5fcfab26/candidate`.
- Off runtime: `pen-m150-dd8abcbe6584-bdc07266`.
- On runtime: `pen-m150-dd8abcbe6584-da555789`.
- Unstripped engine: `dd8abcbe6584cbef8bb6aeadd89f244fb7e48e77d3b7c6705aa9c38954ee9471`.
- Stripped engine: `9a151d0ef0bb818a03808c8049403992836064d01852069bd7547939f223c59a`.
- Off CPU AMR: `325b834104193175555a699c9b182c52e3826e898d1ce48dcd6ba4c0fb766b4d`.
- On CPU AMR: `ad8a752e3b9f874a2798af4dbb956341959719e434e5f920f151f27a6546ce6b`.
- GPU RTC AMR: `b4b44b38cda73ca2bc4de11d38d78ea48192641fdfcb80963a3688439d585db8`.

Each child trial removes its own app/processes/plane/forwarding/server and
restores MiniApp. Normal post-GPU recovery records stock MiniApp 1836/birth 1312,
a new boot ID, taint zero and no owned resources in
`cpu-cache-recovery-20261015.json`. Six sealed packages are checked before
pruning twelve generated asset copies (3450442118 logical bytes), recorded in
`cpu-cache-stage-prune-20261015.json`. AMRs, canonical runtimes, sources and raw
evidence remain intact. WPE/default packages and user data are untouched.

The six historical CPU/VPU packages above still contain GPU files on disk even
when not mapped. The subsequent explicit blob-free CPU/VPU candidate and local
H.264 evidence are recorded in `CHROMIUM_RUNTIME_DISTRIBUTION_STATUS.md`;
historical artifacts are not relabeled. Broader functional/performance/IME
matrices, other SKU and release/security remain open. The full adaptation
objective stays active.
