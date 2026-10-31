# Y02 Framework Scene Compatibility

## Diagnosis And Exact Firmware Proof

Device `MEA2300009007113` is the AArch64 RK3562 Y02, not its fake ADB
`Nexus_4` identity. Its system panel is936x280, framework/touch270, DRM280x936;
Sitronix supplies two slots with X0..279/Y0..935. See the
[persistent device matrix](ADB_DEVICE_MATRIX.md). No kernel/boot/DT, stock
module or user data is modified by this batch; there is currently no Mali node.

The preceding `4ce4d28` bridge presented the page but correctly refused input:
its fresh host scene was unsupported. The local Y02 firmware reference is
`91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58`.
All38 adapter symbol locations match the verified Orange firmware
`2baaeac4c3cd6d6b990a5694431a367d8946d6ce7631a6929e92de5d64f0f4f4`,
but four full function fingerprints differ. Matching locations alone was not
used to authorize the new firmware.

`tools/diagnostics/verify_framework_y02.py --orange <reference.so> --y02 <candidate.so>`
pins both complete ELF SHA256s and verifies every metadata entry. All unchanged
function bodies are byte-identical. The four changed bodies contain exactly25
different instructions:1 dispatcher,4 top,9 bottom and11 left-back handler
sites. Each is an ADD addressing the **same read-only string bytes**, shifted
by16; the preceding ADRP, registers, all other instructions, control flow,
coordinate operations and constructors remain unchanged. The verifier checks
the exact sites, instruction form, base, full function hashes and constant
contents. It reports constant hashes, not vendor source or executable bytes.

## Runtime Change And Tests

`BrowserFrameworkY02.h` contains four numeric metadata overrides, reusing the
other34 Orange entries. The relocated resolver verifies the module path/base,
manager anchor and complete dispatcher fingerprint before selecting Orange or
Y02; every used function then retains its full fingerprint check. Unknown
variants, mixed/corrupt functions, foreign symbols and wrong offsets fail
closed. There is no runtime instruction masking, model-name guess, guessed
offset delta or skipped scene check. The original Y07 path is preserved.

The production resolver and gesture checks run in host ASan/UBSan tests with
both profiles, each corrupted function/anchor, missing symbols and wrong
path/offset/module. The read-only audit also tests forbidden instruction,
register, constant and address-site changes, unknown ELF and linked input.
These are not device or whole-framework sanitization claims.

Only the bridge is rebuilt: SHA256
`5abc793e605df3af7fafdb88168917e5aff93cd9576af1255680474920641be5`.
The raw f73 Chromium engine, cooperative platform, Mali and MPP stay unchanged.
New CPU/GPU8450 AMRs bind this bridge's actual source/toolchain manifest.

## Device Evidence And Failed Controls

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/y02-framework-20261025-cd/`.
Firmware ELFs remain local diagnostic material, not Git/runtime content or a
redistribution grant. `verified-abi-final.json` is the replayable static proof.

- `y02-host-scene-v2` passes a real native-direction control-center roundtrip:
  fresh supported scene, rendered SettingPanel coverage, native input blocked,
  then fresh clear scene/input restored. Opening/closing preserve webpage
  click/down counts; a subsequent trusted corner tap adds exactly one click.
  It does not change volume/settings intentionally, certify all covered
  coordinates, natural IME or rotated control-center arbitration.
- The first `y02-host-scene` is failed: its guessed y260 close origin belongs
  to a control tile, not the handle. Normal Home cleanup and a separate actual
  MiniApp screenshot confirmed the panel closed. A measured open/close pair
  establishes the bottom handle y274..279; v2 uses278->100. Its aggregate
  restoration now requires positive scene restoration, not merely process exit.
  The measurement helper is removed and observed playback values unchanged.
- The first `y02-ui-four` reaches native/90/180 but misses the last rotation
  item. A56px swipe clamps at28px on this280px-tall SKU, while the old actor
  subtracted56 and tapped a gap. The actual list has48px rows,8px gaps/insets,
  a32px fixed header and232px content. The corrected actor uses the bounded
  maximum scroll and taps248, rather than220. Orange's equivalent target is234.
  Pure geometry checks cover these and both portrait layouts. No engine UI
  change or viewport scaling is used to make the test pass.
- `y02-ui-four-v2` was interrupted by an additional active physical contact;
  injection stops before overlapping it. The human confirmed concurrent use
  and then stopped touching. Three read-only samples subsequently show no
  active contacts. The interruption is not counted as a product failure/pass.
- An early v2 preflight refused a mistyped capture-helper path before ADB;
  its log is retained. The first full host run was invalidated by editing the
  executing shell runner; its byte-offset command corruption is not a product
  failure. The final runner is frozen until termination and tested separately.

`y02-ui-four-v3` now passes all four CPU output directions with verified retained
scanout pixels, equal-aspect circle, four trusted corner clicks, two-contact
replay, portrait eight-tab controls, overflow mutual exclusion, physical menu
entries and theme/language changes. `orange-ui-four` also passes the same new
bridge's four-direction CPU UI regression. Both restore the exact MiniApp
PID/birth, unchanged crash counters/taint0, absent test app/owned modules and
closed browser/helpers/forwards. Orange's pre-existing crash counter1 is not
reported as a new crash. `y07-ui-four` passes the same bridge's actual Mali,
advancing WebGL, scoped maps and UI subset in all four directions. Its original
MiniApp273/birth89 survives and stock GPU returns to `suspended`.

The final frozen-source `npm test` passes, including the production resolver,
gesture, evdev and new audit/scene checks. ASan/UBSan coverage is bounded to
those host modules; it is not a whole Chromium/vendor-framework sanitizer run.
`npm run check` exits0 with the existing optional-cnpm/Node advisories. JSAPI
ABI/provenance and both sealed AMR checks pass. Only archive-identical expanded
runtime/native stages are pruned (about1.04GiB logical); SDK, source, actual
runtimes, archives, rollback and failed evidence remain.

`three-device-health.json` verifies unchanged boots/parent identities/taint and
crash counters, no contacts, owned browser/helper/plane/module or host forward,
and removed8450 package/data. No original module is unloaded. This is not a
sustained-performance, media-quality, universal-firmware or public-release pass.
Failed receipts are retained, not relabeled or overwritten.
Passing the narrow adapter/UI boundary does not close Y02 IME, capture, VPU,
GPU, performance, security or public-release gates.
