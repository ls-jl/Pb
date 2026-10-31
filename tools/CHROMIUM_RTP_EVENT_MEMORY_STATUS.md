# RTC Event-Log Payload Retention Repair, 2026-10-22

## Proven Ownership

The preceding native sampling report identifies large live allocations in RTP
packet construction and incoming SRTP buffers. At the pinned WebRTC revision,
`RtcEventRtpPacketIncoming/Outgoing` shallow-copy the entire `RtpPacket`.
`RtcEventLogImpl::LogToMemory` retains up to10000 recent nonconfiguration events
even before output recording starts. Packet buffers remain reference-counted by
these events; the log encoders only read headers, extensions and length metadata.
This is bounded retention, not evidence that packet transport itself leaks.

The new dependency patch stores an independent, exact-size header allocation
and the original payload/padding lengths. `CloneHeader` preserves CSRCs,
extensions and raw header bytes, including the padding flag; its owned buffer
contains no payload. Such a header snapshot is not a padded wire packet.
Event copies can share their small immutable header, not the original media
allocation. Logger capacity, log serialization fields, retransmission history,
RTP/RTCP transport, codecs, sampling cadence and memory limits are unchanged.

## Actual Native Regression

The separate test compiles and links the real packet and event classes, not a
reimplementation. On Y07, the pre-fix critical assertion exits5 because the
event still shares the media packet allocation. The repair passes nine
payload/padding combinations, metadata/extensions, CSRCs, copied events,
source clearing and exact header capacity. The latter capacity assertion is an
additional post-fix check. No production test dependency or diagnostic binary
is added to the runtime. These are not log-codec round-trip or whole-engine
sanitizer results.

Preserved binaries under `diagnostics/rtp-event-header-20261022-k/`:

- Before SHA256: `e8837a3fcbdc1da5af07c0f970686b30933751a7e0dd5cfe3b9294d0fd53d336`.
- After SHA256: `08911b618ce00de65444c9ecc81fc6727577e5501fd129129a3735daa862ac93`.
- Patch SHA256: `289058e9015d9e840840fca19cce47e37e0a18e743f2a83c9e21ce68e1db24e6`.

## Reproducible Dependency Source

WebRTC is a Git submodule; it cannot be patched through the root index.
The root46-patch series remains unchanged. The new dependency series pins
`third_party/webrtc@1f975dfd761af6e5d76d28333191973b258d82a8` and independently
replays its patch against a private index. Source verification requires both
the real root gitlink and actual dependency HEAD, checks all changed tracked
files and compares new files too. Temporary-repository tests reject changed
revisions/gitlinks, unreviewed edits, staged changes, wrong new files and unsafe
or duplicate series. Neither real index is modified.

The engine/source manifest binds this dependency revision and patch hash, plus
the verifier implementation. Do not flatten a dirty submodule into a root
patch or silently reuse an engine predating the dependency repair.

## Bound Artifacts

New engine SHA256:
`1fd52be849bab8f7c8024708d3892620bd011e98b88b16cef3d20e91a5269b5d`,
BuildID `b5aee673b6749eeb`. The actual no-test GN dependency gate, ARM64 ABI,
runtime dependency closure and source/overlay checks pass. The new source-bound
notice bundle still checks274 components/282 original notice files; no new
license exception or authorization is invented.

Diagnostic AMR SHA256:
`a39587b6751b003582427f98b34a2deb6498adcc96c5677c9ed81371626fe1bc`.
It keeps fixed JSAPI `9bf57371...`, scoped Mali, the same cooperative backend
and MPP inputs. Packaging initially rejects the stale default JSAPI stage;
the retry explicitly uses the retained source/ABI-verified9bf library, without
rewriting its manifest. No kernel/module, WPE data, refresh, JIT, isolation,
memory-policy or media-protocol change occurs. This timed diagnostic app8450
is not an ordinary/public package or a permanent WPE replacement.

Hardware soak and frozen host-suite results are recorded below when complete;
build/native-unit success does not certify the remaining long-run,
two-SKU, performance, IME, sandbox or public-release gates.

## Short Hardware And Host Results

