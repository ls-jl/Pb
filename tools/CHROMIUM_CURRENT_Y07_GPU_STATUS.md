# Current Y07 GPU Regression, 2026-10-20

Latest engine44 video matrix evidence is in
[GPU Video Color Matrix Repair](CHROMIUM_VIDEO_COLOR_STATUS.md). The results
below retain their exact older engine/JSAPI identities; they are not implicitly
promoted to the new build.

[Engine44 capture regression](CHROMIUM_COLOR44_CAPTURE_STATUS.md) separately
records real Y07 camera/PDM, native H264 and GPU source-lifecycle evidence.

This batch follows the [GPU-primary objective](CHROMIUM_GPU_PRIMARY_GOAL.md).
It advances actual current-engine hardware acceptance, not the complete browser
or public-release matrix. Engine, frontend, JSAPI, driver and media protocols are
unchanged; only host-side collectors/tests and this evidence index change.

Same-engine follow-ups now include
[ten adaptive-MSE resource cycles](CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md) and
[fifteen native GPU dense-page windows](CHROMIUM_Y07_SUSTAINED_STATUS.md).
These use the complete native proc-FD observer. Resource screens pass, but
dense-page KMS interval P95 remains67.55ms; pacing, physical scanout, arbitrary
IME selection/composition and the wider current-build/SKU matrix remain open.

## Device And Frozen Artifacts

Only Y07 `7G12000010905426`, AArch64 Linux5.10.160, is operated. Its real system
configuration is568x1210, framework/touch180, zero offsets and configured
`/dev/input/by-path/hyn_ts`. The spoofed Android model is not used for selection.
MI6 receives no device command. Existing system `/dev/mali0` is preserved;
`existing-device-only` never loads or unloads a module. MiniApp273/birth89 stays
running throughout the cooperative hole trials; no run.sh entry is used.

All paths below are relative to `/srv/wpe-build/chromium-pen/`:

| Input | Identity |
| --- | --- |
| Unstripped engine | `be677e78310f92a063bb93b7d24b0bdb0a5880d099e46695d17b5627198605b6` |
| Packaged engine | `6deb7283e2c5c459469f8a73e15ca78fcd064df7e777aa084e82aa7259a14776` |
| Runtime | `runtimes/pen-m150-be677e78310f-ce7fd6ac` |
| Runtime manifest | `5453b192b6c3b49b1c98f4d4bcc117259560d8841635aa6975e01d2581fc14fc` |
| JSAPI | `d143554fbc8e27b1d90f190be0f6af8e166c4dee20971b4906ca4b1e56523be2` |
| Ordinary AMR, `packages/miniapp-ho92f2wh` | `39c249932513bda65f3451f2c84eaf7493f820c92896e58b9b3813d52d9d40ff` |
| HEVC diagnostic AMR, `packages/miniapp-mj4u5gz1` | `e79770eb26b628cf9e6f619186cade6fd753115af11f482335dfc15f2070e60b` |
| Capture diagnostic AMR, `packages/miniapp-naf_gj6i` | `4e1ecb8283caab1b0bd5eb2f8d67e86c4412a9649a8b8136d5776a84fe563b09` |

The ordinary archive has no CDP, capture lease, deadline, fixture URL or WPE
import. Diagnostic packages explicitly enable a600s lease and owned loopback
fixtures; no diagnostics enter the ordinary package. Both new AMRs pass runtime
verification of84 AArch64 ELF objects, dependency closure and JSAPI provenance.
No engine rebuild or hand-edited manifest is claimed. Development package names
retain `gpu-private`; this is not a categorical license restriction or approval.

## Actual Results

- Ten ordinary CLI frame/Home cycles select real GPU each time. Seeded eight
  tabs,32 navigation entries, spare Profile, bookmark/history and active tab
  remain intact. Presented-ready takes1.539–1.964s; Home cleanup0.567–0.587s.
  Warm MiniApp FD growth is0 and PSS+SwapPss growth12KiB. Largest sampled owned
  PSS+SwapPss is234809KiB, not a continuous peak or heavy-page benchmark.
