# Profile Storage Startup Safety

## Change

`BrowserContext::Create()` prepares persistent site storage before constructing
the network/crypto context. A storage failure returns exit76 instead of a CHECK
abort. The existing supervisor excludes76 from first-frame GPU fallback.

- Anchor the owned0700 Profile parent with a directory FD; create/open
  `site-data` using `mkdirat/openat`, `O_DIRECTORY` and `O_NOFOLLOW`.
- Change directory permissions through the opened FD, never a link-following
  pathname chmod. No fallback/shared Profile directory is published.
- Open CookieKey with `O_NONBLOCK|O_NOFOLLOW`; reject FIFO, directory, symlink,
  hardlink, wrong owner/mode and malformed length without blocking or replacing it.
- Existing valid keys are reused. Guest retains an ephemeral key and performs no
  directory/key preparation. Public JSAPI, schema and renderer policy are unchanged.

## Evidence

Root: `/home/ls-jl/dictpen/chromium-artifact-archives/profile-storage-20261025-cx/`.

The original header hangs on a real FIFO in the bounded host negative control.
The original constructor prologue follows a site-data symlink and mutates its
target. The complete old ARM64925 engine reproduces the latter on Y02, then
aborts134. Targets and databases are synthetic, freshly owned test data only.

| Trial | Actual Scope | Result |
| --- | --- | --- |
| `candidate-fifo.json`, `candidate-storage-final.json` | Real key helper and context factory; explicit Base/network/crypto mock boundaries, ASan/UBSan | Pass; not whole-engine sanitizer coverage |
| `y02-headless-final` | Complete current engine;12 fault types,15 failed starts including repeats | All exit76, original fault files and schema/data retained, natural child exit; maximum observed RPC duration1.064s |
| `orange-headless-final` | Same12 types and15 failed starts | Same guarantees; maximum observed RPC duration0.267s |
| `orange-storage` | Three real MiniApp Home cycles, trusted Cookie/LocalStorage/IndexedDB writes, native orderly storage barriers | Two writes survive immediate re-entry; final read-only round and all three orderly exits pass |

All headless trials preserve framework PID/birth, boot and taint; they do not
touch DRM, input or modules. Content may still create a GPU service despite
`--disable-gpu`; this is not Mali validation. Standalone headless logs retain
their missing Fontconfig warning rather than claiming a warning-free UI run.

Database comparison includes all tables/columns, schema and actual user_version.
Raw before/after SQL is retained. Startup's existing `INSERT OR REPLACE` of the
unchanged `engine` meta value changes dump order; byte identity is **not** claimed.
The first Y02 collector incorrectly rejected this order difference and remains a
failed record. Host regression also proves a changed tab title is still rejected.

Orange's first headless attempt stopped before creating files at a fixed2GiB
space check. The corrected collector accounts for payload,64MiB logs/cache and
512MiB reserve:856,363,008 bytes required against1,078,206,464 available. No device
files were deleted to satisfy it. Both final fault trials remove their own roots.

## Artifacts And Cleanup

- Current unstripped engine: `d274a0153ca9461394e6d0ad6ae0f53846ebaeff884a6aae604ff5ba53223c79`.
- GPU runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-d274a0153ca9-ba200e01d8ba57d9`.
- Ordinary GPU-auto AMR: `gpu-packages/miniapp-0y1yqmer/8001779591038450.1_0_0.amr`,
  SHA256 `6395b4ffeacbed5764fc4be39779aee3c5be2d94736b923aefaef315c8285783`.
- Explicit CPU data-test AMR: `profile-packages/miniapp-02tro103/8001779591038450.1_0_0.amr`,
  SHA256 `122c16634aa06a7df2013672b6b99b341e4c1f1223c9aba8ff14c8dc2a308fca`.

The final `npm-test-accepted.log` ends `check_repo: all checks passed`; earlier
incomplete runs were explicitly stopped before changing their test inputs.
ARM64 ABI, source/dependency replay, completed engine build, source-bound notices,
runtime closure and AMR assembly pass. GPU uses the fixed licensed Mali material;
`--private` remains a development-tool interface, not a rule forbidding GPU
redistribution. These no-sandbox artifacts have **not** passed public release or
fresh Mali hardware acceptance; Y07 is offline. WPE8449 and user data are untouched.

Sealed-AMR checks remove515,332,748 CPU and602,739,980 GPU staging bytes. Another
248,369,335-byte retired CPU925 cache is recoverable from its retained AMR plus
the original complete manifest. Every payload/mode matches; the sole manifest
difference is the independently verified content_identity marker. The failed
initial exact-manifest guard is retained; no mismatching bytes were discarded.
`prune-retired-cpu925.json` and both package cleanup receipts record the proofs.

## Explicitly Open

`orange-profiles` fails its natural Chinese-name assertion (native verified one
UTF-16 unit rather than the expected two). The read-only observation attempt
`orange-profiles-observed` instead selects Guest before the expected editor;
the observer never receives a matching new-Profile request. Both failed trials
clean up normally and are **not** Profile/Guest or Chinese IME acceptance.
Next isolate native panel hit geometry/focus and capture the actual keyboard
before driving keys; do not blindly repeat fixed coordinates or relax expected
text. The storage-only success above does not close this separate failure.

Creation/fsync crash-error injection, adversarial concurrent root path replacement,
fresh GPU Profile/Guest checks, SDK selection/composition gaps and the broader
adaptation/release matrix remain open. No goal completion is claimed.

## Input Follow-Up

`CHROMIUM_FIRST_SKU_IME_READINESS_STATUS.md` records the next batch's actual
keyboard images: fixed-delay typing started before the key area was painted,
so the original one-unit result was the character the IME actually committed.
The visibility-gated actor passes three fresh full Profile/Guest/Home flows
without an engine change. The earlier unexpected Guest selection is still an
unexplained failed record, not retroactively passed or labeled a fixed UI bug.
