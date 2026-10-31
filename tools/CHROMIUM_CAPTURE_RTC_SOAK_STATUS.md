# Real-Capture H264 RTC Soak, 2026-10-22

This batch extends finite recording/RTC checks to an explicit bounded60/900s
same-browser loopback window. It does not replace independent transport,
physical video, acoustic quality or heavy-page performance acceptance.

## Later Successful Follow-Up

The [read-completion clock repair](CHROMIUM_CAPTURE_READ_CLOCK_STATUS.md) now
records a complete900.028s/181-observation Y07 GPU H264/Opus/DataChannel window,
after the separate RTP event-log payload-retention repair. It retains the
original resource/privacy guards and includes independent source/release/cleanup
verification. That newer bound artifact closes this specific diagnostic window,
not the entire browser or independent/physical media matrix. All older failures
and artifacts below remain historical evidence, not upgraded passing results.

## Frozen Artifacts

Both diagnostic app8450 packages use engine
`d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`, backend
`3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7` and JSAPI
`269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d`.
No engine, driver, media ABI or decoding protocol is rebuilt or changed.

| Variant | AMR SHA256 |
| --- | --- |
| Original200ms host heartbeat | e16142617f7afb7a5190dbdad7a235dc873e006dd391cf6cb11f12e3a8606539 |
| Candidate100ms host heartbeat | 27b2c2c53f3b6940971140026e184f02fe3f6adb6b81a000c1d8abee4ee06990 |

