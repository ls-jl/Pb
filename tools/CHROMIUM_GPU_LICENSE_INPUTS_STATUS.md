# GPU Userspace License Input Binding

## Locale-Independent ABI Gate, 2026-10-21

Following `30eed49`, the real Chinese host environment reproduces a false
`Invalid Mali ABI facade` rejection: readelf translates the SONAME/NEEDED
labels, while the checker expects English. `verifyMaliRuntime()` now sets
`LC_ALL=C` only for its readelf children, matching the existing ELF ABI checker.
The parent environment, license record, allowed files, expected SONAME/NEEDED,
binary/notice hashes and release gates are unchanged. No driver is replaced.

The regression invokes the actual JSON CLI under C, Chinese and German locales,
including Chinese LANGUAGE preference. A small test reader requires LC_ALL=C
and then execs the real readelf, so this guard remains tested even on hosts
without translated messages. All three outputs equal the original portable
record. A real wrong-name facade ELF must still fail with the specific ABI
error in every locale; it cannot pass merely because the host language changed.
The added positive test was observed failing before the fix.

Full `npm test` also passes under real `LC_ALL=zh_CN.UTF-8` and
`LANGUAGE=zh_CN:zh`, on1058 unchanged inputs. Log
`logs/mali-locale-host-tests-20261021-a.log`, SHA256
`5d0603b70a7a635b89c8145d4aa6cbfa8e39ffa680263d1eedb97bcdaf2de544`.
Inventory `diagnostics/mali-locale-host-inputs-20261021-a.json`, SHA256
`608b8af465872affa16f940a642fe2a5dfff76626f464949a6924f1517b9da4b`.
Conditional test skips retain their normal scope; this is not whole-engine
sanitizer, hardware/performance or public-release acceptance. Existing runtime
manifests and original authorization text are not rewritten by this host fix.

2026-10-20, following the GPU-primary goal at `e77debc`. This batch changes host
assembly/verification only, not the engine, native UI, media protocol, installed
MiniApps or kernel/module loading. GPU is not categorically private; development
no-sandbox packages are still not public-release approval.

## Production Verification

`scripts/verify_mali_runtime.mjs` now returns a portable JSON record after its
existing actual driver, notice, provenance and ELF-facade checks. It binds nine
files: the unmodified pinned vendor library, four project compatibility libraries,
EULA, copyright, source record and wrappers' MIT license. Returned source objects
are copied; a caller cannot mutate the verifier's trusted pin through a report.

`chromium/mali_inputs.py` uses that same verifier, not a second hash allowlist.
New assembly manifests contain `mali_redistribution`; `verify_distribution()`
recomputes it from actual files. Altered/missing reports, changed authorization
claims, driver bytes, notices or provenance fail verification. New manifests
cannot drop the report while retaining the bound helper input. CPU-clean records
`null`, never a packaged-Mali grant. Old sealed manifests remain readable without
rewriting historical evidence.

Assembler/helper input hashes also bind the checker and pinned provenance.
The public-blocker text no longer calls licensed Mali itself a private payload.
Source/license review for the rest of the runtime, sandbox and full hardware
acceptance remain explicit blockers. The report intentionally does not authorize
kernel modules or approve the whole runtime.

## Actual Artifacts

Root: `/srv/wpe-build/chromium-pen/`.

| Artifact | SHA256 |
| --- | --- |
| `runtimes/pen-m150-be677e78310f-ce7fd6ac/runtime-manifest.json` | `5453b192b6c3b49b1c98f4d4bcc117259560d8841635aa6975e01d2581fc14fc` |
| Packaged `pen_browser` | `6deb7283e2c5c459469f8a73e15ca78fcd064df7e777aa084e82aa7259a14776` |
| `packages/miniapp-0he0iogg/8001779591038450.1_0_0.amr` | `ece7a70452f146fb69d1f9660f9cdc5e5290481b4abdd24f7b23750eb524c655` |
| Packaged JSAPI | `d143554fbc8e27b1d90f190be0f6af8e166c4dee20971b4906ca4b1e56523be2` |
| `packages/miniapp-0he0iogg/package-receipt.json` | `76f8eba3f2a2bb06f06a145827b95b37e38bb38f1b89da7124e09a872f9676c8` |

The existing successful engine build is reused, not rebuilt or relabeled: pinned
Chromium150,40 patches and the production overlay replay match. The cooperative
platform comes from the verified `platform-capture-owner-20261019` stage, not the
stale default platform stage. Runtime contains scoped Mali, official-API direct
MPP and its encoder; no KO, disputed plugin, WPE or Content Shell engine. The
native supervisor remains the entry, not run.sh. Static verification passes84
AArch64 ELFs, both CPU/GPU dependency search profiles, declared firmware closure
and the existing GLIBC2.36/GLIBCXX3.4.29 ceilings. This is not dynamic GPU testing.

AMR assembly validates all archived runtime file hashes against its manifest,
the native JSAPI source receipt and ABI. This is an ordinary8450 development
package (`auto`, configured input, no CDP/capture deadline, no WPE import), not
a promoted public artifact or replacement of8449.

## Tests, Device And Cleanup

- Five Python tests exercise the production record adapter/distribution check,
  report mutation/removal, changed actual staged files and real JSON CLI. Optional
  driver-dependent cases are skipped only when that driver is not staged.
- Node regression exercises actual licensed binary/notices/facades, the JSON CLI,
  returned-object mutation and rejection of an unreviewed extra driver library.
- Existing27 distribution tests pass. Full `npm test` exits0 with
  `check_repo: all checks passed`, including the existing native sanitizer suites.
  Log `logs/mali-inputs-npm-20261020-a.log` SHA256:
  `65233588834a729b7b0f87a65324a9c8c7b2b038d83c568792f3ac84532612c1`.
  These host boundary tests are not kernel execution or GPU hardware acceptance.
- `npm run check` exits0 with the existing optional cnpm recommendation and Node
  HTTP-parser deprecation. AMR build retains existing native-module warnings.
  Check log `logs/mali-inputs-check-20261020-a.log` SHA256:
  `d82788639d273d52fcdc1059630e39eb4817838d9b9ba4b89496e8a6ae1cbd6e`.
- Explicit-serial read-only queries confirm X7 `MEB0400008900794` is AArch64,
  stock kernel5.10.160/#5, with no Mali node. Xiaomi6 is untouched. No modules,
  browser processes, installed packages, forwards or user data are changed here;
  GPU hardware, newer-engine Y07 and wider acceptance remain open.

`diagnostics/mali-inputs-staging-prune-20261020-a.json` records removal of the two
sealed-AMR-identical expanded runtime trees (574102876 logical bytes). The
intermediate `c81338ef` runtime's410 payload files match the final runtime exactly;
its original manifest/ELF report are preserved in
`diagnostics/mali-inputs-intermediate-prune-20261020-a.json` before removing that
unreferenced generated duplicate (another286097078 payload bytes). Sealed AMR,
current canonical runtime, SDK/source, earlier rollback and evidence are kept.

## Still Required

Publish the exact corresponding kernel/module source through a compliant method
when distributing those binaries; the local source bundle alone is not public
delivery. The existing public-archive denylist and development-only assembly CLI
still require an artifact-specific release path; a manifest record does not
bypass either guard. Complete dependency/license, public-security and
matched-driver acceptance before public GPU packaging is promoted. On supported
hardware continue actual scoped maps, rendering/media/input, performance and
lifecycle tests. Do not turn missing-node CPU fallback into a GPU-success claim.
