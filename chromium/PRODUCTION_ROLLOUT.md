# Chromium Production Rollout

Identity note (2026-11-22): current app ID is `8001237796221269`. Old IDs in the
versioned evidence below are historical, not current deployment targets; see the
[identity change](../tools/CHROMIUM_APP_ID_CHANGE.md). Do not relabel old artifacts.

Host-path note (2026-11-04): the records below retain their original paths and
claims. Current builds use `/srv/Pb-build`; see the
[Pb rename index](../tools/PB_MIGRATION.md) and the historical
[directory migration index](../tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md).
Do not reuse a historical receipt as evidence of a rebuild at the new root.

2026-10-30 cache note: the unpacked `a64e60f0fc21541f` runtime named in the
2026-10-25 section is now an archived build cache, not a current output path.
Its complete AMR, package receipt and original manifest/source binding remain
in `/srv/wpe-build/chromium-pen/packages/miniapp-2vgvj6cd` (AMR SHA256
`e2bc195d879367cc7313f4a6f8eed0879692ed9c3d7e8ce575d741a57bf7e69c`).
The historical findings below and frozen `baseline.json` are unchanged. Current
Orange/Y02 GPU work is tracked in
[the active GPU goal](../tools/CHROMIUM_ORANGE_Y02_GPU_GOAL.md); it is not public
cutover approval.

Endpoint: complete WPE replacement, native Views UI, fresh Chromium site
storage, preserved browser-layer data, a GPU-primary runtime with conditional
public redistribution, CPU fallback and a clean official-MPP adapter.
WPE remains installed/default until every gate
passes. Baseline identities are recorded in `baseline.json`; the retained
baseline commit is `556fd21`.

## Current Acceptance Boundary (2026-10-25)

