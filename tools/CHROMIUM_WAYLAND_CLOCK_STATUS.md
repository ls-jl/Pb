# Monotonic Wayland Clock Repair

## Scope And Reproduction

2026-10-20, after `8738d12`. The retired external-BeginFrame prototype
stalled on Y07. Its retained trace contains two different sequence numbers
with identical frame time. The earlier default feature-off pipeline remains
a separate pacing problem; this repair is not evidence that all GPU stalls
or physical tearing have one cause. See [the earlier evidence](CHROMIUM_Y07_PACING_STATUS.md).

Patch `0390-coalesce-duplicate-wayland-clock-slots.patch` changes the pinned
M150 Wayland source itself. If the snapped display slot has already been
issued, the existing weak one-shot timer waits until real time enters the
next slot. It preserves the last issued time across idle, stops the timer
when issuing, and retains the existing in-flight backpressure. It does not
invent timestamps/ACKs, clear a live frame, bypass fences or change refresh.

## Actual-Source Regression

`python3 chromium/tests/test_wayland_begin_clock.py` compiles the entire
pinned class declaration/method bodies, the actual time snapping method and
Viz continuity predicate. Clock/Wayland/timer/delegate boundaries are mocked,
not a second clock policy. Host GCC ASan/UBSan covers six cases: captured
duplicate timing, callback/ACK ordering, exact boundaries, interval/phase
changes, idle/disable/destroy/stale callbacks and retained in-flight work.
Every issued timestamp is checked against current monotonic time.

The original reproduces the drop/absent-ACK stall and fails the new expected
behavior. The patched source passes. This is not a sanitized whole engine or
hardware acceptance. Private receipt:
`/srv/wpe-build/chromium-pen/diagnostics/wayland-clock-source-regression-20261020-c/receipt.json`,
SHA256 `1a1ac215c0eb29d6394231a0f3e0701badf6a2b35b83cd2a61947ea89df0cbc7`.
Patch SHA256:
`52511b612e500362ce311d00fb11caa69714f057dece6d72cc44c8e574e730c7`.

## Real Rebuild And Packaging

