<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Standalone Chromium Pen Browser

This is the independent ARM64 Content/Views browser and cooperative Ozone/Weston
platform for HaasUI MiniApp appId `8001237796221269`. Production uses the native
supervisor only. Browser data is independent; WPE data import is not supported.
The former Chromium ID is retired. New-ID builds do not import its data or
reuse its archived launch receipts; see [identity change](../tools/CHROMIUM_APP_ID_CHANGE.md).

## Local Keyboard

The default keyboard is Chromium Views/Skia with the independent Pb
pinyin decoder and pinned Rime resources in `input-method/`. It does not load LVGL or open Falcon
textarea/global input panels. Native composition, insertion, deletion and
selection go to Chromium's focused `TextInputClient`, including OOPIF targets.
New MiniApp packages require the build-bound `views-pinyin-v3` runtime capability;
historical runtimes remain inspectable but cannot be repackaged as this version.
The old mailbox/system backend is an explicit diagnostic path, not a fallback
when the local dictionary is absent. See
[implementation and acceptance limits](../tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md).

## Standalone Source Boundary, 2026-10-31

Builds use `chromium/shared/` for DMA-BUF helpers, `chromium/platform/` for touch
gestures, and `chromium/gpu/` for Mali ABI wrappers. No old WPE engine source or
runtime asset directory is a build dependency. The GPU stage is an explicit
external input; canonical driver notices are under `licenses/mali/`, and optional
certificate assets under `assets/certs/`. Preserve the moved code's original
project/upstream attribution; see [third-party notices](../THIRD_PARTY_LICENSES.md).

This source cleanup does not rebuild or qualify any binary. Existing versioned
reports below describe their original source paths, options and artifacts, not
acceptance of the relocated tree. Import-era storage/UI reports are historical
only; they do not define a current migration workflow. See
[repository provenance](../tools/REPOSITORY_SNAPSHOT.md). Content Shell is retained
only for explicit diagnostics, without an engine-comparison workflow.

The current candidate, requirement-by-requirement evidence and remaining gates
are indexed in [Chromium Adaptation Acceptance Gates](../tools/CHROMIUM_ADAPTATION_GATES.md).
Historical bring-up reports must not be treated as complete current acceptance.

[Native capture permission notifications](../tools/CHROMIUM_PERMISSION_SUBSCRIPTIONS_STATUS.md)
now update existing Permissions API listeners on grant, revocation and host
foreground restoration. The bounded real microphone actor checks native Stop
and control-center return without recording audio; CPU results do not certify
GPU/camera or sustained performance.
The [cross-document follow-up](../tools/CHROMIUM_FRAME_PERMISSION_ISOLATION_STATUS.md)
separately records real Orange CPU OOPIF camera/microphone observer isolation
in four directions, active rotation and joint-source Home cleanup.

[Renderer foreground-popup departure](../tools/CHROMIUM_POPUP_DEPARTURE_STATUS.md)
now shares native tabs' queued/before-unload/unload ownership. The diagnostic
`--tab-departure-actions` also checks trusted popup cancel/accept, inactive-opener
cleanup and Home while a popup decision is pending. Keep reader/fixture inputs
frozen during a trial; older UI-only receipts do not certify this extension.

The [native encoder Worker bounds repair](../tools/CHROMIUM_ENCODER_WORKER_BOUNDS_STATUS.md)
adds actual-class ABI-fault sanitizer tests and a source-bound ARM64 GPU
candidate. It rejects invalid capacity/packet descriptors before allocation or
copy, preserving valid media behavior. It has no new hardware acceptance while
Y07 is offline and does not claim to repair earlier optical/PM failures.

