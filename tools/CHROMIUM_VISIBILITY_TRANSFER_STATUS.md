# Visibility Transfer Experiment

Standalone scope, 2026-10-31: this is the historical binary/header experiment,
not a source-build provenance claim or current runtime dependency. The current
external SDK knob is `CHROMIUM_SDK_ROOT`; use the separately qualified
[source-built copy candidate](CHROMIUM_SOURCE_COPY_WORKER_STATUS.md) for that
experiment. Original hashes/results below are unchanged; the source cleanup
does not establish new hardware acceptance.

## Scope

Base: `51889fb`. The production visibility reader still uses its original
full-coverage scan. No Chromium engine patch, GPU policy, runtime dependency,
MiniApp page, input permission or plane submission is changed in this batch.

The prior [visibility profile](CHROMIUM_VISIBILITY_COST_STATUS.md) attributed
about92% of the read cost to the full alpha scan. The rejected wider SIMD load
is not retried. This experiment asks whether an RGA copy into a private cached
DMA-BUF can reduce the relevant memory-read component without discarding pixels.

## Reproduction

Prepare only the fixed official headers, not a new GPU/RGA driver:

```sh
git clone --filter=blob:none --no-checkout --depth=1 \
  https://github.com/airockchip/librga.git \
  /srv/wpe-build/chromium-pen/sources/librga-headers
git -C /srv/wpe-build/chromium-pen/sources/librga-headers \
  fetch --depth=1 origin 97bff5e9c49d6ec2edfb245993cc77425db85bea
git -C /srv/wpe-build/chromium-pen/sources/librga-headers \
  sparse-checkout set --no-cone /include/ /COPYING /README.md
git -C /srv/wpe-build/chromium-pen/sources/librga-headers \
  switch --detach 97bff5e9c49d6ec2edfb245993cc77425db85bea
python3 scripts/build_chromium_visibility_copy_probe.py
bash chromium/tests/test_visibility_copy_probe.sh
python3 chromium/tests/test_visibility_copy_trial.py
```

The original builder allowed output, SDK and header-location overrides. It
rejected changed or wrong-revision headers, bound actual
preprocessor inputs, compiler/linker hashes and existing library bytes, and
checks AArch64 ABI ceilings. It never substitutes the opaque host-test header
into the ARM64 probe. No Ninja or engine rebuild is needed.