Current production-code baseline is `ef089a3`; raw engine is
`e6fc82ad58002c5a91739bf20688d4d9c40a4343d3bc31506b5a239ffa6b572d`.
Its GPU-capable runtime is
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a64e60f0fc21541f`.
The dated sections below preserve their original artifact scopes, not a claim
that all of those results certify this candidate. `baseline.json` stays frozen.

GPU is the primary development/qualification target. CPU evidence is only its
own compatibility/fallback scope. The legacy `gpu-private`/`--private` names
identify development tooling, not a blanket ban on licensed GPU redistribution.
Use the exact `licenses/mali/source.json` driver and original notices. Kernel
GPL corresponding-source duties remain separate; neither a userspace grant nor
a matching release string authorizes a KO. Do not change acceptance flags just
because a source test or historical device run passes.

| Requirement | Evidence and current limitation |
| --- | --- |
| Independent embedder/build | The current6-job/link1 build passes55-patch plus dependency replay,11061-node production dependency exclusion, ABI/closure and original-notice checks. [Build and lifecycle binding](../tools/CHROMIUM_TOOLBAR_LIFECYCLE_STATUS.md). No Content Shell/test-support dependency is introduced. |
| Views, hole, touch and rotation | Current Orange/Y02 diagnostic CPU runs pass all four menu-triggered directions, calibrated input, retained-frame geometry, menus, themes and languages, with unchanged MiniApp identities. This is not current-Mali, full ordinary-package or optical/performance acceptance. |
| Profiles/data/settings | Implemented in the production store/context/Views. [Integrated Y07 data/settings evidence](../tools/CHROMIUM_CURRENT53_DATA_SETTINGS_STATUS.md) and [WPE metadata migration](../tools/CHROMIUM_CURRENT53_ORANGE_MIGRATION_STATUS.md) retain their own versions; do not transfer complete approval to this new binary. WPE site data stays untouched. |
| Native IME | TextInputClient, session/sequence isolation and two MiniApp backends are implemented. [Four-direction Y07 evidence](../tools/CHROMIUM_Y07_ROTATED_IME_STATUS.md) is bounded; natural firmware Confirm, noncollapsed selection and composition metadata remain unaccepted where the public SDK cannot supply them. Do not replace them with JS value injection or private IM_PANEL calls. |
| Capture and official MPP | Native per-document consent and actual system sources are implemented. [Y02 joint-AV](../tools/CHROMIUM_Y02_CAPTURE_STATUS.md), [Y02 HEVC](../tools/CHROMIUM_Y02_HEVC_STATUS.md), [GPU H264](../tools/CHROMIUM_CURRENT50_GPU_BROWSER_MEDIA_STATUS.md) and [GPU HEVC](../tools/CHROMIUM_CURRENT50_GPU_HEVC_STATUS.md) are separate versioned results. Current GPU/media/system-volume/independent-send parity is not inferred. Main10/HEVC encoding and absent native encoders must not be advertised as supported. |
| GPU/PM and kernel | Pinned Mali materials verify in the real current AMR. [Public managed-kernel source](../tools/CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md) is separate from stock-kernel admission. Orange/Y02 presently have no Mali node and lack the required three new OPP exports; Y07 is offline. No forced KO, kernel replacement or silent runtime CPU promotion is permitted. |
| Lifecycle | Native supervisor/posix_spawn, readiness and72/73/74/75 remain. Current actual-method tests cover late toolbar callbacks and real SQLite final save; CPU device cleanup passes. This is not GPU suspend/fault/ten-cycle certification for the new binary. |
| Sustained behavior/performance | A [900s Y07 capture run](../tools/CHROMIUM_CAPTURE_READ_CLOCK_STATUS.md) did pass on its recorded older engine; earlier failures stay failed. Current GPU pacing, sustained games and same-device/second-SKU comparisons remain open. Keep JIT/Wasm/isolation/refresh and existing test limits; do not manufacture savings through swap or lower FPS. |
| Distribution/security | The real current diagnostic AMR fails nine release checks: no-sandbox, diagnostics, DRM capture, test URL, deadline, scoped-GPU declaration, platform/input declaration, full-source/license acceptance and sandbox acceptance. Conditional Mali recognition is not whole-runtime legal/patent approval. Development remains authorized; public cutover remains blocked. |

Audit receipts are under
`/home/ls-jl/dictpen/chromium-artifact-archives/acceptance-audit-20261025-dj`.
`public-archive.json` binds the actual sealed AMR and nine blockers;
`device-facts.json` uses checked remote status, not legacy ADB's misleading local
exit0. The public source branch still resolves to
`cb94ee44dd47026919139ad6aaea7c5e88c197e4`; the retained standalone companion
verifier passes. No hardware, manifest, kernel or user data changes in this audit.

### Next GPU Qualification

The ordinary GPU development candidate is now prepared from the same e6 engine,
without another engine build:

- AMR: `/home/ls-jl/dictpen/chromium-artifact-archives/ordinary-e6-20261025-dk/packages/miniapp-r7gq3zfc/8001779591038450.1_0_0.amr`.
- SHA256: `a2a89e6a4db968a0ebd58e61985618e91f6bf910fb81a1ff4f4efa6947dab127`.
- App8450, GPU default `auto`, keyboard `auto`, configured-seat input, native
  supervisor, existing-device-only modules policy and unchanged official MPP.
- No CDP/diagnostics, DRM capture lease, test URL, lifetime deadline, GPU startup
  override or WPE import. All698 inventoried payload hashes verify in the ZIP;
  source/ABI/dependency/JSAPI binding and packaging checks pass.
- The actual archive checker recognizes the pinned Mali grant but still fails
  five gates: development no-sandbox, scoped-GPU acceptance, platform/input,
  whole-source/license acceptance and public sandbox acceptance. It removes four
  diagnostic blockers, not four hardware/security requirements. No flags change.

`ordinary-e6-20261025-dk/content-audit.json` and `public-archive.json` retain those
checks. The candidate is not installed or GPU-tested. Only sealed-AMR-identical
staging is pruned. Preparing it does not substitute for the following steps:

1. Reconnect measured Y07 `7G12000010905426` (or supply another independently
   measured compatible Mali device). Recheck serial/architecture, boot, foreground,
   memory, existing owned remnants and driver provenance before new work.
2. Test the current GPU artifact with actual scoped mappings/composition/WebGL,
   all four directions, ordinary launch/input/Home, PM/repeat cycles, media and
   matched deterministic pacing. Keep tests isolated, no Douyin/cloud-game time.
3. Qualify the ordinary candidate's full hardware/input/source/security gates
   before release; rebuild if inputs change. A test package's diagnostic blockers
   are not fixed by editing its immutable manifest.

Do not repeat CPU menus or add speculative memory/GPU switches to stand in for
this missing Mali evidence. The user forbids system-kernel replacement. Public
release also needs a supported security solution and source/license/patent review;
the existing no-sandbox development exception does not waive them.

## Original Rollout Baseline (2026-10-09)

| Batch | Status | Required evidence |
| --- | --- | --- |
| Baseline | Verified | Source replay, ELF/ABI checks, retained CPU/GPU AMRs |
| Platform/sandbox | Development exception; release blocked | Kernel APIs fail; DRM TEST_ONLY passes, physical hole unverified |
| Memory | Implemented; not promoted | Single-SKU parking/compiler/pressure regressions pass; heavy-page 10% benefit unproven, auto stays baseline; second SKU pending |
| Production embedder | Minimal target verified | Independent ARM64 target/dependency gate and single-SKU synthetic smoke pass; full capability/UI parity pending |
| Views/data/IME | Pending | All browser features, isolated storage, native input/lifecycle |
| MPP/CPU/GPU | Pending | Official-MPP adapter, actual decode, lifetime and fallback |
| Public release | Pending | License/closure, two ARM64 SKUs, performance and cutover |

### Subsequent Development Evidence (2026-10-15)

The table above is the original rollout baseline, not the current completion
report. Later batches implement the independent Views browser, native
supervisor, cooperative MiniApp output, scoped Mali and official-API MPP.
First-SKU functional evidence and remaining gates are recorded separately:

- `../tools/CHROMIUM_ORDINARY_PACKAGE_STATUS.md`: newer first-SKU CPU package
  with no default debugger, DRM capture or diagnostic deadline; two actual
  launcher/IME/power rounds pass without replacing WPE. This is still a private
  no-sandbox development candidate, not a public or full-matrix release.
- `../tools/CHROMIUM_RENDERER_AUTHORITY_STATUS.md`: subsequent same-engine
  ordinary CPU/private-Mali packages verify actual native GPU feature state,
  live driver scope and repeated launcher/IME/power flow without DevTools.
  This does not replace media, full performance, other-direction or SKU gates.
- `../tools/CHROMIUM_GPU_FINAL_REGRESSION_STATUS.md`: actual UI/input, four
  directions, WebGL, scoped mappings, receive-only media and orderly cleanup.
- `../tools/CHROMIUM_CPU_MSE_STATUS.md`: explicit CPU/VPU MediaSource pixels,
  representation changes and ten bounded resource-release cycles.
- `../tools/CHROMIUM_AUDIO_MIXER_STATUS.md`: shared native ALSA output and
  firmware-volume/control integration, not acoustic measurement.

These results do not certify the second SKU/textarea path, complete performance
matrix, Guest data across engine restart, public licensing or sandbox security.
No permanent WPE replacement has been made. Current private MiniApp integration
does not pause MiniApp or use the old run.sh lifecycle.

Each batch is independently committed. A platform or security failure blocks
production cutover; do not silently pause MiniApp, take primary, or disable the sandbox.
Kernel probes are feasibility evidence, not a completed Chromium sandbox.

## Development Exception (2026-10-09)

The user explicitly approved proceeding without a sandbox for development.
`collect_preflight.py --development-no-sandbox` defers only the kernel sandbox
gate and reports `development_preflight_passed`, `security_deferred=true` and
`cutover_ready=false`. It still rejects changed MiniApp identity, changed DRM
state or a failed overlay test. The default remains strict. Memory research,
embedder and platform integration may proceed with this explicit exception;
kernel work is not required before those development batches.

The existing standalone runtime still requires
`CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1` and logs its unsafe mode. Its bounded Weston
trial separately requires `CHROMIUM_PAUSE_MINIAPP=1`; this is not production
hole integration. No site-isolation/JIT weakening is authorized. Keep separate
development data and retain WPE; do not enable this mode in public packaging.

### Bounded Startup Result

On 2026-10-09, the ARM64 X7 ran the retained M150 private runtime with explicit
no-sandbox/pause acknowledgements and a separate fresh development directory.
`tests/fixtures/startup.html` loaded at `960x266`; its five-second RAF interval
measured 58.8fps. Browser `SystemInfo` reported Mali-G52, GPU compositing and
WebGL enabled, software tile raster and software video decode (MPP was explicitly
off for this startup test). RAF and screenshot evidence do not certify physical
scanout FPS, video decoding, touch or final MiniApp integration.

The trial ended by sending TERM only to the verified owned browser process
group. Content Shell does not implement CDP `Browser.close`; do not rely on it
for cleanup. The supervisor returned 143, removed its GPU modules and resumed
the same MiniApp identity. No browser/compositor processes or port forwards
remained. WPE packages and user data were not changed. Private evidence is in
`/srv/wpe-build/chromium-pen/logs/development-nosandbox-20261009/`.

## Platform Evidence (2026-10-08)

On the connected ARM64 X7, non-root `unshare(CLONE_NEWUSER)`, privileged
`clone(CLONE_NEWPID|CLONE_NEWNET)` and non-root seccomp-filter installation
all returned `EINVAL`. The seccomp query also returned `EINVAL`. The host
seccomp self-test passes under ASan/UBSan. This establishes a current firmware
capability blocker, not an inferred kernel CONFIG value. A setuid helper alone
cannot supply missing kernel primitives. Do not ship root/no-sandbox as a fix.

DRM atomic TEST_ONLY accepted an unused overlay below MiniApp's primary
(`zpos=0` versus `3`). No modeset or real commit was made. The probe FD reported
DRM master, so this is not evidence of unprivileged/non-master scanout. In the
saved repeat, MiniApp PID/start-time and complete before/after DRM state matched.
An earlier repeat saw a state change; it was conservatively rejected rather than
normalized away. Physical hole output and cooperative Weston remain unverified.

Build/collect commands and evidence limitations are in
[`platform/README.md`](platform/README.md). Reports and rollback artifacts stay
under `/srv/wpe-build`, outside the public repository. Production release
requires a compatible firmware/device to pass the kernel gate, then validate
actual Chromium sandboxing and cooperative physical output. Any kernel work
requires matching sources and a verified recovery path; do not flash blindly.

## Locked Requirements

- One active WebContents with no fixed logical-tab count cap; retain site isolation/JIT/Wasm.
- Existing browserPlayer/display contracts; readiness requires native UI
  presentation. Add read-only starting/ready/stopping/exited/error status.
- Reuse Views geometry/menu models and IME/TextInputClient, not framebuffer
  readback or JS value injection. Toolbar resize happens only at endpoints.
- Read panel offsets from system configuration, not diagnostic constants;
  preserve system CRTC/primary/control center and the fullscreen hole.
- Migrate browser SQLite through backup API into separate Chromium data;
  do not import WPE Cookie/LocalStorage/IndexedDB or overwrite old data.
- Keep rotation/GPU/exit/Profile codes 72/73/74/75 and Home/keyboard lifecycle.
- Runtime is package-owned; no external runtime fallback or default debugger.
- auto/balanced/baseline memory policy; <=1536MiB uses an accepted balanced
  profile. Parking starts after 10s with 2s quiet/aging gates and only one
  compression in flight. Preserve locks and pause for input/game/video.
- Compiler candidates: TurboFan/Maglev 4/2, 2/1, 1/1; no simultaneous heap cap.
- Pressure samples every 2s, warning below 192MiB twice, critical below 96MiB
  twice or 64MiB once; recovery above 256MiB for 10s. No reload/GC storm.
- Protect all active scanout/video buffers. Four consumer frames does not
  mean four decoder DPB slots. H264 required; validate HEVC before advertising.
- Scope Mali to GPU/compositor. Official MPP glue must not copy disputed plugin
  implementation. CPU-clean packages exclude Mali/KO. GPU-primary packages keep
  pinned provenance/original notices and may be public only after the applicable
  authorization, source, hardware and security gates pass. Unreviewed KO/plugin
  bytes never gain permission from the userspace grant.
- For production: non-root browser/children and supported sandbox, with minimal
  privileged platform broker. Missing sandbox capabilities block release;
  the explicit development exception above does not satisfy this requirement.

## Original Memory-Research Acceptance

This paragraph records the original research targets, not automatic promotion
criteria or permission to call the current GPU browser qualified. Later
functional-rollout choices do not require meeting the original10% memory target;
unaccepted memory experiments keep `auto` on baseline. Existing workload gates
must still be met without relaxing their limits. The complete current GPU,
feature, performance and public-release boundary is the section above.

Three comparable runs per configuration. Use deterministic local pages first;
current authorization excludes further Douyin and paid cloud-game testing.
Keep allocator categories separate from PSS and
disable Network response retention in normal memory probes. Heavy-page peak
or steady PSS must improve >=10%, other cases must not grow >5%, FPS must not
regress >5%, and startup must not grow >10%. A <3% memory delta does not justify
slower compilation. Never lower refresh rate to pass.

Two ARM64 SKUs cover four directions, CPU/GPU, touch/gesture, menus, profiles,
IME, audio/video/WebRTC and Home/reentry. Never install ARM64 on ARMv7. Use
local WebRTC fixtures, not paid cloud-game time for routine tests. Missing
hardware/feature validation stays unaccepted. Restore every owned platform
resource after tests; retain WPE rollback AMRs and original user data.
