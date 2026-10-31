# GPU-Written Linear Allocation Matrix

2026-10-23, follow-up to `debe5cc`. This validates a prospective allocation
boundary, not a new browser rendering path or a performance improvement.

## Why This Test

The real Chromium owner requested a mixed14-modifier list, received NULL from
its1x1 verification allocation, then used real-size implicit allocations.
Consumer MOD_INVALID alone could not prove a linear layout. Three independent
public allocation methods are now tested without modifying the browser:

| Method | Request | Y07 result |
| --- | --- | --- |
|0|`gbm_bo_create_with_modifiers(..., [LINEAR], 1)`|12 successful allocations, actual modifier0|
|1|`gbm_bo_create(..., SCANOUT|RENDERING|LINEAR)` / flags21|12 NULL results; errno remains0|
|2|`gbm_bo_create(..., SCANOUT|RENDERING)` / flags5|12 successful allocations, actual MOD_INVALID|

This directly contradicts using the legacy LINEAR usage flag as the repair.
It also shows that the mixed-list failure does not mean a LINEAR singleton is
unsupported. Nothing is inferred from stale or missing errno values.

## Actual Offscreen Work

Both ARGB8888 and ABGR8888 cover1x1,64x64,568x1210,1210x568,960x266 and266x960.
The four successful1x1 cases are allocation-only: no RGA1x1 request is sent.
The remaining20 successful BOs each receive three GPU-generated coordinate/color
patterns through a DMA-BUF EGLImage and GL texture FBO. Full glReadPixels output
is checked against a scalar oracle before conversion. This is a GL framebuffer,
not a DRM scanout framebuffer.

Each pattern is copied/rotated0/90/180/270 by the actual pinned RGA library into
an independently owned, PRIME-exported DRM dumb buffer. Every output pixel and
all RGBA channels are checked. There are60 verified GPU-written patterns and240
verified RGA outputs; no vertical flip is required in this experiment. Bounds,
stride, one-plane layout and exported byte size are checked before RGA access.

No gbm_bo_map conversion is used to claim the original FD is linear. The probe
uses diagnostic glFinish, synchronous RGA completion and paired destination
DMA-BUF START/END READ. Uncertain RGA completion exits the isolated context
rather than releasing imports early. This does not implement browser fences,
live source retention, page-flip release or failure recovery.

Explicit singleton allocations really report modifier0; they are not patched
MOD_INVALID records. The implicit control also matches these bounded patterns,
but its MOD_INVALID remains unknown, not blanket RGA/KMS eligibility.

## Build And Host Checks

`scripts/build_chromium_gbm_layout_probe.py` fingerprints200 actual source,
preprocessor-header, compiler/linker and SDK link-library inputs. The MIT probe
reuses the Chromium-owned startup helper; section GC removes its unused entry
and scanout code. The final ELF has no AddFB/modeset/atomic/master API imports.
No engine Ninja, runtime replacement or AMR installation is needed or performed.

Host ASan/UBSan executes the real oracle, private-target setup/cleanup, source
rejection and sync EINTR/failure statements. GBM/DRM boundaries are mocked;
these are not whole-engine sanitizer or injected real GPU/RGA failure results.
The independent parser distinguishes unsupported allocation, allocation-only,
verified pixels and failed stages; incomplete/forged matrices are rejected.
Full frozen-input npm test and CLI both exit0, with existing CLI advisories.

The existing RGA1.9.2 binary remains SHA256
`8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c`.
Public header revision97bff5e9 is not claimed as that binary's source revision.
The existing runtime's licensed Mali bytes/facades/notices are revalidated and
device-side payload hashes checked. Kernel/driver source-license and public
security acceptance remain separate; this is not a redistribution approval.

## Evidence And Cleanup

Under `/srv/wpe-build/chromium-pen/`:

- Candidate `build/gbm-layout-probe-a53e7bf487bf9d18`; probe SHA256
  `39b1e0c9defcea6a54355958e7cce72ece4b576a40a7e7bc296d8414d83ca6b9`.
