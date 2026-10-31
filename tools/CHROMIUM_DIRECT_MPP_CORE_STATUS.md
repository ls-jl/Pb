# Direct Official-API MPP Core: Native Evidence Only

## Change And Boundary

`chromium/media/pen_mpp.{h,cc}` introduces a versioned C API using only the public
Rockchip MPP API. It does not use, link or copy libv4l-rkmpp. Original code is MIT;
the pinned dependency remains the existing Apache-2.0/MIT MPP mirror. Neither
the Chromium engine nor installed browser/runtime selection changes in this
batch. The independent VideoDecoder bridge is the next gate, not completed work.

The core validates progressive 8-bit linear NV12 layout and bounds, retains
source frames/groups/context until consumer release, and limits consumer leases
to four without reducing codec DPB to four. Reset cannot revoke retained frames.
An old external group stays alive until MPP is rebound and all its frames retire.
Partial allocations, failed info-change acknowledgement and bad DMA-BUF FDs
cannot publish a frame. No Mali initialization is needed for this native decode.

The existing media checkout verifier is shared with the separate builder instead
of making production build code import a test module. The builder refuses a
different/modified source checkout, takes the native build lock and keeps output
in an isolated content-addressed directory. It does not use run.sh.

## Host And Build Evidence

- Actual adapter ASan/UBSan tests cover held-frame lifetime, four-frame
  backpressure, group replacement, reset, destruction before foreign-thread
  lease release, queue-full retry, EOS, unsupported layouts, failed controls,
  partial packet/group allocation and bad FDs. Public header also compiles as C.
- Full `npm test` includes those tests. This is not a sanitized Chromium build
  or a mock substitute for the real native result below.
- MPP rebuilt from clean pinned `b29e4b798d28a5d0709bff87479d17f247645bc8`,
  using Clang 18, existing ARM64 SDK, six jobs, no MPP test-program installation.
- Final isolated candidate:
  `/srv/wpe-build/chromium-pen/build/direct-mpp-4d1d287c2638ca21/candidate`.
  Its manifest binds source/configuration/compiler inputs, actual compile-command
  hashes, output files and unchanged license originals.
- Three actual AArch64 ELFs pass existing ABI/static dependency-closure checks,
  within GLIBC 2.36 / GLIBCXX 3.4.29. Core exports only nine versioned
  `pen_mpp_*` entry points. No test/plugin/Mali dependency enters this candidate.
- Adapter SHA256:
  `fe4d2b295ebb13b8987c30bec3a7f1e332fa6ccad280063d584d06c030c288ab`.
- Rebuilt MPP SHA256:
  `5030511b8ed8357386bde7902c72a28816b9378e046e8f89e4f44eea6540ed88`.
- Probe SHA256:
  `c13ab4b227a6f46c5b8d52e8c3e53d7d0a6262689d9cdce135614cbc0d6d520b`.

The first isolated adapter configure failed because the cross-toolchain re-rooted
the explicit target SDK prefix. The fix uses NO_DEFAULT_PATH plus
NO_CMAKE_FIND_ROOT_PATH only for the explicitly rebuilt ARM64 dependency prefix;
it does not enable searching arbitrary host libraries. Failed build logs remain.

## Actual First-SKU Trial

Confirmed aarch64 X7 `MEB0400008900794`; existing MiniApp 1823/birth 1312 remains
running throughout. No app installed, framework pause, GPU module load, DRM
plane commit, browser navigation, remote forwarding or user database access.
Only a unique test directory, candidate ELFs and a controlled H.264 file are
transferred. The native executable has a 20-second internal deadline plus an
external 25-second timeout with a two-second kill bound.

`direct-mpp-native-20261015-c.log` records the final rebuilt candidate:

- 120 decoded frames, zero dropped, EOS reached, 0.733s total probe duration.
- All four held leases exert backpressure without freeing a displayed resource.
- First-frame visible luma checksum unchanged after remaining frames, reset and
  decoder destruction. DMA-BUF CPU reads pair START/END synchronization.
- Final lease release closes its FD. No fixed wait or premature decoder-buffer
  reuse is used to obtain that result.

The misleading historical filename `test-720p30.h264` is not a 30fps assertion:
ffprobe identifies 1280x720, 120 frames and an indicated 25/1 frame rate.
Input SHA256 is
`54219da917b5949d7c7c9dc7252ebf4e348e48c377d9accd20125d4902fc1aeb`.
Probe duration is decode throughput, not browser FPS or physical presentation.
Earlier a used the existing staged library; b/c independently rebuild MPP. None
is claimed as browser-decoder acceptance.

All transferred probe directories are removed after their processes finish.
Stock MiniApp PID/birth remains 1823/1312, kernel taint zero, no browser/Weston
children or loaded GPU modules, plane 75 unused. No reboot or user-data cleanup
is needed. WPE/default AMRs and Chromium test AMRs are unchanged.

## Still Required

Chromium VideoDecoder/FrameResource integration, actual browser/MSE/WebRTC
hardware decode, CPU/VPU conversion, renderer import/color/timestamp and
reset/navigation tests, additional codecs, second SKU and full performance/
release gates remain unaccepted. Do not add this candidate to a public package
or call the complete browser migration finished from native decode alone.
