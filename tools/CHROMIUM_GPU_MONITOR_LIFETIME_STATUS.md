# Mali Monitor Lifetime Candidate

2026-10-19. Source-only continuation of runtime-PM ownership. No device, module,
firmware, runtime, AMR or user-data mutation occurs in this batch.

## Real Source Defects

The matched g17 devfreq code registers a Rockchip monitor but never unregisters
it before removing devfreq or releasing its containing device. The kernel
registration allocates an ordinary global-list entry, not a devm action. It
retains profile/data/OPP pointers. That profile was one mutable global shared
by all devices. Direct voltage lock/unlock also reads mdev_info twice, which
cannot safely coexist with pointer removal.

Candidate `0007-g17-drain-and-unregister-per-device-monitor.patch`, SHA256
`bebe825b5705d869ddbabd94750819d62b6b88a4b80e8c60fdf0113cb6e70b34`:

- Store a copied profile and readiness per platform context; keep the template
  const. Optional registration/allocation failure remains a no-monitor mode.
- Use a short lookup mutex plus owned reader references. A guard snapshots the
  exact monitor for both voltage lock and unlock; NULL is not referenced.
- Serialize register/unregister with a separate publication mutex. Detach the
  pointer and stop new DVFS admission, wait for existing Mali references to end,
  then call kernel unregister. Do not hold platform/devfreq/voltage locks while
  waiting. Readers never take the publication mutex, including QoS reentry.
- Kernel unregister removes its list entry under the real list rwsem, drains
  external monitor readers, removes QoS requests and frees monitor resources.
  Only then free the per-device profile, while devfreq/data are still alive.
- Pair teardown in normal exit and the matched post-registration IPA/cooling
  error path. Repeated unregister is harmless. Existing platform lifetime still
  depends on the core stopping callers before freeing the platform context.
- Reuse existing mutex/atomic/waitqueue APIs; no SRCU ABI, polling sleep, force
  suspend, counter correction or module-unload workaround is introduced.

## Actual-Function Validation

`test_g17_monitor_lifetime.py` verifies source hashes, sequentially replays0001
through0006 for the control and adds0007. The explicit kernel monitor input is
`drivers/soc/rockchip/rockchip_system_monitor.c`, SHA256
`5ba1a649c9d2bf4245bed416e187b99d0e9b326bf5eccee3e9d6212cda6f4762`.
It is not implicitly obtained from another tree or downloaded by npm test.

Strict-warning ASan/UBSan tests compile actual full devfreq init, error labels,
term, target, queue init/term, table cleanup, core term wrapper, platform/power
functions, new guards and kernel register/unregister/voltage locking. Kernel
lookup, QoS, common PM, clock/regulator and workqueue IO are fixtures. Pthread
condition barriers, not sleeps, hold actual guard/PM/target paths during close.

The control's 32 cases reproduce retained monitor entries, devfreq removal before
unregister and two-device profile aliasing. The repaired 42 cases cover both
thermal coefficient branches, early init failures, both post-registration failure
labels, optional absent/OOM/parse failure, copied-profile OOM, repeated teardown,
two devices, normal active/idle power and held Mali/external/PM-on/PM-off/target
readers. All allocated native profile/monitor/table/cooling/queue/context objects
must be gone before fixture disposal. Modeled kernel devfreq objects are retained
after API removal only to observe control witnesses safely, not claimed leaked
native resources or physical kernel frees.

QoS removal reenters the actual target and must be rejected after admission closes.
Closing one copied profile leaves the other device's data intact. The native guard
wait and kernel-list wait each have explicit barriers/evidence. The real populated
thermal model is not exercised: model lookup returns NULL. That model's allocation
unwind, regulator failure lifetime, ignored system-suspend errors and device ABI
remain separate gates; these tests do not accept every thermal or PM failure.

Private matched-source report under `/srv/wpe-build/research/mali-g17`:
`g17-monitor-lifetime-matched-20261019.json`, SHA256
`3dd6b75a2e2e7507a5de3a088f8c2d63a990b87d2d0efcf362b388487dae2c3e`.

## Deliberate Reference Refusal

The sparse reference tree uses devfreq SHA256
`63005dd161365a2372b5a99691f4e6356f738b1f195389522cdfcbd8e44deddc`.
Its IPA/cooling labels occur in a different cleanup order. Initial strict replay
rejected007; the final preflight refuses that layout before creating temporary
output. No loose patch matching, source-body replacement or reference acceptance
is claimed. The production candidate targets the clean migrated acdf68dc tree
whose original compiled functions matched the existing KO. Current receipts do
not broaden support to arbitrary g17 or 5.10.160 kernels.

No runtime builder applies this series, and the existing-device-only delivery
guard stays in force. These are not loadable modules or device acceptance.

## ARM64 And Firmware Import Evidence

Full isolated Bifrost aggregate builds use six jobs/one link and unchanged
source, patch/controller and toolchain inputs. Neither runs modpost or creates KO:

- Pinned GCC10.3/historical config: `compile-only-fkr0q480`.
  Object SHA256 `c565bf27def472eb26ae1b2b6dcd051e9e0ac5901c912bff60b64b0c415cb22e`;
  receipt SHA256 `3bb2886bbd274d85ea8de567f50da2740b3889c30ade2fbf8229019ac3adf474`.
- Clang18: `compile-only-0g9ydjvr`.
  Object SHA256 `d46b2f8e8766662df2f1d7ce1d6af1ae26cd480b930b0b7f2d1e8e774d1d4dec`;
  receipt SHA256 `794e5b5df243060d49d8641eaa2329736d8fac5aa2061f8092e351a709256f96`.

GCC ELF comparison with006 adds only the kernel import
rockchip_system_monitor_unregister, with five new internal guard/lifecycle functions.
All actual code/direct-relocation and allocated-section differences remain in
`monitor-lifetime-object-comparison-20261019.json`, SHA256
`343e8c23f0900441ca2cbaf5c42dd5b45823dd491325928d5ef8b24c0f72ce89`.

The connected landscape ARM64 device was reidentified by explicit serial,
uname and system display config; the other online device is a phone and was not
operated. A new read-only export parser preserves the preceding OPP parser and
report. Fresh kernel notes match Build ID
`ced1bf1edd3947804c5a05bb153d5b4b78fce44d` and the pinned boot Image. That Image
has one PREL32-shaped export for the new import, an empty namespace and four
valid neighbor entries. This is metadata evidence, not a live module-resolution
test, full kernel ABI acceptance or hardware-driver success.

Private `inspect_monitor_export.py`, SHA256
`844c6013f8ff2c302ac9cea5c47195d5779722c07d684dba4bb45ba026e263d6`;
`monitor-export-metadata-20261019.json`, SHA256
`5b4175796d15ec70feacd2700f073007fc3bc2b582daa0f3ea7cb878d9ce7855`.
No browser, module, plane, input injection or forwarding operation was performed.

Final `npm test` reports `NPM_TEST_EXIT=0` and `check_repo: all checks passed`.
Log `g17-monitor-lifetime-npm-20261019.log`, SHA256
`b89788bd02089bce324d04353e42843afc62d88ab944c5c74e89303df195c5a3`.
`npm run check` exits0 with the existing optional cnpm recommendation/Node
HTTP-parser deprecation. Original vendor source remains clean; no user data,
existing WPE package or binary input is replaced. No owned device resources need
restoration after these read-only checks.