Actual ZIP comparison finds694 identical runtime entries and identical native
libraries. Only `frame.js` and its `manifest.json` differ. GPU remains scoped/
auto, visibility direct and capture system-ask. Both have an explicit1800s
diagnostic session deadline and private CDP/capture endpoints; neither is an
ordinary/public-release package. Archives/sidecars are retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/capture-soak-{current-20261022-a,cadence-20261022-b}/`.

Only Y07 `7G12000010905426` is operated, using its existing stock Mali and
MiniApp273/birth89. Orange is not restarted, modified or retried. System-source
diagnostics now query camera G_FMT before starting the browser; the independent
current960x720 NV12 format replaces the old test oracle3264x2448 without setting
the sensor format. Existing camera/mic ownership and restoration guards remain.

## Follow-Up: Distinguishing Descriptor Churn And Memory Growth

[The object/release report](CHROMIUM_RTC_DMA_OWNERSHIP_STATUS.md) adds opt-in
read-only export metadata and a separately versioned sustained-active/released
gate. Default strict-active behavior and the failures below are unchanged. Its
new60s case passes; the900s case still fails at136s on Renderer-dominated memory
growth, not a retained named-export increase. No15-minute acceptance follows.

## Soak Contract

`--capture-rtc-soak-seconds 60|900` requires the measured Y07 system/GPU/native
H264 encoder path and enough session lifetime. Its fixture server explicitly
uses the existing1800s option. Ordinary tests and short fixtures retain their
defaults; neither server nor source lifetime is extended during a run.

The opt-in H264 RTC source guard is duration+30s; other encoding cases retain
their20s emergency guard. The active stream requests640x480, at most10fps. This
is a media constraint, not a lowered browser/display refresh rate. No media file
is saved/uploaded; recording cases stay in bounded RAM and ICE has no external
server. Native Allow still requires the physical trusted Start/consent flow.

Every five-second observation requires live camera/mic tracks, actual native
H264 encoder/decoder names, Opus and increasing decoded/encoded/audio counters.
A new uniquely acknowledged DataChannel heartbeat is required each time;
pending messages are bounded and unexpected/duplicate echoes fail. Complete
native non-atomic GPU FD censuses, real MPP FDs and stable pipeline PID/birth
identities are mandatory. All owned PSS+SwapPss stays within640MiB and sampled
MemAvailable above80MiB. After the fixed10s warm-up, maxima are+8 GPU FDs,
+4 named DMA-BUF descriptors and+32MiB PSS+SwapPss. Missing samples, >10s gaps,
process replacement, stalls and partial windows cannot count as completed.

## Actual Baseline And Preserved Failures

`current46-y07-capture-soak60-20261022-a` passes65.007s/14 samples. H264 encode/
decode observations are9.999/9.983fps at640x480. GPU/named-DMA-BUF FD growth is0;
post-warm-up PSS+SwapPss growth4627KiB, with group344613-358702KiB. It also passes
the existing VP8/H264 recording/RTC, automatic paused finalization and synthetic
24-frame H264 color checks, then normal Home with live sources. Receipt SHA256:
`7407fad119b127659239d5b4fe719f41cedb2532c3394600df80991de421a7a8`.
Initial independent audit compared Python tuples to reloaded JSON arrays; JSON
canonicalization corrects that verifier error without changing numeric checks.

Two900s attempts remain failed:

- `current46-y07-capture-soak900-20261022-a` is deliberately interrupted after
  a140.032s partial window: its fixture server still declared600s, insufficient
  for final reload/Home checks. Cleanup passes. Receipt
  `e974b6a65c1bd3f59698fe6a8f1b9ab5f901f057dbad5ccb8d98823b986ab1b5`.
- `current46-y07-capture-soak900-20261022-b` uses the corrected1800s server but
  fails after65.023s. Native logs show host evidence age517822us, over the
  unchanged500000us boundary, with cached allowed=1/revocations=0. Capture
  authority is correctly revoked; source-end closes the DataChannel, so the
  next heartbeat returns0. It is not evidence that MPP itself failed. Receipt
  `1719f08af5e47944110451ba0d2138d130c12c73dc2bf0f96991c7d5c8e900a7`.

The candidate changes only Chromium's JS host refresh cadence200->100ms, leaving
native timestamps, the500ms cutoff, visibility/IME/stop and stale-session rules
unchanged. The single-owner/cancel/stale/IME fixtures retain those checks.
This adds scheduling margin; it is not permission to renew stale observations.

## Candidate Result: Incomplete, Not Promoted

`current46-y07-capture-soak900-20261022-c` stops at680.032s/137 samples, not900s.
Its receipt SHA256 is
`ecacc5c3b37a085b6c5be0aa973b5a51cc3d6151ad6ff26d54595bd1560f7e21`.
No host-authority expiry is logged during this candidate's active window;
H264 stays near9.997fps with new DataChannel acknowledgements. That bounded
observation supports more scheduling margin, not a completed15-minute fix.

The stop is the unchanged resource gate: named DMA-BUF descriptors jump19->26
and total GPU FDs137->144 in the final sample. The preceding nine samples remain
137/19. Relative to the warm baseline, the final GPU PSS+SwapPss changes-90KiB;
Renderer changes+18195KiB. Neither this one active-phase FD spike nor descriptor
count alone proves a GPU allocation leak. Do not raise the limit to pass: a
follow-up needs comparable released-phase censuses and buffer-owner evidence.
The stored summary describes the preceding675.085s prefix because validation
throws on the last appended raw sample; it is not a full-window result.

All three900s attempts remain failed. The100ms cadence is an unpromoted
development candidate, native500ms rejection is retained, and WPE stays the
default rollback. The full goal is not redefined around the passing60s screen.

## Verification Scope

The initial full host run fails an outdated AST selector that only recognized
the previous MSE-only FD-probe condition. Its corrected test executes the real
ten-cycle-or-soak branch, retaining strict timeout/census checks. Current frozen
`npm test` passes, including native ASan/UBSan and runtime/patch validation;
`capture-soak-tests-20261022-c.log` SHA256:
`7b24129df8cf7c7d692637db3177021f54932a92e563fa44763f5b1e96f0175d`.
This is not an engine-wide sanitizer build or public-release acceptance.

Initial source snapshots and all failed/positive raw receipts remain private
under `/srv/wpe-build/chromium-pen/diagnostics/`. Original source hashes are not
rewritten after the server/cadence changes. Byte-verified pruning removes only
expanded AMR-identical staging; runtime, SDK, source, sealed archives and raw
evidence are retained. WPE8449/user data remain untouched. Broad adaptation,
Orange parity, independent/physical media quality, pacing, SDK IME and public
security/source-release gates remain active.

`capture-soak-final-audit-20261022-a.json` independently binds all four receipt
hashes and their actual source versions (including the preserved initial source
snapshot). All failed and positive actors restore the host and remove their
fresh8450 packages/fixtures. Live audit confirms unchanged MiniApp273/birth89,
idle suspended GPU, closed physical sources, current960x720 format and no owned
process or forward. No module or system kernel change occurs. Two byte-verified
expanded stages remove1,202,930,560 logical bytes, followed by two ZIP duplicates;
the sealed baseline/candidate archives and raw failures remain available.
