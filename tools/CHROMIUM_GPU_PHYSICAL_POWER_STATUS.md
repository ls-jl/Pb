# GPU Physical Power Readback

Batch started2026-10-27; final repository verification finished2026-10-28.
Follows [checked job admission](CHROMIUM_MALI_JOB_ADMISSION_STATUS.md).
This repairs the production power-resource release path and verifies its
read-only PMU reader on Orange/Y02. It is not real Mali binding, GPU work,
forced power-off, DMA-drain or browser acceptance. The full goal remains active.

## Production Path

Canonical GPLv2-only `chromium/kernel-compat/pen_gpu_pmu.c/.h` uses public OF,
syscon and regmap APIs, not private Rockchip PM-domain structures or guessed
`/dev/mem` accesses. Before reading, require the exact RK3562 GPU power-domain
binding: domain ID8, one provider cell, the RK3562 power-controller/syscon PMU,
root 2-address/2-size-cell bus and the measured `0xff258000/0x1000` resource.
Reject translated buses, incompatible providers and unsupported register width
or endianness. Node references are returned on every path; the borrowed syscon
map remains kernel-owned.

Read power status0x230, request0x110, ACK0x120 and idle0x128 twice. A bus error
returns its error without publishing partially read output. Changes to relevant
power/ACK/idle bits return EAGAIN; unrelated-domain changes do not. Report off
only when GPU power-status bit0 and ACK/idle bit1 are all set.

**Request is not completion.** The first observer correctly captured
power=0x5d/request=0x70/ack=0xf2/idle=0xf2 on both devices, but its initial
predicate wrongly required the request bit. The final reader treats request as
diagnostic only, consistent with the source's ACK/idle completion checks and
this boot-off hardware observation. The original report and rejected predicate
are not rewritten as successful final evidence.

`pen_gpu_domain_off_locked()` now performs this readback before disabling its
clocks, relaxing its voltage vote or returning the supply lease:

- Still powered/not idle, or an unstable sample: return EAGAIN with prepared
  resources intact. This is not a permanent power failure.
- Read/validation failure: seal the domain and retain its independent owners;
  do not release resources based on an invalid zero-valued snapshot.
- Confirmed off/idle: continue the existing reverse-order resource return.

The real Mali PM overlay accepts deferred EAGAIN after successful runtime
suspend, retains headroom and permits later activation. It does not report a
false fatal error or release unowned PM references. Caller requirements still
include drained jobs and excluded resume/reattach. A snapshot alone is neither
that exclusion nor proof that previously submitted physical DMA has drained.

## Host Tests And Builds

Three old production-domain controls reproduce premature resource return when
PMU is on, unstable or unreadable. The repaired domain suite passes62 scenarios;
its PMU service is an explicit boundary. The complete production reader passes48
ASan/UBSan DT, reference-return, lookup, eight individual read-failure, transition
and status-bit cases. No register-write API exists in that fixture. The real
PM/client/helper suite passes24 cases, including deferred power-off followed by
reactivation and fatal readback failure; stock inline/callback variants pass.
OF, regmap and physical power providers are boundaries, not real GPU jobs.

The ELF inspection suite passes9 cases, including rejection of observer writes,
clock changes, dependencies and old versions. Build guards pass35. Observer
imports are restricted to the explicit read-only closure. Pyelftools is loaded
only for actual ELF inspection, so compiling/validating the closure does not
require it merely to import that shared policy.