- Two ordinary physical launcher/menu/power rounds report native
  `gpu/essential=1/hardware=1/compositing=enabled/mali=1`. Process maps confine
  Mali to GPU and Weston. Tabs, overflow, History, Bookmarks, Profiles, Privacy,
  Settings and Appearance open. Presented-ready is1.991/1.933s; power exit
  is0.732/0.763s and the actual launcher label recovers.
- Request-specific textarea opens without a simultaneous global request.
  Owned MiniApp Done/Cancel submit unchanged `about:blank` and restore input.
  These are **not** natural IME terminals, character/Chinese/OOPIF, selection or
  composition acceptance. The prior public-SDK capability gap remains.
- GPU HEVC MP4 and MSE each decode60 native frames, with57 observed playback
  callbacks in the first run. WebCodecs verifies12 pixel/timestamp samples.
  Decoder is `PenMppVideoDecoder`, output DMA-BUF, with an actual MPP device;
  software fallback cannot pass. A Mali WebGL readback verifies actual pixels.
- An independent native host sender supplies H265/Opus and bidirectional
  DataChannel. The first GPU WebAudio receiver observes122 video callbacks,
 577536 decoded audio frames and nonzero energy. This is not same-browser RTC,
  a cloud-game test, acoustic quality or sustained throughput certification.
- Real unchanged video30 NV12 at3264x2448 and PDM produce adapted640x480 camera
  media. VP8/H264 recording replay verifies34/32 video frames and151552/150528
  audio frames. H264 requires native hardware encoding. Both paused recordings
  finalize once after native Stop, without page `recorder.stop()`.
  VP8/H264 local RTC, DataChannel and24-frame H264 WebCodecs also pass.
  Media stays bounded in RAM and is discarded; no user recording is retained.

### WebAudio Lifecycle And Failed Collector Trial

The first lifecycle attempt fails while `ls -l /proc/<gpu>/fd` returns nonzero,
before context operations. Its output does not establish which transient FD
caused that failure; it remains failed, restored and unpromoted. It is not
evidence of a browser crash or successful suspend/close.

The collector now uses shared `device_fd_present()`: verify live PID/birth,
resolve FD links individually, tolerate only a link that has disappeared,
reject unreadable existing links, recheck the owner and require the real device
target. Transport, permission and malformed replies remain failures. Real-host
FD/open/close and injected error/identity tests exercise this implementation.
The explicit context-test admission adds only scoped-GPU Y07 alongside the
existing CPU X7; wrong profile/GPU/trace/graph combinations still fail preflight.

Same-engine retry b retains the connected source node, with no forced GC:

| Window | Decoder clock | Remote-source callbacks | WebAudio Process |
| --- | ---: | ---: | ---: |
| Active |212|212|795|
| Suspended |0|0|0|
| Resumed, same Renderer cohort |210|210|787|
| Closed, source still retained |0|0|0|

Actual decoded audio frames/energy increase after resume; live video continues
after close. These finite trace windows are not latency or performance samples.

## Evidence And Cleanup

Receipts are `diagnostics/<directory>/receipt.json`:

| Directory | SHA256 |
| --- | --- |
| `current-be-y07-gpu-lifecycle-20261020-a` | `e9e73ee58040bec88e43921bbb88e8f66dcb518f26c5dc0bca5bd68111ed5533` |
| `current-be-y07-gpu-ui-20261020-a` | `4df4102f63ca6deae689a38d27b92777a11235c79c58b2f1292059763592286e` |
| `current-be-y07-gpu-hevc-webaudio-20261020-a` | `4f10389b2e843d431b9c95a6c46bbf3fd545f5f6a2f463136fbae46f8e3cd38c` |
| `current-be-y07-gpu-capture-20261020-a` | `c89073c754ff344473fbba8d79c34eda2e88d902fc98c333f40d067baeb377b6` |
| `current-be-y07-gpu-webaudio-cycle-20261020-a` (failed) | `9a332659bd241e981a9922ad133e66c565cdbd2666170f82d323c788008c2d44` |
| `current-be-y07-gpu-webaudio-cycle-20261020-b` | `bdd53e0a19b844baa66e709a0d9d1b8b4acff69f436274310128010b5cfc44b6` |

