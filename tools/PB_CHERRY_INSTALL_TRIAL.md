# CHERRY Installation Trial

Date: 2026-12-04. Existing dev 1.1.3 package; no product changes or new whitelist.
The system board name is CHERRY. The commercial model has not been confirmed.

## Installation And Frontend

- AArch64, Linux 4.19.161, glibc 2.29, 4 KiB pages.
- Falcon configuration: 800x254, rotation/touch direction 270, display Y offset
  113 and touch X offset 113. Active DRM transport observed after wake: 480x800.
- The actual application registry is under /userdisk/miniapp/data/mini_app/pkg,
  and miniapp_cli is in /usr/bin. Do not substitute the paths of Y02/Y07.
- App ID 8001237796221269 was absent before installation. The ordinary AMR
  installed successfully; registered version, manifest, launch contract, browser
  executable and supervisor were compared with the archive.
- AMR SHA256: 6cec81f34331e734b132c455776172c031bd8fc8511e756542f680e91b2e5f68.
- The existing index and browser page names, without a prefixed double dash,
  opened the periodic table and browser launcher. Native Falcon capture showed
  both screens. CLI return code alone was not treated as rendered-page proof.
- Anonymous diagnostics consent was not enabled. No user data was cleared.

## Chromium Blocker

The device's dynamic loader, using the ordinary packaged library search path,
rejects three dependencies with GLIBC_2.30 not found:

- libnspr4.so
- libudev.so.1
- libsystemd.so.0

This is an actual ABI mismatch, not a model or firmware-fingerprint rejection.
The package's glibc 2.31 provider acceptance does not imply glibc 2.29 support.
No Chromium webpage, GPU presentation, WebGL or media acceptance is claimed.
No system glibc, loader, library, kernel, boot or device tree was replaced.
Supporting this firmware requires rebuilding/checking the complete required
dependency closure against its older provider, not adding an admission exception.

## Other Compatibility Observations

The configured touch path /dev/input/by-path/platform-4020000.i2c-event was
absent. The live input inventory contains SITRONIX through a different by-path
node. No alternative node was selected for production input and no touch was
injected. This discrepancy needs investigation; it is not proof that all input
on the firmware is broken.

The firmware already has its own Weston as DRM master. It was not stopped,
replaced or deprived of its plane. The current diagnostic primary-snapshot
helper's MiniApp-master assumption was not relaxed; the available native Falcon
capture command supplied frontend screenshots instead. There was no owned GPU
module loading or browser compositor session.

## Evidence

Private evidence: /srv/Pb-build/Pb/observations/new-device-20261204.WGdZly/.
Installation, loader output and native screenshots are retained there; do not
commit firmware logs, credentials, device-unique data or the package payload.
The installed application is retained. No version bump, build, push or release.

Final checks retained the original MiniApp/boot identities, system Weston and
module inventory, with no browser processes or temporary capture/install files.
Display power returned to its initial off state. The bounded CLI request to
return to the firmware Home timed out; its final foreground result was not
verified and is not marked passed. No host restart or retry loop was used.