| Final artifact | Location / SHA256 |
| --- | --- |
| Matched helper build | `/srv/wpe-build/research/mali-g17/helper-module-2qkxdl3k` |
| Power helper | `d0977727c163d33a09f9082254ff4cb9ddc013a3706f6a23fdb811e0b62d309f` |
| Read-only observer | `db3a1375966fa1e5c40abce5067638ffae021ee59c48303f21fd36f95b1299c4` |
| Helper receipt | `d8ce4f249a78787ea71f64d60533e01d172daa7b38c3d6c980c7f5fde8f18f1c` |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-li4lg8do` |
| Relocatable Mali aggregate | `aaf064c40348442733f736226c9247c33dff5daad4992593f9425e2d6f803e4b` |
| Mali receipt | `8648ce045306da54b44ccfe24c8da6ad2fe026f70e5f56031bd9c2f0747ca0b2` |

All final build input postchecks pass. The reference helper symvers is not full
stock ABI approval; real Mali linking/loading remains forbidden. An earlier
helper attempt failed because policy import unnecessarily loaded pyelftools;
its failed receipt remains preserved. The first successfully linked helper used
the subsequently corrected request-bit predicate, not the final one above.
Actual AArch64 MMIO/job-admission call relocations remain present in the new
Mali aggregate. No Chromium, userspace Mali, WPE rollback or AMR bytes changed.

Final `npm test` passes with terminal exit0 in
`pen-pmu-final-repo-test-20261027.service`, invocation
`47b931435c814b87abd169d29cded9bf`, at2026-10-28 00:02:05 CST. Log:
`/srv/wpe-build/chromium-pen/logs/mali-pmu-final-npm-20261027.log`.
`npm run check` also exits0 with the existing optional cnpm advisory. Existing
hardware-dependent skips and checks on the old WPE artifact are not acceptance
of a new browser build. Earlier receipts retain their narrower source versions.

## Device Evidence

All three pens' live DT metadata matches the supported binding. Only Orange
and Y02 received `pen_gpu_pmu_observer`, not the power/platform helper or Mali.
Admission checks the exact build hash, read-only import closure, exports,
resident stock module note/scaffold, kernel version and stock boot hash. Final
trials bind the active `_b` slot; the first trials additionally checked boot_a,
then independently confirmed the active slot has the identical hash.

| Device | Final snapshot | Cleanup |
| --- | --- | --- |
| Orange | power0x5d/request0x70/ack0xf2/idle0xf2; off/idle1 | Normal owned removal; temp files gone; same MiniApp PID/birth and boot. |
| Y02 | Same; off/idle1 | Normal owned removal; temp files gone; same MiniApp PID/birth and boot. |
| Y07 | DT checked only; stock bound Mali retained | No observer or replacement-driver load; PMU/hardware follow-up pending. |

Observer nonce/inode ownership is checked before removal. Each detached load/
unload has a terminal result and matching kernel lifecycle log. The first
Orange load adds the expected out-of-tree taint4096 (persists until reboot);
final trials introduce no additional taint bits. This does not claim stock
driver, system state or kernel taint is byte-for-byte unchanged.

Private receipts under `/srv/wpe-build/chromium-pen/logs/`:

- `mali-pmu-native-final-20261027.json`:
  `5dbbb2ff66e8bf7244c7dec36ca90c0de572c4d969c20c13426fbf2ea606822f`
- `mali-pmu-reader-tests-final-20261027.json`:
  `677f50f2556f5ac9aa0770b67d29b77bc538e0b048776a937147195149a8ece6`
- `mali-pmu-real-pm-tests-20261027.json`:
  `f534bf320bd818e4ab19c29891ce8ba69f2cab49674156b5b0e928a6356ac3f3`
- `mali-pmu-mali-object-calls-20261027.json`:
  `57e5d86b0435fb0d8c759ce8dc753ec86cff10a78fa2467ca1dcf6f12701fee4`

## Remaining Work

Implement and verify fatal physical quiescence, shared IRQ/work draining and
retained-job completion before releasing any DMA storage. The read-only reader
does not request idle/power-off, cancel jobs or make upstream reset/GPU-lost
assumptions valid. Complete stock ABI and module admission, then real node,
EGL/GLES/GBM, Chromium, suspend/exit and per-device tests. Do not repeat these
unchanged observer controls in place of that work.

Future corresponding GPL source must include the exact PMU source/header,
Makefile, helpers, PM overlay, applicable patches, config and build/inspection
scripts. The observer is opt-in (`--pmu-probe` with helper linking), non-packaged
diagnostic code. Older source companions do not cover this candidate; no new
binary is declared publicly releasable by these tests.
