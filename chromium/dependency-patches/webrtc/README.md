# WebRTC Dependency Patches

The exact source is the Chromium gitlink `third_party/webrtc` at
`1f975dfd761af6e5d76d28333191973b258d82a8`, from
`https://webrtc.googlesource.com/src.git`. These patches are relative to that
repository, not the top-level Chromium checkout. Preserve its BSD LICENSE,
PATENTS and copyright headers. This is not a codec-patent grant.

`0001` prevents the RTC event-log ring from pinning full media packet buffers.
An independent header snapshot retains extension parsing and exact original
header bytes, including the padding bit. Payload/padding lengths are captured
as scalar metadata, so legacy and current log encoders retain their information.
No RTP retransmission history, log event count, encoder or packet transport
is disabled or reduced. Header snapshots are not serialized as wire packets.

`0002` removes the fake video-codec factories and their test-codec dependency
from `rtc_internal_video_codecs` only for `pen_production_embedder`. Actual
internal decoder/encoder factories and codec support remain unchanged.
Diagnostic targets retain their original fake factories.

From a clean checkout of that exact dependency revision, apply `series` in
order with `git -C <chromium>/third_party/webrtc apply <absolute-patch-path>`.
Then run `python3 chromium/verify_source.py <chromium>` from this project.
Verification checks both the actual root gitlink and dependency HEAD, replays
into private indexes, compares working files and rejects extra tracked edits.
Its output receipt binds both engine and dependency patch hashes. Never edit
the real indexes or substitute a different WebRTC revision to make replay pass.

The separate ARM64 diagnostic target is
`third_party/webrtc/logging:pen_rtp_event_header_tests`. It exercises the actual
packet/event classes, padding, CSRCs, extensions, copies and source clearing.
It is test-only and is not linked into Pen Browser or packaged. The pre-fix
test fails on actual Y07 because the event shares the full media allocation;
the repaired target passes. This does not alone certify a browser soak,
event-log codec round trip, whole-engine sanitizer or performance result.
