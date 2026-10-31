# Ordinary Y07 GPU Cross-Origin Capture

2026-10-20 follow-up on `fcfb756`. Only test collectors, their regression tests
and documentation change. Browser, JSAPI, driver, capture policy, display resolver
and current engine-build inputs remain unchanged. WPE8449 and user data are not
used or replaced.

## Exact Artifact And Scope

Retained ordinary AMR:
`/srv/wpe-build/chromium-pen/packages/miniapp-gyq9q85l/8001779591038450.1_0_0.amr`.

| Input | SHA256 |
| --- | --- |
| AMR | `4bdbfbc1e13432f6ba642045b3b8f45de7e0093ad2ebd4c40f9ec405fe628eab` |
| Runtime manifest | `ef5370ca8a137660f358cadd6a692fc5ec0c768e9550bdbf692d7bea243925e2` |
| Unstripped engine | `8577019d4709ccd1f97480bfcfb387249b8af3bf947f9f0a86788d4c15bfbc55` |
| JSAPI | `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d` |

This is the retained 42-patch engine, **not** the pending 43-patch paint-cache
candidate. Its explicit `worker-v1` visibility transfer remains experimental;
passing capture does not promote that option or accept the default direct-read
path. The package has no CDP, browser capture endpoint, test URL or lifetime
deadline. It retains the development no-sandbox exception and is not a public
release. `gpu-private` is its historical delivery identifier, not a categorical
restriction on licensed GPU redistribution.

Before installation, extraction into a disposable private directory reruns the
actual runtime verifier: 86 AArch64 ELF objects, ABI ceilings, CPU/GPU dependency
closure, production dependency and Mali input checks pass. JSAPI ABI is checked
separately. All temporary extracted files are removed, not the canonical runtime.
The transferred AMR must also match the sealed archive digest before install.

Only Y07 `7G12000010905426` is operated: aarch64, panel568x1210, native/touch180,
zero offsets and configured `hyn_ts`. Existing `/dev/mali0` is used; no module is
loaded or unloaded. Source camera30 stays NV12/3264x2448; PDM is card1/device0,
`plughw:1,0`, not X7's card0/device1. The Android model spoof is not an oracle.

## Collector Changes

`ordinary_y07_ui_trial.py` adds a separate explicit GPU/cross-origin capture
scope; normal UI/keyboard rounds remain separate. `ordinary_capture_matrix.py
--y07-gpu --cross-origin` runs fresh installations in four measured directions.
Wrong devices, mixed scopes, occupied data and mismatched archives are refused.

- The setup helper adds two exact Y07 panel templates while retaining its
  nonce/loopback URL allowlist, empty-session setup and existing-database refusal.
- Taps use the measured four-coordinate touch crop, not the two-coordinate DRM
  envelope. Framework launcher and rotated browser taps use distinct geometry.
- Audio ownership/idle checks accept the explicit measured profile; existing
  X7 callers retain their old defaults and strict checks.
- The ordinary page publishes bounded metadata through real title persistence.
  Requests use physical evdev taps and native consent. There is no injected
  page script, Pen CDP or successful protocol peer replacing user input.
- Read-only primary snapshots locate the MiniApp launcher only. They are
  explicitly recorded as DRM observations, not browser/camera pixels or
  physical scanout/tearing evidence.

## Actual Results

All four cases pass, with different sessions and unchanged collector inputs:

| Mode | Panel | Page viewport | Absolute output | Home cleanup, s |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.792|
| rotate90 |1210x568|1210x524|270|0.700|
| rotate180 |568x1210|568x1130|0|0.705|
| rotate270 |1210x568|1210x524|90|0.716|

Each case first observes native `gpu/essential=1/hardware=1/compositing=enabled/
mali=1` and actual scoped maps: Mali only in GPU/Weston, not Browser, Renderer,
Zygote or utilities. This is an initial observation, not continuous GPU telemetry.

Twenty-eight real per-document requests establish the following bounded scope:

- Parent microphone is allowed; child microphone is independently denied while
  parent samples keep advancing. Blink preflight PID/birth/client IDs assign
  requests to distinct owned parent/child renderers, not merely two processes.
