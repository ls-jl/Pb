# Orange Offscreen GBM Copy Screen

2026-10-22; baseline `d5c91f1`. This is a diagnostic result, not a browser
performance fix or a change to the default visibility/rendering route.

## Purpose And Boundaries

Orange has the retained Mali modules and `/dev/mali0`, but neither
`/dev/dma_heap` nor `/dev/ion`. Existing worker-v1 cannot allocate its private
cached destination there. Test an alternative without kernel changes:
explicit linear GBM BO -> exported DMA-BUF -> existing isolated RGA worker ->
GBM imported mapping -> full pixel verification.

The probe creates only its own offscreen BOs. It does not create framebuffer
IDs, commit/modeset a plane, read MiniApp pixels, install an AMR, pause MiniApp,
inject input, change user data, or load/unload modules. Existing Orange module
admission remains boot/source/ownership-bound. PenChat stays running.

## Implementation

- `chromium/tests/pen-gbm-copy-probe.c` executes the actual production copy
  client, worker protocol and full-coverage row reduction. Source writes and
  destination reads pair DMA-BUF START/END with GBM map/unmap.
- Only explicit `DRM_FORMAT_MOD_LINEAR`, one plane, bounded valid strides and
  sufficiently large exported objects are accepted. No AFBC/unknown modifier
  exemption is added.
- Four sizes (`64x64`, `960x266`, `266x960`, `568x1210`), four alternating
  opaque/transparent patterns each; compare every pixel, then recheck the source.
  Each device completes three repetitions: 48 pattern/copy checks.
- RGA stays in the unchanged production worker. Its actual maps must include
  the bound RGA binary and exclude Mali. Original 200ms startup/30ms steady
  deadlines remain unchanged; uncertain completion pins BOs until confirmed exit.
- `scripts/build_chromium_gbm_copy_probe.py` binds compiler, linker, actual
  preprocessor inputs, SDK GBM link input, command and ELF hash. This is not a
  complete SDK/firmware link provenance certificate.
- `gbm_copy_trial.py` uses checked ADB exit framing and explicit serials,
  validates the probe/worker/runtime, records payload hashes, checks host
  identity/boot/taint/crash marker/DRM/RGA, and removes only its own temporary tree.

## Actual Hardware Results

Initial Orange attempts `gbm-copy-orange-20261022-a/b` reject the flags-based
`gbm_bo_create()` at allocation, before any copy. Do not relabel them passes.
The explicit-modifier API, already used by the older GPU probe, works without
loosening layout or sync guards. The intermediate `-c` run succeeds but its
scan timing includes the integrity oracle. Keep it separate from final timings.

Final same-probe results (medians of 12 copies per size, including startup for
the 64x64 group):

| Size | Y07 copy IPC | Y07 alpha scan | Orange copy IPC | Orange alpha scan |
| --- | ---: | ---: | ---: | ---: |
| 64x64 | 2.518ms | 0.171ms | 2.329ms | 0.171ms |
| 960x266 | 4.619ms | 10.460ms | 4.624ms | 10.484ms |
| 266x960 | 4.724ms | 11.063ms | 4.689ms | 11.081ms |
| 568x1210 | 7.757ms | 28.083ms | 7.087ms | 28.125ms |

Alpha scan measures only the production row reduction, not the pseudo-random
pattern oracle. Full map/sync/scan/oracle medians are approximately 95-97ms at
960x266/266x960 and 256ms at 568x1210; those are **not** browser visibility-check
timings. These measurements do not establish the mapping's cache attributes.
GBM interoperability is demonstrated, but a fast cached destination is not.
Do not promote this route: copying plus uncategorized CPU mapping overhead is
not evidence of improved input arbitration or frame pacing.

Both final receipts report restored=true, unchanged host DRM state/clients,
same MiniApp PID/birth and boot/taint/crash state, zero RGA buffers/requests,
no new recognized kernel faults, no owned processes and GPU suspended/0.
Orange's original kbase/helper and foreign application remain untouched.

## Evidence And Reproduction

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Material | SHA256 |
| --- | --- |
| `gbm-copy-y07-20261022-a/receipt.json` | `cadad20ec2c5ae17864154cd781392b3e7629fe54df29326f87274bcf480922e` |
| `gbm-copy-orange-20261022-d/receipt.json` | `b54247fa6741621f4e04c52244593096ee0d3c996a1b8f8bb1b1902c038d0349` |
| Final probe | `5c978fa35a0155f04bafffbb2c65802effefc19e5df0a43920b33201b9116185` |
| Final probe manifest | `89f1a72adad03421c19b97b101eadeaebc167a0f812134e70dc01074372feb9a` |

Final candidate: `build/gbm-copy-probe-e476c0cd3a2393ee` under the same root.
Actual worker remains `copy-worker-0128568d300a2f9a`; actual runtime remains
`runtimes/pen-m150-d7ec285a10cc-3e2fa060906d103c` (86 verified ELFs).

```sh
bash chromium/tests/test_gbm_copy_probe.sh
python3 chromium/tests/test_gbm_copy_trial.py
python3 scripts/build_chromium_gbm_copy_probe.py
# The hardware collector requires explicit serial, candidate, worker, runtime,
# a fresh evidence directory, and Orange's retained-module ownership receipt.
python3 chromium/tests/gbm_copy_trial.py --help
```

Host coverage executes the actual map/lease/pixel function with ASan/UBSan,
including failed START/END/map/clock, invalid strides, last-pixel corruption and
row padding; collector tests reject incomplete/mutated/overclaimed results.
This does not certify browser integration, moving host framebuffer ownership,
physical scanout, driver teardown, sustained performance or redistribution.
The existing experimental RGA binary retains its separate source/license gate;
this is not a blanket restriction on the conditionally licensed Mali driver.

Full `npm test` finishes with `check_repo: all checks passed`, including the
actual lease sanitizer test and five collector tests. Log:
`logs/gbm-copy-host-tests-20261022-a.log`, SHA256
`3a028a48e3c0c2ba69cafcdb3401c8207958e231c9b6b422ef5185a5d9d80253`.
`npm run check` exits0 with the existing cnpm recommendation and Node
deprecation advisories. The probe passes ARM64 ABI ceilings; the runtime's86
ELFs pass the separate read-only closure check. No new AMR is needed or built
for this non-packaged diagnostic.

## Follow-Up Boundary

The supplied non-Android kernel tree exposes `ROCKCHIP_BO_CACHABLE` in
`include/uapi/drm/rockchip_drm.h`; `rockchip_drm_gem.c` handles that mmap flag
and exported begin/end CPU synchronization. A separately bound, offscreen
cached-GEM allocation experiment was the next test for this screen. It is now
implemented and separately verified in [the cached GEM follow-up](CHROMIUM_CACHED_GEM_STATUS.md);
do not reinterpret the slower GBM-only results above as that result. Kernel source location:
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`.
Do not infer the running Orange/Y07 kernel implements every supplied-source
detail, bypass ioctl failures, or modify the installed kernel to make it pass.

Full Chromium adaptation remains active. Existing direct-route browser,
multi-SKU UI/input acceptance, sustained media, SDK IME and public/security
gates remain independent; this offscreen screen closes none of them by itself.
