# Current49 Standard GPU Regression

2026-10-23. This is new current-engine acceptance evidence, not a performance
fix, an engine rebuild or promotion of an earlier experimental visibility path.
The full Chromium adaptation goal remains active.

## Bound Standard Runtime

Engine `b4f9490990c7409ce8e1fbbb0d04fe1bdfbf0e2b80205fe7494d8c1c87823217`
retains the49 production patches and11061-target dependency gate. JSAPI is
`9bf57371925399da223233a18fa4a16bd4702aa50ee4ab7f8937f79424fbb942`.
No engine Ninja, kernel/module operation, GPU driver, clock, queue, refresh or
memory-policy change occurs. The newly assembled native runtime uses:

- Default direct visibility, GPU tile raster and scoped Mali composition.
- Native supervisor/posix_spawn and cooperative MiniApp hole, not run.sh.
- Existing-device GPU policy, official direct MPP, H.264 encoder and Main8
  decoder capability; CPU cached output remains available for startup fallback.
- No gpu-v1/worker/copy visibility, CPU-tile, external-frame-clock or repaint
  window marker. Previously rejected presentation experiments remain disabled.

Canonical runtime: `runtimes/pen-m150-b4f9490990c7-45c167d804edc824` under
`/srv/wpe-build/chromium-pen`; manifest SHA256
`301daa218cd38f34720f14aa0a34e228acac57e2a6d923f6a381f3816b33150b`.
All84 runtime ELFs pass AArch64 ABI/dependency checks; JSAPI is checked separately.
The current Mali blob/EULA hashes are verified. The diagnostic variant name is
not a blanket private-distribution requirement for every GPU package; actual
source/license, patent, security and hardware release gates remain separate.

## Ordinary Four-Direction Capture

Only measured AArch64 Y07 `7G12000010905426` receives mutations. MiniApp273/
birth89 and boot `a352f245-567b-49d6-a2a1-75a1a86c3b7d` remain unchanged.
Orange is authorized but absent; no result is inferred for it.

The ordinary8450 package has no CDP, browser capture endpoint, diagnostic
deadline, startup test URL or WPE-data import. A fresh owned database selects
the loopback capture fixture as homepage in each independent installation.
Read-only MiniApp primary snapshots inspect framework controls, not browser
pixels or optical tearing. No raw audio/camera content is saved or transmitted.

| Relative mode | Panel | Page viewport | Absolute output | Home cleanup |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.793s|
| rotate90 |1210x568|1210x524|270|0.777s|
| rotate180 |568x1210|568x1130|0|0.764s|
| rotate270 |1210x568|1210x524|90|0.758s|

Each case verifies scoped Mali maps and actual hardware renderer state, then
parent microphone consent, independent child denial/camera consent, removal of
the live iframe, fresh-document consent, native Stop, control-center revocation
and reconsent, and Home with live tracks. Request tokens and PID/birth/client IDs
bind the parent and recreated cross-site child to their actual renderer owners.
Both documents lose physical capture when the control center opens; closing it
does not automatically resume capture. Native Stop/Home close PDM and camera
ownership, restore MIC OFF and preserve the original camera format/system volume.
All four exits are `host_stop/143/shutdown=orderly`.

Matrix: `diagnostics/current49-standard-y07-capture-20261023-a/receipt.json`.
SHA256 `27014f8a3371a5c69543a5ca9f02b4c4c3292922343a9ad58878f7ee0d5ee46e`.
The per-case receipts and logs retain actual frame counts, source format,
permission decisions, process identity, source closure and cleanup checks.
This is bounded capture/lifecycle coverage, not media quality, recording,
independent transmission, every-menu performance or natural IME acceptance.

## Separate Media Regression

The same696 runtime payload entries and packaged manifest are used in the
separate600s diagnostic package. Unlike the ordinary matrix, this actor uses
explicit CDP and retained browser scanout capture. All eight workloads pass
after actual native-menu rotation/restart, without refreshing or replacing the
engine, driver or decoder implementation:

| Relative mode | Local callback count, first/final | Local new drops | RTC callback count, first/final | RTC new drops |
| --- | --- | ---: | --- | ---: |
| native |33/578|13|14/302|0|
| rotate90 |33/574|11|15/301|0|
| rotate180 |34/572|13|15/300|0|
| rotate270 |34/577|17|15/301|0|

