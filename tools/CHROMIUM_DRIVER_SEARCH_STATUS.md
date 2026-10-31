# Chromium Explicit Driver Search Boundary

## Scope, 2026-10-24

This batch changes the native supervisor and scoped GPU wrapper only. The
53-patch Chromium engine, bounded native GL region implementation, licensed
Mali libraries, MPP adapters, JSAPI and display/input/media protocols remain
unchanged. It is not a new renderer or a performance optimization.

The previous CPU/VPU logs attempted firmware Mesa DRI directories. Those
attempts failed on Orange; they are **not evidence that a firmware driver was
loaded**. The real launch test additionally reproduces inherited
`GBM_DRIVERS_PATH` and GLVND vendor overrides reaching children. Merely clearing
`LIBGL_DRIVERS_PATH` did not cover those paths or compiled-in search defaults.

## Production Change

The supervisor sets `GBM_DRIVERS_PATH`, `LIBGL_DRIVERS_PATH`,
`GBM_BACKENDS_PATH` and `__EGL_VENDOR_LIBRARY_DIRS` to `/dev/null`, an intentional
non-directory search root. `__EGL_VENDOR_LIBRARY_FILENAMES` is explicitly empty.
Driver selectors, `LD_AUDIT` and inherited preloads are removed. The standalone
GPU wrapper enforces the same values before its validated GPU-only `exec`.

Neutral processes retain the packaged GBM/GLVND ABI libraries. GPU and Weston
continue using their explicit Mali library paths and shim. This does not change
JIT, WebGL features, refresh, rendering policy, decoder or system configuration.
Firmware ALSA plugins are intentionally outside this graphics-only policy.
This is deterministic loader configuration, **not a sandbox** or protection
against arbitrary same-UID code changing its own environment.

