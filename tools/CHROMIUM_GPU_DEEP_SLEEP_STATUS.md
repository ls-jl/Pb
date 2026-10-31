# Bound Idle Mali Deep-Sleep Validation

2026-10-28, parent `8adfbe9`. This advances from
[device-callback-only PM testing](CHROMIUM_GPU_BOUND_PM_STATUS.md) to a real
`pm_test=none`, `mem_sleep=deep` cycle with the owned driver still bound.
The reset-retired driver, native owner, Chromium, Weston and AMR are unchanged.
No kernel, boot, persistent DT or WPE/user data is replaced.

## Wake Safety And Evidence Requirements

- Refuse an enabled/pending RTC alarm, an unavailable/busy RTC device, an
  unexpected board/boot, a different RTC driver, or disabled wake capability.
- First schedule a three-second alarm while awake, receive the actual RTC alarm
  interrupt and restore the original disabled alarm through the RTC API.
- Only then admit the idle bound-driver test. Schedule an owned15-second alarm;
  do not set RTC/system time or change wake-enable policy. The runtime must
  already select `deep` and `pm_test=none`; neither is force-changed.
- Temporarily enable PM callback timing and keep the owned device runtime-active
  so its driver callbacks cannot be silently skipped. Restore those policies and
  the original API-visible disabled alarm after return, including failure paths.
- Wait for real GPU probe completion before asking the native owner to unload.
  USB re-enumeration uses the preceding private FIFO/identity protocol, not
  another PM invocation or a timeout-based release.

Success requires more than a zero sysfs return: ordered same-trial driver
suspend/resume callbacks, non-boot CPU disable/enable, no PM debug-test marker,
one successful kernel suspend-counter increment with no failure increment,
an RTC alarm event, and a1-30s `CLOCK_BOOTTIME` minus `CLOCK_MONOTONIC` suspended
interval. Original boot, worker, module and platform ownership must survive the
cycle. The native callback-only gate deliberately remains false; the combined
evidence separately reports `physical_sleep_observed` and
`bound_idle_deep_cycle_verified`. It is not complete browser suspend acceptance.

The RTC alarm interface restores its original logical timestamp/enable state;
this is not a claim that every underlying PMIC alarm register is byte-identical.
The tested alarms start and end disabled/absent. Foreign alarm changes cause
failure rather than being overwritten. No wall-clock-setting ioctl exists in
the diagnostic.

## Actual Results

Evidence root: `/srv/wpe-build/chromium-pen/logs/`.

| Explicit serial | Receipt directory | Suspended interval | Kernel counters success/fail | Result |
| --- | --- | --- | --- | --- |
| Orange `MEB0400008900794` | `native-reset-rtc-orange-20261028-a` | Awake alarm only | No GPU owner started | RTC IRQ and restore pass; not sleep/GPU acceptance. |
| Orange `MEB0400008900794` | `native-reset-deep-orange-20261028-a` | 13.413733893s | 3/0 to4/0 | Bound idle deep cycle, post-resume Mali probe and owned return pass. |
| Y02 `MEA2300009007113` | `native-reset-deep-y02-20261028-a` | 13.278688585s | 1/0 to2/0 | Independent bound idle deep cycle, probe and return pass. |
| Orange `MEB0400008900794` | `native-reset-deep-orange-20261028-b` | 13.569236165s | 4/0 to5/0 | Final strengthened RTC-expiry predicate, deep/probe/return pass. |
| Y02 `MEA2300009007113` | `native-reset-deep-y02-20261028-b` | 14.111238312s | 2/0 to3/0 | Same final source/ELF, independent deep/probe/return pass. |

The original `-a` records retain their actual clock/kernel evidence. Inspection
then strengthens the RTC gate: a generic RTC IRQ is insufficient unless the
owned alarm is disabled after expiry and current RTC time has reached its exact
scheduled timestamp. An early/other-event fixture is rejected. The `-b` cases
repeat the device test using that final predicate; they do not relabel old
receipts or count an unrelated wake event as the owned alarm.

Both deep receipts finish `component-passed`, `restored=true`, and record the
same ready worker/module identities before and after. The real driver callbacks
return0; actual Mali-G52 EGL/GLES/linear DMA-BUF probes pass afterward. The
unchanged native owner then removes its modules in reverse order and supplies
the matching complete/released ACK. Shared-rail users return to4, original
platform/DT state returns, and no recognized kernel/GPU fault is added.

