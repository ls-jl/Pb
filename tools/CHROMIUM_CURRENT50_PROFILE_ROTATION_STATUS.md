# Current50 GPU Profiles Across Four Directions

2026-10-23, actor based on `0dd32dc`. Current50/default-direct GPU is tested on
the measured Y07; this is not the experimental visibility-copy runtime. WPE8449,
its data, system display configuration, kernel and modules remain untouched.
The full adaptation goal remains active.

## Measured Direction And Keyboard Boundary

`second_sku_platform_trial.py` accepts two explicit **Profile-only** options:

- `--profile-display-mode`: stopped persisted-mode setup before first launch.
- `--profile-reentry-mode`: stopped persisted-mode setup after orderly Home,
  retaining the same owned database and site directories for the second launch.

Setup targets only fresh app8450, refuses an active browser, linked paths,
unexpected prior mode/permissions or existing temporary evidence, and publishes
the mode through a private temporary file/rename. Readback/hash must match.
This tests persisted-mode startup, **not physical menu selection or a live
Profile rotation**. No site data, database row or system cfg is rewritten for
setup. Ordinary actor commands remain native unless explicitly selected.

`native_profile_display.py` holds independent measured SKU oracles; it is not
another production display resolver. Browser and public system-keyboard taps
use separate geometry:

| Relative mode | Browser panel | Absolute output/touch | System keyboard |
| --- | --- | ---: | ---: |
| native |568x1210|180|180|
| rotate90 |1210x568|270|180|
| rotate180 |568x1210|0|180|
| rotate270 |1210x568|90|180|

Host tests execute the actual actor's system-keyboard assignment/tap body for
all four browser geometries. The same public keyboard control maps to raw
`141,1186`, never to the rotated browser's coordinates. Real-shell setup tests
cover stopped publication/reentry, retained sentinel data, wrong prior mode,
active process, symlink, permissions, unknown enums and non-owned paths. The
actual CLI refuses these options outside isolated Profile tests before ADB.

## Actual Default-GPU Matrix

Only AArch64 Y07 `7G12000010905426`, stock5.10.160, native568x1210/180,
configured hyn_ts and built-in Mali receives these four fresh installations.
Each uses the same sealed AMR and a new suite-owned database; only its two
rounds share data. The normal launch/first-frame/scope paths are not overridden.

| Private case | Full Profile/privacy round | Persistence-only Home reentry | Orderly Home observations |
| --- | --- | --- | --- |
|g1|rotate90|native|1.304 /1.009s|
|g2|native|rotate90|1.023 /1.052s|
|g3|rotate180|rotate270|0.982 /1.019s|
|g4|rotate270|rotate180|1.054 /1.010s|

Every first round uses real native controls and public textarea/pinyin keys to
create exact Chinese name `中`, restoring the keyboard's original language.
The owned Done action is not a natural system Confirm or selection/composition
acceptance. Retained native-plane images show the CJK name; they are not optical
scanline/stability evidence.

Each case verifies:

- DEFAULT and the Chinese Profile isolate persistent Cookie, LocalStorage,
  IndexedDB, Service Worker and CacheStorage markers.
- All three native Cookie policies control first/third-party DOM and actual
  HTTP requests; rejected writes do not silently replace the original Cookie.
- Confirmed clear-site-data affects only the active Profile, leaving browser
  history/bookmark and the other Profile's site data intact.
- Guest starts/reenters empty; native active-Profile deletion returns DEFAULT
  and removes only the suite-created Profile.
- Home from Guest followed by a different browser direction restores DEFAULT's
  `base` Cookie/LocalStorage/IndexedDB, without fixture marker writes on reentry.
- Both offline audits find0600 DB/key/Cookie files, encrypted DOM/HttpOnly
  Cookie values with zero plaintext, no deleted Profile and no Guest site files
  or browser data rows.

There are36 explicitly checked Profile/Guest switches preserving their host
session/supervisor, plus one native active-Profile deletion per case. All eight
Home receipts are `host_stop/143/orderly`, with unique subsequent sessions.
All eight scope samples require enabled Mali composition and mappings confined
to GPU/Weston, not a GPU preference flag accepted as proof of acceleration.

This is four-direction Profile/privacy functionality and stopped cross-direction
persistence, not eight-Profile/rename limits, eight-tab/navigation-stack restore,
WPE import, live Guest rotation, ordinary-package, CPU, Orange, media, sustained
resources or performance acceptance.

## Fixed Build And Verification

No engine rebuild or new runtime occurs. The existing50-patch engine is raw
SHA256 `4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`,
with JSAPI9bf5 and the default-direct normal runtime19a8. Fresh MiniApp packaging
keeps scoped Mali, official direct MPP, native supervisor/spawn and auto keyboard;
no WPE, KO, disputed decoder or `run.sh` enters the archive. The diagnostic URL,
capture/CDP and600s deadline make this a development test package, not public
security approval or a restriction on Mali's separately verified redistribution.

Sealed archive under `chromium-artifact-archives/profile-current50-20261023-g`:
`efd842ca8a0a8155c4561de08dd77c8bc71ec3ec441058daac9a78685f88023b`.
ABI/dependency/source/package checks pass. Full `npm test`, including the new
actor/setup and existing native ASan/UBSan tests, passes; log SHA256
`76ac4c5b1838b35ff7fb6116473c84cb611210d6a840cd1c9dadfa656eaef10a`.
`npm run check` exits0 with the existing optional cnpm advisory. This is not a
fully sanitized Chromium build or a new engine performance result.

## Evidence And Independent Cleanup

Private root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Receipt | SHA256 |
| --- | --- |
|`profile-display-y07-20261023-g1/receipt.json`|`dc8ef1ddfbae6fb4ca669aea1061aa90ffdf8cd23542a068c89ba0ff49a7eeb0`|
|`profile-display-y07-20261023-g2/receipt.json`|`66be596cd414251b561dc99645ab9e7ebd9ef631b126bffda676c352419dcae0`|
|`profile-display-y07-20261023-g3/receipt.json`|`f600d41f5a05409a6ed3678c98ba29fb7d35eedbd78bac22a6b1a8cf67e63427`|
|`profile-display-y07-20261023-g4/receipt.json`|`ac64dfbfb9242464c331d4518a32dbf688766ab47bea9bdf35dd1da623962ccb`|

`profile-display-matrix-audit-20261023-i.py` independently revalidates every
actor/helper/fixture hash, identical package, scope/geometry,36 switches/eight
orderly receipts and live resource cleanup. Final report SHA256:
`6b1ba9932ec7d0e6fcf346e9d24e3034a0855f88ca9e78b00e6a748f9815246b`.
The preliminary h audit fails its stale "Orange absent" assumption when Orange
reconnects. Its source/failure note is retained; the new i audit records peer
inventory separately without weakening any Y07 assertion or relabelling a
failed hardware trial. Orange receives only separate serial-qualified preflight
at this point, not borrowed GPU acceptance.

MiniApp273/birth89/boot/taint0 remains unchanged, sole DRM master. Owned
planes75/89/103 are detached, GPU suspended/utilisation0, RGA0 buffers/requests,
PDM closed/MIC OFF; no browser/worker/fixture/test8450/directory/forward remains.
After sealed-archive comparisons,602235168 logical expanded bytes and129878069
temporary duplicate-AMR bytes are removed. Archives, source, SDK, rollback and
evidence remain; no broad cache or user-data deletion occurs.
