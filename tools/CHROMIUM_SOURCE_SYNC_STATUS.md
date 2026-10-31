# Chromium LINEAR Source Synchronization

2026-10-23, based on `11e4456`. This is a bounded producer-synchronization
qualification and build-input repair, not RGA output or a performance promotion.
The complete Chromium adaptation goal remains active. Default rendering,
memory/refresh policy, driver, codecs, JSAPI and WPE are unchanged.

## Source Lifetime Boundary

The pinned Weston10.0.1 core calls `output->assign_planes()` before
`output_accumulate_damage()`. The latter may clear both the surface's normal
buffer reference and explicit release reference before backend `repaint()`.
`weston_buffer_reference()` controls ordinary `wl_buffer.release` through
busy_count; `weston_buffer_release_reference()` independently controls the
explicit fenced/immediate release event. An owned FD alone does not prevent
the client from reusing its buffer.

A future RGA consumer must retain both references before that core cleanup,
copy its attributes/FDs, wait for the actual producer completion and keep the
source until the synchronous copy completes. A sampled release association is
not proof that such retention has been implemented. The current GL renderer
already owns its references and exports consumer release fences; this batch
does not replace that mechanism.

## Bounded Diagnostic

`pen-source-sync-trace.h` queries `SYNC_IOC_FILE_INFO` only within the existing
three source samples per explicitly activated native trace. It requests scalar
status/count, never fence names, detailed arrays or pointers. Missing FD, ioctl
failure, active fence, signaled fence and negative GPU status remain distinct.
Retries are capped at four interrupted calls and caller errno is preserved.
There is no wait, FD duplication/close, mapping, buffer retention or frame-policy
change. Ordinary inactive tracing performs no query.

ASan/UBSan executes the actual helper. Injected ioctl responses cover active,
signaled, negative status, zero count, failures and interrupted partial replies;
a real non-sync pipe verifies rejection without consuming bytes or closing it.
These host cases do not simulate valid kernel dma_fence completion.

## Build Input Repair

`record_build.py` now obtains every compiled backend translation unit's actual
preprocessor dependency list and hashes it. Assembly recomputes the list and
requires exact equality. This closes the missing SDK-header binding, including
`linux/sync_file.h`; the GPU reader reuses the same collector. Absolute source/
output paths are required, and ambiguous response files, duplicate sources and
unbound post-source compiler flags are refused.

Real host compilation tests cover transitive/system headers, paths containing
spaces, changed/missing inputs and unsupported command shapes. The actual
AArch64 command resolves387 inputs. Four isolated metadata faults are rejected
by assembly's real verifier, without modifying the SDK. Gate receipt
`diagnostics/source-sync-sdk-gate-20261023-e.json` SHA256:
`1b29d23a3ce5441f245926a2d24e9503e5b782978ca69b189c952d5b084869ce`.

Platform build: `/srv/wpe-build/chromium-pen/platform-source-sync-20261023-e`.
Backend SHA256 `f171fda9763a2228f70c8c64918a3581a9362bdf693a3580bc88419a02756d92`;
input-record SHA256 `c24b5b3f47beba836c1b1d55a92351f585d8d4075c997c56f68fb4599506d21e`.
The earlier `-d` candidate predates this binding repair and is retained as
prebinding evidence, never installed or relabeled as the tested candidate.

## Bound Runtime And Hardware Result

The unchanged50-patch engine is unstripped SHA256
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.
No engine recompilation or Ninja job occurs in this batch. Runtime
`pen-m150-4070eafb34be-6cc66c3f2b7da98f` explicitly enables the existing legacy
sync-file experiment; it does not promote that switch to the default.
Compared with the standard50 runtime, only supervisor/backend payloads differ;
the other694 payloads match. ABI, dependency, source/overlay and package checks
pass. The complete575-input snapshot remains unchanged through testing.

The sealed app8450 AMR is under
`/home/ls-jl/dictpen/chromium-artifact-archives/source-sync-20261023-e/`, SHA256
`164b6443698570c85c40cee52bd6365324cc724d0d6e0915f227844193cb4b89`.
Development no-sandbox/private diagnostic packaging is not public approval.

Only Y07 `7G12000010905426` receives this candidate. Four real directions pass
geometry, retained marker/circle pixels, Mali/WebGL, scoped mappings and native
menu rotation. One native10-second physical-scroll diagnostic also passes its
stopped image samples and records12 ends/0 cancels. It is not another natural
IME, media, sustained-performance or physical-scanout acceptance.

The canonical source log contains exactly three distinct samples:

| Client / phase | Modifier | Acquire | Kernel status / fences | Release ref / busy_count |
| --- | --- | --- | --- | --- |
| 1 / 0 | LINEAR0 | present | active0 / 1 | 1 / 2 |
| 59 / 1 | LINEAR0 | absent | not queried | 1 / 2 |
| 153 / 2 | LINEAR0 | present | active0 / 1 | 1 / 2 |

All are single-plane ABGR8888,568x1210/stride2304/offset0, identity source/view
transform, scale1 and full declared opaque region. **Arrival is demonstrably
not producer completion.** The absent-acquire sample is not relabeled ready;
three samples do not establish an absence/failure rate.

The pinned Perfetto processor finds330 prepare and330 fenced-release events
in the verified Browser PID/birth window, with observed queue maximum2. These
are existing GL-consumer events, not proof of a new RGA source lease. Copies of
the same log are not additional source observations.

The single instrumented window reports32.357 KMS commits/s and67.563ms interval
P95, including a253.408ms maximum interval. This is not a matched untraced
comparison, input-to-photon result or stutter fix. The50ms tail target remains
unmet; do not infer an improvement from an earlier differently realized run.

Evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `source-sync-y07-20261023-e/receipt.json`:
  `f35121cb9a8d91dc84768eae01fc3e93d7f7b38926a3e029989cdd4c2e58b559`.
- `source-sync-analysis-20261023-e.json`:
  `bac54c2ba1f3ead64abf74ad1495e9594ab1d92d5a76d6f866efc26d1188e738`.
- `source-sync-pipeline-20261023-e.json`:
  `5d4ce88d9a13d935f93e7b666d197c6ff1eefb4ccdc1c193c5c72fb0e883c886`.
- Full frozen `npm test` log SHA256:
  `bcf8783887d6adf21f5232adad2a236fe27f5141e4d9f2bc082ac5ad76f39d40`.
  `npm run check` exits0 with existing optional cnpm/Node advisories.

## Cleanup And Next Action

Independent final audit preserves boot/MiniApp273/birth89/taint0, sole MiniApp
DRM ownership, detached planes75/89/103, suspended GPU/utilisation0 and zero
RGA buffers/requests. No owned browser, supervisor, fixture server, app8450,
trial directory, module or forwarding remains; WPE8449/data stay intact.
Audit SHA256 `a13230501b43a7d71c78a23a2662aabc99d5ab020d3d5fddfa159531c88a76e9`.
Orange receives no new mutation or GPU acceptance in this batch. Expanded
package/native copies are removed only after complete sealed-ZIP comparison;
source, SDK, canonical runtimes, archives and receipts remain.

Next compare current LINEAR builds with/without explicit sync under matched
untraced conditions before claiming a performance benefit. Then implement a
bounded source lease at the pre-flush assignment boundary and a synchronized
RGA output candidate, retaining GL for unsupported/unproven scenes. Do not
treat an absent acquire fence as completed without a proven producer contract,
reuse the source before copy completion, or repeat rejected clock/repaint
experiments. RGA output and the full adaptation/release gates remain open.