The pinned SDK uses Mesa22.3.6. Its
[GBM DRI loader](https://sources.debian.org/data/main/m/mesa/22.3.6-1%2Bdeb12u2/src/gbm/backends/dri/gbm_dri.c)
checks `GBM_DRIVERS_PATH` before `LIBGL_DRIVERS_PATH`; its
[shared loader](https://sources.debian.org/data/main/m/mesa/22.3.6-1%2Bdeb12u2/src/loader/loader.c)
uses configured paths instead of compiled defaults. Exact payload/runtime
checks and live maps remain necessary when changing dependencies.

## Tests And Observer Limits

- Original supervisor fails the new real-child environment regression.
- The real supervisor is exercised under ASan/UBSan, including controlled
  restarts, GPU startup failure and CPU selection. Actual host GBM-backend and
  GLVND loaders execute a constructor-only sentinel in positive controls;
  the environment observed in supervisor children prevents that load.
- A separate attempted host DRI positive control could not reach its sentinel
  through the host's different GBM backend. Its two failed logs are retained;
  it is withdrawn, not counted as a pinned ARM64 DRI integration pass.
- `--driver-search-actions` adds opt-in per-direction observations. Browser and
  Weston loader fields are checked without retaining unrelated environment
  values. Children are bound to that Browser by live PID/birth/parent chains;
  all observed file mappings use the existing complete native map reader.
- Chromium can relocate environment strings and overwrite the old
  kernel-visible range while setting process titles. Child `/proc/environ`
  is therefore explicitly **not** reported as current `getenv()` evidence.
  Missing/unreadable maps, stale identities and incomplete roles still fail.
- Six observer tests cover private projection, NUL padding, malformed or
  duplicate fields, missing/session mismatch, native-reader failure, parent
  identity change, external graphics mappings and Mali owner violations.

## Bound Artifacts

Canonical runtime: `pen-m150-d0872365bfb8-fba76b0262865ab9`.

| Artifact | SHA256 |
| --- | --- |
| Raw Chromium engine, unchanged | `d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5` |
| Native supervisor | `e81a51c25ef73112fa8e97f1308b1e2707b9453cc490461e110ea59fa956cc61` |
| GPU wrapper | `11da72c27943a3fd8bd9e42c3d5c64bfc8ea8856f9a3e4eea73e3759ba4d5af6` |
| GPU test AMR | `ef87d46014e35b050f5d5e34c2de195565eb5b48d6b2c760cc4602ca95ccebd3` |
| GPU-capable, GPU-off Orange test AMR | `12799db5d3287b65a77d432000064d7f096243aa4686d273bb62f830ba0b8ef5` |

AMRs, source bindings and receipts are under the corresponding
`driver-search-{gpu,orange}-20261024-bg` directories in
`/home/ls-jl/dictpen/chromium-artifact-archives/`. The Orange artifact contains
GPU payloads but runs CPU; it must not be labeled a CPU-clean public package.
Both remain development-only, independently of Mali's conditional grant.

## Device Evidence

Y07 `driver-search-y07-20261024-bg4/receipt.json` has SHA256
`4ecafbd78c4799e1deb994089d93f03a7a8602b39a704a8ac3c943bbe941ab0e`.
It passes actual Mali/WebGL progress, H264 file and same-browser synthetic
H264/Opus/DataChannel RTC, retained marker/letterbox checks and all four native
menu restarts. Each direction observes seven processes: Mali appears only in
GPU and Weston; Browser, Renderer, utility and both Zygotes have none. Browser
and Weston search values pass, every child parent chain reaches that Browser,
and no external graphics mapping is found. MPP remains DMA-BUF output and
continues reporting decoded frames. This is not independent-peer or real-source
capture acceptance, a HEVC retest, or physical/performance evidence.

The exact neutral GBM payload is byte-identical to SDK `libgbm.so.1.0.0`, SHA256
`e3d658722199ad8e4c79f4d1338c7d3a0a036ee9603585ce661a6e94b8ef446d`.
The observer source is bound as
`344d19c725e37c47ce9fd070525b6d2e12b636e464ecdbad4e361b31e6908501`;
it explicitly keeps relocated child environments unobserved rather than
certifying their live `getenv()` state from erased `/proc` bytes.

Y07 retries `bg1` (wrong host interpreter), `bg2` (NUL padding) and `bg3`
(relocated Renderer environment) remain failed/preflight or failed/restored;
they must not be reported as successful media acceptance.
Orange `bg1` fails/restores because CPU diagnostics did not stage the native
map reader. The real staging guard now also includes driver-search-only CPU
intent, with an AST regression over that actual guard; no text-map fallback
or relaxed complete-census rule is introduced.

Orange `driver-search-orange-20261024-bg2/receipt.json` has SHA256
`24857ee4164aa86f1faa188887dfd11f4fa911524215d8b56afb5dc28286bfa4`.
All four directions pass retained geometry/touch markers, eight Tabs, menu
reversal/scroll, internal pages, light/dark and Chinese/English UI. All seven
processes in every direction have no Mali or external graphics mapping.
Browser/Weston search values and child ancestry pass. Actual pinned Mesa logs
now report `/dev/null` exclusively, with `Not a directory`, instead of firmware
DRI directories. Those expected refused probes are not a GPU failure or a
software-WebGL capability claim. Orange GPU and current CPU media are not
promoted by this UI-only, GPU-off package.

`driver-search-replay-20261024-bg.json` rechecks both immutable receipts,
56 live process observations, current observer fingerprint and every CPU
direction's reported Mesa search root. Runtime inventories differ from the
previous bounded build only at `browser-supervisor` and
`runtime/gpu-launcher.sh`; the raw engine and native output remain identical.

Fresh final snapshots retain Y07 boot `a352f245-567b-49d6-a2a1-75a1a86c3b7d`
and MiniApp273/birth89; Orange boot `8dd91409-c40a-4cb9-93af-befdf8c4ea16`
and MiniApp2000/birth1295. Both have taint0 and unchanged framework crash
counters. Orange's unrelated PenChat3897/birth3296354 is untouched. No owned
browser/Weston/WPE child, forwarding or module remains; owned planes are
released, inspected PCM endpoints are closed and Y07 GPU is suspended.

## Cache And Delivery Boundaries

Two stopped, byte-verified expanded runtimes (`d5e16af3e2f51e86` and
`d9c960c47bf727cf`) were retired after checking every payload against retained
sealed AMRs and original/portable manifest bindings. About584MB of logical
expanded payload was removed; both rollback AMRs, source and evidence remain.
Package staging cleanup separately removes verified duplicate runtime/native
trees, mostly on tmpfs, not an equivalent amount of SSD space.

## Final Validation

- Production repair commit: `e5cb4ea`.
- Complete `npm test`: exit0, log
  `driver-search-tests-complete-20261024-bg.log`, SHA256
  `bd4a28cadff1602cc89e614a50b92f0d9c43332c182096c298cc559e190205db`.
  A previous full run failed the old GPU-only observer-guard assertion; the
  actual guard is now executed for all four GPU/driver-intent combinations.
- `npm run check`: exit0, existing optional cnpm warning retained, log SHA256
  `11de987c3f0e1560430ce9d6b9df9baa9b4317ad73a041a3287d337c2a8e4ddb`.
- Separate read-only Chromium runtime validation:84 AArch64 ELFs, ABI and
  declared dependency closure pass; log SHA256
  `3feecd5b8d2ed4567e3692bdb04dc995e2c8711e714bb446dbb8ad65caa62930`.
  Repository WPE package checks are not substituted for this Chromium check.
- Live receipt replay SHA256:
  `ebc9fd92af0818d6668b26e687e4d44718caba8ff06a694e09c60e95afd62df0`;
  final-state replay SHA256:
  `a540ae0105839c6988f601ceaba5184e5409de1d9e2a0e226faae5c10b395d34`.
- Root available space remains above the20GiB reserve. Identical tmpfs AMR
  duplicates were removed only after comparison with retained canonical
  archives; manifests, receipts, failed evidence and rollback packages remain.

The complete adaptation goal remains active. This batch cannot certify Orange
GPU, optical tearing, heavy-page/game performance, complete capture/IME,
long/faulted media, whole-engine sanitizers or public security/legal delivery.
No system kernel/DT/boot change, module loading, WPE replacement, user-data
migration, Douyin or paid cloud-game test is allowed by this batch.