Independent `diagnostics/current-be-y07-gpu-final-cleanup-20261020-a.json`
binds all six raw receipts and collector inputs; SHA256
`bf486a40a2d644a58902b4372ec2241e045b01bb558bd6b58971ac55833d177f`.
Test app8450/data, processes, diagnostic forwards, host sender, capture PCM,
MPP sessions and owned planes are gone. MiniApp remains sole DRM master,
primary54 live and75/89/103 disabled, MIC OFF, taint0, stock Mali node preserved.
WPE8449 and user data are not changed. An initial audit suffix-selector error
is corrected to exact directory equality before publishing this receipt.

After dry-run/full archive comparison, four expanded package runtime trees are
removed:1148205752 logical bytes. Sealed AMRs, canonical runtime, source, SDK and
all failed/passing evidence remain; this is not an RSS saving. Cleanup receipt:
`diagnostics/current-be-y07-gpu-package-prune-20261020-a.json`.
SHA256: `b28a6c1e55d14c01cdd8a489850d74a8e6cddf551d021a07d8cf3e19ca37bfc7`.

Final frozen-source `npm test` passes, including the new FD/admission tests and
existing native ASan/UBSan suites. Log
`logs/current-be-y07-gpu-npm-20261020-b.log`, SHA256
`7d56576dbf6479067ec6fd0a4cea4854873fc93c8a1f9a5e912318c2da272535`.
This does not imply vendor-library or whole-Chromium sanitizer coverage.
`npm run check` returns0 with the existing optional cnpm recommendation and
Node HTTP-parser deprecation warning; log SHA256
`9ae5e8e9a38e6c2e5649c4f63bfec22a95de2a6e4eb5be8d5a38694ab3e8089d`.

## Four-Direction IME Follow-Up

The same engine/runtime/JSAPI now also passes the explicit auto-textarea GPU
diagnostic in `packages/miniapp-dpdsnp6k`, AMR SHA256
`d691d44914b0a3cdec1a77a7343917eafcfde89ced1261eb29e690b6cffeac6b`.
This is a600s CDP/capture/loopback fixture package, not ordinary-package parity.

| Mode | Panel / content viewport | Absolute output | Retained circle | Presented-ready |
| --- | --- | ---: | --- | ---: |
| native |568x1210 /568x1130|180|98x98|1.974s|
| rotate90 |1210x568 /1210x524|270|98x98|2.641s|
| rotate180 |568x1210 /568x1130|0|98x98|2.945s|
| rotate270 |1210x568 /1210x524|90|98x98|2.684s|

Each direction requires four physical marker taps, failed-pair multitouch replay,
unscaled retained raster, progressing Mali/WebGL, scoped maps and three real
editor sessions in a cross-process iframe: `abc` -> `abc中`, backspace to empty,
then literal `q` followed by owned Cancel. Parent text and input count stay
unchanged. Every request owns its session, scene gate and terminal. Cancel keeps
already-applied preview text; this does not assert rollback, natural system
Confirm, noncollapsed selections or composition metadata.

The first attempt remains failed: Space accepted the system's predicted `quiet`
instead of literal `q`; the browser actually received trusted `quiet`. Trial b
adds primary candidate snapshots and passes with Space, but is not the final
deterministic procedure. Trial c verifies the measured blue literal candidate
ROI `(10,682,47,719)` and explicitly taps `(27,696)`. Prediction words are not
part of that ROI; an unknown glyph/layout prevents the tap. The ROI hash is bound
to b's four real snapshots, not inferred from the observed DOM value. No user
dictionary, predictive-input setting or browser input behavior changes.

