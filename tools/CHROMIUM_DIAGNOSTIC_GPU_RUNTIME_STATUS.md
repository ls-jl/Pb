# Diagnostic GPU Browser Admission

Follow-up: `CHROMIUM_DIAGNOSTIC_GPU_FATAL_BROWSER_STATUS.md` records the actual
Orange failure and supplementary recovery. The host-build results below are
historical; they do not imply fatal cleanup passed.

2026-10-30, parent `0cf8ded`. This batch makes a separately bound diagnostic
runtime and AMR buildable and verifiable. **It does not run a browser fault on a
pen or qualify fatal recovery.** Both-device normal reset evidence remains in
`CHROMIUM_ACTIVE_KERNEL_RESET_STATUS.md`; the overall GPU goal remains active.

## Separate Admission, Not A Production Allowlist

- `gpu_owner_inputs.verify_runtime()` remains normal-only. It rejects
  diagnostic metadata, the actual owner receipt and diagnostic owner bytes,
  including renamed/relabelled payloads.
- `verify_diagnostic_runtime()` separately requires the diagnostic module,
  source and owner pins. `runtime_policy.verify_distribution()` and
  `verify_runtime.py --diagnostic-gpu` select it explicitly; manifest text alone
  cannot opt in. ELF/ABI/dependency, inventory and content-seal checks remain.
- Assembly takes `--diagnostic-gpu-owner <sealed-build-directory>` along with
  its matched diagnostic link/helper/source. It imports the original owner and
  receipt, never reports them as newly compiled, and binds their descriptor and
  diagnostic profile in cache/build inputs. Rendering experiments cannot be
  combined with this path; local media capture is denied.
- AMR building additionally requires `--diagnostic-gpu --diagnostics --capture
  --touch`, a 15..600 second deadline, GPU-auto, no startup override/WPE import
  and the owned loopback rotation fixture. AppID remains 8450. The eventual
  device runner must independently require fresh app/data/registry and current
  device/boot ownership; the package cannot prove that.
- Ten packaging/validation helpers are captured before admission, recorded in
  package `source_inputs` and checked unchanged after packaging.

A worker implemented the source/owner verifier and rejection tests. The parent
implemented runtime/assembly/package integration and actual builds. A separate
read-only reviewer checked boundaries and found a vacuous callback test; adding
an exact call-count assertion fixed it before the final focused rerun. No agent
operated ADB or shared a write scope.

## Source And Artifact Binding

The existing non-Android kernel reference is
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`. No kernel, KO or owner C++
is changed or rebuilt in this batch.

| Artifact | SHA256 |
| --- | --- |
| Diagnostic kbase | `a1608a6c258fe545b4e72d21575b146efe7426724e2e06c6d23ece53b01dde3b` |
| Source manifest | `d607630423c806b0d69fbc2365c8e5e6862a5874e9fea480a0c2e70ac1907184` |
| Corresponding source archive | `dbe44b7c8c6b3f3925f89d30f4a39500db915dbf39bd08133f6db1c05cea4ab3` |
| Sealed diagnostic owner ELF | `f1b298be65bc1c9ff920985645c01cde6543994274799dcdd4bae0512083f6d5` |
| Original owner build receipt | `ff0044c21ac478158d52ecf777192bba38528b15224dc15a3b3302ebabeb497d` |

Owner build: `/srv/wpe-build/chromium-pen/native-gpu-owner/owner-4tggzzv7`.
Source kit: `/srv/wpe-build/research/mali-g17/stock-thermal-client-source-kit-20261029-a/source-kit`.
Its original `diagnostic_only=true` and `runtime_module_binding=unpackaged-modules`
designation stays byte-exact. Browser packaging is separately recorded, not
implemented by rewriting that historical source manifest.

`OWNER-BUILD.json` is copied unchanged. Its old Python selector hash is sealed
historical provenance, not a claim that current assembly glue is old. Current
compiled C++/headers/profile, builder and compiler still must match; current
Python glue is independently bound in assembly/package inputs. This is a
closed qualification of one artifact, not arbitrary prebuilt-owner admission.

## Actual Host Build And Controls

New runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-40da3753f88dbb4b`.
Its manifest SHA256 is
`4982ece3b96c3d708519f7960a5c749a0eb8527b3e29aaa6576e78987ae892ed`.

Use `CHROMIUM_PLATFORM_OUTPUT=/srv/wpe-build/chromium-pen/build/platform-acquire-fences-final2-20261025-cs`.
The default platform-stage is stale; it is not a reason to rebuild the engine.
The existing engine receipts, 55 patches, overlays and platform inputs pass real
verification. No Ninja task is started. The new runtime passes AArch64,
ABI/dependency, source, notice/provenance and inventory checks at staging and
publication. Public/security acceptance remains separate; this inherits the
normal artifact's incomplete engine-notice acceptance, not newly complete GN
third-party notices.

