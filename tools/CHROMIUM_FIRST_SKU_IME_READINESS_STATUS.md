# First-SKU Natural Chinese Input Readiness

## Finding And Boundary

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/profile-input-20261025-cz/`.

`orange-profile-observation` reproduces the previous name failure without changing
the browser. The before-input primary capture contains only the system editor
bar and a black key area. Fixed-delay typing loses the first `n/i`; the captured
preedit is `hao`, the selected candidate is U+597D, and the database contains one
UTF-16 unit. This does **not** demonstrate Chromium dropping a confirmed second
character. The failed receipt and all three primary images remain retained.

The read-only visibility-wait prototype uses the same auto-backend AMR and the
same physical keys. Ready captures0..3 are incomplete; capture4 has the upper
keys but not the full last row. Capture5 has both measured public key regions.
Only then typing produces `nihao`, selects U+4F60/U+597D and creates the exact
two-character Profile. Neither a UUID, onHide nor a merely nonblack frame proves
that the system keyboard can yet receive physical keys.

## Actor Changes

These changes are host-side diagnostics, **not production frame polling**:

- `native_first_sku_chinese_keyboard.py` waits for the measured960x266 public
  Chinese keys with a12-second/64-attempt bound. Static regions exclude preedit,
  candidates and Space's changing caption. Both region digests must match.
- Session/request/kind and keyboard input ownership are checked before every
  key. Unknown layout, stale request or missing authority stops the actor; it
  does not toggle an unknown keyboard or fabricate a text response.
- Profile and webpage Chinese checks share this actor rather than duplicate a
  fixed one-second sleep and raw key list. Actual natural completion and exact
  control/database values are still mandatory in their callers.
- `run_profile_checks()` requires an explicitly measured name actor. Y07 keeps
  its separate measured layout/actor; no device-name backend guess is added.
- Optional Profile menu observation records the pre-create native menu. The
  formal runs below omit this flag and any monkeypatch.

No engine, MiniApp keyboard backend, touch calibration, driver, refresh policy or
memory setting is changed. The partial keyboard is MiniApp/system UI, not proof
of a Mali framebuffer defect. A new firmware/layout needs a new measured actor;
these strict diagnostic hashes do not limit the production browser's keyboard.

## Actual Device Results

`formal-profile-runs.json` binds the actual actor sources and three fresh trials:
`orange-profile-ready-1`, `-2`, `-3`. All pass on authorized ARM64 Orange.
Each uses the standard repository runner with the explicit `global` backend
configuration, CPU control mode, no extra pre-create menu snapshot and no fake
keyboard responses. The package implementation forbids backend fallback for a
forced override. The earlier successful visibility prototype separately uses
the auto configuration; the image-reader unit tests are not device acceptance.

Each complete flow checks:

- Exact two-character name in SQLite, persistent Profile switches and stable
  supervisor session identity across controlled restarts.
- Independent Cookie, LocalStorage and IndexedDB markers for DEFAULT/named
  Profiles; Guest re-entry starts empty and writes no persistent site files or
  Profile0 browser rows.
- Deleting only the owned named Profile removes its directory and returns to
  DEFAULT; Home re-entry preserves DEFAULT's marker.
- Post-shutdown read-only audit: database/key/Cookie modes0600; Cookie plaintext
  length0, encrypted length67; all six Home exits across the runs are orderly.

The browser engine remains `d274a0153ca9...`. The explicit-global test AMR is
`global-packages/miniapp-53jq9yrr/8001779591038450.1_0_0.amr`, SHA256
`59e50d25cf74ed39bf34f33e732d3a80cb0393dbc3487ffad396c1ffeab3d4bd`.
Its runtime manifest matches the preceding CPU control byte-for-byte. Sealed-AMR
verification removes515,332,748 duplicated staging bytes, not the retained AMR.
The unchanged ordinary GPU-auto package remains available from the storage batch.

The final repository tests pass, including the actual actor's delayed readiness,
stale target, lost authority, unknown layout and explicit-actor guards. Pixel
decoding/touch are mocked at declared unit boundaries; the real device runs use
Pillow and the pinned default digests with physical evdev input.

## Still Open

The preceding single unexpected Guest selection is not reproduced in these
three standard runs. No production menu-hit fix is claimed; its original failed
receipt remains open for targeted presentation/hit tracing if it recurs.
The shared webpage actor has host coverage but is not a fresh OOPIF device
acceptance in this batch. Y07/Mali, four-direction natural IME, composition/range
selection SDK limits, media, performance and public-release gates remain
separate. No broad goal-completion or keyboard-startup speed improvement is
claimed. Tests do not use Douyin, cloud games, system KO changes or WPE data.

Follow-up: [device-local OOPIF trial](CHROMIUM_LOOPBACK_OOPIF_IME_STATUS.md)
adds natural webpage cancel/confirm/empty/Chinese coverage using the shared
measured actor. Its scope is still first-SKU/global, not a new SDK composition
or textarea acceptance.
