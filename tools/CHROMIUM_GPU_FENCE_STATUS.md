# GPU Sync-File Completion Repair

## Defect and Scope

The shared production gate, `chromium/platform/pen-fence.h`, previously treated
`POLLIN` as successful GPU completion. The supplied non-Android kernel at
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`, contradicts that assumption:
`sync_file_poll()` returns readable whenever the DMA fence is signaled,
including errors. Its `SYNC_IOC_FILE_INFO` scalar query returns
`dma_fence_get_status()`: zero is active, one is successful, negative is error.
No kernel, DT or driver change is necessary for this repair.

The old helper fails the new negative-status regression with a readable fence
whose status is `-EIO`. This is an actual completion-gate defect, not proof that
every observed white block, stale frame or slow input has the same cause.

## Changes

- Query scalar sync-file status only after nonblocking readiness. No detailed
  fence arrays, waits, allocation, logging or new polling timer are introduced.
- Only status one permits GPU buffer use. Active status and interrupted queries
  remain pending; query errors, failed status and invalid status fail closed.
  Each call attempts at most one query, so repeated EINTR cannot block input.
- Keep the existing ownership policy: the cooperative backend enters its
  controlled presentation-error path, the alpha reader retains unsafe GPU
  resources, and RGA refuses both copying and release. There is no force-release
  escape, refresh-rate change or runtime GPU-to-CPU performance fallback.
- Host ownership fixtures now explicitly mock the sync-file ioctl. Their
  eventfds model readiness only, never successful GPU rendering. Real eventfds
  are rejected without consuming or closing them.

## Evidence and Reproduction

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-fence-status-20261025-cr/`.
The failing control is `before-fix.log`; successful focused sanitizer runs are
`kms-fence.log`, `rga-owner.log` and `alpha-owner.log`.
`rga-before-fix.log` also compiles the production RGA consumer with the old
completion helper: it incorrectly copies the source despite failed fence
status. The first force-include attempt's feature-macro compile failure is
retained separately, not counted as reproducing the defect.

```sh
bash chromium/tests/test_cooperative_kms.sh
bash chromium/tests/test_rga_output.sh
python3 chromium/tests/test_alpha_gpu.py
```

Tests execute the production helper, RGA lease/copy code with pinned Weston's
reference implementation, and actual alpha context owner. They cover negative
status, unknown descriptor types, zero/invalid status, interrupted queries,
poll errors and retained FD/reference ownership. They do not emulate GPU pixels.
The complete `npm test` run passes, as does `npm run check` (exit zero with the
existing optional cnpm recommendation and Node deprecation advisory).

Orange `MEB0400008900794` and Y02 `MEA2300009007113` also run the ARM64 helper
control. Both reject real non-sync descriptors; failed/successful sync-file
statuses remain explicit syscall mocks. Their temporary binaries are removed,
boot and taint are unchanged, and neither browser nor MiniApp is restarted.

## Artifact and Acceptance Boundaries

Platform build:
`/srv/wpe-build/chromium-pen/build/platform-fence-status-20261025-cr/`.
The rebuilt backend and GPU reader bind this header through compiler dependency
hashes; the optional RGA backend also cross-compiles separately. The alpha GPU
reader and RGA experiment are not enabled or added to the ordinary package.
Engine `c62cd6a0b6f2...`, bridge, conditional Mali license/driver and
official MPP inputs remain unchanged. The GPU candidate is
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-c62cd6a0b6f2-b36b7ae25bcfbdbe`.
Only `modules/pen-backend.so` changes among runtime payloads; the manifest binds
the new inputs. ABI/dependency closure and every packaged payload hash pass.
Ordinary app8450 AMR SHA256:
`50e745122e38881f4243af4c17c56cfce3a09bdfe9e2bcfceab852256b5bb1ea`.
Build/test/package receipts are retained in the evidence directory. The archive
inventory collector explicitly accounts for portable removal of host-local
cache identity; its earlier ad-hoc byte-equality assumption was not a product
failure and did not alter the package. Verified, AMR-identical expanded staging
copies are removed (602717028 logical bytes); source, SDK, evidence, canonical
runtime, sealed AMR and previous rollback artifacts remain intact.

Y07 is offline. Actual successful and errored Mali fences, GPU scrolling,
physical white-flash/tearing behavior, query overhead and sustained operation
remain **unaccepted**. Orange/Y02 helper tests and CPU behavior cannot satisfy
those gates. Do not reload the known-unsafe Orange KO to obtain GPU coverage.
Recover the earlier Y07 post-fault session's ownership/cleanup state before
starting any new GPU trial. Existing GPU license, public-source, codec-patent,
sandbox and whole-browser acceptance requirements remain independent.
