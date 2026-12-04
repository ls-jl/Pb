# CHERRY glibc 2.29 and Native Focus Investigation

Date: 2026-12-04. Development only; application version stays 1.1.3.
No firmware/library/kernel/boot/device-tree replacement, new GPU/KO
admission, main merge, push or release was performed.

## Compatibility Build And Installation

The target identifies as an AArch64 Rockchip RK3566 CHERRY board, kernel
4.19.161, glibc 2.29, 4 KiB pages. No commercial model is inferred.

- Rebuilt NSPR 4.29 and systemd 247 libraries from pinned Debian source,
  retaining upstream gettid syscall fallbacks instead of requiring the
  GLIBC_2.30 wrapper. No libc shim or symbol-version spoofing is used.
- Installed only the selected libraries into a new private runtime. Meson's
  normal RPATH cleanup removes development search paths. Actual exports,
  version definitions and target firmware symbol providers are checked.
- New runtime passed 87-ELF validation, Chromium/ANGLE/WebRTC patch replay,
  JSAPI provenance and actual glibc 2.29 dependency closure. The target's
  own dynamic loader resolved the browser after installation.
- The configured touchscreen path is absent. The new missing-only selector
  validated the unique integrated Type-B touchscreen actually open in the
  active DRM compositor. It does not scan for the first event node or
  admit a device by controller/model name. Existing valid configuration
  remains first choice; unreadable or unusable configuration is not bypassed.
- Preserving-data installation switched to the inactive package slot;
  hashes matched the new AMR and the 32 pre-existing data files remained.

Build source: `03db46e`. Ordinary candidate AMR SHA256:

`3b2998d549cdeef59a2af5ef52578d0f1284f393b7a2e7da1ada847eaa49c930`

Private build/evidence roots:

- `/srv/Pb-build/Pb/builds/cherry-compat-20261204.emwBRq/`
- `/srv/Pb-build/Pb/observations/cherry-compat-20261204.y5snAY/`

## Actual Startup Result

Chromium and the packaged Weston started, using CPU fallback after the
system-Mali GBM probe failed. The allocator KO was not admitted. This is
not GPU acceptance and no 4.19 module whitelist was added.

The current production focus provider has no `$am.hasWindowFocus()` on
this old Falcon. Touch/display leases consequently report focus-unknown
(reason 14); the browser was not physically presented. The renderer/status
file alone is not proof of scanout. GETFB2 also returns EINVAL, but KMS
selected an upper-overlay candidate; this is not the sole current blocker.

Thus glibc loading and touch discovery passed, but ordinary browser pixels,
WebContents touch, keyboard, media and GPU remain unaccepted on this board.

## Non-Fingerprint Focus Alternative

The user requested a new method rather than a Falcon fingerprint whitelist.
The standalone experiment in `tools/diagnostics/native-focus-root/`
compares the current native page element's root with the focused native
window's decor root. It uses exported functions, module identity and
standard C++ RTTI, not private object offsets, function byte hashes or a
commercial-model allowlist. It does not issue browser input/display leases.

| Device | Existing JS focus API | Native root in foreground | Control panel open | Home | Return |
| --- | --- | --- | --- | --- | --- |
| CHERRY | absent/unknown | matches | mismatches; panel=1 | mismatches; top=false | matches after reattachment |
| ordinary Y02 | available/true in foreground | matches | mismatches; panel=1 | mismatches; top=false | matches |
| Y07 | available/true in foreground | matches | mismatches; panel=1 | mismatches; top=false | matches |

The tested probe archive SHA256 is
`13142084421d55b3334e851cb045a7bf9b16cba73ec81d79ffd673c79d2f4aee`.
Exact sources, commands, SDK-object hashes, snapshots and scalar transitions
are retained with the private experiment receipt.

One CHERRY return observation was still unbound at the initial 600 ms
sample. It became a verified match within the bounded three-second window
(the recorded run settled in about 1.68 seconds including CLI/capture time).
That is not an input-latency measurement. Early experiments exposed stale
element observations; page/target/instance generations were then added.
The final native state, not an early screenshot, determines the return result.

## Interpretation And Remaining Work

This is evidence of broader compatibility, not proof of universally higher
reliability. The new method verifies concrete element/window identity and
works when the JS wrapper is absent, but relies on more native ABI exports
and RTTI than the current JS call. Missing capabilities must remain unknown.

Before production integration, bind observations to the browser's existing
session/page generation and 300 ms lease, remove diagnostic disk I/O, and
verify official IME, floating windows, UI stalls, repeated lifecycle changes,
actual browser menu/page touch and control-panel non-transmission. Keep
panel, power and IME arbitration independent; never OR two contradictory
focus answers. No production policy was replaced by this experiment.

All browser-owned processes/planes exited after Home on CHERRY; system
Weston, MiniApp birth identity, boot ID and module set were preserved.
Y02 and Y07 comparison applications were removed after their trials.
No claim is made for Orange, which was not in the online comparison set.
