# Current47 Y07 Profile And Chrome Checks, 2026-10-22

## Scope And Bound Inputs

This batch changes no production engine, driver, keyboard or media code.
It uses the same engine SHA256
`47cd4c81511f2e86481bc63055129c34fcdbec95503b0d0afa028559de7fa6bf`
and JSAPI SHA256
`9bf57371925399da223233a18fa4a16bd4702aa50ee4ab7f8937f79424fbb942`
as the preceding [ordinary regression](CHROMIUM_CURRENT47_ORDINARY_STATUS.md).
Unlike that ordinary package, these two fresh app8450 packages explicitly
enable diagnostic observation, capture, fixture startup URL and a600s deadline.
They must not substitute for ordinary-package or matched performance acceptance.

Only ARM64 Y07 is online. The latest Orange test authorization does not make
Orange present: ADB lists only Y07 during the final check. Orange remains
unaccepted for this build. No module load/unload, kernel/boot/DT change, WPE8449
replacement, user-data import, paid cloud game or Douyin test occurs.

## Profile And Privacy

Evidence directory under `/srv/wpe-build/chromium-pen/diagnostics/`:
`current47-profile-privacy-y07-20261022-a`.
Receipt SHA256:
`7b09ac74af7e19882652b1acc9f99492d6b7bf0a75ce051471957ced2c0983f7`.
AMR SHA256:
`510afa059353fe206bf43051277973310339c2d3e6d51788ab4449bb7f445b6c`.

- Physical Y07 input creates a Chinese Profile name using the real keyboard;
  the test restores keyboard language and uses the owned Done control.
  Natural system terminal, selection range and composition are not accepted.
- Native Profile switches preserve distinct Cookie, LocalStorage, IndexedDB,
  CacheStorage and Service Worker markers. Guest writes disappear on reentry.
- Cookie NEVER blocks access/write; ALL restores the prior Cookie. Third-party
  checks compare actual DOM access and request Cookie behavior, not policy text.
- Clearing the current Profile removes its site storage without clearing the
  other Profile, history or bookmarks. Deleting the test Profile removes its
  directory; Guest leaves no persistent files or browser rows.
- Two orderly Home exits take0.967/0.942s. Reentry selects persistent Profile1
  and recovers its markers. Database/key/Cookie permissions are0600 and the
  post-stop Cookie audit reports67 encrypted bytes.

## Native Menu Rotation And UI

Evidence directory: `current47-chrome-rotation-y07-20261022-a`.
Receipt SHA256:
`115c4706bb461c5982d11410aa5e2bcce4ef107bb3bcd4ba224b968892546f62`.
AMR SHA256:
`5fe0bd2fbaa04c7e9d5ae5d80fdd25162b3d1890fc6c344d9c2a12cd7b7baa6e`.

The actor physically opens the rotation menu and invokes the72 restart chain,
including returning to native; directions are not only seeded before startup.

| Relative mode | Panel | Toolbar | Absolute rotation | Overflow grid |
| --- | --- | ---: | ---: | --- |
| native |568x1210|80|180|2x3|
| rotate90 |1210x568|44|270|3x2|
| rotate180 |568x1210|80|0|2x3|
| rotate270 |1210x568|44|90|3x2|

All four sessions show progressing Mali WebGL and scoped process mappings.
Retained owned-scanout corner colors match and the aspect marker measures
98x98px. This is bounded pixel evidence, not physical tearing acceptance.
Both portrait directions exercise eight tabs, ninth-tab rejection, first/
middle/last selection, active/inactive close, menu exclusivity and outside
dismiss consumption. All directions exercise native panels, dark/light themes,
English/Chinese with navigator language, and interrupted overflow swipes.
The stopped menu pixel discrepancy is0; portrait/landscape widths are378/806px.
Screenshots were inspected for readable upright controls and actual Mali status.

Final cleanup in this particular actor is signal-assisted after Home, recorded
as `signalled`; it is not another Home-only lifecycle pass. The separate Profile
rounds and preceding ordinary ten-cycle test provide their own orderly evidence.

## Independent Verification And Cleanup

Both sealed ZIPs are independently rehashed: all694 manifest-listed runtime
files match, with no extra/missing runtime payloads. Collector/fixture hashes
match current source. Raw storage and third-party observations are revalidated
with the production test checkers rather than relying solely on pass booleans.
Archives, package receipts and source bindings are byte-verified into home
archives `current47-profile-20261022-a` and `current47-chrome-20261022-a`.

Verified staging cleanup receipts `current47-profile-stage-pruned-20261022-a.json`
and `current47-chrome-stage-pruned-20261022-a.json` each remove602016520 logical
bytes of AMR-identical runtime/native copies. Sealed packages, canonical runtime,
SDK, source, rollback and all evidence remain. Root free space is22164652032
bytes at the final check, above the20GiB reserve.

Independent live reads find no browser/compositor/supervisor/fixture/injector,
no app8450 installation or ADB forwards, GPU suspended/utilisation0, PCM closed,
MIC OFF and camera G_FMT still960x720 NV12. Boot, MiniApp273/birth89 and taint0
are unchanged; MiniApp is the sole DRM master and owned plane75 has no CRTC/FB.
The first audit's plane parser expected the wrong `plane[75:` spelling; a
separate raw-state check of actual `plane[75]:` confirms disabled state.

Actual zoom/font/JavaScript/autoplay/popup/search and HTTP Accept-Language
behavior are not accepted by this batch. Natural IME terminal/range/composition,
Orange/current-build compatibility, matched performance, physical scanout,
public delivery and sandbox/security gates remain open. Full adaptation is not
complete and Chromium is not permanently substituted for WPE.

The later [actual settings regression](CHROMIUM_CURRENT47_SETTINGS_STATUS.md)
adds bounded Y07 zoom/font/language/UA/JavaScript/autoplay/popup evidence. It
does not retroactively broaden this earlier batch or accept every setting.
