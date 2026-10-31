# Ordinary Four-Direction Cross-Process Capture

2026-10-20, based on `ea64526`. This closes a previously unverified ordinary
X7 CPU capture matrix. It changes external test collectors/setup only, not the
browser engine, JSAPI, permissions, input mapping, drivers or display resolver.
The earlier `CHROMIUM_ORDINARY_FRAME_CAPTURE_STATUS.md` remains tied to its
native-only artifact and explicitly unassigned renderer observations.

## Artifact And Method

Retained ordinary CPU AMR:
`/srv/wpe-build/chromium-pen/packages/miniapp-2yadanl9/8001779591038450.1_0_0.amr`,
SHA256 `36216b8f1d52aa76d3b29bc49ed3e7990bdd38f2d40b8608da833c0030bb94f0`.
It uses the existing c31b engine and d143 JSAPI from the host-scene completion
batch. No new engine/library/AMR build or runtime promotion is claimed.

The known X7 serial is `MEB0400008900794`, aarch64, native960x266/direction270,
DRM480x960 envelope and measured113..378/0..960 touch crop. MI6 remains
inventory-only. Every case refuses occupied8450 data, uses a fresh independent
database/session and returns to the original Home app before uninstalling8450.
WPE8449 and user Cookie/Profile/tab data are not used or replaced.

`ordinary_package_trial.py --capture-frame-actions` now accepts four measured
CPU/X7 modes. The real setup helper adds `capture-frame-portrait`, using the same
exact loopback URL/nonce allowlist and BrowserStore existing-data refusal. It
selects266x960/80px portrait consent geometry instead of incorrectly retaining
the landscape960x266/44px setup. The page's CSS/JavaScript is unchanged.

The existing parent127.0.0.1/childlocalhost fixture reports bounded metadata
through normal title persistence. All requests/consent/Stop actions use actual
evdev taps. There is no Pen CDP, browser/DRM capture lease, injected page script,
startup test URL, camera image/audio recording or network media transmission.

## Request-Process Evidence

For each physical request, the collector brackets fresh native logs and requires
exactly one `UserMediaClient::PenConsentComplete` Blink preflight result matching
the expected grant/denial. Its real stderr PID must have:

- A live/stable `/proc` birth, the packaged engine executable and browser group.
- Renderer process type and one positive native renderer-client ID.
- The same live browser owner before/after identity observation.

The parent remains the same renderer across both requests. Initial/recreated
child requests execute outside that parent PID/client ID. Each document's token
and renderer birth/client identity remain stable during its request sequence;
the recreated child's token differs. Process reuse by a newly created document
is allowed: a different PID is not substituted for fresh permission evidence.

This directly associates these controlled requests with separate renderer
processes, unlike merely counting two processes. It is not a complete RFH-tree
enumeration or proof about all iframe types, workers, IME, sandbox or Spectre
security. No special site-per-process switch or isolation override is added to
the ordinary runtime/test command to obtain the result.

## Actual Results

All four cases pass with unique sessions and identical frozen collector inputs:

| Mode | Panel | Actual page viewport | Absolute output | Home cleanup, s |
| --- | --- | --- | ---: | ---: |
| native | 960x266 | 960x222 | 270 | 0.563 |
| rotate90 | 266x960 | 266x880 | 0 | 0.382 |
| rotate180 | 960x266 | 960x222 | 90 | 0.426 |
| rotate270 | 266x960 | 266x880 | 180 | 0.570 |

Each case verifies seven per-document requests and these real lifecycle steps:

- Parent PDM allowed, child mic separately denied; parent keeps advancing.
- Child camera produces at least seven real960x720 frames before removal.
- Removing the live child closes its camera FD without ending parent PDM;
  parent totals reach551936--553984 samples at that step.
- Recreated child requires another prompt; denial leaves camera closed while
  parent advances further to721920--728064 samples. Fresh Allow reopens it.
- Native Stop ends both documents, with `removed=2 stops=2`, closed PDM/MIC OFF
  and camera FD. Fresh consent then Home releases both sources orderly.

All native Blink requester observations pass, including different parent/child
PIDs and client IDs in portrait. Post-test log review finds no ALSA read,
recovery or dropped-short-read warning. Callback counts establish data progress,
not gap-free/acoustically correct audio, camera scene quality, encoding, FPS or
input-to-photon latency. Metadata/control hits verify these tested viewport and
input routes, not every visual aspect or physical tear-free scanout.

## Evidence And Cleanup

Private matrix root:
`/srv/wpe-build/chromium-pen/diagnostics/ordinary-rotated-frame-meb-20261020-a`.
Its receipt binds the AMR, all four receipts, unique sessions, helper/page sources
and frozen case-collector hashes; inputs are rechecked after hardware testing.

| Record | SHA256 |
| --- | --- |
| Matrix `receipt.json` | `636a97b41684af3a59e8878fdfd6e97b1ea45813b8839dda4a2110a1b6c4d90d` |
| `native/receipt.json` | `e9d20690065629268cc082c3afdb0cffb876672ac8eb450a543699aaae968fbd` |
| `rotate90/receipt.json` | `7f78eae0ce7bed591343d75d72ed9b82fdf631c6a05f028b91a4990580961d24` |
| `rotate180/receipt.json` | `07a3544a40277beba31764edde49cd6f4dcbe28238e795006a2d3654c6e2cdda` |
| `rotate270/receipt.json` | `533b04f4b19b02b19e71d671f574dd57b6afeced93abddafe8ab371bfb9deebb` |

Independent audit `diagnostics/ordinary-rotated-frame-final-audit-20261020-a.json`
SHA256 `1fca2b8a125c106e17fb121be9d6a78147fdcc0459d5347ab25cc01448ffcada`
checks all source/code hashes, requester rows, closed fixtures/physical sources/
encoder, restored microphone route/camera format, no browser/Weston/supervisor,
absent8450 and disabled owned plane75. Stock MiniApp/CaptureFrame/rkaiq births
stay unchanged; crash count0 and taint4096 remain unchanged. No GPU module is
loaded, and this device still lacks `/dev/mali0`.

## Local Validation And Remaining Gates

Actual setup-helper/BrowserStore ASan/UBSan includes the portrait route. Reader,
requester identity and matrix tests reject missing/duplicate/wrong preflight,
foreign process, role/group/client mismatch, PID reuse, stale document token,
inherited requester, malformed receipt and mixed/unmeasured CLI scopes.
`npm test` passes; log SHA256
`83b4e7360f4c16cae4c3fff7211b906a8de19acdaca9444ca42565c7cf697034`.
JSAPI source/binary provenance still matches the retained runtime.
`npm run check` exits0 with the existing cnpm recommendation/http_parser warning;
log SHA256 `d5a11a90fee1a9be26d2401194b6e091622877fe3d1792d4be1622daab6d04f2`.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/ordinary_capture_matrix.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-2yadanl9/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-matrix> \
  --fixtures chromium/tests/fixtures --cross-origin
```

No full adaptation/public-release promotion follows. Current-artifact OOPIF
text input/Chinese/range/composition, other-SKU/GPU capture, independent rotated
media transmission, encoding/decoding matrix, sustained performance and
matched-kernel hardware/license/sandbox gates remain separate. No Douyin or
paid-game session is used.