- Child camera provides 5--6 actual3264x2448 frames before live iframe removal.
  `video:true` preserves the fixed source; this is not the encoder's640x480
  adapted-stream case. The camera FD closes while parent PDM reaches
  528384--540672 frames and continues after the child operation.
- Recreated child gets a new document token and requires fresh Deny/Allow.
  Denial does not reopen camera or end parent PDM.
- Native Stop detaches both documents with `removed=2 stops=2`, closes source
  FDs/PCM and returns MIC OFF. Fresh consent leaves live sources for orderly Home.

Counts and native ownership prove this finite source/lifecycle path, not camera
scene quality, acoustic continuity, encoding, FPS or end-to-end latency. No raw
camera/audio payload is retained or transmitted. Profile, natural IME, system
control-center capture arbitration, sustained/default-direct/current-engine and
public-release acceptance remain separate gates.

## Failed Attempts And Cleanup

Attempt a stops before browser startup: the new collector mistook the DRM
envelope for a touch crop. Attempt b receives real PDM/camera data but fails an
incorrect640x480 assertion. Both remain failed and restored, not relabeled as
passing. Actual-function regressions now exercise all four raw tap mappings and
the measured fixed camera dimensions; setup runs under ASan/UBSan.

The independent final audit rechecks the four success receipts, both failures
and fourteen frozen inputs. Y07 remains MiniApp273/birth89, sole DRM master;
planes75/89/103 are off, RGA counts zero, MPP sessions empty, capture/playback
PCMs closed, MIC OFF, GPU load zero and runtime PM suspended. Taint remains0
and the crash-counter file remains absent. Six owned remote directories,
fixture processes,8450 and forwarding are gone. Camera format and playback
volume match their before values. No stock module is unloaded.

X7 is read-only inventory, not another acceptance case. Another MiniApp is
using DRM as a non-master client and is left untouched. No claim of global
X7 idle state or cleanup is made from this Y07 trial.

## Host Validation

The final `npm test` passes on fourteen frozen setup/checker/production-reference
inputs, including actual setup-helper ASan/UBSan and real collector cleanup at
an uncertain-install boundary. Actual tap/checker methods cover both measured
source sizes and all raw touch mappings. These use mocked IO, not simulated
hardware acceptance or whole-engine sanitizer coverage. The pre-existing
conditional skips are not promoted. Earlier a/b host logs remain historical;
b's mid-run source change is explicitly excluded from final frozen acceptance.

`npm run check` exits0 with the existing cnpm recommendation and Node
HTTP-parser deprecation. This is not an advisory-free environment check.
The batch audit binds the final test log, fourteen inputs, sealed archive audit,
hardware cleanup audit and absent owned fixture process/listening ports.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `ordinary-y07-frame-archive-audit-20261020-a.json` | `b8c1f0fe3f3b9fe86679307d769dda0956353fcdd32ad15e6e905104cca5f520` |
| `ordinary-y07-gpu-frame-20261020-a/native/receipt.json` (failed) | `16fd2d2f036dfa293363f88287a8e16b9039780d954afb93980fb79310e0068d` |
| `ordinary-y07-gpu-frame-20261020-b/native/receipt.json` (failed) | `bbc54388067eb91a6450ab4d4751c89a1ec5b93aa90820d58e4d11a2eab03df8` |
| `ordinary-y07-gpu-frame-20261020-c/receipt.json` | `f265224127b63adc5233b0d2a372fb74dfbe494e01fdbe37ea6324d6d6b2da16` |
| `ordinary-y07-frame-final-device-audit-20261020-a.json` | `0afa9bab0e999c4250d8341d692f8be4ac162768e89f45893909d679f18bd1cc` |
| `ordinary-y07-frame-full-tests-20261020-c.log` | `485fc7c7dac86148baa49a1d4db942d2092bf00d45de662b2692cfa2d9252e3e` |
| `ordinary-y07-frame-final-batch-audit-20261020-a.json` | `4a1cef6a1630e21136221085924f616cb734e7db62f6a16eefccd333805b46ea` |

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/ordinary_capture_matrix.py \
  --serial 7G12000010905426 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-gyq9q85l/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/ordinary-y07-capture-next \
  --fixtures chromium/tests/fixtures \
  --cross-origin --y07-gpu
