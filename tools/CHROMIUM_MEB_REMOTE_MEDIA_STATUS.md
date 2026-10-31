# Landscape MEB Independent Remote Media

## Scope And Frozen Inputs

2026-10-19: serial `MEB0400008900794`, confirmed AArch64/5.10.160,
960x266 framework/touch270, configured `hyn_ts` with touch X offset113.
Only this pen is installed/touched. Y07 is offline; the connected CPH2723
phone receives no deployment. This is a separate first-SKU CPU/VPU receipt,
not borrowed Y07 acceptance or a Mali test.

The existing verified CPU package is reused without rebuilding or relabeling:

- Engine unstripped SHA256:
  `9b0fccdf873146fe60f66d264f7b9b925e1baa8b882c94fd1921930684a413bb`.
- JSAPI SHA256:
  `a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.
- Runtime `pen-cpu-m150-9b0fccdf8731-90a49e17`, manifest SHA256:
  `2a5209db7c9fb8598a5b3b07e62a1d20470cbec03fb53fe69308263e256cf2a2`.
- Package `packages/miniapp-dqxbbmey/8001779591038450.1_0_0.amr`, SHA256:
  `0653f548e9e2daeb8c08366297e032ee712046319a236aa1d66b2857b3d2cc0a`.
- Source MP4 SHA256:
  `a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
- Independent-host fixture SHA256:
  `d727c6909c611c38b7c4312d2bec378983f7f364daaefed98b8d674cd10cf2ac`.

Fresh test app8450 registry/data guards pass. Normal Home navigation hides the
previous application; no unrelated process is killed or plane stolen. MiniApp
continues running, and the browser uses its native supervisor/cooperative
Weston path, not `run.sh` or an exclusive compositor. GPU is explicitly off;
no KO is loaded/unloaded and existing-device-only policy is not bypassed.
WPE8449, its package and user data are untouched.

## Remote Playback And Rotation

An owned host Chrome151 encodes an actual1280x720 file video track plus a
generated low-level440Hz tone. The pen receives H.264/Opus, and DataChannel
exchanges eight messages each way. Neither endpoint acquires camera or
microphone. Real configured evdev taps start playback and select native menu
rotation; four distinct browser sessions exercise exit72 and recomputed
geometry. No cloud-game time or Douyin testing is used.

All directions retain connected peers, continuing native MPP decoded-frame
reports, bundled direct-MPP libraries/device access and cached-SHM output.
Live mappings contain no Mali or disputed `libv4l-rkmpp` plugin. The process
named GPU hosts VPU decode; that name does not imply GPU composition.

| Mode | Panel | Absolute Rotation | Video Callbacks First/Last | Decoded Last | New Drops In Sample Window |
| --- | --- | --- | --- | --- | --- |
| native | 960x266 | 270 | 23 / 635 | 627 | 0 |
| rotate90 | 266x960 | 0 | 27 / 631 | 628 | 0 |
| rotate180 | 960x266 | 90 | 24 / 637 | 628 | 0 |
| rotate270 | 266x960 | 180 | 26 / 630 | 628 | 0 |

Initial observations already contain3/2/2/2 dropped frames respectively; zero
new drops does not mean zero drops since navigation. Every consecutive sampled
interval advances callbacks (minimum54). Retained scanout samples have video
RGB `[33,150,242]` and letterbox RGB `[32,33,36]`, with the expected rotated
framebuffer size. This checks bounded continuity and point-in-time color and
letterboxing, not every physical scanline, hardware input latency or flicker.

The final host encoder counters are656/656/655/656 frames, with actual H.264
and Opus reported. Last audio packet counts are1049/1051/1049/1051, decoded
audio RMS remains nonzero, and the owned native playback PCM stays RUNNING
during sampling. There is no acoustic-gain or rotated system-volume claim.

Maximum sampled owned PSS+SwapPss is258280KiB (252.2MiB), all sampled SwapPss
is0, and minimum system MemAvailable is239572KiB. These are one-run sampled
observations with collection overhead, not instantaneous peaks or a three-run
CPU/GPU efficiency comparison. First-presented ready observations are
1.697/2.098/1.468/1.152 seconds; they do not establish a startup regression gate.

## Receipt, Cleanup And Limits

Private evidence under `/srv/wpe-build/chromium-pen/logs/`:
`meb-host-remote-rtc-four-cpu-20261019-a/receipt.json`, SHA256
`74d51200585ce00b71201dc54f4ffad844be08e6a480de6927c675ba0a1a7a0e`.
It binds actual serial/configuration, collector/fixture hashes, sender identity,
all four sessions, process maps, resource samples, native logs and captures.

The controller exits0/restored=true. Independent post-run reads additionally
confirm MiniApp2752/birth5863221 unchanged, crash count0 and taint0; no browser,
Weston, supervisor or owned modules; playback PCM closed; all three app8450
roots and the owned remote directory absent; plane75 detached/FB0, primary54
still owned by MiniApp and CRTC active. Owned forwarding19381 is removed;
the preexisting unrelated19317 forwarding is preserved. Host sender exits0
and its temporary profile/server are closed. No fixture/engine/controller code
changes during the run.

Post-run host regressions also pass: five actual rotated-media validator tests,
three real signaling HTTP tests and eight allowlisted media-server tests.
This batch changes acceptance documentation only; it neither rebuilds the
engine nor presents those host tests as a full new Chromium sanitizer build.

Landscape independent remote CPU/VPU functional coverage is now accepted for
these exact artifacts. Landscape Mali remote playback, long continuous media,
matched performance, physical scanout stability, broader IME and the complete
browser adaptation remain unaccepted. The kernel cleanup candidates are not
packaged or installed as part of this result.