- `diagnostics/gbm-layout-inputs-20261023-b.json`,565 inputs, SHA256
  `86de25f160b3b968851a16c85086a6545271b84d01e863ade977982403caf4c0`.
- `diagnostics/gbm-layout-y07-20261023-b/receipt.json`, SHA256
  `c03030b1749f362b4ce1cf75b0d5fa290dc2e168bf065ed6713eeffd2008732b`.
- `diagnostics/gbm-layout-analysis-20261023-b.json`, SHA256
  `d3bcb0596716b0557adf37c0fb09af4862edafef32d08951c3d5b56d3dd269e7`.
- `diagnostics/gbm-layout-final-audit-20261023-b.json`, SHA256
  `866418c7f93f34b65ec264ba6f3b6273cfe35542fd92d756de27dbea3ffb1787`.
- `logs/gbm-layout-host-tests-20261023-b.log`, exit0, SHA256
  `5c1f526e69bd3d3caaf0f157b350ffb160a3517764357b98f7e7300c6c046f58`.

Only Y07 `7G12000010905426` is operated. The actor checks identical before/after
DRM state/clients, original boot/MiniApp273/birth89/taint0/crash counter, no new
recognized kernel diagnostics and RGA buffers/requests0. It removes its44MB
temporary payload. Independent final reads confirm no owned process/directory,
GPU suspended/utilisation0 and the original WPE package present. No module,
kernel, firmware, system setting, app data or input change occurs. Orange is
absent; testing Orange-sized buffers on Y07 is not Orange hardware acceptance.

## Next Production Boundary

Test a guarded allocation-owner fallback: after a mixed explicit request fails,
retry a LINEAR singleton only if LINEAR was originally advertised. Preserve
upstream import validation, final-size allocation, raw driver metadata and
implicit fallback if the new attempt fails. Do not force flags21 or globally
rewrite MOD_INVALID. Qualify actual browser buffers and synchronization before
adding any RGA output path; retain the existing GL path when unproven. No FPS,
physical tearing or complete Chromium adaptation acceptance is claimed here.
The probe constructs its test EGLImage at offset0; a production path must check
the actual exported plane offset/stride rather than infer them from this matrix.

## Public Diagnostic Gate

The public archive verifier now rejects the allocation observer by metadata,
marker or actual helper path, even if release flags are forged or metadata
hidden. Positive CPU/licensed-GPU policy fixtures still pass their own gates;
the prior real observer AMR is explicitly blocked. Its raw rejection is retained
in `diagnostics/gbm-layout-public-diagnostic-rejection-20261023-b.json`. This
closes that diagnostic-exclusion gap, not the remaining public release gates.

## Orange Reconnected After This Matrix

Orange `MEB0400008900794` then reappears. Read-only admission confirms AArch64,
stock5.10.160, DT `rk3562-orange-v10`, panel960x266/framework270, MiniApp1734
and taint0. Boot `c7bd3948-1e9f-4e5b-a15e-c8ce587e2f84` differs from the retained
module receipt's `4d269677-51dd-420c-ac50-bed4a6203a49`. The GPU DT node is disabled,
no Mali module is loaded and `/dev/mali0` is absent. This is not proof of absent
GPU hardware or permission to reuse the old ownership record.

The GPU matrix is therefore not admitted on Orange. No module/DT/system write
is performed. Clarification is requested about temporary runtime KO loading
under the no-system-kernel-change boundary; the original pair's unload defect
would require retaining it until a natural reboot. Other Y07 adaptation work
continues; this does not pause or complete the full goal.

Read-only evidence: `diagnostics/gbm-layout-orange-admission-20261023-b.json`,
SHA256 `81cfdd8754d69c4e3afef0ae42835d28dd27bd1082cb8a35afbf2492d7912f21`.

The [production allocation follow-up](CHROMIUM_LINEAR_RETRY_STATUS.md) now
implements the allowed LINEAR-singleton retry, validates real browser buffers
and records standard-package/media regression. It does not implement RGA
presentation or declare the remaining performance/security gates complete.
