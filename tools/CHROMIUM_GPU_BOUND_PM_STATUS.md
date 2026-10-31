# Bound Mali Driver PM Callback Tests

The subsequent [deep-sleep follow-up](CHROMIUM_GPU_DEEP_SLEEP_STATUS.md) adds
independent RTC/clock/platform evidence on the same driver cohort. It does not
retroactively promote these debug-device cases to physical sleep acceptance.

2026-10-28, parent `fce8bb5`. This batch advances real bound-driver PM coverage
after the [normal GPU/browser ownership cases](CHROMIUM_MALI_RESET_OWNER_STATUS.md).
It does not rebuild or change the driver, Chromium, Weston, supervisor or AMR.

## Exact Scope

Both measured stock kernels expose `pm_test=devices`. The explicit diagnostic
uses that kernel test stage and `state=mem`, not a physical deep-sleep test.
Linux executes device suspend/resume callbacks, waits five seconds, then returns
before platform deep suspend. The kernel still prints `suspend entry (deep)`;
that line alone must not be reported as physical deep-suspend acceptance.

The diagnostic temporarily sets `pm_print_times=1`, `pm_test=devices` and the
owned GPU's runtime `power/control=on`. Keeping runtime PM active prevents an
already-suspended device from silently bypassing its driver callbacks. This is
the normal sysfs policy interface, not direct PM-counter editing. Original
settings are read first, restored on every returned path, and read back.
No swappiness, wake policy, RTC alarm, boot, persistent DT or kernel is changed.

The native helper requires the actual owning worker PID/birth, current boot,
module inode and unique platform override. It publishes a private ready record
and consumes one start command. After the synchronous PM call and restoration,
it runs the real scoped Mali EGL/GLES/linear-DMA-BUF probe and waits for its
actual child exit. Only then may the controller ask the native owner to stop.
Timeouts or transport loss never authorize forced removal.

PM can reset USB. This diagnostic's private FIFO control and redirected logs
survive ADB re-enumeration without changing the production supervisor's host-loss
semantics. A ready handshake is required before the finite launch RPC ends.
Read-only observations reconnect to the same boot/operation; they never replay
the PM transaction. Repeated private start messages can be consumed only once.
Owner journals and module identities must remain unchanged across the PM call.

## Evidence And Failed Controls

Evidence root: `/srv/wpe-build/chromium-pen/logs/`.

| Orange case | Result |
| --- | --- |
| `native-reset-pm-orange-20261028-a` | USB reset drops the original ADB-controlled worker transport. Automatic case fails. A separate recovery audit confirms real callback return, successful post-resume probe, complete owner ACK, restored settings/module/platform/rail/MiniApp identity and removes only the owned directory. Original receipt remains failed. |
| `native-reset-pm-orange-20261028-b` | Detached startup initially lacks a ready handshake; no new worker admission occurs. Separate recovery proves the prior marker-absent case complete and resources returned. Original failure remains. |
| `native-reset-pm-orange-20261028-c` | Ready handshake fixes startup. Lost RPC completion and a fault-classifier false positive still fail automatic verification. Private recovery preserves probe/owner logs and proves resource return. Original receipt remains failed. |
| `native-reset-pm-orange-20261028-d` | Complete corrected transaction passes, including same ready owner before/after, actual paired callback evidence, post-resume GPU probe and reverse owned removal. `restored=true`. |

The old case-insensitive substring expression misclassifies `debug:` as `BUG:`
and `ramoops:` as `Oops:` when PM prints device names. Token-boundary matching
fixes this without filtering genuine WARNING/BUG/Oops, refcount/rail underflow,
unbalanced operations or GPU timeout/fault messages. No actual kernel fault is
silently reclassified as success; failed receipts and the separate recovery
audits retain the distinction.

Orange's final bound trial records actual `kbase_device_suspend` return0 in
557us and `kbase_device_resume` return0 in208us. Callback order and the unique
`pen-mali-<trial>` prefix are checked, not inferred from a successful sysfs write.
These are individual debug callback observations, not rendering benchmarks.

Y02's separate `native-reset-pm-y02-20261028-a` receipt also finishes
`component-passed`, `restored=true`. The same owner remains ready across its
actual suspend/resume pair; both return0 (2351us/350us), followed by a successful
Mali-G52 probe and complete native reverse removal. Original `auto/none/0`
settings, shared-rail count4, MiniApp218/birth85 and boot identity all match
after cleanup. Orange retains MiniApp1797/birth1303 and shared-rail count4.
All callback predicates pass and neither trial adds recognized kernel faults.
Both still retain the pre-existing out-of-tree taint4096.

Y07 is deliberately refused
by this owned-driver PM diagnostic; its stock driver and occupied application
remain untouched.

## Source Tests And Remaining Gates

`pm_device_transaction.h` is the actual native transaction, with only its IO
boundary replaced in host tests. ASan/UBSan cases cover setup/state/restore write
failure, a write that partly takes effect, foreign setting changes, rejected
preconditions and non-default original values. Actual file/proc parsing is also
compiled and tested. The first IO regression catches incorrect use of stream
EOF state; that diagnostic bug is fixed before device use.

Callback fixtures reject missing, duplicate, reordered, wrong-trial and nonzero
returns. Genuine fault tokens remain detected while normal debug/ramoops lines
are accepted. All four test groups are part of `npm test`. ARM64 diagnostic ABI
checking passes. No whole-kernel sanitizer acceptance is inferred.

Final repository verification exits0:

- `native-reset-pm-npm-20261028-a.log`, SHA256
  `aba65847e21a8cb8a809ef3977404f5ebb0e54bc77b9f6132f4a0ef24275d2bb`.
- `native-reset-pm-check-20261028-a.log`, SHA256
  `b8fb6169ab2508c637b158865a4cd2df5ab94cff6cee8eba26e3e3bc8fb9c811`.
  The existing optional cnpm recommendation remains; it is not a new failure.

The two final device receipts have SHA256
`5f865ff8ca8ee6c56cdb04cf3b741f4350c843896874227b7d34a6b87b979b1d`
(Orange) and
`d1597d6ed6fbed92952e73e4ffd8162b6e8a5e98a14276197b04cf797222b5f8`
(Y02). Both compile the same diagnostic ELF
`92c0139843d29c0141d7320aabfbe7cf1e72d192c05462156d75b0461eb8a152`
and bind the final actor/checker source hashes and unchanged owner manifest.
Final explicit-serial census finds no candidate modules, native test/browser
processes or owned temporary directories on Orange/Y02. All three PM test modes
are `none`, printing is0, and their original MiniApp/boot identities remain.
Y07's system GPU remains suspended/utilisation0. No test forward is created.

Physical deep sleep, fatal recovery, endurance and full browser/media behavior
across suspend remain separate gates. These tests run with an idle bound owned
GPU and no browser WebContents, not an active WebGL game kept across sleep. The
previous four-direction AMR remains the browser evidence; this PM diagnostic
does not replace it or approve public distribution.

Stock Hynitron suspend logs include `[HYN][Error]` sleep-request messages even
though that callback returns0. They are retained, not treated as a proved touch
failure or silently declared benign. No physical touchscreen, audio or camera
post-suspend acceptance is inferred from the successful Mali callback pair.