The actual decoder is `PenMppVideoDecoder`, with progressing MPP frame reports,
official libraries and `/dev/mpp_service` retained by the live owned GPU process.
Every workload uses DMA-BUF, not the CPU cacheable-output experiment. Scoped
Mali/WebGL, decoded center RGB33/150/243, retained scanout and object-fit
letterboxing pass. Both RTC peers connect, H.264/Opus and PCM progress, and eight
DataChannel messages pass each way. These page-local peers are not independent
remote-sender, interoperability, full-rate video, acoustic-volume or long-session
acceptance. Zero *new sampled* RTC drops does not mean zero startup drops.

The final media cleanup records `cleanup_stop_observations=[signalled]`; it is
not another Home-only exit pass. The ordinary cases above provide separate
orderly Home evidence. Media result:
`diagnostics/current49-standard-y07-media-20261023-c/receipt.json`, SHA256
`f01f54dbb9e6b690eabf3257f7cee50c40e1d2463d38203f3eced5dd9f17f681`.

Two setup failures are preserved with `restored=true`, not relabeled as browser
or codec regressions. Attempt A had no generated MP4 and never installed8450.
Attempt B incorrectly pointed device loopback at a host-served fixture; Chromium
presented its network error page, so the actor correctly rejected readiness.
Y07's ADB reverse service is unavailable. Attempt C only repackages the reachable
host LAN URL `192.168.100.110:49153`;696 runtime entries and manifest stay identical.
Its external fixture directory combines current HTML with the SHA-verified
retained232929-byte H.264 High/B-frame,1280x720/30fps/900-frame clip, SHA256
`a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
`current49-standard-media-validation-plan-20261023-c.json` records that correction.

## Evidence And Cleanup

Sealed AMRs, receipts and runtime source bindings:
`/home/ls-jl/dictpen/chromium-artifact-archives/current49-standard-20261023-a`.

- Ordinary AMR: `ca2f6698f855766b925c6768f4bb5ffebf4f2fdd2b0186e9e85f768bc29022af`.
- Successful LAN media AMR: `45cf6417ec53d78a5b8e6f9595845d7e00b01ec240f4998f0c0d3f6e9f02123c`.
- Failed loopback media AMR remains separately sealed under `media/`, SHA256
  `7db072688e3daa1294173bf6017e9db5b8c03762d4e53aefa62aef58345188cf`.
- Packaged manifest: `197f286264fc5ae7e4b3f90c90e921df64b13a7a3d89a3c5e4f853bde4735528`.
- Frozen542 inputs: `diagnostics/current49-standard-source-inputs-20261023-a.json`,
  SHA256 `df68e37bad0ee9cae4467b028ec0bd6466773d135f38f4c641a82a54465e36f1`.
- Full `npm test`: `logs/current49-standard-host-tests-20261023-a.log`, exit0,
  SHA256 `c3d8092fb03f6a9de953bfad905bcc68def3ee9f326c5d18ba28447bafc7f743`.
- CLI check exits0 with existing optional cnpm/Node advisories, not warning-free.
- Independent sealed-pair check validates every packaged runtime entry, no KO,
  disputed plugin, WPE engine, run.sh or experimental markers.

Verified archive-identical expanded assets/native staging removes1806305478
logical bytes, plus389568437 bytes of duplicate tmpfs archives after comparison
against their independently retained sealed copies. Canonical runtime, SDK,
sources, sealed AMRs, rollback and raw
evidence remain. The first prune invocation omitted the explicit tmpfs root and
was refused before deletion; its failed receipt is preserved, followed by the
proper-root successful receipt. WPE8449 and user data are never modified.

The independent post-media audit replays all four ordinary case validators,
checks every ZIP payload/JSAPI,542 frozen inputs, helper/platform bindings and
the actual media results, then rereads device state. MiniApp273/birth89 and boot/
taint0 remain unchanged. Only MiniApp holds DRM master; planes75/89/103 have FB0,
GPU is suspended/utilisation0, PDM is closed/MIC OFF and camera remains960x720
NV12/stride960. No owned process,8450 installation/data, five temporary device
directories, forwarding or49153/9222 listener remains. The initial audit's blank
ADB-list parser error is retained in script A; corrected script B accepts blank
lines but still rejects malformed nonempty records and repeats all checks.

Audit: `diagnostics/current49-standard-final-audit-20261023-b.json`, SHA256
`f04447ba0686febf6236d9798295fec18c22f24d2eb35b0b4a28149941b73b63`.
Root reserve remains above20GiB. Performance/physical tearing,
current HEVC/MSE/WebCodecs/independent send, full IME range/composition, Orange,
matched kernel/PM lifecycle, long sessions and public/security gates remain open.