Observed wake IRQ64 on Orange and68 on Y02 maps to each stock RK817 PMIC parent
interrupt. RTC child IRQ counts also advance. This supports the RTC wake path;
the parent IRQ alone would not establish the cause. USB resets/disconnects are
expected during platform suspend and do not invalidate native ownership.

Stock dmesg timestamps restart near zero after resume on both pens. They are
not used as the sleep clock or evidence of reboot: the boot IDs, MiniApp PID/
birth and native owner identity remain identical. Orange preserves MiniApp1797/
birth1303, Y02 MiniApp218/birth85. Actual boottime/monotonic samples provide the
independent suspended interval.

Y07's stock Mali driver and occupied test-app data are untouched. The owned
deep-sleep diagnostic refuses that path; no replacement module or RTC test is
performed on Y07.

## Tests And Remaining Scope

The native RTC lease tests cover active/pending foreign alarms, missing IRQ,
failed/partly applied arm, failed restoration and foreign replacement. Real UTC
conversion tests cover epoch zero, leap day and invalid dates. The actual deep
transaction runs under ASan/UBSan with PM/RTC IO boundaries replaced: setup,
state and restoration failures, early return, absent RTC IRQ and wrong modes.
Evidence fixtures reject callback-only debug tests, missing phases, non-boolean
status, unadvanced counters and zero suspended clock time.

These tests belong to the repository suite. ARM64 diagnostic build/ABI and
source fingerprints are recorded per device. No full kernel sanitizer or new
browser build is inferred. The diagnostic remains outside production AMRs.

This records two observed **idle bound-driver** deep-sleep cycles per measured
target, with one final strengthened-predicate cycle each. It is not endurance,
active GPU-context preservation, fatal reset,
browser/UI/input/media continuity or public delivery. The probe creates a new
EGL context after resume; no active browser WebContents/game is held through
sleep in this batch. Those broader goal requirements remain open.

Final device receipt SHA256 values are
`718dad028d776f86619a855ec0bfb095993f6ed684e556c496d5adb3c033ff90`
(Orange) and
`9a07fe696f409870a2a682e5f33be61bb4d641a9c1401454db2ce2eccc798189`
(Y02). Both use the same diagnostic ELF
`dad47edae410e9e7f17b4e336b113500060aab2ea8b79f6091981ef65a030571`.
Source, compile command, ABI result, source hashes and native-owner manifest are
retained per receipt, not manually inserted into an old production manifest.

Final `npm test` and `npm run check` both exit0. Logs under the same evidence root:

- `native-reset-deep-npm-20261028-b.log`, SHA256
  `04904ff333b0e75c25f405955941907bd4dd28722f8435d1b35a655526bd3463`.
- `native-reset-deep-check-20261028-b.log`, SHA256
  `aaa7a7107106c7aa99d3b0be88eee5ef8d4649b57a2892c59af30cbcf2edd81a`.

The check command retains its existing optional cnpm recommendation. Hardware-
dependent skips and the old WPE package checks are not new Chromium hardware
acceptance. Final census finds no test processes, candidate modules or owned
temporary directories on Orange/Y02, with original boot/MiniApp identities.
Both RTC alarm files are empty and PM policies restored. Y07 remains on its
original stock driver, suspended/utilisation0; no test forward is created.

Read-only fault-path audit also confirms that `pen_gpu_domain_get()` constructs
a new exclusive owner and rejects a second one; it is not a lookup of Mali's
current domain. Existing `pen_gpu_domain_fail_client()` cannot safely be called
with a guessed private pointer. Fault validation therefore still needs an
explicit owned diagnostic entry and matched source/admission, not a forced
clock cut, private-layout cast or fabricated GPU-lost result.

The linked Mali cohort does export `kbase_find_device`, `kbase_release_device`,
`kbase_prepare_to_reset_gpu`, `kbase_reset_gpu` and `kbase_reset_gpu_wait`.
`find_device` takes a device reference, not general teardown exclusion. These
actual module exports are a possible bounded **successful reset** test path with
the exact source/configuration, real minor and module/device ownership held;
they are not already a failed-reset injection API or fatal-drain acceptance.
