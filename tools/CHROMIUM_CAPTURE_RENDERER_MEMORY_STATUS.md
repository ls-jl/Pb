# Real-Capture Renderer Memory Attribution, 2026-10-22

## Scope

This follows [the export/release investigation](CHROMIUM_RTC_DMA_OWNERSHIP_STATUS.md),
not a new engine, memory policy or passing 15-minute test. The same diagnostic
app8450 AMR `27b2c2c53f3b6940971140026e184f02fe3f6adb6b81a000c1d8abee4ee06990`
runs on Y07 only. WPE, user data, GPU driver, refresh configuration, native
500ms host-authority expiry and all resource gates remain unchanged.

## Explicit Read-Only Counters

`miniapp_session_trial.py --capture-rtc-heap-checks` requires the isolated RTC
object-check path. Its actual resource sampler reads `Runtime.getHeapUsage` and
`Memory.getDOMCounters` at each existing observation, including idle-source
before/after samples. It records the sole Renderer PID/birth from the native
process sample. Multiple Renderers, missing/non-finite fields, invalid heap
capacity or malformed DOM counters fail rather than become zero.

No Runtime/Performance enable, remote object retention, heap snapshot, forced GC,
page injection, native trim or network-body collection is added. The pinned V8
implementation reads heap statistics and brief CppHeap statistics; these are
counters, not an allocation stack profile. Target/isolate, Blink/embedder,
backing-storage and whole-process PSS have different, potentially overlapping
scopes. Do not sum them or claim their subtraction identifies a native owner.
Native and target observations are sequential, not atomic.

Host tests exercise the real counter reader, reject malformed data, and execute
the production sampler wrapper to verify opt-in behavior, PID/birth binding and
multi-Renderer refusal. Existing default collectors keep their behavior.

## Actual Failed Diagnostic

Raw receipt:
`/srv/wpe-build/chromium-pen/diagnostics/current46-y07-rtc-heap900-20261022-c/receipt.json`.
SHA256 `780783b541c5564b4285089fca00bd8381963871b25bf4089b3e4b3e19f973fc`.
It remains `failed`, `restored=true`, not a completed 900s or performance sample.

The first warm sample at11.204s and last at106.214s show:

| Counter | First Warm | Last |
| --- | ---: | ---: |
| Renderer PSS, KiB | 102541 | 131439 |
| Renderer anonymous PSS, KiB | 28742 | 57314 |
| V8 used heap, bytes | 1089252 | 1303088 |
| V8 total heap, bytes | 2621440 | 2621440 |
| Embedder heap used, bytes | 1069424 | 5013320 |
| Backing storage, bytes | 28907 | 62272 |
| DOM documents/nodes/listeners | 1/26/14 | 1/26/14 |

V8 used memory fluctuates around1MiB and DOM counts stay fixed; that does not
explain the28MiB Renderer anonymous growth. Embedder counters also grow, but do
not by themselves account for all process growth. The pre-stream idle document
still includes garbage from earlier recording cases; its ten DOM documents fall
to one naturally after start. No GC is requested to alter that comparison.
Next attribution requires bounded native allocator dumps, not an invented JS
heap limit, a guessed ScriptProcessor leak or immediate allocator trimming.

This attempt ends for a **separate host-authority failure**, not the memory
limit: after the last raw sample, native logs report observation age547693us,
sample age103047us and read IO124us. The original500000us check correctly
revokes capture. The100ms JS refresh therefore does not yet establish reliable
long-run authority delivery. The old200ms/100ms failures remain recorded; do
not increase expiry or automatically resume capture after revocation.

The failing heartbeat path currently stores the preceding valid observations
but not the later non-live state; the saved native log supplies the explicit
failure reason. This is a diagnostic reporting gap, not permission to call a
partial window complete. Source snapshots/hashes in the receipt bind the actual
collector used; later host tests are not another hardware execution.

## Release And Next Work

Native Stop/navigation and actor cleanup close the physical sources. All three
released observations return four named DMA-BUF FDs/two export identities and
zero MPP handles; group memory stays about13.5MiB above its idle baseline.
This rules out additional *recognized exported files* in that bounded phase,
not all GPU/native allocation retention. Final live reads preserve MiniApp273,
taint0, suspended Mali/utilisation0 and closed PCM. No kernel/module operation
or foreign process termination occurs.

Independent checks recompute the released-phase result, bind every captured
source/probe hash, verify the unchanged boot/birth, disabled owned plane75,
unchanged960x720 camera format, absent app8450 and no owned ADB forward. Full
`npm test` and the final focused11 encoder/diagnostic tests pass; the full-suite
log `rtc-heap-tests-20261022-c.log` has SHA256
`bccbb7434c1574860c07655a8eea4ed9ec2022686fea9177bc43dce2eb0cd3d2`.
Existing independent native ASan/UBSan checks are included, not an engine-wide
sanitizer or fresh public-release validation.

Two actionable threads remain: remove avoidable JS/caller-looper delay from
actual framework scene publication without renewing stale facts, and attribute
native Renderer growth with a capped allocator diagnostic. Full adaptation,
long-run capture, Orange media headroom, independent media quality, SDK IME and
public-release gates remain active.

[The subsequent native Observer repair](CHROMIUM_HOST_SCENE_CADENCE_STATUS.md)
reproduces and removes an avoidable completion-throttle half-rate effect; a
short hardware pair confirms the cadence change without altering500ms expiry.
It does not turn this failed long-run sample into a pass or resolve the native
memory-attribution requirement.