The collector also distinguishes an absent framework crash-counter file from
an existing zero. It never creates the file or hides permission, symlink,
directory, malformed-value or transport errors. Before/after state is
`{present:false,count:null}`; MiniApp273/birth89 and taint0 remain unchanged.
The earlier raw receipts retain their original schema and assertions.

| IME receipt under diagnostics/ | SHA256 |
| --- | --- |
| `current-be-y07-four-ime-gpu-20261020-a/receipt.json` (failed) | `cb34f84f27a8e1733f60812f39bce0c87aa9a7bc925eb9e971897eb2ad33a5ce` |
| `current-be-y07-four-ime-gpu-20261020-b/receipt.json` (Space observer) | `0fb0ce610827909cc7cf7c79507cedc4ca2766b5358308d9a733cfedcbdcb4bf` |
| `current-be-y07-four-ime-gpu-20261020-c/receipt.json` (literal selection) | `4dc42e77d7ea0bfd284f06cd2903657b6527f269dd71883673825b1b24644ea5` |

### Media Observation Boundary

Four-direction remote-media attempts a/b remain failed and restored. The b
receipt captures the actual third failed FD census: `ls` reports that FD138
vanished while enumerating the live GPU. This is known entry churn after three
bounded retries, not permission loss, a vanished process or a decoder result.
A separate native-only instrumented run passes; it is not four-direction proof.

Functional media observations now separate owned memory/identity sampling from
the optional complete FD census. They still require real MPP mappings, a live
process's actual device FD, progressing decoded pixels/audio, scoped Mali,
640MiB protective PSS+SwapPss and80MiB system headroom. Memory-only observations
carry `descriptor_census=not_requested` and omit FD counts rather than reporting
zero. Complete descriptor/retry/counting logic stays in resource-lifecycle tests;
their summarizer explicitly refuses memory-only observations. No leak, exact
active-FD count, decoder, image or memory-budget criterion is relaxed.

### Four-Direction Independent H264 Reception

GPU diagnostic `packages/miniapp-be1au48w`, AMR SHA256
`abec22da5d797ff61b0ce09a53734ba4e8ee93d80d8ed2d2f78b24327668130e`,
uses a temporary allowlisted LAN fixture. A separate owned desktop Chrome151
sends generated1280x720 H264, Opus and DataChannel; the pen remains M150/be677.
Neither endpoint captures a physical camera/microphone or uses a cloud account.

Final c passes all four distinct native-menu rotation sessions: connected peers,
eight messages each way, actual direct MPP/device ownership, DMA-BUF output,
continuing decoded-frame reports, decoded audio and scoped Mali. Three retained
inside points read `[33,150,243]`, letterbox `[32,33,36]`, in every direction.
These are retained-FB observations, not physical no-tearing certification.

| Direction | First / final video callbacks | Final decoded frames | Dropped-frame delta in sampled window | Host encoded frames |
| --- | ---: | ---: | ---: | ---: |
| native |23 /844|838|0|867|
| rotate90 |24 /848|837|0|865|
| rotate180 |24 /849|837|0|867|
| rotate270 |25 /857|853|0|867|

Initial cumulative drops are1–3; zero window delta is not zero-drop startup or
end-to-end delivery. Largest sampled owned PSS+SwapPss is312288KiB, lowest
sampled MemAvailable410120KiB. Sampling overhead, unpaired runs and different
host/boot state prevent a memory/performance improvement claim.

| Remote-media receipt under diagnostics/ | SHA256 |
| --- | --- |
| `current-be-y07-four-remote-gpu-20261020-a/receipt.json` (failed) | `8d33084ec52cbc5ca8c25546f543b3a357d204de081fd9044703fe3d746979ba` |
| `current-be-y07-four-remote-gpu-20261020-b/receipt.json` (FD churn) | `ff4948c402f2e9c09e5c80bd8a31424148aa7f5db53fc94de2efe594917eebe6` |
| `current-be-y07-native-remote-observer-20261020-a/receipt.json` (native only) | `5df40f5978de025fe07ad0a6e4ef4027a51c54e2c69216bd0d1924f13e026a31` |
| `current-be-y07-four-remote-gpu-20261020-c/receipt.json` (final) | `21d9144bc8903d4eca3c57dbb350d1f4dd13c9a79635046dacc011ec40cdb734` |

