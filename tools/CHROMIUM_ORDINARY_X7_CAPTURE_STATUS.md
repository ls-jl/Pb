# Ordinary X7 Input And Four-Direction Capture

2026-10-20, based on `6bbe206`. Current-engine ordinary CPU package acceptance
on X7. The production engine, JSAPI and display resolver are unchanged. These
new receipts do not relabel earlier debug-only rotation/capture results.

## Ordinary Boundary

All cases use the retained `miniapp-l3a0ru_x` AMR:
`bd415e7ec178e90e5452e103f1a62a99f678d9f86ab4336ef2bcb9e0ccc984e7`.
Engine28bd7bffbc6c, CPU runtime3b54c955 and JSAPI087983f91f0b retain their
identities from `CHROMIUM_SYSTEM_CAPTURE_STATUS.md`. No package rebuild or new
driver is required. Capture policy is system-ask, not diagnostic provisioning.

The collector verifies the sealed flags and real process arguments: no
pen-diagnostics, remote debugging, browser capture lease, lifetime deadline,
startup test-URL override, WPE import, GPU startup override or private GPU payload.
Port9222/capture-endpoint stay absent. No CDP client or web/DRM readback is used.
Framework screenshots are only the launcher before startup/after power exit,
never a substitute for the hidden underlying web plane.

## Real Keyboard And Exit

`ordinary-current-ui-meb-20261020-a` passes two native-direction rounds:

- Physical launcher Start; Tabs, overflow, Appearance and actual CPU-off renderer
  status/scope, not merely PID existence or a preference label.
- First address-editor round naturally confirms unchanged about:blank; second
  naturally cancels. Both require the exact request/UUID, actual page-hide
  evidence, native completion and returned foreground/input authority.
- Global backend learning persists between rounds. UUID acceptance alone cannot
  qualify success; no fabricated protocol terminal or text response is written.
- Native power exits74 in0.771/0.769s, storage callbacks complete, MiniApp returns
  the closed message, and launcher button pixels no longer show a busy label.

This is confirm/cancel and backend/lifecycle acceptance, not typed Chinese,
selection, composition or ordinary OOPIF input acceptance. Those retain separate
gates. Neither root UI screenshots nor unchanged text prove all browser features.

## Ordinary Capture Matrix

`ordinary_capture_matrix.py` runs four sequential, freshly installed8450 cases.
Only measured serial `MEB0400008900794` is admitted. It validates each child's
ordinary flags, real terminal steps, geometry, Home receipt and restored state.
All sessions differ; every case is removed before the next starts.

The selected mode is written0600 only into the fresh test app's normal
display-mode preference. The physical launcher stays on "last" and calls the
production display resolver. This tests ordinary startup preference resolution,
**not** ordinary menu72 transitions or live hot rotation. Browser taps use the
existing measured mapper; framework launcher/control-center gestures retain
their native physical direction.

The external page publishes bounded synthetic metadata through normal active-tab
title persistence. New viewport/button metadata is finite, bounded, non-boolean
where numeric and strictly sequence/version/nonce checked. Resize republishes
geometry; no JS is injected. Native consent buttons come from the actual shared
WebDialogBounds header whose hash must match the packaged engine. No input text,
camera pixels or microphone waveform is stored or sent.

| Mode | Panel | Page viewport | Absolute output | Orderly Home cleanup |
| --- | --- | --- | ---: | ---: |
| native | 960x266 | 960x222 | 270 | 0.399s |
| rotate90 | 266x960 | 266x880 | 0 | 0.407s |
| rotate180 | 960x266 | 960x222 | 90 | 0.389s |
| rotate270 | 266x960 | 266x880 | 180 | 0.399s |

Every mode verifies Deny plus immediate ungestured retry (one prompt, zero data),
Allow (>=5120 PDM samples/five real960x720 frames), native badge Stop,
control-center revocation, then fresh live sources at Home. SourceGuard timeout
is an error, not an ended-track pass. Browser AudioService/camera utility
executable, process group, PID birth, active PCM and actual video30 FD are checked.
Weston geometry must match the measured mode independently of the seeded dialog.
All Home receipts report host_stop143/orderly with the correct browserMode.

The20s fixture guard bounds media for privacy; it is not a browser lifetime
deadline. Title/FD observations and installed-home setup are test instrumentation,
not extra production interfaces. This does not certify physical LCD pixels,
tearing or frame-rate performance. No capture preview is rendered or recorded.

## Identity And Cleanup

Private root `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `ordinary-current-ui-meb-20261020-a/receipt.json` | `ce9f03dc69b8b0a6c0458b1d45be38eaa73a5db6cc3fd9e137e0c4821175503d` |
| `ordinary-capture-four-meb-20261020-a/receipt.json` | `fb9032c392136b1ab8e755fc596a1d06ce30cd28de0bc72f829592509db49125` |

The matrix binds each child receipt hash and all source inputs; they match the
current code. Every child records restored=true, crash count0, existing taint4096
unchanged, no owned module and removed8450. An independent final read confirms
closed PCM/MIC OFF, camera format and stock MiniApp/CaptureFrame/rkaiq births
unchanged, empty encoder sessions, no browser/supervisor/Weston or forwarding.
WPE8449, user site data and phone MI6 remain untouched. No module/firmware/power
setting, paid game or external site is involved.

```sh
python3 chromium/tests/ordinary_capture_matrix.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-matrix> \
  --fixtures chromium/tests/fixtures
```

Requires fresh8450 and no concurrent manual touch. The full goal remains active:
ordinary OOPIF capture/input, real-source independent transmission, GPU/Y07,
long-session performance, full IME selection/composition, matched kernel hardware
and public source/license/patent/sandbox gates remain open.

## Local Validation

The fixture, strict metadata reader, ordinary-package scope checks, matrix
validator and real C++ dialog/store helper tests pass; the helper also runs under
ASan/UBSan. The final complete `npm test` passes, including patch-series and
single-source overlay checks. No engine rebuild or WPE package build is claimed.

Under `/srv/wpe-build/chromium-pen/logs/`:

- `ordinary-rotation-final-npm-20261020.log`, SHA256
  `3f378429f8d4bb0e989a51bcbfd8eeff1afad8cb57e52d66337c70e7ec493ecc`,
  ends with `check_repo: all checks passed`.
- The earlier failed `ordinary-rotation-npm-20261020.log`, SHA256
  `5da93edac6ca698d07e7eace284150baee437888c850e11131c06bcaf24a7686`,
  is retained. Registering a test while the live shell was reading its driver
  corrupted that run's read offset and produced a spurious compiler option.
  Shell syntax validation and a fresh full run passed after the driver was
  frozen. Finish editing test registration before launching the suite; never
  modify an actively executing shell driver.