The actual ordinary verifier rejects this diagnostic runtime, while the
original normal runtime still passes. A second **copy-only** staging operation
exercises the real cache-hit path without recompiling: actual diagnostic
verification runs against both staging and the existing sealed target,
`reused=true`, and the canonical manifest remains unchanged. The callback test
also executes the actual assembly callback for both normal and diagnostic
selection. Private evidence is under `/srv/wpe-build/chromium-pen/logs/`:

- `diagnostic-browser-runtime-assembly-20261030-a.log`.
- `diagnostic-browser-runtime-cache-20261030-a.json` and `.log`.
- `diagnostic-browser-payload-diff-20261030-a.json`.

Payload comparison with the normal runtime finds only six changed entries:
capture marker removal, diagnostic policy, kbase, owner, original owner receipt
and source manifest. Chromium, Mali userspace/provenance, Weston/backend, MPP
and other payload hashes are unchanged. This is not a performance comparison.

## AMR And Cleanup

Package:
`/srv/wpe-build/chromium-pen/packages/miniapp-diagnostic-gpu-20261030-a/8001779591038450.1_0_0.amr`.
SHA256 `c23ef8c11e1cc86d7b1524c5e385515b2614c1d90efc9db22f1c3a67c2e666c5`.
It uses the previous two-device normal AMR's exact source-verified JSAPI,
`/srv/wpe-build/build/stage/jsapi-stock-mali-browser-20261028`, SHA256
`b9da169323d76fbcb9ae90e4553f202c79870a7c85e6ba2e69f46faa43990569`.
The older default JSAPI stage is not substituted or relabelled.

Assembly and packaging use owned tmpfs staging. Only the checked archive,
package receipt and portable runtime/source binding are retained on disk.
The real staging pruner verifies and removes 595587712 bytes of duplicate
runtime/native copies; the remaining owned tmpfs stage is removed after all
three retained files compare exactly. Existing artifacts, WPE and user data
are not removed. Build-disk reserve stays above 20GiB.

The unchanged public-archive checker explicitly rejects the actual AMR because
kernel payload/source-release qualification is unfinished. That expected
denial is recorded in `diagnostic-browser-public-denial-20261030-a.json`.
This is a diagnostic-development restriction, not a new claim that licensed
GPU userspace must be private. Keep the original Mali authorization and
matching GPLv2 source/patch/config/archive delivery; no new driver license
exception is introduced.

## Validation And Next Gate

Final focused run: 77 tests pass, covering actual normal/diagnostic admission,
CLI forwarding, callback invocation, relabelling/mixed cohorts, source and
receipt mutation, writable/symlink payloads and ordinary-package regressions.
Six self-contained tests run without private build artifacts; artifact-backed
tests explicitly skip unavailable defaults, but an invalid explicit artifact
override fails. Full `npm test` exits0, including applicable ASan/UBSan, runtime,
ABI, license and patch/overlay checks. The explicit sealed-owner override and
local `PEN_MPP_SOURCE` are supplied; other optional source suites retain their
declared skips. No whole-engine sanitizer or hardware acceptance follows from
those host tests. The final77-test focused rerun includes the reviewer-requested
call-count assertion. `npm run check` exits0 with existing Node/cnpm advisories.

Final private host-log SHA256 values:

- `diagnostic-browser-final-npm-20261030-a.log`:
  `1accb7c21baa89104d4b9f19813731578dfc6a7eb87f7612a8671f814289f5ef`.
- `diagnostic-browser-final-check-20261030-a.log`:
  `02d2c779f9bbdbcdb63aa8c300582fd2a5e4baaecb0aadb30c08428e4b32735f`.
- `diagnostic-browser-focused-final-20261030-b.log`:
  `1f730b28478a2ff90d14f99cf96dd7eb090401c84d7335b614483b71d2efd0fd`.
- `diagnostic-browser-runtime-cache-20261030-a.json`:
  `31e8261090ee7a0dce68b0d25db19299c672c705e09e0bfd88dff7b3c09065e8`.
- `diagnostic-browser-runtime-assembly-20261030-a.log`:
  `2f7ae0ed6d3545da68e9077ce3568954e523a3b7bf6154f6bb30831f60eb6e53`.

All parent build/test sessions are reaped and workers closed. No diagnostic
package is installed or new GPU consumer started on a device by this batch.

The next implementation is a separately bounded diagnostic browser runner,
fault actor and ownership guard. First qualify actual fatal shutdown: one
consumed injection, expected EIO/status, consumer groups closed, then native
`stop` and matching complete/released ACK with baseline resource return.
Uncertain closure must retain ownership. Only after verified release may a new
generation start; neither timeout nor a reset counter is retirement proof.
Do not install this package through the normal-reset runner or change its
normal-only admission. Both targets still need that fatal-browser experiment,
active-context suspend/resume and sustained performance/ownership tests.