### Four-Direction Native UI And Final Cleanup

`packages/miniapp-f8i5umg9` is the same GPU runtime with explicit loopback UI
diagnostics, AMR SHA256
`cb50c2c9341ab09b23bce37980321a56ecc39b9155068ca4a7f26e395eabe735`.
All four menu-rotation sessions pass trusted marker touches, Mali/WebGL/scope,
panel-header seam pixels, actual light/dark preference writes and en-US/zh-CN
changes including `navigator.language`. This does not independently retest
HTTP Accept-Language. Portrait uses2x3 and landscape3x2 overflow geometry.
Portrait checks eight Tabs, first/middle/last positioning, inactive/active close,
ninth-tab refusal, menu mutual exclusion and consumed outside dismissal.
Landscape exercises real list scrolling and its Settings child. No successful
preference is supplied by direct DB writes; only fresh fixture initialization
uses the production Store helper. These remain diagnostic-package results.

Receipt `diagnostics/current-be-y07-four-ui-gpu-20261020-a/receipt.json`, SHA256
`96922b484e44b824fc68e67d5364f7d235e80e21c5f1e8483c6a57b6ca2983bc`.
`diagnostics/current-be-y07-four-final-cleanup-20261020-a.json` independently
binds all eight new successful/failed receipts, source-frozen tests and archives;
SHA256 `8f6efde207b67b2766265bef87e188dd314fb81df38fd865b143722ec62bab45`.
MiniApp273/birth89, taint0, missing crash counter and stock Mali node persist.
All test apps/data, eight remote directories, browser/host actors, diagnostic
forwards, temporary LAN listener, MPP sessions, capture PCM and owned planes are
released. Only MiniApp primary54 remains live; MIC OFF. Whole retained kernel
log has no matches for the audited warning/oops/GPU-fault patterns. No firmware,
WPE data, phone, system module, cloud-game account or permanent engine switch
is touched. A subsequent read also finds no `/run/pen-browser-*` directories.

Final frozen `npm test` passes with unchanged Python/check-repo source hashes,
including existing ASan/UBSan and the new counter, candidate, actual sampler and
strict census-rejection tests. It does not sanitize all Chromium/vendor code.
Test log SHA256 `a862af24b2de6750dce4c69cd7d6e2aca109715fffa73f27f9958565d5ecdfad`;
frozen receipt `diagnostics/current-be-y07-four-frozen-tests-20261020-c.json`,
SHA256 `cd39933d0ea8b22e22161ec5d00ceeedc56b05309699cc00dc0fe6526e6705c0`.
`npm run check` exits0 with the existing cnpm/Node warnings; log SHA256
`fbaff8a020e0cfd31550f9c4e630820cddffcbb21df5235b14e322cceb216e38`.

Dry-run and exact AMR comparison precede removal of six expanded runtime copies,
1722308628 logical bytes; all three sealed AMRs are rehashed unchanged. Source,
canonical runtime, SDK and failed evidence remain. Cleanup receipt:
`diagnostics/current-be-y07-four-package-prune-20261020-a.json`.

The subsequent [strict resource follow-up](CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md)
adds actual current-Y07 GPU ten-cycle adaptive MSE/release evidence using complete
native FD observations, unlike the memory-only functional samples above. Its
source, failed trials, plateau bounds and limits remain separately recorded.

Remaining gates include current-engine ordinary four-direction/fullscreen/input and
performance matrices, natural IME/selection/composition capabilities, independent
real-source transmission on Y07, sustained/matched-SKU GPU tests, compatible
missing-node kernel deployment and security/license/public-release acceptance.
No HEVC encoding, physical no-tearing claim or full adaptation is inferred.