Owned services `dictpen-chromium-clock-build-20261020.service` and its `-b`
successor completed with
exit0, six compile jobs and the unchanged20GiB reserve. All41 patches replay
exactly against revision `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
New unstripped ARM64 `pen_browser`:
`a1a2e01047705e704c4a175346096597b1aa5ca1db90934a731e28baf353c79a`.

The build now atomically seals source/config/build-graph/stage/output hashes
in `logs/engine-build.json`, including production embedder and dependency
inputs. Assembly validates that receipt, not just binary
existence or mtime. Changed sources cannot relabel an old engine. A no-op
build needs an exactly matching prior receipt; an unproven old output fails.
Five host tests execute the production recorder with actual tiny host ELFs,
including stale/missing/wrong-stage/output and symlink failures.
Build receipt SHA256:
`cdfd76015cf1eeaab6c7bc9aec4c7fa3cb8a05a81536019dfafcf769dccb7bbe`.
The second owned build relinked the missing output after preserving the first
linked engine and its receipt in a separate rollback directory; it did not
retroactively attest the old binary. Both actual engine hashes are identical.
Previous unstripped `be677e78310f...` and its original40-patch manifest are
retained in `rollback/engine-be677e78310f-pre-clock-20261020`.

The repaired trial is explicitly assembled with
`--wayland-frame-clock monotonic-v1`. It requires the exact patch hash,
matching completed engine/source receipt, cooperative GPU configuration and
bounded diagnostics. CPU, fallback, ordinary packaging, sync-file combination
and unbounded use cannot activate it. The old truthy `wayland_begin_frames`
prototype remains rejected. The actual supervisor sanitizer trial inspects
child argv and verifies a single feature list, unchanged default and CPU
exclusion. Default feature enablement is not changed by rebuilding.

## Build Space Recovery

Before rebuilding,69 old sealed AMRs were copied to
`/persistent/home/ls-jl/dictpen-build-archives/chromium-pen/packages-20261020`.
Every source/archive receipt and copied SHA256 was verified before atomic
replacement of the old path with a symlink. All archive bytes and original
path access remain; no SDK/source/user data or other project's cache was
removed. This relocated8,567,734,272 allocated bytes, raising root free space
from17,229,987,840 to25,797,394,432 bytes; target retains44,748,820,480 bytes.
Recent packages and canonical runtimes are unchanged.

Receipt `diagnostics/amr-relocation-20261020-a.json` SHA256:
`a900197a8045bab67e68a5f85b987a539603abca83b0cc50daa7a9f9ee02ba2d`.
The staging pruner deliberately refuses symlink AMRs. These older packages
have already had verified expanded staging removed; do not weaken that guard
or treat a link as proof that another copy may be deleted.

## Acceptance Boundary

The first frozen full host run exits1 because `runpy` packaging could not
import the new sibling policy module. Normal CLI assembly had worked; neither
is substituted for the failed test. The packaging entry now explicitly adds
its own module directory, and all five actual default-GPU packaging tests pass.
The frozen full suite is rerun after the fix.

That second frozen run passes: `npm test` exits0 in286.05s. Recomputing the
complete900-file source/test input set and every SHA256 after the run finds
no additions, removals or content changes. Native sanitizers, clock red/green,
provenance, runtime/distribution and patch/overlay checks are included; this
is not a sanitized whole Chromium. Receipt
`diagnostics/monotonic-clock-host-tests-20261020-b.json` SHA256:
`77a953e39f6472d1cca2863c64bfbd86ebcc46d6ad25752f4f6674537fc76724`;
log SHA256 `d522c1052f2749a11a36ecfe43d192f79f6c955fbd4ee6409f6e85434261c410`.
`npm run check` exits0 with the existing cnpm recommendation/Node deprecation.

Host and build success are not device success. The rebuilt experiment must
pass strict before/after-capture WebGL progress, repeated active benchmarks,
idle restart, four-direction geometry/input/pixels and orderly Home cleanup.
Full-sampled untraced windows and traced pipeline diagnosis remain separate.
Default control must use the same new engine and dependencies. Do not waive
the absolute pacing, physical-scanout, second-SKU or full adaptation gates.

## Y07 Result: Functional Repair, Performance Not Promoted

Mutating tests address only `7G12000010905426`: actual `aarch64`, Y07
568x1210, framework/touch180. MI6 is untouched; the landscape X7 is offline.
Both new-engine configurations complete the four-direction corner touch,
multitouch/cancel and strict WebGL progress checks before/after capture.
All eight checks per configuration advance. The repaired trial also completes
three20-second native dense-page windows and51 stopped-image cell checks,
then exits through orderly Home without restarting the framework. This
addresses the earlier prototype's bounded freeze reproduction, not all stalls.

The native-only comparison reruns production metric/pixel/scope validation
from raw samples. All420 AMR files are hashed: only the supervisor, runtime
manifest, ELF report and the MiniApp manifest's corresponding checksum rows
differ. Compiled MiniApp JS, JSAPI, actual Chromium, driver and media bytes
are identical. The earlier control's original host-builder/provenance receipt
is retained, not relabeled with the later stronger receipt.

Medians of three full-sampled20-second warm windows:

| Metric | Feature-Off Control | Repaired Clock Trial |
| --- | ---: | ---: |
| Page content updates/s |28.79|25.45|
| Page update interval P95 |50.60ms|66.70ms|
| KMS completed commits/s |29.04|46.39|
| KMS commit interval P95 |67.54ms|33.89ms|
| Active median PSS+SwapPss |309.52MiB|314.72MiB|
| Maximum sampled active/edge PSS+SwapPss |330.34MiB|333.99MiB|
| CPU, one core=100% |169.62%|161.58%|

**Performance admission fails.** Content update rate regresses11.62%, content
P95 worsens31.82%, and content update rate is below27/s. Faster KMS commits
are not faster unique page content, and neither is physical panel/camera
evidence. Memory changes stay within5%, but that cannot waive interaction
gates. Do not enable this feature by default. The old default's absolute
pacing tail also remains unaccepted. The source repair and bounded diagnostic
admission remain available for the next focused trace; no refresh, JIT,
isolation, fence, release or memory guard is relaxed.

Artifacts under `/srv/wpe-build/chromium-pen/`:

| Artifact | SHA256 |
| --- | --- |
|`runtimes/pen-m150-a1a2e0104770-0df81c09/runtime-manifest.json`|`197a6b35dbeccbee0fc49a523dd650b6959b5e20c89a712bd6195715986a0884`|
|`packages/miniapp-ajznl8jl/8001779591038450.1_0_0.amr` (trial)|`e8188d761582fd5f16841f2eb00760f498a680542a3fdc89d72ec735b7ac83d7`|
|`packages/miniapp-d0kk0uve/8001779591038450.1_0_0.amr` (control)|`86778fa00fe71ad8a1c2c2352017eb47a2d392719a1316552ab5755a2081252a`|
|`diagnostics/monotonic-clock-y07-dense-20261020-a/receipt.json`|`8164ea0faa9ecaa08edc13b1e77778ee7a4bd4817fc3eb4c54e0d9f02886d42b`|
|`diagnostics/monotonic-clock-y07-control-20261020-a/receipt.json`|`11d896a0dbe530b90c004230f324a9c1370142a237c92a5ba6206bc19ca972bd`|
|`diagnostics/monotonic-clock-paired-analysis-20261020-a.json`|`2097d101838b93d102b1422e17ee045002172e1055f49609a389bf12e081adb8`|
|`diagnostics/monotonic-clock-payload-comparison-20261020-a.json`|`8d3968c1c3e28ad5d4b66ab1c61afdb5cbe74342e5a758e947cfe580e10fdaa9`|

Both full-sampled trials restore MiniApp273/birth89, remove the owned test app,
stop fixtures/forwards/processes, preserve stock Mali, retain taint0 and leave
the crash counter unchanged. A separate bounded trace is diagnostic only;
it cannot replace these untraced windows or promote the failed configuration.

## Rebuilt Clock Trace And Final Audit

A separate single-window edges-sampled diagnostic completes its workload and
four-direction cleanup. The9,474,829-byte trace has no recorded stream loss;
the pinned host processor independently confirms no error/loss stats and
zero offset between the native and trace monotonic clock. On the same browser
track it observes950 emissions and949 ACK events: every emitted frame time
strictly increases and none is later than its actual emission timestamp.
The native selected window completes852 KMS commits. ACKs carry no frame IDs;
these counts are not a fabricated per-frame ACK join or proof that every
request completes. The frame at a trace boundary can still be in flight.

Receipt `monotonic-clock-y07-pipeline-20261020-a/receipt.json` SHA256:
`ad2f6742f95214480f36826f95533a5f133985a7f5a7d748661d008e7e4151fc`.
Trace SHA256 `777b5388f713e38f135f6fb1043a81efbeae2a1f87859b73ea8ef4bc98dff9b7`;
analysis `monotonic-clock-trace-analysis-20261020-a.json` SHA256:
`d160595dcd4c11c9a1acf076ded59503807662f944810cb6d566cf98fca01488`.
All are under the same private diagnostics root. There are no active memory
samples in this trace-only window; its edge snapshots do not establish a peak.

Independent final read-only audit confirms all three actors restored, source
file set/hashes unchanged, both owned build services completed, MiniApp273/
birth89 live and sole DRM master, primary54 live and75/89/103 disabled.
No owned app/data/transfer/process/forward remains; the stock Mali node and
modules are untouched, taint0 and framework crash counter absent. All three
ALSA capture nodes are closed, MIC OFF, MPP session files empty, playback
volume remains134/134, and retained kernel error-pattern matches are0.
Final audit SHA256:
`b1922e28a76bff5604ff1da9fd8e2544bff326432f6704d0e8983dd12d65a77d`
(`diagnostics/monotonic-clock-final-audit-20261020-a.json`).

Verified intermediate/final staging pruning removes six redundant expanded
runtime trees,2472 files and1,722,327,722 logical bytes, preserving all three
AMRs, canonical runtimes, source/SDK and receipts. Intermediate cleanup receipt
SHA256 `0be87b083b3d08eaa43887934e43d560c4b5fbf36b16040a88faaed685b56c79`;
final cleanup is `diagnostics/monotonic-clock-final-staging-cleanup-20261020-a.json`.
The successful final assembly follows a separately retained lock-refused
attempt while verified pruning owned the shared output. No second Ninja was
started and no lock or disk reserve was bypassed.

Next work must focus on actual page main-frame/RAF deadline propagation and
content-to-present correlation. The repaired upstream external source is a
useful bounded diagnostic, not an accepted default-pacing solution. Do not
repeat this comparison solely to relabel extra KMS submissions as page FPS;
require the existing page update/latency gates, mixed workloads, both layouts,
ordinary UI/IME/media, sustained tests and second-SKU evidence before promotion.
The complete GPU-primary adaptation and public-delivery goals remain active.
