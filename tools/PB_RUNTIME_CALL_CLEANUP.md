# Runtime Call Cleanup

## Scope

This batch follows the runtime API scan, after the performance/NPU work on
`feat/performance-npu-background`. It changes the Pb-specific Weston frontend,
not Chromium, libweston, the cooperative backend, renderers, touch, audio or
GPU ownership. Application version remains 1.2.1. No AMR is regenerated or
installed and no device UI or system configuration is changed.

## Removed Or Replaced

- Remove unused compositor-side desktop client creation and autolaunch.
  Pb already launches Chromium through its native supervisor. Keep the
  frontend's exported ABI; unsupported compositor-side launch requests fail
  explicitly. Ordinary Wayland client connections are unaffected.
- Remove the default attempt to launch an unshipped `weston-keyboard` helper.
  Retain the text-input protocol, Chromium's native keyboard and Falcon IME.
- Replace the optional calibration helper's shell command with
  `posix_spawnp` and a fixed argument vector. Preserve matrix formatting,
  helper paths containing spaces, child exit/signal status and interrupted
  waits. Neither helper nor device path is interpreted as shell text.
- Bind the freshly built frontend and notices into runtime assembly and
  verification. A stale recipe, changed payload or missing declaration is
  rejected. Do not patch the sealed SDK, historical runtime or old manifest.

Actual AArch64 `libexec_weston.so.0` imports removed:
`system`, `fork`, `execl`, `seteuid`. The remaining `posix_spawnp` serves the
calibration helper. Removing `seteuid` here removes only the now-unused child
launcher, not the browser's privilege separation.

## Retained Deliberately

- Chromium's process creation, `chroot` and privilege separation support;
  supervisor/launcher process, signal, FD and parent-death handling.
- GPU module loading and owned-module cleanup; proprietary Mali bytes and
  existing kernel/heap admission remain unchanged.
- ALSA, D-Bus, GLib/GIO, libmount, libblkid, libselinux, libsystemd and crypto
  dependencies. A matching imported function is not sufficient evidence that
  its library can be removed. GLib's no-libmount fallback, for example, loses
  mount-root/bind-mount information; it is not adopted in this batch.

The inspected current `pen_browser` already has no dynamic `system` import.
No raw syscall substitutions, symbol renaming or string stripping are used
to hide capabilities from the scanner.

## Audit Tool

`chromium/runtime_call_audit.py` reports actual undefined ELF API symbols and
DT_NEEDED references. For relocatable KOs, it separately identifies defined
`init_module`/`cleanup_module` entries. A module entry or a debug/string match
for `mount`, `ptrace` or `reboot` is not a call to that syscall. This tool does
not prove that an imported function ran, inspect indirect/raw syscalls, or
replace the existing scoped loader and dependency checks.

```sh
/srv/Pb-build/host/venv/bin/python3 chromium/runtime_call_audit.py /absolute/runtime
```

## Validation And Limits

- ASan/UBSan: real calibration children, literal shell metacharacters,
  exit status, signals, interrupted waits and failure paths; actual patched
  frontend launch/autolaunch methods.
- Assembly fixture: execute the production copy block; replace only the two
  frontend ELFs and add their notices, leaving libweston unchanged.
- Source/payload binding and real ELF import-vs-string/KO-entry regressions.
- Fresh six-job, single-link AArch64 Weston 10.0.1 frontend build; patch replay
  against the entire sealed upstream source. Public symbol names/types and
  object sizes, version interfaces and DT_NEEDED compatibility are checked
  against the original frontend. Target glibc requirements do not exceed
  2.29 and required versioned symbols resolve against the actual target SDK.
- Existing runtime distribution, cache, firmware ABI and source-builder
  regressions are run separately. This is not the full release suite.

Private build evidence lives under
`/srv/Pb-build/Pb/builds/runtime-call-cleanup-20261211/`.
The current-source frontend candidate is not an AMR or a complete assembled
runtime. Full browser output/input/IME/media hardware regression is pending;
source tests and ABI equality alone do not certify all device behavior.
The published package, rollback package and installed applications are kept.
