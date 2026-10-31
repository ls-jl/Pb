# MPP Encoder Initialization And Early Rate Updates

## Confirmed Defect

The production VEA returns `kOk` from `Initialize()` after scheduling its MPP
worker. A valid `RequestEncodingParametersChange()` before the worker reply
previously called `Fail("rate-config")` solely because `ready_` was false.
The pinned upstream VEA interface describes Initialize as synchronous acceptance;
rate-only updates have no extra RequireBitstreamBuffers precondition. The
adapter must accommodate the window its asynchronous implementation opens.

The added test executes the original request method and aborts: a legal
300kbps/15fps early update poisons the session. That failed baseline is retained.
This confirms a control-state defect, **not the cause** of the old device run
that failed after one encoded frame. That log lacks the readiness/flush/config
fields added later, and subsequent controls have not reproduced it. Preserve
the independent [rate and NV12 findings](CHROMIUM_NV12_ALLOCATION_STATUS.md).

## Repair

- Validate mode, rate, frame rate and codec constraints before retaining an
  update. Existing bitrate floors/ceilings, levels and quality policy stay;
  there is no guessed clamp.
- During native initialization retain only the latest valid rate-only config.
  A new size change in that window is rejected, not queued for another init.
- Apply the retained config on the existing sequenced worker before publishing
  buffer/info callbacks. A newer reentrant client request follows it instead
  of being overwritten.
- Deferred controls participate in the existing control count, so an already
  accepted Flush waits for their native result. Initialization failure clears
  the retained item; a late reply cannot revive a failed session.
- Invalid updates and newly submitted updates during Flush retain their old
  rejection behavior. This is not a complete control-state rewrite or proof
  that every possible `rate-config` failure has been removed.

`chromium/embedder/pen_mpp_video_encoder.{cc,h}` is the only editable source,
staged through the existing overlay map. No duplicate engine patch is added.

## Test Scope

`test_mpp_video_encoder_rates.py` executes actual NativeConfig, Request,
Initialized, ApplyRates, RateChanged, Flush and MaybeFlush methods under
ASan/UBSan. Codec utilities, worker scheduling, client/native ownership remain
explicit fakes, not whole-engine or driver sanitization. Cases cover1000 early
updates coalescing into one item, CBR/VBR, reentrant newer rates, invalid rates,
overlapping resize, initialization/rate-result failure, ignored late callbacks
and one ordered Flush completion. Real hardware concurrency is not fabricated.

## Build Binding

The ARM64 build retains55 engine patches and the WebRTC dependency patch.
New raw engine SHA256:
`f73b528f1678e416c17ff81374b92a8a4e13fabf1c1eee386f68e7565fff03a6`.
BuildID: `027c5125b67d4f42`. The GN graph rejects Shell/test dependencies.
Source-bound notice discovery covers274 components/282 original files. ABI,
dependency and notice checks are not independent legal/security clearance.

Only `pen_browser` and its engine notice manifest differ among696 payloads
from diagnostic540b. Weston, MPP encoder/decoder, licensed Mali, JSAPI and
launch policy remain bound separately. New runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-f73b528f1678-2dac7cc020a7b7a6`.
Evidence, original raw ELF and build records:
`/home/ls-jl/dictpen/chromium-artifact-archives/encoder-early-rates-20261024-cb/`.

Twelve unused old runtimes were copied and file-hash/mode verified into retained
home storage before retiring root copies; canonical links remain usable.
`retained-runtimes-20261024-cb/migration.json` binds the inventory. This frees
3542310912 root bytes without deleting rollback/SDK/source/WPE/user data;
the20GiB reserve remains enforced.

## Device Regression Boundaries

A fresh Y07 native-direction GPU WebCodecs case passes48 native encoded/decoded
frames across CBR/VBR and eight rate/size phases, with scoped Mali, MPP
FD/library/output and marker evidence. It restores the host and releases
app8450/processes/forward. It does not prove that an early rate arrived in that
real run; the deterministic timing case is the host production-method test.

The fresh four-direction followup passes192 native encoded/decoded frames and
32 held phases through real72 rotation restarts. Its receipt SHA256 is
`51e552162fc0fb80567f6e47d4612e058743b709527e2ceac49e70823f75faf2`;
the native-only receipt is
`b431ce887447e9f1e2e20faf78cbc13591abdd8041b13910c2781b1f508e1838`.
Both retain actual MPP evidence and scoped Mali, not just hardware preference.

The separate native RTC regression finishes with640x480 H264/Opus,307 video
callbacks/decoded frames and8 DataChannel echoes; final cumulative drops are0.
Native hardware encoder counters pass241 and flush reports reach304, without
rejected rate updates. However, two320x240 quality-policy selections and real
resize/reinitialization cycles remain in the log: this is not uninterrupted
all-hardware sending. Local1280x720 H264 has583 callbacks and13 cumulative drops;
do not transfer the RTC zero-drop observation to local playback. RTC receipt:
`3a0789d4ea42c3306db3c48010025dc57e8dc0a91ded5aa1dc9e5d0ed172aa5a`.

Full `npm test` passes, including the source/method sanitizers; the final
targeted test additionally covers ignored late init and unchanged config before
ready. `npm run check` exits0 with its existing optional cnpm advisory.
The host fixture's missing counter/invalid assert syntax were corrected without
weakening production checks; the separate original-method failure replay still
aborts as expected. A baseline reproduction snapshot and final source snapshot
are retained, rather than treating a host compile error as a runtime finding.

All three test cases restore MiniApp273/birth89 on the same Y07 boot/taint0;
app8450, owned processes and forwards are removed, capture stays unused and
stock GPU runtime state returns to suspended. No paid game, Douyin, camera/mic,
Orange KO, firmware modification or user-profile deletion occurs. This is not
sustained/performance, physical video quality, the intermittent-error attribution
or full adaptation acceptance; the complete goal remains active.
