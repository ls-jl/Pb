# WebAudio Context Clock Ownership

2026-10-20, based on `280069f`. This follows the basic receive repair in
`CHROMIUM_WEBRTC_AUDIO_CLOCK_FIX_STATUS.md`. Full adaptation remains active;
this is bounded private X7 CPU evidence, not public-release acceptance.

## Reproduction And Change

The0370 implementation released a clock when its sink/track ended, but a closed
AudioContext could retain a source node and its started proxy. Matched control b
confirms actual `context=closed`, a held node and live remote track, then212
RenderData/NetEq/source callbacks in the next trace window. It stays failed.
Control a similarly records211, but used an older collector and is not assigned
the final collector identity.

`0380-webaudio-context-clock-ownership.patch` binds that proxy to context state:

- Add a default no-op main-thread activity callback to the two Blink provider
  interfaces and forward it through MediaStreamWebAudioSource. All native
  consumers are rebuilt together; no HaasUI/widget SDK or JSAPI is extended.
- Native sink construction no longer starts a clock. Source registration and
  actual context state transitions enable it only while the context runs and
  its execution context is valid/not frozen. Suspend, close, freeze and context
  teardown disable it; resume reacquires the existing shared paused proxy.
- Snapshot/refcount matching MediaStream handlers under the graph lock, then
  release that lock before provider initialization/stop. No polling, JS event
  listener, background worker or per-input/per-audio-block IPC is introduced.
- Change consumer activity under the FIFO lock, clear its buffered frames and
  prevent inactive ProvideInput from reenabling consumption. Renderer stop is
  outside that lock too. Ordinary playback references remain independently owned.
- This does not stop a remote video track, revoke getUserMedia permissions or
  close a physical device owned by another consumer. Existing consent/indicator/
  Stop/foreground/Home rules still own capture authority and device release.

The original BSD notices remain intact. Engine implementation exists only in
the production patch series, not a second repository source mirror.

## Native Tests And Build

Source-bound ASan/UBSan replays0370/0380 against the pinned Chromium revision,
extracts actual context filtering/publication, handler, provider, sink and shared
proxy methods, and checks inactive creation, duplicate updates, suspend/resume,
freeze/destroyed/missing execution contexts, retained closed nodes, FIFO clearing
and no renderer operation under the graph lock. Existing0370 tests re-pass
shared-proxy/end/failure/handoff ownership. GC, device factories and threading
boundaries are substitutes; whole Chromium/vendor-library sanitizers are not
claimed. Initial substitute-conversion/virtual-stub compile failures remain logs,
not product failures or successful tests.

The first build attempt ran before patch export was sealed and was correctly
refused by source verification, before Ninja. After export finished, one local
6-job/1-link build completes517 tasks in832.3s. All40 patches replay and the
11027-target production dependency gate, ARM64 ABI/dependency/runtime checks pass.
The explicit source-verified platform-capture-owner stage is unchanged.

| Artifact | SHA256 |
| --- | --- |
|0380 patch | `3414c5a2c0c88f5205e2f883fbaee370b206c52202021efc0a29d6fdbbc3487e` |
| Unstripped engine | `be677e78310f92a063bb93b7d24b0bdb0a5880d099e46695d17b5627198605b6` |
| Packaged engine | `6deb7283e2c5c459469f8a73e15ca78fcd064df7e777aa084e82aa7259a14776` |
| Runtime manifest | `a505fff9e41f02913dfc24a329a670200f6ab8d8a57b8cd6d6e2bc43c47f617c` |
| Diagnostic AMR | `f507e1606793fc0c485cc87b9543f453a4fef08341c15c6d3b6ccfea0017119d` |
| Ordinary AMR | `18557edc1865c447d11808e727d0a6dceecc23a030cfcdffebc2ea4920902513` |

Private root `/srv/wpe-build/chromium-pen/`: runtime
`runtimes/pen-cpu-m150-be677e78310f-3b54c955`, diagnostic package
`packages/miniapp-7wa1422y`, ordinary package `packages/miniapp-j9f4mqp6`.
Archives retain their normal8450 filename. JSAPI remains d143; exact diagnostic
AMR comparison permits only the engine, regenerated runtime/ELF reports and
their verified size/MD5 manifest certificates to differ from the0370 package.
All other payloads/settings/frontend are equal. Comparison receipt
`diagnostics/webaudio-context-package-comparison-20261020-a.json` SHA256:
`d9e0815a4f5f59e1eec2e1401f78519c5979dba01bd5d36d035f75bdc7dcd186`.