```

The main ARM64 engine build stays in the same owned systemd unit. No second
Ninja, browser/driver input change, new-engine installation or performance
promotion is included in this collector batch. The complete goal remains open.

## Current46 Ordinary Package Recheck, 2026-10-21

The four-direction collector now separately passes the current46-patch engine,
not the older42-patch/worker-v1 artifact above. New ordinary AMR:
`packages/miniapp-nwmfb6ay/8001779591038450.1_0_0.amr` under the private build
root. It uses canonical `pen-m150-c05c91dc6267-d93bd43d`, default direct
visibility transfer, scoped Mali, native supervisor and unchanged JSAPI269ee3.
No engine rebuild or media/driver policy change is made for this recheck.

| Input or evidence | SHA256 |
| --- | --- |
| AMR | `1a8d17e8dc8e41e1c339651c906df2fad3c791a3cdbd5ddd8a554d51dbaaef82` |
| Runtime manifest | `688734602b3f5fdbd13e2c2f8be31974955ccd082c8c07c9750631acf3b3c9eb` |
| Unstripped engine | `c05c91dc626737ca6a9e41597a17a143de8fb386aab9e715a90bbeeb26543e54` |
| Packaged engine | `1f6804da172406264065f020821305267f1e304382e2cd9578f85ff5e86c93f3` |
| Matrix `ordinary46-y07-cross-capture-20261021-a/receipt.json` | `e81691954a476b1cfee8e3784fe48ff2c7bf8f473e3f51df8c33a0ee2990de33` |
| Same directory `final-audit.json` | `f2c2df2b0d524c9232518b93a70b719d05f7ed09a01bcc407f7cef02f47090a0` |

The normal package has no CDP, browser capture endpoint, test URL or diagnostic
lifetime deadline; it is still development/no-sandbox, not public release.
The build verifies84 AArch64 ELFs, dependency profiles, production target and
JSAPI provenance/ABI, then hashes all archived payload files. The independent
final audit again verifies all695 manifest payload entries directly from the
sealed AMR and confirms46 patches/exact engine hash. No old manifest is edited.

| Mode | Panel | Page viewport | Absolute output | Orderly Home cleanup, s |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.742|
| rotate90 |1210x568|1210x524|270|0.781|
| rotate180 |568x1210|568x1130|0|0.730|
| rotate270 |1210x568|1210x524|90|0.700|

Four fresh sessions independently exercise28 physical per-document prompts,
parent/child renderer identities, Deny/Allow, live iframe removal, fresh consent
after recreation, native Stop and Home with live sources. Parent PDM advances
to549888--600064 frames across child removal and remains live afterward.
Each child supplies five actual camera frames before removal; each final Home
case has20 observed child frames. These are finite frame/lifecycle counts,
not acoustic/camera quality, sustained FPS or encoder acceptance.

The current independent G_FMT oracle is960x720 NV12/one-plane/stride960,
not the historical3264x2448 format. It is unchanged after each case. Actual
`plughw:1,0` ownership, PCM closure and MIC OFF are checked. Native renderer
state and scoped mappings are observed before each capture sequence; this is
not continuous maps telemetry. No raw camera/audio is saved or transmitted.

The final audit revalidates unchanged collector/source hashes, same Y07 boot,
MiniApp273/birth89 as sole DRM client, taint0/absent crash counter, released
planes75/89/103, GPU suspended/load0, closed PCM/MIC OFF, and no owned processes,
four remote directories,8450 or forwarding. No kernel/module operation occurs;
Orange's foreign application is not operated. Full host regression under the
Chinese locale is bound in `CHROMIUM_GPU_LICENSE_INPUTS_STATUS.md`; it does not
turn this finite media case into performance or whole-engine sanitizer proof.

After byte-for-byte sealed-AMR checks, the staging pruner removes601505506
logical bytes of duplicated runtime/native libraries. The AMR, canonical
runtime, receipts, source/SDK and rollback remain. Wider ordinary UI/IME, media
encoding/WebRTC quality, control-center capture, sustained/performance,
second-SKU current-engine and public-release gates remain explicitly open.
