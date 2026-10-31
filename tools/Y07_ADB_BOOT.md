# Y07 Development ADB Boot Hook

## Scope

This owner-requested development setting applies only to Y07 serial
`7G12000010905426`, hostname `YoudaoDictionaryPen-426`, AArch64 Linux.
Do not install it on Android phones or other dictionary pens.

Firmware `/usr/bin/adbd_auth.sh` checks the existence of
`/tmp/.adb_auth_verified`. This bypasses the firmware's ADB shell password
prompt, not Android RSA authorization. The separate `/tmp/.adbOn` marker is
read at initialization and created/removed by `YSystemInfoModulePrivate` in
`/oem/YoudaoDictPen/output/libs/libyddal_business_core.so`. Both markers are
needed; bypassing the password does not enable a USB ADB interface.
Treat the pen as an unlocked development
device while this setting is installed. No TCP listener is added. The temporary
USB configuration enables MTP and ADB, using the firmware's existing USB service.

## Installation And Recovery

The read-only firmware's `/etc/init.d/S99_run_test_scripts` executes
`/userdisk/skip_re/skip_login.sh` at boot. That file was absent before this
installation. Install `diagnostics/y07_adb_boot.sh` there as root with mode
`0700`; the script creates both temporary markers with mode
`0600`. It verifies AArch64, `/etc/hostname=Y07-3562`, and the hardware CPU serial;
the runtime hostname is unsuitable because firmware changes it after boot.
It refuses symlink markers, writes `/tmp/.usb_config` atomically with
`usb_mtp_en` and `usb_adb_en`. For at most 60 seconds, it waits for adbd or the
firmware's existing gadget; only if adbd is absent and that gadget is ready
does it restart the stock USB service once. It never creates a competing
gadget, runs an indefinite loop, or alters login/application state.
`/tmp/pen-y07-adb-boot` records the boot ID proving the hook ran.

To undo, remove only the installed hook and marker on this exact device:

```sh
adb -s 7G12000010905426 shell 'rm /userdisk/skip_re/skip_login.sh /tmp/.adb_auth_verified /tmp/.adbOn'
```

Reboot after removal to restore the firmware's default MTP-only configuration.

Do not overwrite a preexisting boot hook or remove unrelated files from
`skip_re`. Rootfs, boot partitions, firmware, and user application data are
unchanged. Firmware updates that remove the vendor boot hook require a fresh
inspection rather than a rootfs modification.

## Driver Test Boundary

The owner permits reversible driver tests, including tests that may crash and
require rebooting this pen. This is not authorization to flash partitions,
force-load ABI-incompatible modules, unload storage/rootfs/USB recovery drivers,
or modify persistent hardware calibration. Record the kernel, module identity,
initial ownership, and recovery route before loading a candidate. Do not treat
a matching `5.10.160` release string alone as ABI compatibility proof.

## Validation

Installation and cold-marker recreation after reboot must be checked on the
device; source inspection alone does not prove startup execution.

The first two boot attempts were not successful acceptance: the first used an
unstable runtime hostname, and the second omitted `.adbOn` and restarted USB
before configfs was ready. The owner manually restored ADB. Preserve this
distinction when reviewing the test results.

Final corrected hook passed a fresh reboot on 2026-10-19. ADB returned without
requesting manual activation, USB enumerated as `2207:0011` (MTP + ADB), both
markers were `0600`, the installed hook was `0700`, and its SHA256 was
`6babba2d738c9458a36973ac0b9882113ab7b65c90061f10b27c0719a32e51da`.
The hook receipt and live kernel boot ID both read
`a352f245-567b-49d6-a2a1-75a1a86c3b7d`, proving this was a new boot rather
than the previous manual session. adbd, MiniApp and CaptureFrame were running;
kernel taint remained zero. No driver load/unload was performed in this step.