## Actual X7 Results

Measured ARM64 X7 only, native960x266, cooperative hole with stock MiniApp still
running. Synthetic HEVC/Opus and independent host sender are unchanged; no paid
game or live site is used. Diagnostics require their explicit private flags.

| Test | Result |
| --- | --- |
| Matched retained-node close | Old212 clock callbacks; new0, with video continuing |
| Suspend/resume/close | Suspend0; resume210 clock/source and788 WebAudio pulls in the same Renderer; close0 |
| Resume data, independently checked | After first recovery observation,303104 additional callback frames and growing nonzero energy |
| Normal media-element RTC | HEVC/Opus/data pass; no forced WebAudio-only workaround |
| Ordinary camera/PDM | Deny/retry, explicit Allow, native Stop, control-center revoke and Home pass |

All diagnostic candidates also pass cold MP4, MSE and12-frame WebCodecs pixel/
timestamp checks. PCM callback counts alone are never treated as decoded audio;
nonzero energy, new native pulls/source callbacks and unchanged Renderer identity
are required. These are functional windows, not acoustic, A/V-sync, latency,
performance or long-session certification.

The first cycle trial is deliberately retained failed: its fixture kept a newly
created **unconnected** node, not the connected input source. After suspend,
clock/source callbacks resumed but the actual graph had no source processing;
the stricter validator rejected the apparent callback/energy recovery. The
corrected fixture strongly retains the connected source and creates no spare
node. Same-engine cycle b passes without lowering the predicate. This does not
diagnose all upstream GC behavior or relabel trial a. Paired close controls keep
their original fixture version; final cycle/element use the corrected version.

| Receipt under diagnostics/ | SHA256 |
| --- | --- |
| `webaudio-context-control-meb-20261020-b/receipt.json` (failed) | `6b5eb9f332529cfa556c6af01f9fd6a60ada85d2f9f82741272b2adf0d3e1c1d` |
| `webaudio-context-fixed-meb-20261020-a/receipt.json` | `7d118962c6e8193f31568004553aa02799a6fffe0036cd7c0bfaf9cfa9a73de7` |
| `webaudio-context-cycle-meb-20261020-b/receipt.json` | `6480e44c9ed8cde4c06fb55ad0c4a1e90b26db4f7b8e671fb38a5cf91d41b6f5` |
| `webaudio-context-element-meb-20261020-a/receipt.json` | `914a9e7891c76a58519793ead472fe23a85c8d04b89542c0621e26d8b8eb2849` |
| `webaudio-context-ordinary-capture-meb-20261020-a/receipt.json` | `572f8b4ea850803f944527e051ab6af9b55e9fc7e9c7e161229086fc749bb14b` |

## Cleanup And Remaining Gates

Independent audit verifies all seven device trials restored, including failed
controls; paired final collector/fixture identities match. Browser-owned camera/
PCM/encoder, host senders/servers, test app, forwarding and plane75 are released.
MiniApp/CaptureFrame/rkaiq identities are unchanged, crash count0 and baseline
taint4096 remain; no Mali node/module is present. WPE8449/user data and MI6 are
untouched. Audit `diagnostics/webaudio-context-final-cleanup-20261020-a.json`
SHA256 `928098b3c52cd6f8d1591822a88289e993057d00ac943464bf1984322c35eb58`.

Per the updated goal, each batch ends with generated-cache cleanup. Two exact
AMR-verified expanded runtime pairs were removed here:973389872 logical bytes.
Sealed archives, canonical runtimes, SDK, source, user data and failed/accepted
evidence remain. `chromium/prune_package_staging.py` now provides an explicit,
dry-run-first cleanup with lock, ownership, hash, inventory, link and race checks;
it never sweeps arbitrary build directories. Final verification finds no remaining
expanded copies for these two packages and about20GiB free, not a new saving of
that no-op run. See `chromium/README.md` and private staging-prune receipts.

Native-source/fixture/trace/cleanup tests and `npm test` pass. Hardware freeze,
multiple independent AudioContexts, element handoff during context close, Y07,
GPU/other directions, long-session quality/performance, IME range/composition,
matched kernel and source/license/patent/sandbox public release remain separate
gates. Do not mark full adaptation complete from this CPU/native batch.