[Session-bound renderer evidence](../tools/CHROMIUM_RENDERER_EVIDENCE_STATUS.md)
adds nullable actual GPU-manager observations to `getBrowserStatus()`, with
first-presentation/producer/session validation and no new per-frame IO. Fresh
ordinary ten-cycle tests pass on Y07 GPU and Orange CPU fallback through the
real MiniApp JSAPI. Display-awake admission and an explicit verified Y07 wake
prevent unqualified sleeping-screen Home tests; failed attempts remain separate.
This does not close GPU recovery, media, performance or public-release gates.
The [current publication repair](../tools/CHROMIUM_RENDERER_EVIDENCE_STATUS.md#bounded-publication-recovery-2026-10-25)
adds bounded IO retries without a GPU event. Ready and optional renderer results
remain independent; failed optional telemetry does not close a working page.

For isolated active-receive Home diagnostics, use
`tests/miniapp_rotation_trial.py --media-actions --media-native-only
--media-home-actions --fixture-directory <owned-fixtures>` with a qualified
diagnostic AMR, explicit pen serial/profile, matching capture tool and fresh
output. Home is requested while the local H264/Opus/DataChannel peers remain
active; success cannot depend on navigation, fixture timeout or agent TERM.
Keep this separate from UI/IME, remote/capture, performance and rotation matrices.
See [the exact dual-SKU result and limits](../tools/CHROMIUM_ACTIVE_MEDIA_HOME_STATUS.md).

[Current50 Orange native UI/global IME](../tools/CHROMIUM_CURRENT50_ORANGE_UI_IME_STATUS.md)
adds real menu-driven four-direction CPU tests on the reconnected SKU. Retained
pixels, portrait eight-tab controls, paging, themes/language and eight natural
keyboard confirm/cancel terminals pass. A live feature/maps query confirms
software composition, not Orange GPU acceptance. No kernel/module change or
public/performance promotion occurs; both owned installations are removed.

[Current50 ordinary dual-SKU lifecycle](../tools/CHROMIUM_CURRENT50_ORDINARY_DUAL_SKU_STATUS.md)
adds ten native sessions/Home exits each: Y07 GPU-profile/scoped maps and newly
reconnected Orange's genuine no-node CPU fallback. Eight seeded tabs/stacks
survive; no debug/capture/deadline is enabled. This is not a browser-compositing
feature query or UI/media/performance acceptance. Older SDK mappings and Orange
host CPU activity remain explicit; no unsafe KO or framework reset is used.

[Current50 four-direction Profile/privacy](../tools/CHROMIUM_CURRENT50_PROFILE_ROTATION_STATUS.md)
uses the ordinary default-direct GPU runtime in four fresh Y07 cases. Physical
Chinese names, policies/site clearing, Guest isolation and cross-direction Home
persistence pass, with36 explicit switch checks/eight orderly exits. Browser
geometry rotates while the system keyboard remains native. The new flags seed
only stopped owned metadata; they do not certify menu-driven/live rotation,
natural IME terminals, Orange, performance or public release.

For the separate measured Y07/native-direction management case, add
`--profile-management-actions` to `second_sku_platform_trial.py --profile-actions
--gpu-actions`, with its fresh600s Profile fixture package, matching capture
tool/injector and verified `--profile-language-reference`. Do not combine this
mode with Profile rotation or first-party Cookie subtrials. It physically enters
names, commits words/literal characters, checks native lengths, rename rejection,
eight-user capacity and two Home audits; it never writes mailbox text. See
[current53 management evidence and preserved input failures](../tools/CHROMIUM_CURRENT53_DATA_SETTINGS_STATUS.md#profile-management-follow-up).
Owned Done and committed words are not natural/preedit/range IME acceptance.
The separate `--profile-direct-word-actions` tries `qa` without word-commit
keys, rather than the eight-user matrix. Adding `--profile-system-confirm-actions`
uses only the measured system Confirm key (at most twice, ownership/pixel
guarded), not owned Done. These are explicit capability probes; the current
Y07 negative results remain failures, not normal input or composition passes.
See [the owned-Done timer repair and preserved SDK limits](../tools/CHROMIUM_Y07_CURRENT_IME_STATUS.md#owned-done-return-race-2026-10-24).

[Current swap/render-pass attribution](../tools/CHROMIUM_VIZ_SWAP_ATTRIBUTION_STATUS.md)
adds exact display/Viz ACK analysis and fresh current50 Y07 traces. Pending swap
limit1 is already active; GPU-finish-to-ACK is short, while input tails remain
above target. A separate shader trace finds a78ms render-pass command missed by
the old raster-only query; the tested v2 query retains its actual ancestry.
This is diagnosis, not a buffering/default/performance or Orange promotion.

[Source-built input copy](../tools/CHROMIUM_SOURCE_COPY_WORKER_STATUS.md) is an
explicit `build_chromium_copy_worker.py --rga-source <qualified-candidate>`
experiment. It ships the matching Linux RGA source/notices/build record, passes
Y07 patterns/four-direction input/control-center checks, but remains above the
input-latency target. Direct stays default; do not promote from gate FPS alone.

[Current50 GPU Main8 browser media](../tools/CHROMIUM_CURRENT50_GPU_BROWSER_MEDIA_STATUS.md)
now has fresh native-portrait MP4/MSE/WebCodecs and independent H265/Opus/SCTP
evidence, with complete observed timestamp counters, exact WebCodecs identities,
source snapshots and owned-resource cleanup. It is a320x240/10fps functional
case, not higher-resolution, optical, throughput, Orange or public acceptance.

[Input admission timing](../tools/CHROMIUM_INPUT_HEALTH_SCHEDULING_STATUS.md)
preserves the original50ms recovery deadline instead of restarting it on each
physical callback. Its separate three-pair health-timer experiment reduced
scans but worsened input tails and was not retained. Do not reuse that rejected
candidate as a scrolling fix or weaken full visibility checks.

The current50 [Y07/Mali HEVC MSE record](../tools/CHROMIUM_CURRENT50_GPU_HEVC_STATUS.md)
separates native-portrait ten-cycle resource evidence from a later four-direction
matrix. The latter checks 40 decoded headers and eight actual retained DRM
barcodes, explicitly selecting both 360p and 720p in every direction. It is
functional/pixel evidence, not other-SKU, every-codec-path, optical stability,
performance or public-release approval.

Select `tests/miniapp_rotation_trial.py --gpu-actions --hevc-mse-actions` with
an isolated fresh current-app diagnostic AMR, explicit pen serial, new output and a
`--fixture-directory` containing the pinned rotation/MSE assets. Keep it separate
from `--media-actions`, performance and IME workloads. This uses real native-menu
rotation and existing display geometry, takes private source snapshots before
installation, and admits only its five fixed HTTP files; source manifests are
not served. See the linked result for exact artifacts and limits.

Explicit diagnostic real-camera RTC soak uses
`tests/miniapp_session_trial.py --capture-rtc-soak-seconds 60|900` only with the
measured Y07 system/GPU/native-encoder path and sufficient session lifetime.
It retains native consent, bounded source/server deadlines and resource guards.
Earlier900s screens failed; their original strict-active descriptor and later
memory/authority failures remain preserved, not retroactively accepted.
The source-bound47cd engine subsequently passes a bounded900.028s Y07 local
camera/PDM-to-MPP-H264/Opus/DataChannel trial after the RTP ownership and
read-completion-clock repairs. See
[the complete result, exact inputs and limits](../tools/CHROMIUM_CAPTURE_READ_CLOCK_STATUS.md#complete900s-y07-hardware-result).
This is not every runtime's900s acceptance, independent transport, matched
performance, Orange parity or public release. Explicit `--capture-rtc-object-checks
--capture-rtc-release-checks` adds matching-pass export identities and a separate
sustained-active/released-phase gate. Its original60s case passes; that older
900s attempt remains failed for Renderer-dominated growth. See
[RTC soak results and preserved failures](../tools/CHROMIUM_CAPTURE_RTC_SOAK_STATUS.md)
and [object/release checks and their limits](../tools/CHROMIUM_RTC_DMA_OWNERSHIP_STATUS.md).
Explicit `--capture-rtc-heap-checks` adds read-only isolate/DOM counters, not GC
or a heap snapshot. [Actual attribution](../tools/CHROMIUM_CAPTURE_RENDERER_MEMORY_STATUS.md)
finds Renderer anonymous growth with a small V8 heap and another host-authority
expiry; those attempts did not establish long-run acceptance. The later bounded
result above does not erase these failures or close all sustained workloads.

For a separate real-source GPU-service fault, add
`--capture-rtc-gpu-loss-actions` to the measured Y07 diagnostic invocation with
`--rounds 1 --touch-actions --capture-av-actions --capture-encode-actions
--capture-hw-encoder-actions --capture-gpu-actions --capture-source system
--device-profile y07 --require-orderly-stop`, a fresh output, the source-qualified
AMR/capture tool and local fixture directory. Do not combine it with a soak or
apply it to another SKU. It injects exactly one owned userspace GPU crash and
requires new presentation/process identity before testing media continuity.
The current52 negative result is [H264 sender software fallback](../tools/CHROMIUM_CAPTURE_GPU_LOSS_STATUS.md),
not successful hardware-encoder recovery or a kernel/module test.
The later [production repair and independent four-direction follow-up](../tools/CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md#ordinary-independent-four-direction-follow-up-2026-10-25)
remain separately bound. For its ordinary no-Pen-CDP case, use
`ordinary_y07_ui_trial.py --gpu-actions --capture-send-actions
--capture-send-gpu-loss-actions --remote-media-host /usr/bin/google-chrome
--browser-mode native` with the measured Y07 serial, qualified ordinary AMR,
fresh output and local `remote-rtc-seat.html` fixture directory. Repeat with
`rotate90/rotate180/rotate270`, sequentially. The explicit fixture guard is90s;
normal capture stays30s. One exact owned GPU child is killed, never Weston,
MiniApp, a kernel or module. Same-page/peer/tracks, new presented GPU/native
encoder, post-fault DataChannel progress and physical Stop are all required.
[The native Observer cadence repair](../tools/CHROMIUM_HOST_SCENE_CADENCE_STATUS.md)
subsequently removes a reproduced half-rate effect, retaining the500ms boundary.
Its short hardware pair is not15-minute or broad performance acceptance.
Explicit `--capture-rtc-allocator-trace` adds capped four-point light counters,
with no forced GC and separate request/export IDs. See
[allocator evidence and preserved failures](../tools/CHROMIUM_CAPTURE_ALLOCATOR_STATUS.md).
It diagnoses active allocation growth; it does not enable a new memory policy
or certify performance from profiled samples.

`--capture-rtc-native-sampling` adds bounded private native allocation samples;
the sampler captures warm/end/Native-Stop points and at most one observed
high-heap point. Match the exact engine ELF before interpreting stacks.
The separate `--capture-rtc-gc-diagnostic` is admitted **only** with the isolated
60s native-sampling/release-check path. After Native Stop, zero live tracks and
physical-source-idle checks, it requests one explicit inspector collection and
records a further `collected` sample before reload. It never retries that
request, including after a failed RPC. This opt-in sets `no_forced_gc=false`:
post-collection/reload resource observations cannot certify natural release,
ordinary performance or a production memory optimization. No heap snapshot is
saved and no runtime policy is changed. See
[native allocation evidence and the stopped-source control](../tools/CHROMIUM_NATIVE_ALLOCATION_ATTRIBUTION_STATUS.md).

The [2026-10-20 goal update](../tools/CHROMIUM_GPU_PRIMARY_GOAL.md) makes GPU
the primary development and intended release target, retaining CPU fallback.
Licensed Mali userspace and matching GPL kernel-source delivery replace the
blanket GPU-private policy. Existing `gpu-private`/`--private` commands below
remain development compatibility interfaces, not a permanent distribution ban;
public release still requires artifact-specific checks and tooling promotion.

New runtime manifests bind `mali_redistribution`: actual upstream driver,
unaltered license/notices, provenance and facade hashes. `verify_runtime.py`
re-runs the same Mali verifier and rejects changed inputs or a changed report.
This is conditional userspace redistribution evidence, not kernel source or
whole-package release approval. CPU-clean records `null`; historical sealed
manifests remain readable without rewriting their original evidence.

The public archive hook now checks actual ZIP contents rather than rejecting
Mali by name. Use `node scripts/verify_public_archive.mjs <package.amr> --json`
to inspect integrity, the pinned userspace authorization and remaining declared
release blockers. A blocked candidate returns1 even when its Mali inputs pass.
V4 also checks the actual packaged `manifest.json` launch properties: runtime
approval flags cannot hide development no-sandbox, diagnostics, a fixture URL,
deadline or startup override. See the
[startup consistency controls and limits](../tools/CHROMIUM_PUBLIC_STARTUP_POLICY_STATUS.md).
This checks archive policy, not independent legal/security approval: do not turn
acceptance flags on without the separate reviewed evidence. Kernel payloads
without a verified source-delivery path and the disputed media plugin remain
blocked. Development assembly still requires `--private`; no existing package
is promoted or modified. See
[GPU archive policy evidence](../tools/CHROMIUM_GPU_PUBLIC_ARCHIVE_STATUS.md).

Finite device-test RPCs must check the remote command result, not just the ADB
transport status. The X7 legacy transport returns host status zero even for
`false`; use `tests/remote_shell.py` with an explicitly selected serial. See
[ADB status validation and X7 codec retest](../tools/CHROMIUM_ADB_STATUS_VALIDATION.md)
for coverage, streaming exceptions and current hardware limits.

For ten same-install native frame/Home cycles with fresh offline data, use
`tests/ordinary_lifecycle_trial.py --serial <id> --archive <ordinary.amr>
--output <new-directory> --device-profile y07` (add `--gpu` for Mali). It accepts
only sealed ordinary packages, seeds eight tabs in its own fresh data, and uses
no CDP, screenshot, touch injection or fixture server. It is not the physical
launcher/menu/IME collector. See `tools/CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md`.
For the recorded Y02, use `--device-profile y02 --serial MEA2300009007113`;
its measured936x280/touch/backlight checks are independent of Orange. Add
`--renderer-evidence --native-proc-observation` for the source-built strict
process observers and before-launch, rotation-aware MiniApp log window.
`--gpu-unavailable` explicitly tests an ordinary GPU package's absent-node
fallback, never GPU acceptance. See the [Y02 lifecycle evidence](../tools/CHROMIUM_NATIVE_CENSUS_STATUS.md#measured-y02-follow-up).

New source-qualified packages may add `--renderer-evidence` to require actual
browser-feature observations returned through MiniApp, not only maps/probe.
Displays must be awake; only the measured Y07 serial supports the explicit
`--wake-display` conditional key helper. Other SKUs never inherit its key path.

For explicit Y07 ordinary GPU cross-origin capture under the system panel, use
`tests/ordinary_capture_matrix.py` with `--cross-origin --y07-gpu --wake-display
--control-center`, a fresh output, ordinary AMR and `--fixtures` directory.
It checks all four directions, physical release and fresh consent after closure;
it is not a media quality/throughput benchmark. See
[control-center evidence](../tools/CHROMIUM_ORDINARY_CAPTURE_CENTER_STATUS.md).
The physical Y07 collector reads the session-bound PNRS renderer observation,
binds both live process identities and actual MiniApp status sequence, and saves
its wire/hash. It does not wait for the removed `Pen renderer status` log or
accept a successful GPU probe as browser composition. Current results and the
separate Orange plane conflict: [current52 media](../tools/CHROMIUM_CURRENT52_MEDIA_STATUS.md).

For the measured Orange only, select `--device-profile x7-landscape --gpu` and
add `--retained-gpu-ownership /absolute/path/module-ownership.json` pointing to
its explicit same-boot receipt. Unknown modules remain a refusal; this is never
permission to load/unload them. GPU trials require an existing-device-only AMR
with no KO. Each round requires192MiB startup headroom and samples an80MiB
active floor; malformed readings abort with owned cleanup. These bounded blank
cycles do not certify heavy-page memory, frame pacing or module teardown.

Orange ordinary capture has a separate opt-in
`tests/ordinary_capture_matrix.py --orange-gpu --cross-origin
--retained-gpu-ownership /absolute/receipt.json` path. It preserves the same-boot
modules and stops under sampled memory pressure; do not use it to retry the
current low-headroom condition. The actual first native screen is **failed**,
not four-direction media acceptance. See
[Orange GPU capture evidence](../tools/CHROMIUM_ORANGE_GPU_CAPTURE_STATUS.md).

For stopped-framework attribution without installing anything, use
`tests/host_residency_trial.py --serial <known-pen-id> --output <new-directory>`.
It partitions real smaps counters, resolves observed DRM nodes through sysfs,
and writes only a host receipt. Pathname classes are not allocator ownership;
never assume card1 is Mali or that anonymous memory is disposable cache. See
[host residency evidence](../tools/CHROMIUM_HOST_MEMORY_RESIDENCY_STATUS.md).

Use the mutually exclusive `--gpu-unavailable` instead of `--gpu` only for a
GPU-capable auto package on a device with no Mali node. That separate collector
requires `existing-device-only`, verifies CPU maps and unchanged kernel taint,
and labels the result `cpu-unavailable`, never GPU acceptance. See
[default GPU and fallback evidence](../tools/CHROMIUM_GPU_DEFAULT_STARTUP_STATUS.md).

## Native MiniApp Session

New `pen_browser` runtimes use a real `browser-supervisor` ELF, not `run.sh`.
MiniApp calls the explicit `engine: 'chromium'` JSAPI branch, which uses
`posix_spawn` and a small exec helper. The supervisor owns Weston, Chromium,
restart codes 72/73/74/75 and owned cleanup. New GPU assemblies use the directly
spawned `pen-gpu-owner` ELF with session/generation/PID ready and release ACKs.
It borrows an existing system GPU, or uses the explicitly staged measured stock
development modules described below. `gpu-session.sh` remains only for unmarked
immutable existing-device-only rollback runtimes. The old shell launcher remains solely for
immutable diagnostic baselines/Content Shell.
Pen Browser assembly never copies `run.sh` or the diagnostic shell lifecycle
helpers. Missing native supervisor/spawn ELFs fail validation; there is no
shell-launcher fallback.

Frame resume now waits for a stopping owner instead of navigating away or
spawning over it; hide/stop invalidates that generation's retry. The bounded
`miniapp_rotation_trial.py --native-stock-gpu --gpu-actions
--native-stock-home-rounds 10` case passes on Y02 with the updated frontend.
Optional `--native-stock-power-rounds 1` adds a finite physical-key/read-only
input observation, not an unconditional pass: the current Y02 sleep case still
fails on early wake/extra input. See the [exact lifecycle scope and controls](../tools/CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md)
before interpreting those results or retrying a failed kernel operation.

### Verified Runtime Reuse

Assembly stages and verifies fresh content on every invocation, then reuses an
identical validated canonical runtime instead of naming another copy after the
build event. Source/config/toolchain inputs, payload, notices and host modes
still bind. Existing manifests are never rewritten; `runtime-seals` and
`assembly-events` retain original and fresh provenance separately. Missing or
changed seals fail closed. No legacy/runtime/public acceptance is inferred.

Append `--staging-root /absolute/scratch` to the normal assembly command to keep
temporary copies off the build partition. Check RAM and scratch capacity first;
canonical publication remains under `$CHROMIUM_PEN_ROOT/runtimes` with a20GiB
reserve. `verify_runtime.py <runtime> --read-only` checks without changing its
report. Identical rebuilds avoid another persistent runtime, not all staging IO.

The AMR copy omits the host-only cache identity, preserving portable extraction;
`runtime-package-source.json` beside the AMR binds both manifest versions without
changing cached bytes or other source/license fields. The package receipt hashes
the actual ZIP manifest, not the host cache manifest. Do not manually edit a
cache or treat its key as release approval. See the
[real no-op and portable-package evidence](../tools/CHROMIUM_RUNTIME_CONTENT_CACHE_STATUS.md).

### Visibility Copy Experiment

The reader defaults to direct, full-coverage reading. Explicit assembly option
`--visibility-copy <candidate>` enables the isolated worker/cache only in a
cooperative GPU-capable Pen Browser runtime. Build the candidate with
`python3 scripts/build_chromium_copy_worker.py`; use a freshly built JSAPI that
restores the declared helper's execute bit after MiniApp extraction. No run.sh,
user setting or inherited environment enables it; CPU stays direct.

Input checks improve, but **not all page-P95 gates pass**. Keep this opt-in;
similar FPS or a favorable repeat does not establish promotion or physical
scanout acceptance. See [integration and fixture evidence](../tools/CHROMIUM_VISIBILITY_COPY_INTEGRATION_STATUS.md).

When a DMA heap is absent, the explicit worker route can use a bounded cached
Rockchip GEM allocation; other allocation errors still fail closed. Actual
Orange/Y07 four-direction UI checks pass, but the matched Y07 dense tail
regresses, so direct remains default. See [the source-bound cached GEM results](../tools/CHROMIUM_CACHED_GEM_STATUS.md).

### Runtime Variants

`assemble_runtime.py --cpu-tile-raster-trial` is a bounded diagnostic with CPU
2D tiles but unchanged Mali composition/WebGL, not CPU fallback. It requires a
timed GPU diagnostic package and is refused by public release checks. The first
Y07 screen loses throughput; ordinary GPU tiles remain default. See the
[source-bound result and limits](../tools/CHROMIUM_TILE_RASTER_STATUS.md).

For a source/build-bound engine notice bundle, first run
`python3 engine_license_audit.py --metadata-profile licenses/engine-metadata-d309-native-origin.json`
from this directory with fresh `--output` and `--report` destinations. Pass that
output to assembly as `--engine-notices <bundle-directory>`. Assembly validates
before staging and again before publishing; runtime and AMR checks bind the
same original notices, engine and resource pack. Do not copy a different build's
bundle or edit an immutable runtime in place. See the
[actual packaged evidence](../tools/CHROMIUM_ENGINE_NOTICE_STATUS.md).

For new Pen Browser builds the bundle is required. Keep the original build
tree, including thin archives and object files, until the audit completes.
The [link review](../licenses/chromium-linked/review.json) pins the GN catalog,
link graph, third-party compilation units, external notices and exact per-group
output. From the repository root, compare the candidate printed by
`python3 -B scripts/review_link_notices.py <delivery>/intermediates <chromium-src>`
against that file. The input is the [reviewed object map](../docs/licensing/intermediates-3e75a927.md)
and its sibling portable/original-notices. The external originals come from
the same delivery's Rust and Debian copyright inventories and the LGPL 2.0
and GCC runtime exception supplement. Preserve exact bytes.
Review new sources, nested grants and file headers before changing pins;
never regenerate them automatically during packaging. Archive membership
is not evidence that every member survived dead-code elimination. This
check does not replace linker traces, corresponding source or relink tests.

The historical `gpu-private` variant name is not a blanket ban on Mali
redistribution; current development packages still lack independent full-release
and security acceptance, even when their engine and Mali notice checks pass.

MiniApp packaging now defaults to `auto` for a declared GPU runtime and `off`
for `cpu-clean`; `--gpu-mode` remains an explicit launch-default choice.
`package-receipt.json.gpu_mode_source` records `runtime-default` or `explicit`.
Saved database settings still take precedence, and the first-generation
diagnostic override remains separate. Missing/unknown variants are refused
before staging; old immutable archives are not rewritten or default-promoted.

Assembly defaults to `--variant gpu-private`. For the development CPU-clean
candidate, use the same native entry with an explicit variant:

```sh
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative --variant cpu-clean
```

`cpu-clean` excludes Mali, kernel modules, GPU probe/loader helpers and the
disputed experimental MPP plugin. Its packaged capability file overrides an
`auto` GPU preference without changing the saved preference; `required` fails
explicitly. By default it uses software video decoding and an empty private
plugin directory, never system video plugins. Explicit CPU/VPU candidates are
described below; they do not change the software-only default.
Native `gpu-private` assemblies default to **existing system GPU devices only**
unless exact stock development inputs are explicitly selected. The probe itself
never loads modules or sources the WPE module loader. Without a character
`/dev/mali0` and without an admitted stock bundle, auto selects `cpu-unavailable`
(Skia CPU, GPU unavailable); required refuses startup. A probe failure
with an existing device still selects `CPU FALLBACK` under auto. The setting
expresses a preference, not proof of acceleration. Default native GPU packages
omit KOs and `gpu-runtime.sh`; their manifest records
`gpu_kernel_policy=existing-device-only` and `gpu_owner_protocol=native-v1`.

For the measured Orange/Y02 stock-kernel development path, assemble with paired
reset-cohort receipts and their matching source kit, not the old WPE KOs:

```sh
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative \
  --gpu-stage /absolute/path/to/qualified-gpu-stage \
  --stock-gpu-link /absolute/path/to/stock-reset-mali-link \
  --stock-gpu-helper /absolute/path/to/paired-reset-devfreq-helpers \
  --stock-gpu-source /absolute/path/to/source-export/source-kit
```

This validates unchanged source/build receipts, module/note hashes and natural
metadata, the complete source inventory and the pinned `stock-gpu-source.tar.gz`
beside the kit. It stages `pen_gpu_power`, `pen_gpu_platform`, `bifrost_kbase`
and the pinned source manifest; retain the separate matching archive for source
delivery. Its `stock-owned-development-v1` policy additionally checks the
actual board/boot/platform/ownership before normal module syscalls. Y07's stock
driver is always borrowed, not replaced/unloaded. This is not generic5.10.160
compatibility or completed fault/suspend/public-delivery acceptance. Such AMRs
may use ordinary packaging without CDP/capture or a session deadline; CPU-clean
continues to forbid every GPU/KO/owner payload. See the [reset-cohort ownership
report](../tools/CHROMIUM_MALI_RESET_OWNER_STATUS.md) for the current device scope;
the [earlier integration report](../tools/CHROMIUM_NATIVE_GPU_SUPERVISOR_STATUS.md)
remains evidence for its own older cohort.
The [thermal-client follow-up](../tools/CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md)
records the current repaired helper, independently rebuilt normal source kit
and two-device browser evidence; do not mix its helper with an older owner/source binding.

For the sealed normal cohort, historical source inputs are resolved only through
the pinned kit's explicit 84-file map and must also match this repository's
current driver source. Original receipts, module/source hashes and all other
external-input checks remain unchanged; the old repository is not read.
Unsupported historical diagnostic fault cohorts fail before source input opens.
See [standalone build results](../tools/CHROMIUM_STANDALONE_STATUS.md) for the
separate source, artifact and pending-device checkpoints.
The [normal-cohort requalification](../tools/CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md)
records the subsequent retired-power-off repair, separate normal rebuild/source
pins and actual Orange/Y02 four-direction, Home/display and reset checks.
Use its exact artifact bindings; earlier receipts retain their own scope.

Diagnostic fault-cohort browser packages have a separate explicit path:
add `--diagnostic-gpu-owner <sealed-diagnostic-owner-build>` when assembling
with its diagnostic link/helper/source. Ordinary runtime verification continues
to reject that cohort. Use `verify_runtime.py --diagnostic-gpu` and
`build_miniapp.py --diagnostic-gpu --diagnostics --capture --touch --without-log-upload` with the
owned loopback fixture and a 15..600 second deadline. No WPE data import or
startup override is allowed. The corresponding source/owner receipt is not
rewritten to claim browser acceptance. See the [diagnostic runtime report](../tools/CHROMIUM_DIAGNOSTIC_GPU_RUNTIME_STATUS.md)
for sealed artifact paths, controls and the still-unverified fatal-browser gate.
That report is historical; the [repaired fatal-shutdown follow-up](../tools/CHROMIUM_RETIRED_GPU_BROWSER_STATUS.md)
passes the named Orange/Y02 diagnostic cases without promoting diagnostics to
the normal policy or claiming same-session recovery.

An unpublished GPU probe has a20s observation deadline. The native path requests
stop and waits for the actual owner exit plus matching release ACK before CPU
retry or another generation. It never SIGKILLs a pending module operation.
Home requests cancellation but does not turn an unknown kernel operation into
completed cleanup. Old unmarked probe-only rollback helpers keep their legacy
bounded group cleanup; they never load modules. Presented-GPU failures and
unproven cleanup never gain a CPU retry. Content Shell's explicitly legacy
diagnostic path remains separate from production.
`gpu-private` retains scoped Mali/experimental MPP development support.
Neither variant is approved for public distribution: license,
sandbox and full hardware acceptance are still required. See
`tools/CHROMIUM_RUNTIME_DISTRIBUTION_STATUS.md` for evidence and limits.

The independent official-API MPP backend is an explicit private experiment:
`assemble_runtime.py --private --engine pen_browser --platform cooperative
--gpu-stage <qualified-gpu-stage> --direct-mpp <candidate-directory>`. It excludes the disputed plugin and legacy
decoder marker; load failure cannot select that plugin. Browser H.264/WebRTC
first-SKU evidence is in `tools/CHROMIUM_DIRECT_MPP_BROWSER_STATUS.md`;
`tools/CHROMIUM_MPP_TRANSITIONS_STATUS.md` records the later B-frame pause,
seek/EOS/reload scope. `tools/CHROMIUM_MPP_MSE_STATUS.md` records the subsequent
adaptive MSE reinitialization repair and actual RTC low-delay evidence; CPU/VPU
and wider hardware acceptance remain separate gates. See `media/README.md` before using
`python3 chromium/build_direct_mpp.py`. Default runtime selection is unchanged.

Direct MPP also has an explicit **private CPU/VPU experiment**: add
`--mpp-cpu-output` to that assembly command, then build a test AMR with
`--gpu-mode off`. The decoder returns synchronized shared-memory NV12 without
Mali mappings; GPU display mode still uses DMA-BUF. To also exclude Mali and KO
from the package, add `--variant cpu-clean`. This combination requires explicit
`--mpp-cpu-output`; an `auto` GPU preference remains CPU-only without loading
GPU helpers. Only the canonical, verified direct MPP libraries are permitted.
This does not promote the experiment or certify the wider media matrix.
See `tools/CHROMIUM_CPU_VPU_STATUS.md` for real pixel/decode evidence and limits.
The later explicit `--mpp-cpu-cacheable` experiment reduces CPU readback cost in
three first-SKU pairs without changing GPU output. It is still opt-in, not
public/performance-matrix acceptance; see `tools/CHROMIUM_CPU_CACHEABLE_STATUS.md`.

For an isolated native-direction media diagnostic, the rotation collector accepts
`--media-actions --media-native-only`. It runs only local H.264 and generated
receive-only RTC, publishes a `native-only` receipt and cannot certify four
directions. Default media acceptance still runs all four sessions. Failure
diagnostics use the owned retained-frame capture lease, never a firmware
`miniapp_cli capture` fallback. Current Y07 CPU/Mali media results and remaining
volume/IME limits are in `tools/CHROMIUM_Y07_MEDIA_STATUS.md`.
The source fixture directory intentionally does not contain generated MP4s.
Prepare a new external directory before passing `--fixture-directory`:

```sh
python3 chromium/tests/generate_cpu_vpu_fixture.py \
  --output /srv/Pb-build/Pb/fixtures-local-new
cp chromium/tests/fixtures/rotation-seat.html chromium/tests/fixtures/rotation-webgl.js \
  /srv/Pb-build/Pb/fixtures-local-new/
```

Use the newly generated manifest and actual served-file hashes; do not copy an
old HTML fixture with a retained video or claim an absent-video preflight as a
browser failure. `--media-actions` serves HTTP on the host: its package test URL
must use a private LAN address reachable from the pen, not device `127.0.0.1`.
Unlike the device-served capture/input fixtures, it does not configure ADB
reverse forwarding. Verify connectivity before installation; do not weaken
certificate/origin checks to repair a wrong fixture route.
Current49 standard-direct ordinary capture and separate media
evidence are recorded in `tools/CHROMIUM_CURRENT49_STANDARD_STATUS.md`.
The bounded native source/scene trace in `tools/CHROMIUM_SOURCE_SCENE_STATUS.md`
records geometry and synchronization presence without reading or retaining
client buffers. Its first-three-commit samples do not certify scrolling-wide
DMA-BUF layout, source completion or direct-scanout eligibility.
The later `tools/CHROMIUM_SOURCE_LAYOUT_STATUS.md` uses pinned DMA-BUF headers
and time buckets to observe actual format/modifier/opaque regions during the
gesture train. Unspecified modifiers remain unknown, not implicitly LINEAR;
the generator/SDK input binding is rechecked before runtime assembly.
The explicit `--y07-volume-actions` additionally requires measured Y07 and
native-only media. It tests public control-center decrease/restore, live owned
AudioService/PCM and native input blocking; unknown firmware/original slider
state is refused. It is not a generic volume API or acoustic test. See
`tools/CHROMIUM_Y07_VOLUME_STATUS.md` before reusing its measured coordinates.

For a distinct **independent remote sender** test, add
`--remote-media-host /opt/google/chrome/chrome` to the explicit rotation
`--media-actions` command. The allowlisted fixture directory must contain
`rotation-seat.html`, `rotation-webgl.js`, `remote-rtc-seat.html` and the sealed
`test-720p30.mp4`. This replaces the two local/loopback workloads with one
receive-only 720p H.264/Opus/DataChannel workload per direction; it cannot be
combined with the volume action. An owned headless host Chrome uses a temporary
profile and loopback CDP port, then exits with the controller. Bounded in-memory
Trickle ICE signaling invalidates the prior session on every new workload.
No camera or microphone is acquired on either side. The host encodes a file
video track and generated tone, not a page-local Peer on the pen. The separate
`remote_rtc_host_trial.py --chrome ... --fixtures ... --output ...` checks the
fixture on the host only and is never hardware acceptance. See
`tools/CHROMIUM_Y07_MEDIA_STATUS.md` for actual device results and limits.

The separate `--remote-send-actions --media-native-only --media-actions` mode,
with the same explicit `--remote-media-host`, reverses this relationship for
measured X7 CPU testing. Pen Browser sends generated640x480 H264/Opus and data
to an owned computer receiver; no physical camera/microphone is acquired.
Native encoder output, MPP FD/library ownership and decoded dynamic ordinals
are all required. See `tools/CHROMIUM_INDEPENDENT_SEND_STATUS.md` for artifacts,
native HEVC-encode rejection, source-bound host tests and unaccepted scopes.

The explicit CPU/VPU profile also has a context-free RTC decoder factory;
receive-only H.264/DataChannel evidence and the separate unresolved audio-output
gate are in `tools/CHROMIUM_CPU_RTC_STATUS.md`. A GPU-named process still hosts
VPU decoding; this is not Mali composition or a claim of full CPU media parity.

The same explicit CPU/VPU candidate has bounded adaptive MediaSource, decoded
header/timestamp and ten-cycle release evidence in
`tools/CHROMIUM_CPU_MSE_STATUS.md`. This does not promote the default video
backend, other-SKU/direction coverage or public delivery.

Native audio uses the firmware `default` PCM (including its volume/effects
chain), with 960 output frames to avoid the first SKU's rejected 48kHz/85.333ms
negotiation. The native supervisor accepts `CHROMIUM_AUDIO_BUFFER_FRAMES=0` for
upstream sizing or a bounded `1..8192` diagnostic override. This is not a
MiniApp settings option. See `tools/CHROMIUM_NATIVE_MEDIA_STATUS.md` for actual
CPU H264/Opus/DataChannel evidence and the separate MPP/system-volume gates.

For native ALSA/default playback, the existing Chromium mixer now shares one
physical output even without capture listeners. Diagnostic
`CHROMIUM_AUDIO_MIXER=upstream` restores upstream selection. Real module tests,
two-sink RTC and system-volume/control evidence (not acoustic measurement) are
in `tools/CHROMIUM_AUDIO_MIXER_STATUS.md`; no firmware configuration is edited.

The subsequent exact-build Mali/MPP/mixer and four-direction UI/WebGL/global-IME
regression is recorded in `tools/CHROMIUM_GPU_FINAL_REGRESSION_STATUS.md`.
It verifies scoped mappings and DMA-BUF output, not second-SKU, textarea,
four-direction media or full performance acceptance.

The subsequent CPU/GPU four-direction local H.264/RTC suites, playback-to-rotation
IPC repair and identified mapping observations are recorded in
`tools/CHROMIUM_ROTATED_MEDIA_STATUS.md`. Earlier failed GPU receipts remain
failed; a later same-AMR trial passes the first-SKU functional gate, not the
longer/performance or second-SKU matrix.

Current-engine CPU/Mali sampling controls and their still-unmet presentation
tail gate are in `tools/CHROMIUM_NATIVE_PERFORMANCE_STATUS.md`. The explicit
`--performance-sampling paired --rounds 6` collector mode is diagnostic only;
it changes neither engine refresh nor production memory settings.
`tools/CHROMIUM_DENSE_PERFORMANCE_STATUS.md` describes the opt-in dense workload,
native/portrait matched comparisons and stopped-frame image-color checks. Use
the rotation collector's `--performance-actions --performance-heavy` only with
an explicitly matching local fixture package and fresh isolated test data.
For bounded native timing, pass `--performance-sampling edges` and
`--performance-trace` with a 20-second workload. Optional
`--performance-chromium-trace` exports a capped private Perfetto protobuf for
host analysis; diagnostic timings are not untraced performance acceptance.
Current native timing also records bounded input-gate spans on the same
monotonic clock. The512-entry buffer is enabled only by explicit trace start,
exports after stop, and fails analysis on missing/partial/overflowed records;
older platforms return no gate evidence, not zero overhead. No permission or
visibility decision is bypassed. The actual Y07 cost and correlation limits
are in `tools/CHROMIUM_Y07_PACING_STATUS.md`; this diagnostic is not a pacing fix.
`tools/CHROMIUM_IDLE_GATE_STATUS.md` records the subsequent idle-only read
elision and authority regressions. A complete trace with explicit idle-skip
counts can validly contain no full checks; missing metadata cannot. Native
evdev and gesture-expiry authority checks remain mandatory, and the absolute
presentation-tail target remains unmet.
Task-timing traces alone now use16MiB (other pipeline modes8MiB), within the
unchanged32MiB stream cap; loss is still fatal. The same progress oracle runs
before and after capture. The rejected external-BeginFrame prototype and its
duplicate-clock/ACK evidence are recorded in `tools/CHROMIUM_Y07_PACING_STATUS.md`;
retired prototype runtimes cannot be repackaged, even as timed diagnostics.
The opt-in trace includes upstream Viz batch posted/ready/started timestamps,
separating resource dependencies from runnable wait and earlier batch execution.
Default raster-worker policy remains two after the three-worker screen failed
to improve pacing; no unsupported Linux DrDc feature is enabled.
The experimental native GPU supervisor now enables GPU tile rasterization;
CPU and startup fallback do not. `tools/CHROMIUM_GPU_RASTER_STATUS.md` records
actual GPU command evidence, untraced native/portrait comparisons and four-way
H.264/RTC checks. The KMS tail and remaining game/UI/second-SKU gates are not
declared fixed or accepted.
`tools/CHROMIUM_WEBGL_RASTER_STATUS.md` adds a separate opt-in mixed WebGL/Canvas2D
screen (`--performance-webgl`), with three warm rounds per direction/policy and
post-timing GPU/retained-scanout checks. It is not actual-game acceptance.

For same-configuration revision acceptance, `tests/compare_native_performance.py`
requires both sealed AMRs, package receipts and completed native/portrait
three-round receipts. It verifies actual engine/manifest hashes, matching
non-engine inputs and served fixture hashes, then recomputes KMS and memory
metrics from raw samples. Traced, incomplete or restarted-process windows fail;
PSS+SwapPss is summed at the same timestamp, not from independent peaks.

Keep canonical runtimes, SDKs, rollback AMRs and measurement receipts when
freeing space. Generated package asset/library trees are disposable only after
their complete contents match the retained, receipt-verified AMR. Old diagnostic
work directories may contain unique source experiments or evidence: archive and
compare them before removal rather than deleting every directory named cache.

New cooperative Pen Browser runtimes default to `--capture-policy system-ask`.
The supervisor discovers a unique admitted RK3562 ISP/PDM source through
read-only metadata queries; discovery is not permission. Camera/microphone
requests still require native per-document consent, physical activation and a
fresh foreground session. Unknown or ambiguous sources stay unavailable; screen
capture stays denied. This currently accepts one bounded X7 CPU capture scope,
not universal cameras, GPU capture or public release. See
`tools/CHROMIUM_SYSTEM_CAPTURE_STATUS.md` for exact artifacts and real ordinary
no-debug results. `--capture-policy deny` (and older marker-absent runtimes)
retains the prior ordinary early-denial policy and timed diagnostic provisioning;
`tools/CHROMIUM_CAPTURE_POLICY_STATUS.md` preserves that historical evidence.

```sh
CHROMIUM_ENGINE=pen_browser JOBS=6 bash scripts/build_chromium_pen.sh
bash scripts/build_chromium_platform.sh
bash scripts/build_jsapi_remote.sh
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative \
  --gpu-stage /absolute/path/to/qualified-gpu-stage
python3 chromium/build_miniapp.py --runtime '/srv/Pb-build/Pb/runtimes/<version>' \
  --capture --without-log-upload
```

For isolated backend experiments, set `CHROMIUM_PLATFORM_OUTPUT` to the same
directory for platform build and runtime assembly. Assembly validates that
stage's manifest and copies that exact module; it never falls back to a stale
default stage. Omitted or empty values retain the normal `platform-stage` path.

Engine assembly also requires `logs/engine-build.json` from a completed owned
build. It binds the actual engine bytes to source-patch, embedder, production
dependency, GN configuration, Ninja graph and stage-receipt hashes; source verification alone cannot certify
an older binary. Preserve old receipts/runtimes rather than hand-editing them.
Pinned dependency changes have their own series, rather than patches applied
through a Chromium gitlink. Source verification checks the exact dependency
HEAD/gitlink and replay too; see
[WebRTC payload-retention repair](dependency-patches/webrtc/README.md).
Explicit native allocation diagnostics and their still-failed long-run evidence
are documented in [the native sampling report](../tools/CHROMIUM_CAPTURE_NATIVE_SAMPLING_STATUS.md).
The optional rebuilt `--wayland-frame-clock monotonic-v1` experiment is admitted
only for source-bound, timed GPU diagnostics; it is not a new default or an
ordinary package option. The retired boolean prototype remains rejected. See
[clock repair and device evidence](../tools/CHROMIUM_WAYLAND_CLOCK_STATUS.md).
For the explicit20-second native/Chromium diagnostic, add
`--performance-main-frame-trace` to `miniapp_rotation_trial.py` to record the
upstream benchmark main/impl-frame events. `analyze_main_frame_trace.py` requires
patch0400's exact64-bit trace fields; it rejects old truncated IDs instead of
matching by time. It reports drawn/aborted cohorts separately and does not grant
performance admission. See [renderer evidence](../tools/CHROMIUM_MAIN_FRAME_STATUS.md).
The cooperative backend now uses guarded monotonic CRTC sequence timestamps
when supported, with same-domain software fallback and fractional nominal-mode
metadata. It does not modeset or claim HW_COMPLETION from a sequence query.
See [clock regression and fallback scope](../tools/CHROMIUM_PRESENTATION_CLOCK_STATUS.md);
the absolute pacing gate remains open despite the metadata correction.

`CHROMIUM_CAPTURE_TESTS=1` additionally builds separate native camera discovery
and streaming test executables. They are not packaged and do not themselves
enable a webcam. System capture is selected by the sealed runtime policy above,
not by a diagnostic executable or a user-data device-path file. See
`tools/CHROMIUM_CAMERA_DISCOVERY_STATUS.md` and
`tools/CHROMIUM_CAMERA_STREAM_STATUS.md` for their separate acceptance scopes.

Use the Python environment containing `pyelftools`. The package builder verifies
all archived runtime hashes and writes appId **8001237796221269** into an isolated
stage under `/srv/Pb-build/Pb/packages/`; it never replaces another app's outputs.
Saved database GPU preference now takes precedence over the launch default and
repairs `gpu-mode`. For an explicit CPU-only diagnostic run,
use `--diagnostics --gpu-startup-override off`; the override is not persisted and
does not suppress subsequent GPU/Profile restart choices. See
`tools/CHROMIUM_SETTINGS_PARITY_STATUS.md` for actual settings and Home evidence.
Home now uses a session/generation-bound native control pipe before group cleanup;
browser save/flush failure returns 76 instead of a successful controlled restart.
See `tools/CHROMIUM_ORDERLY_SHUTDOWN_STATUS.md` for immediate Cookie/LocalStorage
re-entry tests, timeouts and durability limits. The control channel has no idle poll.
Pending Profile writes and the final save share a shutdown-only lock budget;
see `tools/CHROMIUM_PROFILE_HOME_SHUTDOWN_STATUS.md` for blocked-Home failure,
rollback and early-release evidence. Ordinary SQLite lock tolerance is unchanged.
`tools/CHROMIUM_PORTRAIT_CHROME_STATUS.md` records physical portrait Tabs/menu/
theme/language checks, the native blank-area dismiss-layer repair, and readable
renderer rows. The optional rotation collector `--chrome-actions` requires a
fresh isolated app and a local Home fixture; it never imports WPE data.
The first-generation integration package was private, CPU-first and
input-disabled. Those bring-up defaults are not the current GPU-primary goal;
use the selected package's verified capabilities and current acceptance matrix.
Ordinary native sessions have no lifetime deadline and require the spawn helper's
parent-death guard. `--capture` enables only an owned-plane capture lease, not CDP.
Capture/diagnostic builds default to a 600-second deadline; use
`--diagnostic-timeout-seconds 15..3600` to bound a trial, or explicit `0` for a
host-supervised long run. Timeout exits orderly with code 124 and reason
`diagnostic_timeout`, not Home or OOM. First-frame and shutdown guards remain.
Rebuild runtime and JSAPI together; the `session-policy` marker rejects old runtimes.
Diagnostic integration artifacts are not public release candidates or proof of
completed input/GPU/security acceptance.
For `tests/miniapp_session_trial.py`, pass `--capture-tool <qualified-pen-drm-capture>`.
The collector binds its ELF hash to the sealed AMR platform manifest before
device mutation and verifies it again after transfer; an unmatched default
staging tool is rejected rather than silently used.
Packages use independent Chromium state; startup does not discover or import
another app's database, Cookie keys or site storage. Preserve existing data;
missing/corrupt/orphaned Chromium state is not permission to reset it silently.
See `tools/CHROMIUM_NATIVE_SESSION_STATUS.md` for evidence and remaining gates.
After assembly, run `python3 chromium/tests/test_runtime_launcher.py <runtime>`
in the same Python environment to verify that missing native executables,
extra shell launchers and diagnostic launcher metadata are rejected.

As of 2026-10-09, the user has approved no-sandbox **development** while kernel
security work is deferred. Use the explicit runtime acknowledgements below;
`platform/collect_preflight.py --development-no-sandbox` allows development
past the kernel gate, not production release. DRM, lifecycle, license and
data-isolation requirements are unchanged. See `PRODUCTION_ROLLOUT.md`.

## Source And Build

- `sources.json` pins Chromium M150, Rockchip patch provenance and media inputs.
- `patches/series` is the only Chromium patch source. `verify_source.py` replays
  it in a separate index and checks the working tree before building.
- `dependency-patches/` adds libv4l plugin mmap support and a bundle-owned plugin
  directory. No `/usr/lib64/libv4l2.so` runtime fallback is used.
- Build data stays in `/srv/Pb-build/Pb`, not the nearly full `/home`.
- Work root is `/srv/Pb-build`. The external SDK is selected by
  `CHROMIUM_SDK_ROOT` (default `/srv/Pb-build/sdk`); generated outputs by
  `CHROMIUM_PEN_ROOT` (default `/srv/Pb-build/Pb`).
- `CHROMIUM_BUILD_ROOT` defaults to `/srv/Pb-build/host` for host
  tools/caches; `CHROMIUM_DEPS_MANIFEST` selects the gclient revision receipt.
  `CHROMIUM_NATIVE_BUILD_ROOT` separately defaults to `$CHROMIUM_PEN_ROOT/build`
  for native JSAPI/GPU helpers; it does not redirect the host tool cache.
  Prepare the SDK, pinned `CHROMIUM_SOURCE` worktree, Weston headers/baseline
  and media inputs separately. Neither this repository nor an old runtime tree
  substitutes for verified external inputs.
- `args.gn` enables V4L2/plugin decoding and disables AV1 hardware advertising.
  It disables development DCHECK/EXPENSIVE_DCHECK and unwind tables, following
  Chromium's release configuration options. CHECK and buffer safety stay enabled.
  ThinLTO/PGO remain separate follow-up optimizations, not silently assumed.
  Vulkan, its validation layers and SwiftShader are disabled for this GLES DDK.
  Dawn's GLES compatibility backend remains; full Vulkan WebGPU is not promised.

```sh
# Use an isolated Python environment; do not replace host Python packages.
export CHROMIUM_SDK_ROOT=/srv/Pb-build/sdk
export CHROMIUM_PEN_ROOT=/srv/Pb-build/Pb
python3 -m venv /srv/Pb-build/host/venv
. /srv/Pb-build/host/venv/bin/activate
pip install -r chromium/requirements.txt
python3 chromium/import_patches.py  # once, on the clean pinned source
python3 chromium/export_local_patch.py  # maintainers only, after reviewed edits
CHROMIUM_ENGINE=pen_browser bash scripts/build_chromium_pen.sh
npm run build:test-host  # required host archives for the full regression suite
bash scripts/build_chromium_platform.sh
bash chromium/build_media.sh
python3 chromium/tests/test_media_sources.py
python3 chromium/tests/test_gbm_link_scope.py
python3 chromium/tests/test_watch_session.py
python3 chromium/tests/test_stop_group.py
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative --variant cpu-clean
python3 chromium/verify_runtime.py /srv/Pb-build/Pb/runtimes/<version>
```

GPU assembly instead requires `--gpu-stage /absolute/path/to/qualified-gpu-stage`
and `--variant gpu-private`. Build/stage the helpers with `npm run build:gpu-helpers`
and `npm run stage:gpu` using isolated outputs. The stage uses
`libpen-mali-gbm-compat.so` and `pen-gpu-probe`, the pinned unmodified Mali
userspace driver, and its original notices. Explicit selection is not admission:
source bindings, ABI, licensing, ownership and runtime verification must pass.
Never silently fall back to a repository asset tree or unqualified legacy KO.

The private cooperative GPU assembler has an explicit `--wayland-sync-file`
experiment for Weston's legacy acquire/release protocol. It is off by default,
rejected for CPU packages, and not a frame-pacing or release promotion. See
[`CHROMIUM_SYNC_FILE_STATUS.md`](../tools/CHROMIUM_SYNC_FILE_STATUS.md) for
ownership tests, same-engine Y07 results and the remaining startup/media gates.

Do not run another Ninja in the same output directory. Preserve sparse-index
flags when replaying patches; raw `read-tree` plus a whole-tree diff can trigger
huge lazy downloads of intentionally excluded Blink web test data.

## Hardware Acceptance

Initial target: RK3562 X7, aarch64, kernel 5.10.160, business panel 960x266.
Weston is a temporary DRM compositor, not the final MiniApp hole integration.
`runtime/pen-shell.c` accepts bounded panel/content coordinates; it must not
derive page aspect ratio from the 480x960 DRM transport envelope.

Mali initialization requires vendor symbols to be globally visible to the
preloaded GBM compatibility shim when Weston loads its backend with RTLD_LOCAL.
The shim source is `chromium/gpu/mali-gbm-compat.c`; its runtime library is
`libpen-mali-gbm-compat.so`. Do not duplicate it in another engine tree.
Validate `SystemInfo.getInfo.gpu.featureStatus.gpu_compositing=enabled` after
navigation; a WebGL renderer string alone does not prove page GPU composition.

MPP acceptance needs all three: native decode, libv4l-rkmpp plugin operation,
and browser Media/decoder evidence. Do not claim browser hardware decode from
the library's presence or its static codec support table. Start with local H.264
up to 1080p; do not advertise AV1/4K/other codecs without device tests.

Tests must be bounded and close owned Chromium/Weston processes and GPU modules
afterward. Never overwrite libraries mapped by an active process. Root/no-sandbox
test mode is not a safe daily browser. Native Pen Browser keeps MiniApp running;
its UI, input and hole integration have partial first-SKU evidence, not complete
adaptation acceptance. Do not consume cloud-game minutes for codec acceptance.

### Content Shell Diagnostics Only

The following shell entry is not the Pen Browser startup path and must not be
used for MiniApp integration. Old Content Shell baselines require explicit
`--engine content_shell --platform exclusive` assembly. Their `runtime/run.sh` requires
`CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1`; if MiniApp is running it also requires
`CHROMIUM_PAUSE_MINIAPP=1`. Default timeout is 120 seconds (maximum 600).
`CHROMIUM_GPU_MODE=auto|off|required` controls startup GPU selection.
`CHROMIUM_MPP_MODE=auto|off` permits comparison with software decode. This first
profile enables MPP with Mali; CPU-only VPU import is not yet accepted.

Generate local media with `bash chromium/tests/generate_media.sh`. Deploy it
outside the immutable runtime and open its `file://` page, or serve it over a
controlled local HTTP endpoint. Forward device port 9222 to host 19222, then
use `tests/collect_media.py --url <test-page> --output <evidence.json>` from a
Python environment containing `websocket-client`. It records CDP Media events,
actual decoded frame progression and post-navigation GPU status. Confirm MPP
activity from the owned GPU process/plugin logs as well; a platform decoder
label alone is insufficient. Remove the forwarding and terminate the bounded
trial after acceptance. Test pages must not enter release AMRs.

`tests/collect_site.py` performs a read-only live-site probe with isolated
runtime PID filtering, PSS/SwapPss samples, Media evidence and screenshots.
It does not click cards or start media. A timed-out probe is saved explicitly,
not treated as successful playback or conclusive proof of a permanent freeze.
Use a fresh private output path; live recommendations and UA differences
prevent treating single runs as controlled engine benchmarks.

For memory research, add `--heap-stats` to collect V8, DOM, Performance and
process-role counters without repeated `innerText` layout queries. Network
inspection is now disabled by default: desktop CDP otherwise permits 200MB
of response-body retention. `--network-buffer-mb=1..10` enables explicitly
bounded network inspection. `--gc-once` is a diagnostic intervention, never
a production memory policy; its result/timeout is recorded separately.
`tests/collect_allocations.py` records bounded MemoryInfra allocator dumps
(32MiB trace cap, capped network retention), not a full JS heap snapshot.
Do not sum allocator parents/children or treat allocator size as PSS.

## Experimental Memory Policy

The user-approved low-memory batch is tracked in
`tools/CHROMIUM_LOW_MEMORY_STATUS.md`. It does not certify release.

- `CHROMIUM_PEN_MEMORY_POLICY=auto|balanced|baseline` maps to the native switch.
  Auto only enables balanced on real RAM <=1536MiB with an accepted package
  manifest; experimental packages remain `accepted=false`. Baseline restores
  upstream parking/pressure behavior and compiler caps 4/2.
- `CHROMIUM_PEN_COMPILER_PROFILE=auto|4-2|2-1|1-1` is a diagnostic A/B choice.
  Baseline ignores the selected override. Balanced uses explicit choices, or
  the accepted manifest profile for auto; no heap cap or jitless is added.
- `CHROMIUM_PEN_PRESSURE_POLICY=on|off` isolates pressure experiments. Baseline
  forces off. Balanced/on adds one evaluator owned by the existing monitor;
  polling is off the UI sequence and weak replies cannot outlive the evaluator.
- Foreground source parking starts no earlier than 10s, with 2s quiet/aging
  gates. Native input/loading/media/fullscreen/pointer lock and coalesced
  rendering activity protect all related/OOPIF renderers. One compression per
  renderer; locked sources are retained, and foreground parking stays in RAM.
- The session-owned `hal-screen` keeper uses the stock API, not cpufreq writes.
  Tests record CPU frequency; an inactive 408MHz run is not comparable to an
  active 1416MHz run. Keeper exit is bound to PID birth and zombie detection.
- New package directories bind both engine and launcher hashes; changing a
  helper cannot silently reuse a previous immutable runtime.

`CHROMIUM_NATIVE_TESTS=1 bash scripts/build_chromium_pen.sh` builds focused
Blink parking and pressure evaluator tests. `npm test` also compiles the actual
policy header reconstructed from the delivered series under ASan/UBSan.
`tests/run_memory_matrix.py` runs sequential three-repeat scroll/compile/WebGL
groups; its report is not permission to change manifest acceptance. MemoryInfra
OOPIF diagnostics are separate from performance samples and capped at 32MiB.

The single-SKU results are in `tools/CHROMIUM_LOW_MEMORY_RESULTS_20261009.md`:
the source-heavy fixture saves about 13% stable PSS without swap, but live Douyin
does not establish the 10% heavy-page goal. Compiler caps remain 4/2 and auto
remains baseline. `--workload webrtc` uses an owned canvas loopback (no device
capture); `--workload media` uses the local four-second H264 fixture under
`/srv/Pb-build/Pb/fixtures`. These bounded regressions are not external
WebRTC/cloud-game or uninterrupted media-performance acceptance.

## Independent Pen Browser Bring-Up

Current ordinary CPU-clean/private-Mali packages, without CDP, DRM capture,
test URL or diagnostic deadline, are pinned with their source/receipt manifest in
[`CHROMIUM_ORDINARY_PACKAGE_STATUS.md`](../tools/CHROMIUM_ORDINARY_PACKAGE_STATUS.md).
The native renderer-authority implementation is described in
[`CHROMIUM_RENDERER_AUTHORITY_STATUS.md`](../tools/CHROMIUM_RENDERER_AUTHORITY_STATUS.md).
These first-SKU launcher/IME/power/reentry checks do not constitute full feature,
performance, second-SKU or public-security acceptance of the standalone tree.

```sh
CHROMIUM_ENGINE=pen_browser bash scripts/build_chromium_pen.sh
python3 chromium/assemble_runtime.py --private --engine pen_browser --platform cooperative --variant cpu-clean
```

The production target is independent of Content Shell, with an explicit
`embedder/overlay.json` and a dependency gate. Its Views implementation includes
the native TextInputClient bridge, toolbar/Tabs, paged overflow, grouped settings,
theme/language, Profile/history/bookmarks/privacy panels and independent SQLite
storage. Implemented controls are not automatically hardware accepted. The complete
Profile/IME/platform/performance migration is still undergoing acceptance. Build and assembly
share a lock; modified or foreign staged inputs are preserved, not overwritten.
The old diagnostic target remains separately available through
`CHROMIUM_NATIVE_TESTS=1 bash scripts/build_chromium_pen.sh`.

`CHROMIUM_PEN_GPU_LIBRARY_SCOPE=global|scoped` selects an explicit experiment;
native Pen Browser defaults to scoped; legacy Content Shell defaults to global.
Scoped uses a GPU-only exec wrapper and independent
Weston environment while browser/renderers/zygotes/services use neutral GBM.
The existing no-sandbox lab runner additionally disables only the GPU sandbox
to avoid zygote bypassing the wrapper; this is not a production sandbox fix.
`tests/collect_gpu_scope.py` checks live owned mappings, not just arguments.
Pen Browser's loopback debugger requires `CHROMIUM_PEN_DIAGNOSTICS=1`;
`CHROMIUM_PEN_HIDE_TOOLBAR=1` is a diagnostic comparison option.

New Cookie storage uses Chromium's OSCryptAsync and a private per-Profile
random key file; malformed keys fail closed. No other app's cookies/data are imported.
See `tools/CHROMIUM_PRODUCTION_EMBEDDER_STATUS.md` for evidence and remaining
UI, cooperative output, IME, lifecycle and migration gates. Do not install
this standalone lab runtime as a completed MiniApp replacement.

`--pen-workdir` uses the supervisor's private directory for MiniApp keyboard
requests and terminal acknowledgements. Web edits use Chromium native focus
routing, not DOM value injection. Current CPU/global and cross-site protocol
evidence, bounds and unresolved backend/lifecycle gates are recorded in
`tools/CHROMIUM_NATIVE_IME_STATUS.md`.
`tools/CHROMIUM_IME_PREVIEW_CANCEL_STATUS.md` records the observed incremental
Cancel behavior and an explicit keep/restore diagnostic contract; it does not
change production keyboard semantics or accept real textarea firmware.

Browser state is separate under `<pen-workdir>/chromium`; persistent site data
and Cookie keys are isolated under `profiles/p<id>/site-data`. There is no
WPE database discovery, import option or automatic data migration. Historical
import-era SQLite fault, initialization, Tabs and lifecycle evidence remains in
`tools/CHROMIUM_WPE_IMPORT_STATUS.md`, not as a supported user workflow.
See `tools/CHROMIUM_BROWSER_DATA_UI_STATUS.md` for versioned native UI evidence
and the settings/Profile/platform gates, not current import instructions.
`tools/CHROMIUM_HISTORY_NAVIGATION_STATUS.md` records the later real about/file
history-target corruption repair and the bounded native library regression;
visit counts alone do not establish title integrity.
Later settings/exit protocol implementation and its bounded CPU device evidence
are recorded in `tools/CHROMIUM_CHROME_SETTINGS_STATUS.md`; GPU/Profile/rotation
and final MiniApp acceptance remain separate gates.

## Explicit Input Copy Experiment

The [readiness-driven input experiment](../tools/CHROMIUM_ASYNC_INPUT_STATUS.md)
uses one bounded copy job with Wayland fd/deadline callbacks and completion-time
foreground checks. It remains explicit, not the direct-reader default or an
accepted latency/performance preset. Build into a new isolated
`CHROMIUM_PLATFORM_OUTPUT` and pass that same directory to assembly; a stale
default stage is not a valid substitute. `--visibility-copy` still requires the
source-verified worker candidate. Only the RGA wait is asynchronous; synchronous
mapping, cache synchronization and alpha scanning remain measurable costs.

Historical cross-engine measurements remain in the dated Chromium status
reports, with their original hashes and limitations. They are not a standalone
build dependency or current acceptance workflow. JS update/RAF timing is not
physical scanout FPS; retain fresh trial outputs and negative results, and keep
raw reports/screenshots private outside Git.

## Native H264 Encoder Candidate

The production Pen Browser can explicitly package the independently built
official-API MPP encoder with `assemble_runtime.py --mpp-encoder <sealed-candidate>`
alongside `--direct-mpp`. The marker, library, source identity and runtime
capability must agree; it is not enabled merely because a library exists.
Encoding works without a GL context in the CPU/VPU configuration. No test
executable or diagnostic page enters the runtime.

See [native browser acceptance](../tools/CHROMIUM_NATIVE_VEA_STATUS.md) for Y07
WebCodecs, physical-camera H264 recording and local WebRTC sender evidence in
CPU/VPU and Mali modes, failed cases and remaining device/public-release gates. Native
HEVC decoding tests do not establish browser HEVC support or HEVC encoding.

The subsequent [recorder lifecycle fix](../tools/CHROMIUM_RECORDER_FINALIZATION_STATUS.md)
handles native source-end without a page `recorder.stop()` workaround, including
paused recording. Its device scope and remaining capture gates are explicit.

The [real-capture GPU-loss regression and encoder repair](../tools/CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md)
cover one owned GPU-service replacement during live Y07 H264 RTC. Native MPP
encoding and decoding resume without replacing the page, peers or source tracks;
the earlier software-fallback baseline remains recorded separately. This is a
finite same-browser diagnostic, not universal GPU/driver recovery or sustained
remote-call acceptance.

The separate [ordinary Y07 GPU sender](../tools/CHROMIUM_REAL_SOURCE_SEND_STATUS.md#y07-ordinary-gpu-follow-up-2026-10-24)
uses real camera/PDM, native consent/Stop and a fresh host Chrome receiver with
H264/Opus/DataChannel checks. Pen CDP is disabled; only the owned host has it.
This short native-direction path is not long-call, post-fault or physical
camera/acoustic quality acceptance.

## HEVC Main8 Candidate

HEVC Main8 browser decoding is a separate opt-in private experiment:
add `--mpp-hevc` to direct-MPP runtime assembly. CPU/Mali WebCodecs, ordinary MP4
and MSE evidence, CPU capability-cache repair and remaining RTC/device gates are
in [HEVC browser status](../tools/CHROMIUM_HEVC_BROWSER_STATUS.md). This does not
enable HEVC encoding, Main10 or public release.

The [independent HEVC WebRTC test](../tools/CHROMIUM_HEVC_RTC_STATUS.md) uses a
privately extracted native host sender, real ICE/Opus/SCTP and decoded-pixel
checks on Y07 CPU/Mali. Standard AV playback passes; WebAudio-only remote
reception remains a recorded failure. Host smoke, packet counts and same-browser
loopback are not substitutes for device acceptance.

The later [HEVC display-order fix](../tools/CHROMIUM_HEVC_POC_STATUS.md) separates
latency hints from MPP decode-order output and legitimate reorder-tail waiting.
Its X7 CPU/VPU B-frame/seek/pause/source-replacement and independent RTC evidence
is separate from pending Mali, second-SKU and long-session acceptance.

## Strict Resource Observations

Ten-cycle MSE diagnostics automatically build and verify the read-only native
proc-FD observer in `tools/diagnostics/pen_proc_fd_snapshot.c`. Both decoder-node
and complete-census checks use it; it is not shipped in the AMR. It checks the
exact live process birth/executable, rejects unresolved entries and bounds churn
retries without stopping the browser. A complete scan is explicitly non-atomic;
named DMA-BUF descriptors are not unique allocations or total GPU memory.

Run `python3 chromium/tests/test_native_fd_snapshot.py` for the actual host
ASan/UBSan/CLI and actor-boundary tests. ARM64 device trials still require the
normal architecture, unused current-app data, explicit GPU and finite-fixture guards.
Do not suppress a failed read, accept partial counts or reuse this result as a
performance/physical-scanout claim. Current Y07 evidence and failure history:
[native MPP resource cycles](../tools/CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md).

## Generated Cache Cleanup

After each batch, close owned device/host resources and clean redundant generated
copies. Use an absolute stage path and a new receipt filename:

```sh
python3 chromium/prune_package_staging.py \
  --package /srv/Pb-build/Pb/packages/miniapp-ID \
  --receipt /srv/Pb-build/Pb/diagnostics/cache-new.json
```

This is a dry run; add `--apply` only to remove expanded
runtime trees after they match every sealed AMR member. Add `--native-libs` to
also check and remove the generated `libs/` and `.falcon_/libs/` copies against
the archive and its JSAPI digest. This never removes the canonical JSAPI build
output or the sealed AMR. Missing/mismatched native metadata refuses the entire
package cleanup before deletion. It refuses changed files,
links, foreign app IDs and a busy build lock. Keep sealed AMRs/receipts, source,
SDKs, canonical runtimes, rollback files and user data. Never sweep the whole
build root or remove a running build's output to free space.

## Licenses And Publication

Original licenses are retained under `licenses/`. MPP is Apache-2.0/MIT;
libv4l-utils is LGPL. libv4l-rkmpp's COPYING says LGPL-2.1 while some source
headers say GPL-2.0-or-later: preserve both and block public binary delivery
until clarified. The recipe's license label does not override source headers.

`npm run build:media` builds the two V4L libraries used by CPU and direct-MPP
runtimes. `npm run build:media -- --legacy-rkmpp` additionally builds the
private-only plugin and its pinned MPP revision; direct-MPP builds do not read
those plugin inputs. The media builder verifies the Debian source archive and
patches, installs into a private `DESTDIR`, and seals the target ELF files and
input hashes under `$CHROMIUM_PEN_ROOT/media-stage/`. The assembler uses the
matching recipe directory by default, or an explicit `--media-stage` with the
same verified inputs. It never reads the retired shared media stage. Assembly
and packaging reject retired provenance and nonportable ELF loader paths;
archived packages and receipts are not modified. Tests/fixtures are not shipped
in the runtime.

The pinned Mali replacement permits conditional redistribution with its EULA
and notices. GPU is the primary development/release target, not inherently
local-only. Distributed kernel/modules require matching GPL source delivery;
exact provenance, dependency and public-security gates still apply. Current
development commands do not approve legacy private artifacts for publication.
See [the current policy](../tools/CHROMIUM_GPU_PRIMARY_GOAL.md). Existing external
rollback artifacts retain their original source and license scope.

Matching GPU kernel source patches/configs and reproduction scripts are now
public in the [source companion](https://github.com/ls-jl/WPE4YDPv2/tree/source/g17-managed-20261020).
Its official-base cold rebuild reproduces the candidate kernel/module bytes;
it does not authorize stock-kernel loading or public binary release. See
[the scoped evidence](../tools/CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md).

## Emoji Font Input

Pen Browser CPU and GPU runtime assembly both require the pinned Debian
`fonts-noto-color-emoji_2.042-1_all.deb`. Place the unmodified package from a
trusted signed APT repository in `CHROMIUM_DOWNLOADS_ROOT` (default:
`/srv/Pb-build/downloads`), or pass its absolute path via
`--emoji-font-deb`. Assembly verifies the package, font, and upstream
copyright notice hashes; it never uses an arbitrary host font. The runtime
includes the original SIL OFL notice. Verify the entire picker repertoire with
host HarfBuzz using `python3 chromium/tests/check_emoji_font.py <package>`.
