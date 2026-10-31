# Dark Native Chrome Outlines

## Scope And Evidence

Evidence directory:
`/home/ls-jl/dictpen/chromium-artifact-archives/dark-border-20261025-db`.

The baseline Orange captures are actual retained DRM scanout, not a DOM
screenshot. Straight address and panel edges contain RGB `80,84,87` in dark
mode. A separately compiled read-only primary-plane tool captures MiniApp
plane54 without modesetting or requesting DRM master; that static capture has
no white edge. This does not diagnose unrelated dynamic tearing or GPU faults.

## Changes

- Native address/editor fields, Tabs/internal panels and web/permission dialog
  cards share `ChromeOutlineColor()`. Dark mode uses transparent static outlines;
  light mode retains RGB `218,220,224`.
- Keep the existing one-pixel border insets, radii, layout and hit regions.
  Focus rings, danger styling, text and raster icon outlines remain intact.
- The root view gets the same theme background on construction and theme
  changes. Website colors, viewport, touch, keyboard and GPU policies are not
  changed.
- Device pixel checks distinguish address fill `60,64,67` from panel background
  `41,42,45`; they reject both the old gray outline and stale light-theme edges.
  Rounded corners must still contain the theme background, not webpage pixels.

The rebuilt AArch64 engine SHA256 is
`9abf1675f72c6a4b0f79be6cc5a91da86f44c3b6be06052633aee8e4f56d984a`.
The isolated CPU test AMR is `packages/miniapp-_x2_0ksp/8001779591038450.1_0_0.amr`,
SHA256 `8f443fa0db93ae1dc0df3cf862a771fb8d64f04e253d515de8a820b6a0586fe5`.

## Checks And Limits

The production theme setters pass ASan/UBSan; all60 rotation-geometry tests pass,
including stale-outline rejection. The full repository suite passes before the
subsequent device-palette assertion update; those updated assertions and their
geometry tests pass separately. ABI, source/dependency gates, notice generation,
runtime verification and AMR packaging pass. `npm run check` retains the existing
CLI recommendation to install optional `cnpm`; it exits0.

Orange's `baseline` and `orange-fixed` receipts both complete all four directions
and report `restored=true`. Fixed dark captures contain the expected surface
colors at all six sampled straight edges; light captures retain the original
outline. Settings/menu controls, eight portrait Tabs and language roundtrips
also pass. The updated checks reject the original baseline's gray edges. The
test app, owned browser processes and forwarding are removed at completion.
Y02's first fixed-version trial stops during rotate90 after an orderly host
shutdown. The user reports a possible accidental touch; the cause is not proven
by that report. Its failure and successful cleanup are retained. The fresh
`y02-fixed-observed` repeat completes all four directions with `restored=true`,
including the same dark/light edge assertions and actual menu controls. A
bounded lifecycle log records only the final intended hide/unload. No input
permission or shutdown rule is relaxed to obtain that pass.

Neither current device exposes `/dev/mali0`;
the existing render nodes are Rockchip DRM and RKNPU, not Mali. The UI test
package is explicitly CPU-clean/off, not a GPU acceptance or promotion.

Actual device outcomes and owned-resource restoration are recorded separately in
each trial's `receipt.json`. This UI-only change does not grant Mali, public
release, full IME or general rendering acceptance. WPE and user data are not
replaced. Y07 is not part of this batch.

## Build-Disk Handling

The first runtime publication correctly stops at the20GiB reserve. The unused
historical timing diagnostic executable is retained under this evidence
directory as `retained-timing-baseline-pen_browser`; its original path is a
symlink, with unchanged SHA256
`4f1c36cb223b91f6a6eea0491e99f223bebc038d0d7c3ec257f559b2f9e54228`.
No GPU rollback runtime or rollback AMR is deleted. The failed240MiB assembly stage
is removed only after its complete content projection matches the published
runtime; its original manifest and verification receipt remain. Verified AMR
staging cleanup removes515,332,712 duplicate bytes while retaining the AMR.

The follow-up GPU assembly also retires248,369,353 bytes of the superseded
`pen-cpu-m150-d274a0153ca9-121144877ad1796b` expanded cache only after every file,
mode and hash matches the retained baseline AMR. The sole manifest difference
is its content-identity marker; the original manifest is separately retained.
`retire-previous-cpu-cache.json` identifies the exact recovery archive. The new
CPU runtime and old GPU runtime remain available.