Y07 receipt `current46-y07-rtp-header-native60-20261022-k/receipt.json`, SHA256
`0dba1b2cb076babf4226d73dc2a1754a4d030eeb7fea36923d1887ea18450224`,
passes60.050s/13 observations at9.992fps H264 encode/decode,640x480, with Opus
and new DataChannel round trips. Sustained PSS+SwapPss growth is6364KiB,
sustained FD growth0. Released FD growth0, PSS+SwapPss growth-3931KiB and no
new recognized exports pass the unchanged release gate. Sampler starts/stops,
the actor restores the host and removes app8450; independent pre-next-run checks
find MiniApp273, GPU suspended, PCM closed, package absent and taint0.

Warm/end/released weighted native estimates are5636096/15532032/8912896 bytes.
Matched-ELF symbolization checks all35 allocated sections and the BuildID.
At the repaired60s endpoint, event-header construction accounts for1048576
sampled weighted bytes and other COW-buffer allocations262144. The earlier
failed150s endpoint has18087936 weighted bytes in other COW-buffer allocations.
Different durations and random sampling prohibit a matched percentage claim;
these observations supplement the native ownership test, not replace it.
The private, redacted comparison is `rtp-event-header-20261022-k/`
`native-sample-comparison.json`; raw stacks remain private.

Full `npm test` passes, including the real Git/gitlink replay cases, parser and
capture hooks, plus existing independent ASan/UBSan modules. Log
`rtp-event-final-tests-20261022-l.log` SHA256:
`d9b28152844d7ec07f74b65c819964250c3c490d306cd535fa1aadef100b0390`.
The earlier k log is not a passing frozen suite: editing the running shell
script shifted its buffered read position and caused a late syntax error.
Standalone syntax checks pass; the final l run uses the stable script. Do not
rewrite that failed log or confuse it with the complete rerun.

## Long Window Remains Unaccepted

`current46-y07-rtp-header-heap900-20261022-l` uses the same package and guards,
heap/object/release counters but no allocation sampling. It fails on a missing
DataChannel heartbeat, not the memory threshold. The last complete metrics
span70.071s; PSS+SwapPss sustained growth7793KiB, FD sustained growth0 and
H264 encode/decode10.004/9.976fps. Native logs show host authority revoked
around75s, followed by source shutdown and peer closure. The actor restores
the host. This is not a completed15-minute or performance result.

The reader currently captures its `now` argument before filesystem reads.
A concurrent fresh publication can therefore appear to be from the future
at validation. This is a separate, testable race hypothesis, not yet proof of
this specific hardware revocation. Keep the original500ms authority deadline,
foreground/consent checks and privacy shutdown; investigate with controlled
publication ordering rather than relaxing permission or ignoring revocation.

The failed long-run receipt SHA256 is
`2812fa6b038c20720bd56a8c8a1cf1f810c400e740d21c70f75af571ede1bf52`.
Both outcomes are retained without overwriting earlier failures.

## Final Restoration And Retention

Independent `diagnostics/rtp-header-final-audit-20261022-k.json`, SHA256
`181c00e6119ede43262eec7fa5ba6909171bbbda9bb7adab7565efeb2de309d4`,
rechecks the same Y07 boot/MiniApp273-birth89 and taint0, no owned browser,
supervisor, compositor, fixture, injector or FD probe, no owned forward, absent
app8450, plane75 disabled, GPU suspended/utilisation0 and camera/PDM/MIC idle.
The query-only camera format remains960x720 NV12. Orange is not online in this
batch; no Orange driver/module operation or second-SKU acceptance is claimed.

Sealed AMR/package receipts are byte-verified into the home artifact archive
`rtp-header-20261022-k`; unstripped engine and exact build inputs are preserved
in `engine-symbols-1fd52be849ba`. The old4db engine remains separately retained.
The verified staging pruner removes602016462 bytes of AMR-identical expanded
runtime/native copies, keeping sealed artifacts, source, SDK and evidence.
Six additional already-sealed old package directories move to home with
recursive/hash comparison and original-path symlinks, not unique-data deletion.
Root free space remains above the20GiB reserve. Full adaptation remains active;
the next batch must test the authorization read clock and complete a real long
window before claiming sustained capture acceptance.

The later [read-completion clock report](CHROMIUM_CAPTURE_READ_CLOCK_STATUS.md)
records the independently verified900s Y07 local-capture result. It fixes a
separate reproduced authorization-read race while retaining this RTP repair;
the failed long window documented above remains failed. Wider adaptation and
ordinary/performance/public-release acceptance do not follow from that result.
