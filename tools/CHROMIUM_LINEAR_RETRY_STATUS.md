# Chromium Allowed-LINEAR Retry

2026-10-23. Based on `cada8ab` and the preceding offscreen matrix, this batch
changes the real allocation owner rather than relabeling consumer metadata.
The complete Chromium adaptation/performance/release goal remains active.

## Production Change And Failure Tests

Patch `0480-retry-allowed-linear-gbm-allocation.patch` changes only
`ui/gfx/linux/gbm_wrapper.cc`; it is entry50 in the canonical patch series.
After a mixed explicit request returns NULL, retry a LINEAR singleton only if
LINEAR remains in the filtered advertised list. Singleton requests, unsupported
formats, blocked LINEAR, successful mixed requests and implicit caller fallback
retain their existing semantics. Import verification and final-size allocation
use the same selected request. No flags21, GPU-name guess, forced format or
modifier rewrite is introduced.

The verification loop now rejects plane counts outside1..GBM_MAX_PLANES before
filling fixed arrays, and aborts on failed FD export. Its owned BO/FDs are released
on these failures. Tests compile the actual allocation and unchanged blocklist
methods, replay the patch into the pinned baseline and compare the whole file.
The baseline fails the LINEAR-retry expectation and reproduces an out-of-bounds
response under sanitizer injection. The candidate passes16 cases, including
import/final-size failure, filtered capability refusal,1x1 reuse, alias-ref
ownership, maximum planes and first/second FD-export failure. No failed driver
response was injected on hardware; GBM/type/logging boundaries are mocked in
the host ASan/UBSan run, not the whole engine.

Method receipt: `diagnostics/linear-fallback-methods-20261023-a.json`, SHA256
`ab26c9f83ace106e5af9bcdad9543b6af9b4b9e835ea3185d3cccc1a3d73f247`.

## Build And Bound Artifacts

Source remains `d3091a1912a6669eb7bf4afac17352c9c314b04d`, now50 patches plus
the existing single WebRTC dependency patch. Six compile jobs and link pool1
perform a real recompile/relink in123.7s. Existing no-LTO/no-PGO settings and
memory/refresh policies stay unchanged. The production dependency graph remains
11061 targets, with no new Shell/web-test/test-support dependencies.

New unstripped engine SHA256:
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.
The old b4f9 engine, pen_state and provenance/build records (11 files total) are preserved
under `/home/ls-jl/dictpen/chromium-artifact-archives/linear-fallback-baseline-20261023-a`;
the entire7.4GiB build cache is not copied. No prior manifest is edited.
Fresh GN notices bind274 components/282 files to the actual new build.

Frozen570 inputs: `diagnostics/linear-fallback-inputs-20261023-a.json`, SHA256
`12b14c6ae7fff4bf88048f49dda1317cdd64301289f39a9008aa9d201f115467`.
Full `npm test` and CLI exit0 before installation; existing advisories remain.
Host-test log SHA256:
`378de88e9ae1448e39031fea39237ee0da38e5b17fce94e3fea4d15b579acf6d`.

Under `/srv/wpe-build/chromium-pen/runtimes/`:

- Diagnostic: `pen-m150-4070eafb34be-6e27e758ced7f37e`,85 checked ELFs. Versus
  the preceding49-patch diagnostic, only engine and notice manifest differ;
  the other696 payloads are identical.
- Standard: `pen-m150-4070eafb34be-b37581d465f2b5f4`,84 checked ELFs. No
  allocation observer or marker; standard/media packages share all696 payloads
  and the packaged manifest.

Sealed8450 archives/receipts live under
`/home/ls-jl/dictpen/chromium-artifact-archives/linear-fallback-20261023-a/`:
`diagnostic/` SHA256 `db707171ce7f93125419cdb1ad3da99431db315ece0b419f1f9a5f598e4e8c2c`,
`ordinary/` SHA256 `36cd8499e19676c702ec1f1c64527fed62fc41e2d9efe3cad8ed90fce4267327`,
`media/` SHA256 `d99a10dac166b678707d42a5a430e9b908f9161b8e3ac8355c04c09ec61a53d9`.
All actual ZIP runtime/JSAPI bytes, ABI and dependency bindings are checked.
No driver/kernel/JSAPI/backend/codec implementation change occurs.

## Actual Browser Allocation And Regression

Only AArch64 Y07 `7G12000010905426` receives installs. Four diagnostic sessions
each show two complete production sequences: mixed1x1 failure, successful
LINEAR1x1 allocation, successful FD_MODIFIER import, successful full-size LINEAR
allocation. Eight final BOs across four directions genuinely report modifier0,
ABGR8888, one plane and offset0. The temporary validation-import BO reports
MOD_INVALID; this raw value is preserved and is not the final exported BO.
PID/birth/session/inode checks confirm the observer only maps in GPU, not
Browser, Renderer, utility, Zygote or Weston. Actual scoped Mali/WebGL and
four-direction retained marker/circle pixels pass.

One canonical native timing log directly observes three received Wayland
sources at client1/54/147:568x1210, stride2304, offset0, modifier0, transform0,
scale1 and full opaque region. Copies in later log snapshots are not extra
observations. Analysis: `diagnostics/linear-fallback-analysis-20261023-a.json`,
SHA256 `53ea27c27368a1ed9da25c166e8e6cc483f8231b7d553e436469e13775e53f22`.
Twelve physical short strokes produce12 ends/0 cancels. The single traced heavy
window remains15.476 updates/s, P95 interval118.7ms, with different realized
scroll distance from earlier samples: **no controlled speedup or performance
promotion**. This patch does not add RGA output or alter fence/clock policy.

