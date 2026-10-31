# Normal GPU Cohort Requalification

2026-10-30, parent `6acab54`. This rebuilds the **normal**, non-injectable
`g17-reset-refs` sibling after the retired power-off fix. The separate
[diagnostic shutdown tests](CHROMIUM_RETIRED_GPU_BROWSER_STATUS.md) remain
evidence for their own bytes; this normal cohort is not a renamed diagnostic.
The Orange/Y02 GPU goal remains active.

## Reproducible Inputs And Artifacts

The clean non-Android kernel revision is
`acdf68dc443a7c9a68be769abc6cf4d85617f283` at
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`.
Original config SHA256 is
`be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`.
The isolated GCC10.3 build uses6 jobs, `historical_config=false` and the pinned
toolchain; original source/config/controller/toolchain post-checks pass.

Evidence roots are `/srv/wpe-build/research/mali-g17/` and
`/srv/wpe-build/chromium-pen/`. SHA256 values below bind actual files, not a
manually edited old manifest.

| Artifact | Relative Path / SHA256 |
| --- | --- |
| Normal aggregate | `compile-only-me_a_0dp`, `c736f8971ff8cd45bd06182d815dac2eb1ee9c02240a90f43302a93a79840d0b` |
| Stock-target link | `stock-mali-module-xyyb55he` |
| Normal kbase KO | `f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670` |
| Kbase GNU-note hash | `62073683d2a7a17ddc8b4a13889ecd5ee1a0dcba715b6b26c9de9de438443045` |
| Matching source kit | `normal-retired-off-source-kit-20261030-a/source-kit` |
| Source manifest | `ed7490d1ec047da89258fbefe42e0bcfdc84774e2b91056a967fd077cf129b7c` |
| Source archive | `1b089e57ffa96d6b5064dbdc0aecdeb6e847540ec448f356c85fb5bc4d8df2ae` |
| Runtime | `runtimes/pen-m150-e6fc82ad5800-65ee210818501637` |
| Normal AMR | `packages/miniapp-normal-retired-20261030-a/8001779591038450.1_0_0.amr` |
| AMR SHA256 | `89e91426b9e56c7e22e52bf438d13659cb7b64ec60c06df63bf4da308107430e` |
| Package receipt | `ba7fb3a576d59da281a1c6e6c1e8109d4377ed57f983f8b4cbb969e4ec913d71` |
| Portable source binding | `453e6f9ac59cef5060635500ca3e287d17e1634ac3e8e916cb9a4264cf66caa7` |
| Normal reset actor | `build/kernel-reset-control-20261030-e/gpu-reset-control` |
| Reset actor SHA256 | `0baf80fbefd178dea1fd4116a32b16febeec7bd5bb1318651f7712e91dd77ccb` |
| Reset actor build receipt | `d9fb3a68481fc3116ab22885d1d62e9941a40d1f7ae5ab4ccabf199a61fe4871` |

The matched power/platform helpers remain unchanged. The normal owner is rebuilt
against the new pins; native supervisor, Chromium, Weston, Mali userspace and
media implementation are unchanged. Actual source, ABI, dependency, inventory
and AMR payload validation pass. Normal/diagnostic separation tests execute
against the new normal runtime. No full engine Ninja build was required.
Source-kit historical acceptance fields remain unchanged; compile/link/export
success is not itself public-release or whole-device acceptance.

## Fresh GPU Completion And Four Directions

The old rotation fixture verified its first WebGL draw but subsequently relied
on a JavaScript animation counter. The fixture now accepts an explicit random
nonce, draws two alternating full-screen shader colors, reads their exact RGBA
values, restores verified blue and reports a strictly increasing sequence.
Context loss/restoration and WebGL errors reject acceptance. Normal animation
does not gain per-frame readback. These fresh completion witnesses supplement,
not replace, separately retained DRM scanout and actual scoped process maps.

Private receipts under `logs/`:

| Device | Trial | Receipt SHA256 | Result |
| --- | --- | --- | --- |
| Orange `MEB0400008900794` | `normal-orange-four-20261030-b` | `2d495c62b1c921e5924ca6666810d55b9724d6ff26f210695b2533985bfdc5b4` | Four modes and owned return pass; restored |
| Y02 `MEA2300009007113` | `normal-y02-four-20261030-b` | `0a60992d2d08dd8ba1229bd3e9b13993d48173765b78e0e62559ae9811e933d0` | Four modes and owned return pass; restored |

Each case starts without a Mali node/modules. Native supervision loads the
cohort. Native/90/180/270 exercise real Mali-G52 raster/composition/WebGL,
eight fresh completion witnesses, 1:1 retained scanout markers/aspect, trusted
corner and two-contact input, toolbar geometry and rotation72. Panel sizes are
960x266/266x960 on Orange and936x280/280x936 on Y02. Mali remains scoped to GPU
and Weston; CPU fallback is rejected. Restore-to-native starts a fifth session,
observed live before its complete/released exit. Test8450, forwards and staging
are removed; WPE/user data are preserved.

Both retain their original boot/MiniApp identity, rail baseline4 and taint4096.
Orange returns to disabled DT/absent platform; Y02 retains platform inode4743,
DT okay and null override. No new recognized kernel fault is accepted.

The preceding `normal-*-four-20261030-a` runs remain **failed**. Their final
restore-to-native session was not observed by the test guard, which compared
its terminal identity with the prior rotate270 session. This is an observer
defect, not permission to ignore identity. A regression executes the actual
final-rotation block; the fix observes that new live owner without weakening
terminal checks. Separate supplementary cleanup verifies exact archive/session,
complete native ACK and baseline return before removing only owned test data.
It does not turn those failed receipts into passes. The independent `-b` runs
above use the corrected observer from the beginning.

## Display And Home Lifecycle

`normal-orange-lifecycle-20261030-a` passes3 physical power-key display
off/on cycles and10 Home/explicit-launcher cycles,14 distinct ready sessions
and28 fresh GPU completion witnesses. Every off/Home observation requires
actual consumer/owner exit, native terminal ACK and baseline return before
the next generation. Waking is natural framework `onShow`, not a private
visibility override or CLI restart. Final resource/taint/kernel checks pass
with `restored=true`. Receipt SHA256:
`07c8f063628e63958eece024cbddb627b0a7873ba88c86e1154554adbe4f4163`.

Y02 independently repeats the same3 power and10 Home cycles in
`normal-y02-lifecycle-20261030-a`:14 distinct sessions,28 fresh completion
witnesses, no new recognized kernel faults and `restored=true`. Its receipt
SHA256 is `79397244816cd53c6b8c78a1ca33e9aa8b66ad03ae4610b28e4fe0a9c667633c`.
Neither trial forcibly signals/unloads a module; native supervision alone owns
the teardown. These verify teardown and reload, not a GPU context kept alive
through platform suspend.

## Reset Tool Source Validation

Independent review confirms the real normal KO/note, exported kit, runtime,
owner, AMR and reset actor bindings. It also finds that actor admission trusted
receipt-reported UAPI hashes without re-verifying the source kit or comparing
its upstream revision/bytes. The current files actually match, but this was a
provenance gap. Admission now reuses the source exporter verifier, checks normal
target/module pins and compares all three staged headers byte-for-byte with
the pinned Git snapshot. Git IO uses the isolated existing environment and
disables lazy fetch; no network/source fallback or receipt rewrite is added.

The17 new source-binding tests cover header-and-receipt co-tampering, wrong or
missing kit/revision, malformed header sets, exporter/Git failure and byte-exact
receipt preservation. The real current kit is also exercised read-only. An old
ELF-boundary fixture first fails because it mocks all Git IO; its source IO
boundary is made explicit, while the new suite tests actual source admission.
All26 combined reset/checker/source tests pass. Earlier actor build `-d` is
preserved; build `-e` uses the hardened builder and a fresh original receipt.
The C source/ELF bytes remain identical, with hardware acceptance still false
in the build receipt. Actual device reset results are separate evidence.

## Retained Browser Normal Reset

`normal-orange-kernel-reset-20261030-a` passes three actual synchronous kernel
reset requests while the original WebGL page continues asynchronous drawing.
Its disjoint transitions are4-to6,7-to12 and13-to15. Browser, GPU, Weston,
native owner, session, target token, program/buffer and context remain the same;
there is no page reload, context-loss/restoration or CPU fallback. Distinct
post-reset shader phases, later fresh readbacks, retained scanout pixels and
trusted post-reset input pass. Actual consumer exit and native owned return
complete with `restored=true`, no new recognized kernel fault. Receipt SHA256:
`0702d22697268eb6bc02e7a9487e081b4970a2d77dfef6abf441f852a5b050de`.

Y02's independent `normal-y02-kernel-reset-20261030-a` also passes three
retained-browser resets:4-to6,7-to9 and10-to12, fresh continued drawing,
unchanged actors/context and complete native return. No recognized kernel
fault is added; `restored=true`. Receipt SHA256:
`04ee5dda5383bc4e8ea74dfd3c2b7080ace42cb2c0e1747ed4652dcb3d27df92`.
These are successful normal-reset cases, not intentionally hung in-flight
work, failed-reset retirement or physical browser suspend.

## Process-Loss Observation

The first Y02 process-loss attempt `normal-y02-process-loss-20261030-a` fails
**before injection**: `crash_requests=0`, while native return and test cleanup
still finish with `restored=true`. Firmware rotates its application log during
the case. The exact actual MiniApp observation for the live wire is present
in `.log.0`, not the current file. The separate preserved filtered line has
SHA256 `4f8b145b0a0cc6c7dc5fc084c5ed447f21ad5978267b0d4c01610f3915630458`;
the failed receipt remains unchanged.

A fail-first regression reproduces the missing observation. The common reader
now checks one bounded predecessor only if the exact current event is absent.
It still requires the live session/process identity, generation, presentation
epoch and sequence, then rechecks session ownership. The predecessor must be
a regular non-link file; missing returns no observation, read/grep failures
are errors, and only its last1MiB is read. The process-loss checker reuses this
reader instead of keeping its separate1000-line implementation. Tests cover
wrong session/sequence, no record, bounded history, missing/link/directory
predecessors and real shell IO with quoted temporary paths. No renderer,
driver or real MiniApp status is faked or changed to pass the gate.

Independent review catches an unintended admission difference when reusing the
common reader: it can return `gpu-mali`, while the fault recorder requires full
`gpu`. A new fail-first control proves that such a record would otherwise issue
a crash. `joined()` now keeps its original strict `gpu` filter before injection.
The actual normal/other fault admission, process identities and final strict
wire checks remain intact. The37 related observer/kernel/process/capture
regressions pass after that final fix, including native sanitizer cases.

Independent device retry `normal-y02-process-loss-20261030-b` passes one actual
`Browser.crashGpuProcess`. Original Browser/Weston/native owner/session/page
remain; a different GPU child produces one genuine loss/restoration, advances
fresh drawing, retained orange shader scanout, trusted input and actual MiniApp
renderer observations at presentation epoch2. Initial/final status is full
`gpu`, so the subsequent strict-filter correction does not alter this positive
case's conditions. Final Home/native return/test removal pass with
`restored=true`, no new recognized kernel faults. Receipt SHA256:
`cecf50e1589c1d356bcc03cd334d11f709ccabd05e4854adb1946dfc70e07d9f`.
This is GPU-service recovery with WebGL context restoration, not preserving a
GL context through kernel-fatal failure. The subsequent two-device follow-up
below extends the formerly Y02-only fixture/admission with independent evidence.

## Orange And Y02 Process-Loss Follow-Up

Parent `85eb366`. No driver, engine, supervisor, JSAPI or normal AMR bytes change.
Host fail-first tests first reproduce Orange's narrow admission rejection, then
the old fixed-y200 canvas being outside its222px content sampling region.
The diagnostic canvas now fits the content height, without page scaling;
its DOM bounds must match the known96x96 fixture and the live viewport before
any crash request. Sampling remains in panel-native coordinates, transformed
through each measured scanout rotation. A clipped or wrong box is rejected
before injection; missing pixels and identity/sequence/epoch failures remain
errors. Only the two already measured serial/profile pairs are admitted.

| Target | Private trial under `logs/` | Receipt SHA256 |
| --- | --- | --- |
| Orange | `normal-orange-process-loss-20261030-a` | `908ca740aea6ca343552d4f0e96859fbf24505f7a17f14c301a26c40316ed0c2` |
| Y02 | `normal-y02-process-loss-20261030-c` | `0a862021168dc00e06a0cf69cc2f4b86b7d03ecd00094f90f8b34c550deed295` |

Both pass one actual GPU-child crash, unchanged Browser/Weston/supervisor/
native owner/page, distinct recovered GPU child, one genuine context lost/
restored pair, pending/restored renderer packets, trusted input and retained
fresh pre/post shader pixels. The new observed canvas y is126 on Orange and140
on Y02; the full96px fits each viewport. Mali remains scoped to GPU/Weston.
Both finish orderly Home, complete native release, normal rail/platform/DT/
module return, test-app/fixture/forward cleanup, `restored=true` and no new
recognized kernel faults. Neither resets the kernel GPU, reloads the page,
reboots the device or uses CPU fallback as recovery.

The35 focused host tests pass with applicable native ASan/UBSan controls;
private log `orange-gpu-loss-host-20261030-b.log`, SHA256
`dad73e685d1d87512730d8796a918ec8c9d381bc50d2ba4a7ca62eddb047f5bd`.
Legacy Y07 checker compatibility is host-tested only; no Y07 fault operation
is performed. This does not promote active-media recovery, physical browser
suspend, endurance/performance or public release.

Combined source-enabled full regression exits0 after updating the legacy Node
DOM stub for the new actual-canvas bounds field. The original late fixture
failure remains recorded; it is not a browser crash or a passed run.
`gpu-process-and-browser-pm-final-npm-20261030-b.log` SHA256:
`0228e1b134c325dbca6377286dc5596a38817e75046cb431ed878b3f27459a30`.
The unchanged normal AMR is reused; no engine or driver rebuild is inferred.

## Archived Host Duplicates

Four earlier expanded runtime caches are retired only after matching every
payload against preserved AMRs, original manifests/source bindings and content
seals under the build lock. No source kit, canonical AMR, receipt or user data
is deleted. The original normalb08 and current diagnostic939 caches are kept.
Private cleanup receipts are `gpu-normal-retired-cache-apply-20261030-a.json`
and `gpu-normal-retired-cache-extra-apply-20261030-a.json` under `logs/`.
The olda64 unpacked baseline reference is explicitly annotated in
`chromium/PRODUCTION_ROLLOUT.md`; its complete AMR remains available.

Protected host-process mappings cannot all be inspected. This limitation stays
in the receipts: unlinking these verified host duplicates preserves existing
mappings/FDs and canonical archive bytes, not proof of whole-host non-use or
permission to release device DMA resources. No kernel test depends on those
retired caches. Build-disk reserve remains above20GiB.

## Repository Verification

Full `npm test` exits0 with the build venv, matching diagnostic owner and both
`PEN_G17_SOURCE`/`PEN_MPP_SOURCE` pointing to the pinned non-Android source.
It includes actual-source sanitizer, patch, source, ABI, packaging and license
checks. The last observer delta is also verified separately by the37 focused
tests above; source/engine/driver bytes do not change during those observer
corrections. `npm run check` exits0 with existing CLI cnpm/deprecation
advisories. These checks are not whole-kernel/engine or proprietary-blob ASan.

Logs under `/srv/wpe-build/chromium-pen/logs/`:

| Log | SHA256 |
| --- | --- |
| `gpu-normal-retired-final-npm-20261030-c.log` | `a50e36b420db99fe70340f34d35c57590699df9934f54790b8794c50bf4877b9` |
| `gpu-normal-retired-final-check-20261030-b.log` | `1e174fa3b49ed2446c15400baaef7c017b891a73ea3032e3e722e7129b14009c` |
| `normal-renderer-final-focused-20261030-b.log` | `2a7a807fa283111f291d438d83f155bd0c6e366d5c6593b4dadd2f39a32e19de` |

Final explicit-serial census finds no named test consumers on Orange/Y02,
no owned modules or Mali node, original platform/DT/rail/taint state and no test
forward. Primary54 remains allocated to the original MiniApp and active;
browser plane75 has no CRTC/FB. Y07 remains on its stock suspended driver and
receives only read-only final inventory. Per-trial restored receipts, not host
process timeouts, prove native ownership return. No new test runtime is left
installed on the two pens.

## Continuing Gates

The whole GPU goal remains open. Next distinct requirements:

- Live-browser retained-context PM is now separately qualified on both pens:
  [callback/deep report](CHROMIUM_BROWSER_RETAINED_PM_STATUS.md). Native actor/
  supervisor integration and a bounded natural Frame-return fix preserve the
  old Browser/GPU/Weston/page/context, new readbacks/DRM pixels, real foreground
  input and owned resource return. Physical deep is not inferred from devices
  callbacks. The standalone idle CLI still must not operate on a live browser;
  no duplicate Go or forced foreground flag is introduced.
- Sustained load, input/presentation latency and same-device performance
  comparison remain unmeasured for this cohort. Short fresh readbacks and
  four-direction screenshots do not prove all queue retirement or all tearing.

Display teardown/new-session recreation is not retained-context suspend.
Shutdown after an injected fatal error is not same-session recovery; an
unretired failure still cannot authorize unsafe DMA storage/module release.

Reversible test crashes remain permitted on Orange/Y02. A lost ADB response
does not authorize a duplicate operation, killing a kernel owner, early buffer
release or forced module removal. No system kernel, boot/DT/firmware, raw disk,
OTP, voltage or permanent system setting is changed. Y07 and phones are excluded
from faults/resets/unloads. No paid game or Douyin is used.