The official [headers](https://github.com/airockchip/librga/tree/97bff5e9c49d6ec2edfb245993cc77425db85bea/include)
and [COPYING](https://github.com/airockchip/librga/blob/97bff5e9c49d6ec2edfb245993cc77425db85bea/COPYING)
remain at their pinned revision. That is not a claim that this revision built
the existing1.9.2 library. Its existing SHA256 is
`8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c`.
No new binary is added to Git or the Chromium runtime, and no broader public
dependency/license acceptance follows from this local experiment.

## Probe And Test Boundaries

- The C probe includes the actual `pen-visibility.c` mapping, property snapshot
  and scan functions. It has no input delivery or DRM commit/modeset call.
- All RGA destinations are newly allocated private cached system-dma32
  buffers, never a MiniApp or scanout destination. Six owned source patterns
  cover three geometries, random RGBA words and transparent alpha. Every
  visible pixel word, including alpha, must match, and source data must remain
  unchanged before a primary-plane trial is attempted.
- Each primary round exports a fresh object, reads the full image, copies it,
  compares all words and checks source data plus binding/object identity again.
  No FB_ID mapping cache, sampled-pixel permission or retained old image is used.
- CPU READ/WRITE START and END calls are paired. CPU sync, direct scan, import,
  copy and cached scan are timed separately; verification is excluded from the
  component comparison. Missing clocks, failed sync/copy or changed source
  reject the round rather than publishing a successful result.
- The host sanitizer fixture exercises real scan/sync/parser functions with
  guard pages, row padding, last-pixel alpha changes and syscall/clock errors.
  Its opaque RGA boundary is intentionally not a vendor ABI or hardware test.
  The collector fixtures only test evidence validation, not device bandwidth.
- The Y07 collector uses a hard-bounded independent process, exact device
  identity, hash-verified files, explicit bundled libdrm/RGA and a previously
  sealed ordinary AMR as an uninstalled source-matched baseline. It never
  operates the connected phone, installs a browser, injects touch or pauses
  MiniApp. It removes only its own temporary directory after proving the
  process exited and the framework still owns DRM.

## Acceptance Limits

The frozen full suite exits0 in286.80s with all917 source/test hashes unchanged;
`npm run check` exits0 with the existing cnpm recommendation. The ARM64 probe
binds179 compiler/header/source inputs and uses the real official header, not
the host ABI mock. The original backend and42-patch engine remain unchanged.

Y07 driver: `RGA multicore Device Driver: v1.2.25`, RGA2 core4 hardware
`3.6.92812`. Three independent finite trials each pass all six owned patterns
and twelve real-primary rounds. All36 primary samples match every visible
pixel word, including alpha, plus source samples and binding/object identity.
No source pixel body is written to a file.

| Trial | Direct scan + CPU sync | Import + copy + cached scan + CPU sync |
| --- | ---: | ---: |
| A |8.390ms|3.314ms|
| B |8.412ms|3.313ms|
| C |8.407ms|3.241ms|

These are per-trial means of twelve static samples. Trial A separates1.630ms
copy,1.070ms cached scan,0.344ms cached CPU sync and0.271ms import. Both the
source and destination timing paths exclude verification and full production
authority/lifecycle work. The selected `system-dma32` heap is intended to be
cacheable; page-table memory attributes are not decoded by this probe.

All observed primary frames are **opaque**. The probe deliberately scans the
whole frame; production would normally stop on opacity. It does not compare a
real opaque admission path against an artificially slower one. The idle,
no-browser8ms scan is also not the prior mixed-GPU/transparent-hole13ms sample;
the compiled loop context and contention differ. The measured component
advantage justifies a real-hole experiment, not immediate default enablement.

After all trials, MiniApp273/birth89 remains sole DRM master; primary54 is live
and75/89/103 disabled. RGA imported buffers and requests are both zero. No
browser/probe, temporary transfer, test-app or module residue remains; taint0,
crash counter absent, capture closed, MIC OFF, MPP sessions empty, Master134/134
and stock Mali unchanged. Retained kernel error-pattern matches0. Three
superseded compile-only probe stages are archive/hash-verified before removal;
the current probe, official headers, production artifacts and user data remain.

Private SHA256 receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
| `visibility-copy-host-tests-20261020-a.json` | `6a2c79bfbb09b11239ca14cc879ba322b58be8a5e24ed34ec55f23410e86a066` |
| `y07-visibility-copy-20261020-a/receipt.json` | `877f2fce78160ef1aa01dd71c0d20f1f3ce0db85892023708ce3df0b8f1a3d5f` |
| `y07-visibility-copy-20261020-b/receipt.json` | `b04478dbdcf198e6fb135545bafed844e82259f8be5afefb9f011a03792d20d7` |
| `y07-visibility-copy-20261020-c/receipt.json` | `7d34093182e17343cdbf09d626532c1a8afd7461e35835ff052ee9578db44350` |
| `visibility-copy-final-audit-20261020-a.json` | `f9d9ae692689b31169e7e760bbbb1f67198b02098fd7116fbf4f6a1f636a8a43` |

A static opaque-primary bandwidth result is not a transparent-hole input
authority check, dynamic producer-fence proof, total gate cost, browser FPS
gain, physical scanout proof or second-SKU acceptance. Component timing omits
the complete production binding/authority/lifecycle path.

Before any promotion, validate the real transparent hole, fresh permission and
scene checks through completion, producer synchronization, RGA/copy/sync
failures, cache lifetime/pressure, full pixel coverage, fallback and control
center/keyboard arbitration. A faster private copy alone cannot enable it.
The subsequent [authority-completion batch](CHROMIUM_AUTHORITY_COMPLETION_STATUS.md)
now adds the deterministic authority-change regression and completion-time
revalidation missing from the earlier clock fix. It also repeats this private
probe under a real progressing MiniApp hole/GPU browser. That evidence does
not enable a transfer or asynchronous path; dynamic producer/ownership and
failure handling still need their own production integration and tests.
The [isolated copy worker](CHROMIUM_COPY_WORKER_STATUS.md) now adds persistent
IPC, pidfd-bound failure retirement and54 owned-buffer hardware matches.
Its shared-row component comparison retains the advantage including IPC;
the browser reader remains direct and full authority/performance integration
is still a separate gate, not inherited from private-pattern success.