The separate ordinary package has no CDP, capture lease, test URL or deadline.
Two real GPU menu/address-editor/power rounds pass; first presentation2.339s/
2.004s and code74 user exits0.994s/0.999s. The unchanged-text owned keyboard
actions are not new Chinese/selection/composition acceptance. Ordinary receipt
SHA256 `759572c715ddc10dd02cde07c590fc5439591b8d37cdf17fb6115e0f987fd60a`.

The same standard payload also passes eight local-media checks:

| Mode | Local callbacks first/final | New local drops | RTC callbacks first/final | New RTC drops |
| --- | --- | ---: | --- | ---: |
| native |31/571|12|13/299|0|
| rotate90 |34/581|14|15/302|0|
| rotate180 |32/574|17|15/303|0|
| rotate270 |33/576|19|15/305|0|

Local decoding reports PenMppVideoDecoder; RTC uses native MPP frame/library/
device-FD evidence because webpage decoder stats are redacted. H264/Opus,
audio progress,8 DataChannel messages each way, actual scoped Mali and scanout
RGB33/150/243/object-fit checks pass. These are short page-local peers, not
external interoperability, full-rate/no-drop, acoustic-volume or HEVC acceptance.
Media cleanup is signal-assisted, not another Home-only result. Receipt SHA256
`7e0cdf30e5b5ef44a9fff1278428aa01eb383f5f4abb699fd881718a1bc87a50`.

## Cleanup And Remaining Boundary

Independent final audit SHA256
`77312812734f394ecb269e85fe7540e90eaca45cf228269b177bfc0cae7db87e`
binds unchanged boot/MiniApp273/birth89/taint0/crash counter, sole MiniApp DRM
master, FB0 on75/89/103, GPU suspended/utilisation0, idle RGA and no owned
process/app8450/directory/forward. WPE8449/data are preserved. Hash-matched
expanded/native staging removes about1.8GB, plus389583267 duplicate tmpfs archive
bytes; source/SDK/cache, canonical runtimes, sealed archives and evidence remain.
Root reserve remains above20GiB. Orange is online after reboot but has no GPU
node/modules; its old ownership is invalid, and no load/unload is attempted.

Next: qualify live producer synchronization, source retention and rotated RGA
output while retaining the GL fallback. Received acquire-fence remains absent
in this diagnostic; offscreen glFinish is not a production synchronization
contract. Keep the49-patch rollback and do not claim stutter/tearing fixed,
performance gates met, public/security approval or full adaptation completion.

The [source-sync follow-up](CHROMIUM_SOURCE_SYNC_STATUS.md) qualifies the new
LINEAR producer with the opt-in explicit protocol. Two sampled acquire fences
are still active on arrival; one is absent. It also closes backend SDK-header
input binding. This is not an implemented RGA consumer or performance promotion.

## Orange Missing-GPU Follow-up, 2026-10-23

After renewed user testing authorization, AArch64 Orange `MEB0400008900794`
receives the same sealed standard AMR `36cd8499...` above. Its current boot is
`c7bd3948-1e9f-4e5b-a15e-c8ce587e2f84`, stock kernel5.10.160/#5,
960x266/framework270. There is no Mali node or loaded Mali module. The older
boot's retained-module receipt is not reused; no module is loaded or unloaded,
and no kernel/boot/DTB or GPU policy is changed.

The existing `ordinary_lifecycle_trial.py --device-profile x7-landscape
--gpu-unavailable` verifies ten fresh CLI frame/registered-Home cycles in one
installation. Every session actually presents using `cpu-unavailable`, exits
orderly, and preserves the seeded eight tabs, navigation stacks, two Profiles,
history, bookmark and settings. The additional10+20-second stopped observation
finds no stale restart. This is native-layout CPU fallback acceptance, not
Mali, four-direction, physical menu/IME, media or heavy-page performance testing.

- CLI start to presentation:1.026-1.217s; registered Home to exit:0.550-0.625s.
- Minimum sampled MemAvailable:354800KiB; host FDs remain136. Whole MiniApp
  post-warm-up PSS+SwapPss growth is987KiB, including framework/stock activity,
  not an isolated Chromium allocation measurement.
- Full `npm test` passes. `npm run check` exits0 with the existing optional
  cnpm/Node advisories. Test-log SHA256:
  `432f2522442ac01f93d4b20e8961d3b31ce38ef5f66beb8b1ccd754e42e11454`.

Raw receipt is under the diagnostics root at
`linear-fallback-orange-unavailable-20261023-c/receipt.json`, SHA256
`98f84e094ba723587e94013f20711abe117c5db3f9ae02dfabed57553dba5c69`.
Independent checks recompute its source hashes, all ten data audits and resource
summary. Final reads preserve boot/MiniApp1734/taint0 and WPE8449, with planes75,
89 and103 detached, and no owned browser/Weston/supervisor, app8450 or temporary
trial directory. An unrelated PenChat app is switched away through normal
framework navigation, never killed or deleted; its process is not counted as
a browser leak. Orange GPU admission remains separate and untested this boot.
