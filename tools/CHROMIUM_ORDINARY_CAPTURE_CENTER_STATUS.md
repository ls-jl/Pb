# Ordinary GPU Capture Under Control Center, 2026-10-22

This closes a bounded ordinary-package Y07 verification gap: the earlier
four-direction cross-origin screen did not open the system control center,
while earlier control-center source checks used diagnostic packages. Only
collectors, their tests and documentation change. The browser, JSAPI, drivers,
memory policy, media protocol and current runtime defaults are unchanged.

## Artifact And Admission

The sealed app8450 AMR is
`2dea47d5da7a3c8df91855afe7a268cec057067c1482dfb7562dfaf4f63870d1`, retained at
`/home/ls-jl/dictpen/chromium-artifact-archives/ordinary-direct-current-20261022-b/`.
It contains engine
`d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`, backend
`3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7`, and JSAPI
`269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d`.
Direct visibility remains the default; the rejected worker pacing experiment
is not enabled. GPU is runtime-default auto/scoped, capture is system-ask and
kernel policy existing-device-only. No module operation, engine rebuild or
runtime/manifest rewrite occurs.

There is no Pen CDP, browser capture endpoint, startup test URL or diagnostic
lifetime in the AMR. The owned loopback HTTP fixture and fresh BrowserStore
seeding are external test setup, not shipped configuration. The development
no-sandbox exception and unaccepted release/performance manifest flags remain.
This is not public-release promotion or a permanent replacement for WPE8449.

Only Y07 `7G12000010905426`, aarch64/Linux5.10.160, is operated. Framework/touch
remain568x1210/180 degrees with configured `hyn_ts` and zero offsets. The camera's
independently queried current format is960x720 NV12; do not restore the older
3264x2448 format. PDM is card1/device0, not Orange's card0/device1.

## Checks And Actual Results

The opt-in `--capture-control-center-actions` extends the existing ordinary
cross-origin collector. It requires explicit Y07 GPU/capture admission and
rejects mixed IME/compositor/copy workloads before device access. Existing
CPU/ordinary/cross-origin paths retain their previous default scope.

- Parent PDM is allowed; child microphone is separately denied. Child camera
  works, removal releases its FD, and a recreated child needs fresh consent.
- Native Stop ends both documents' sources. Both explicitly request again.
- A real framework-oriented swipe opens the control center, independently of
  WPE/Chromium rotation. Session-bound host-scene evidence transitions to BLOCKED
  with no clear-input rectangles. Primary-plane snapshots visibly show the
  actual system panel, not a webpage imitation.
- Native logs require host-authority loss and two removed/two stopped sources.
  Both documents report ended tracks; native PCM/mic-route/camera-FD checks
  confirm physical release. A webpage guard timeout cannot pass the title oracle.
- Closing the system panel requires a newer CLEAR observation. Same documents
  remain ended, with no extra request, consent prompt or automatic device resume.
  Two new physical clicks then require two new native prompts before live sources
  are left for normal Home cleanup.

A standalone native smoke passes first; the subsequent independent matrix uses
four fresh sessions and36 per-document requests (nine each, including two Deny
actions per direction). It does not count the standalone smoke as a fifth matrix
direction or substitute it for another mode.

| Relative Mode | Panel | Web viewport | Absolute Output | Home Cleanup, s |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.589|
| rotate90 |1210x568|1210x524|270|0.761|
| rotate180 |568x1210|568x1130|0|0.751|
| rotate270 |1210x568|1210x524|90|0.823|

All cases observe actual native GPU status and initial scoped process mappings;
this is not continuous mapping telemetry. At revocation, parent audio callback
counts range354304-372736 and child video counts84-93. Counts/source ownership
prove this finite operational path, not acoustic/image quality, frame rate,
encoding, MSE/WebRTC transmission or a maximum revocation-latency bound. No raw
camera/audio payload is saved or transmitted. Primary snapshots cover static
MiniApp UI only, not browser pixels or physical tearing.

## Reproduction And Evidence

```sh
/srv/wpe-build/chromium-build/venv/bin/python3 chromium/tests/ordinary_capture_matrix.py \
  --serial 7G12000010905426 --archive /path/to/ordinary.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/NEW \
  --fixtures "$PWD/chromium/tests/fixtures" \
  --cross-origin --y07-gpu --wake-display --control-center
```

Raw receipts are under
`/srv/wpe-build/chromium-pen/diagnostics/ordinary-center-matrix-y07-20261022-a/`:

| Receipt | SHA256 |
| --- | --- |
| receipt.json |57d0db14e606e41ff789ebd4c935f9e056787ab418712295270eb4aa4515a1e9|
| native/receipt.json |d1cec865f3e5370fb4a8f6ec50fe2ad9430948a9c69119dd4257e34360d77b0b|
| rotate90/receipt.json |c382c3774148cd077197f9c04ab96d839dde461fd73230b5150716ae414a0472|
| rotate180/receipt.json |d0adb2ac6e54f7f1ad52c9db4338aa8567912e2848e6967ab3473cc581f9b0cd|
| rotate270/receipt.json |da44a2c367954d7bf162bfc7d03140cc424be0bd2024aeece251a7f8f10ffe07|

Collectors/fixture inputs remain unchanged during the matrix; final audit
rechecks those hashes and every actual helper binary. The extended matrix
validator rejects missing reconsent, old/cross-session scene evidence, an
unrestored panel and unsupported source-release claims. Actual checker tests
exercise open failure, incomplete stop, retained source, missing native revoke,
document replacement, spurious prompt and resurrection, always attempting close.
Those host faults are not relabelled as hardware fault injection.

Full `npm test` passes, including existing native ASan/UBSan, runtime and patch
checks. Log `ordinary-center-tests-20261022-a.log` SHA256:
`078560bc0b5c750c4d4f571587da3de88adb528c3ca20ad8131485727f220222`.
`npm run check` exits zero with existing optional cnpm/Node advisories.

## Cleanup And Remaining Gates

All four Home exits report143/host_stop/orderly with completed storage callbacks.
Actors restore the control center, camera format and mic route, uninstall only
their fresh8450 app, stop the owned fixture and require plane75 disabled. Every
display setup reports already-awake/zero key events; no backlight write occurs.
MiniApp273/birth89, DRM master, boot, absent crash marker and taint0 are preserved.

`ordinary-center-final-audit-20261022-a.json` independently validates the four
receipts and live cleanup: no owned browser/Weston/copy worker, suspended Mali/
utilisation zero, closed physical sources, unchanged960x720 format, no test app
or ADB forward. Its SHA256 is
`c5beca73b65811c76a4f1183149955280700efb7c507b0d3ae51bc2fa6c87584`.
No system module is loaded/unloaded and Orange is not operated. Owned PPM
intermediates and device staging are removed; retained host evidence is under3MiB,
without another runtime or AMR copy.

Orange's same GPU/privacy matrix, sustained media/quality, performance and
physical scanout, SDK IME capabilities and public-security/source-release gates
remain separate. Full adaptation stays active; this batch does not change its
scope or treat a green functional test as a GPU pacing fix.
