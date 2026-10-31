# Mali Composition With CPU Tile Raster Experiment

2026-10-23. This is a bounded diagnostic, **not an adopted optimization**. The
initial Y07 screen loses page throughput and worsens inertial input latency.
Ordinary GPU tile rasterization remains unchanged; the full adaptation goal stays
active. CPU fallback is still reserved for the existing startup/compatibility
path, not silently substituted for successful Mali rendering.

## Exact Variable And Isolation

`assemble_runtime.py --cpu-tile-raster-trial` publishes the exact immutable
`tile-raster-policy` marker and matching `tile_raster_trial=cpu-tiles-v1` metadata.
The native supervisor selects `--disable-gpu-rasterization` instead of the normal
`--enable-gpu-rasterization`. This affects eligible 2D compositor tiles, potentially
including UI tiles; it is not a full-frame CPU readback/composition implementation.
Mali composition, WebGL, reported Canvas acceleration, MPP, scoped mappings, JIT,
Wasm, isolation, refresh, worker counts, fences and buffer-release rules remain.

The native marker must be an exact safe regular file. Only timed diagnostics may
use it; a CPU-only package, off/unavailable GPU or missing live GPU composition
cannot satisfy the trial. There is no silent CPU-compositing retry for this
experiment. Ordinary GPU startup fallback is unchanged without the marker.
Packaging rejects unbounded/forced-off launches. Runtime/receipt/ZIP/source
bindings must agree. Public archive checks reject the trial even if metadata is
hidden or release flags are forged. This is not a blanket ban on licensed Mali
redistribution; independent GPU/public/security gates remain separate.

The actor binds the actual Browser PID/birth, reads its raster switch and checks
SystemInfo: GPU composition/WebGL/Canvas availability remain enabled, while tile
rasterization is `enabled_force` for control and `disabled_software` for trial.
Real Mali WebGL pixels/progress and process maps supplement those availability
flags; flags alone are not game, Canvas performance or video-decoder acceptance.

## Tests And Artifacts

Six policy tests exercise exact/missing/hidden/unsafe/symlink/FIFO markers,
metadata/argv/feature mismatches, invalid packaging and assembly refusal before
native work. Actual supervisor ASan/UBSan executes the new bounded GPU-only
admission/argv/failure paths with fixture children. Existing CPU fallback tests
still pass; this is not whole-Chromium sanitizer coverage.

The first full host run catches a diagnostic preflight ordering regression:
opening an archive masks the existing-data refusal in a fixture. Read-only
occupied-path protection is restored before archive validation; no installation
or hardware mutation precedes that validation. Failed logA remains failed.
The complete frozenB `npm test` passes before both device runs. CLI check exits0
with existing Node/cnpm advisories, not a warning-free claim.

No engine Ninja rebuild occurs: engine remains `b4f9490990c7...`, JSAPI9bf5 and
backendF. Both new runtimes rebuild their helpers and verify85 ARM64 ELFs/ABI/
closure. All696 common payload files, including every ELF, are byte-identical;
only the trial marker is added. Helper compiler commands match after normalizing
the known staging prefix. No disputed plugin or KO enters either package.

## Initial Y07 Screen

Only AArch64 Y07 `7G12000010905426`,568x1210/framework180, is operated. GPU and
MiniApp are restored between fresh8450 installs; CPU-tile execution follows
control in the predeclared order. Each runs the same10s/12-swipe local dense
fixture plus four-direction functional checks. Both retain12 starts/12 ends/
0 cancels, actual Mali composition/WebGL/scoped mapping and valid stopped pixels.

| Single instrumented window | GPU tiles | CPU tiles, Mali composition |
| --- | ---: | ---: |
|Page update FPS|18.375|16.673|
|Page interval P95|100.2ms|101.4ms|
|KMS interval P95|33.904ms|33.895ms|
|First-input-to-KMS P95|144.194ms|140.492ms|
|Regular-input-to-KMS P95|153.758ms|141.373ms|
|Inertial-input-to-KMS P95|119.581ms|136.226ms|
|Realized scroll distance|16185px|15499px|

Exact displayed-input cohorts contain12/90/311 control and12/90/350 trial
first/regular/inertial inputs. Missing/coalesced display links remain explicit.
Both unchanged strict full pipeline readers pass, joining343/329 native frames
and their fence handoffs. Receive-to-draw P95 remains32.123/31.839ms;
record-to-KMS P95 is50.804/52.140ms. These nested quantiles are not additive CPU
costs or proof of a shader/compiler cause; shader-command categories are absent.

Observed page-FPS ratio is0.9074 and inertial-input P95 ratio1.1392. The emergency
stop rule (simultaneous FPS<80% and latency>120%) does not trigger, but the
required5% throughput/tail targets are not supported. No adoption or further
unchanged Y07 screen follows. This is one chronological instrumented pair with
unequal realized work, not repeated/randomized equal-work or untraced evidence.
Edge memory samples do not establish active PSS/CPU, peaks or memory savings.
No game/media, complete UI/IME, optical-tearing or second-SKU promotion follows.

## Evidence And Cleanup

Under `/srv/wpe-build/chromium-pen/diagnostics/`:

- Frozen542 inputs: `tile-raster-source-inputs-20261023-b.json`, SHA256
  `b422a5473b43b26d2b4a7c0fdcc00d7e012ed908b0159d929458712e6cef1ec8`.
- PlanB: `tile-raster-screening-plan-20261023-b.json`; it preserves planA's
  order/gates and records the host-only preflight correction before hardware.
- `tile-raster-runtime-pair-20261023-a.json` binds control
  `pen-m150-b4f9490990c7-f268df433e0ca289` and trial
  `pen-m150-b4f9490990c7-aec26c8370518bd5` under the runtime root.
- `tile-raster-{control,candidate}-y07-20261023-a/receipt.json`, corresponding
  phase/pipeline reports and raw traces retain both samples and source hashes.
- `tile-raster-screening-comparison-20261023-a.json`, SHA256
  `7ab8e7434a919787208e946083c87415aee4e7d16f4564f30fd5adc09195ce80`.
- Actual archive refusal: `tile-raster-public-refusal-20261023-a.json`.
- Final source/archive/raw-gate/parser/live cleanup audit:
  `tile-raster-final-audit-20261023-a.json`, SHA256
  `4c0c3eeaaf65783e8b141c8056f1922e97c7f691b0321297a99c52dbf22cac50`.

Sealed AMRs and source/package receipts remain in
`/home/ls-jl/dictpen/chromium-artifact-archives/tile-raster-20261023-a`.
Both Home exits are orderly. Independent checks retain the same boot,
MiniApp273/birth89/taint0 and sole MiniApp DRM client; plane75 has no CRTC/FB,
owned8450 processes/package/forwarding are absent, GPU suspended/utilisation0.
No WPE/user data, module, kernel, Douyin or paid-game operation occurs. Orange
is authorized but absent. Verified staging cleanup removes1,204,288,600 logical
bytes, preserving runtime/source/SDK/rollback/evidence; root reserve stays>20GiB.

Next address actual composition/preparation and presentation ownership/cost.
Do not use this negative screen to weaken synchronization, enlarge queues,
repeat rejected timing constants unchanged or replace the requested GPU browser
with CPU fallback. Full functionality, performance, SDK-limited IME, media,
Orange and public/security gates remain open.
