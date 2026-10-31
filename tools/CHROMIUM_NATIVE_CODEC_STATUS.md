# Native MPP Codec Capability Gate

Later `CHROMIUM_INDEPENDENT_SEND_STATUS.md` repeats the native capability and
production encoder tests on current X7 and adds actual browser H264 sending to
an independent computer. HEVC encoding is rejected on that device too. The
older Y07/native-only results below keep their original scope and identities.

Later integration: [native H264 encoding](CHROMIUM_NATIVE_VEA_STATUS.md) and
[browser HEVC Main8 decoding](CHROMIUM_HEVC_BROWSER_STATUS.md) now have their own
device evidence. The original probe-only results below remain historical.

2026-10-19, Y07 only. Continues
[capture and recording](CHROMIUM_CAPTURE_ENCODING_STATUS.md). This is an
official-API native diagnostic, not Chromium hardware-encoder acceptance.
No engine, runtime, AMR, camera format, firmware or module was replaced.

## Verified Hardware Paths

Fresh inventory identified AArch64 Y07, Linux5.10.160, DT compatibles
`rockchip,rk3562-y07-v10` and `rockchip,rk3562`. The running MPP service exposes
RKVENC`0x50603313`, RKVDEC`0x72bb0f01` and RKJPEGD`0xdb1f0005`.

| Test | Actual result |
| --- | --- |
| H264 encode, then decode | Twelve320x240 synthetic NV12 frames, twelve encoded packets and twelve decoded frames; matching PTS and distinct luma markers; both EOS observed |
| H265 encode | Rejected at `mpp_init(MPP_CTX_ENC, HEVC)`, code-1; zero packets/frames; **unsupported**, not a passing encoder |
| H265 Main8 decode | Twelve independently host-encoded access units decoded; matching PTS/luma markers and decoder EOS |

The H264 test generated6137 encoded bytes and observed an active RKVENC H264
session. That kernel table does not contain PID, so its row is not claimed as
independently PID-attributed proof. The probe additionally checks the public
MPP API's actual packet, buffer, timestamp and decoded-pixel results.
The H265 decoder consumed7450 elementary-stream bytes. No benchmark, sustained
frame-rate, resolution limit, Main10 or additional device is certified.

Official MPP revision`b29e4b798d28a5d0709bff87479d17f247645bc8` maps this
RK3562 encoder to **VEPU540C**, specifically `vepu540c_no_hevc`, allowing AVC
and MJPEG. Its table explicitly describes H264 encoding, not HEVC encoding.
The build-wide `mpp_check_support_format()` list is insufficient to advertise
SoC support. Do not patch the capability mask or force the HEVC HAL to bypass
this rejection. H265 decoding and encoding are separate capabilities.

## Implementation And Ownership

`chromium/build_mpp_codec_probe.py` verifies the clean pinned MPP checkout,
installed headers, existing sealed library and source hashes before building
an isolated diagnostic. Its original MIT code uses official MPP APIs, not
the disputed V4L2 compatibility plugin. The pinned library's Apache/MIT license
texts accompany the candidate. No binary from this experiment enters Git.

Encoder jobs retain input frames, packets and DMA-BUFs until context teardown;
CPU access is synchronized, returned packet identity/bounds are checked, and
decoder output is validated before reading. Consumer limits do not truncate
the decoder's separate DPB pool. Internal and external deadlines bound the test;
a timed-out process is never treated as a successful codec result or unlinked
while its executable remains mapped.

The independent HEVC fixture uses the host's FFmpeg/libx265 to encode synthetic
patterns, not a camera or user recording. Those host tools are not packaged.
The temporary device bundle is hash-checked and removed after the test.
Malformed layouts, Annex-B headers and capability classifications have host
ASan/UBSan or Python regression coverage. This does not mean the whole vendor
library or Chromium was built with sanitizers.

## Evidence And Reproduction

Paths are relative to `/srv/wpe-build/chromium-pen/`:

- Probe: `build/mpp-codec-probe-4a26a0f4edf5f15a`.
- HEVC fixture: `diagnostics/synthetic-hevc-codec-20261019`.
- Actual trial: `diagnostics/native-mpp-codecs-y07-20261019-d/receipt.json`.
- Receipt SHA256:
  `1a96666e07dd5a2d79725b85a49f1e2eee574615acb46afa3876de9953868bd4`.
- Pinned `osal/mpp_soc.cpp` SHA256:
  `0c4ca2482f24d64c8b9c747ec3c00db79089aabe5ddbbd011a46b22e01210d60`.

Build with `python3 chromium/build_mpp_codec_probe.py --mpp-candidate <sealed-candidate>`.
Generate a fresh fixture with
`python3 chromium/tests/generate_hevc_codec_fixture.py --output <new-directory>`.
Run `chromium/tests/native_mpp_codec_trial.py` with explicit `--serial`,
`--candidate`, `--hevc-fixture` and fresh `--output`. Only measured dictpen
serials are accepted; the script also checks architecture, hostname, idle
encoder/browser state, stock process identities and available disk space.

Failed trials a/b are retained: a exposed the distinct MPP asynchronous API
selected by input-timeout0; b passed H264 but stopped on HEVC encoder rejection.
The final test uses the documented normal task API and records HEVC as
unsupported rather than relabeling that rejected operation successful.

All probe processes and the owned device directory were removed. Encoder
sessions returned to empty; MiniApp/CaptureFrame/rkaiq process births remained
unchanged; kernel taint remained0. No phone, user site data or paid game was used.

Full `npm test` passed, including the new real parser/layout ASan/UBSan and
capability-classification tests. The two diagnostic ELF files pass AArch64,
GLIBC<=2.36/GLIBCXX<=3.4.29 and dependency-closure checks. Source/payload hashes
still match the sealed probe manifest; the final receipt matches the current
runner. `npm run check` exits0 but retains its existing optional global`cnpm`
recommendation. No new AMR or engine build is claimed by this native-only batch.
Test log: `logs/native-codec-gate-npm-20261019.log`, SHA256
`81978079f1f4ba75d251a8a7de05f9330bf403d256997c4e652b0f9cfb1003ff`.

## Next Integration Gates

The subsequent [production encoder adapter](CHROMIUM_MPP_ENCODER_STATUS.md)
now passes72 actual H264 encode/decode frames with CBR/VBR, requested IDRs,
rate changes and explicit color metadata. It is not yet wired into Chromium.

The browser still uses software H264 encoding and its direct MPP browser
decoder currently advertises H264 only. Native HEVC decoding does not change
that browser capability automatically. Implement and verify the official MPP
encoder adapter and Chromium integration, then independently admit HEVC decode.
Keep CPU/VPU separate from Mali GPU enablement and preserve real fallback/error
reporting. WebCodecs, MediaRecorder and WebRTC require actual output/receiver
tests; an initialization probe is not sufficient.

Independent-host sending, automatic recorder finalization, owned camera mode
negotiation, second SKU/rotations/GPU, long-run performance, kernel ABI/config/DT,
licenses/patents and sandbox/public-release gates remain open. No universal KO
or public-release approval follows from these tests.
