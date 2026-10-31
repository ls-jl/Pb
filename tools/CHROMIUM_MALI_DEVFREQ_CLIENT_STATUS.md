# Mali Client Integration With Independent Devfreq Ownership

## Scope

2026-10-28, based on `8b5abe9`. Patch0035 wires actual Mali registration, init
unwind and normal term to the independent helper. The new explicit compile
target is `g17-devfreq-owner`; preceding targets and admitted runtime/source
kits remain separate. No new Mali KO, installed runtime or AMR is published.

## Corrections

- Mali enumerates OPPs highest-first. Integration reproduced the preceding
  helper rejecting this real descending table. The supplied devfreq core's
  `get_freq_range()` supports both directions. Accept strictly ascending or
  descending input, reject duplicates/nonmonotonic/zero values, and preserve
  order rather than sorting the client's indices.
- Mali retains its private frequency table. The helper copies profile/table/
  governor data and owns delayed core release. Set the client exit callback to
  NULL; the core must never retain the old Mali callback or embedded profile.
  Init failures and normal term explicitly return the client's table.
- Stop cooling, OPP notifier and suspend/resume queue users before helper
  detach. Clear the core child device's Mali drvdata pointer before removal.
  The independent helper closes and joins target/status/frequency callbacks;
  a core-removal error after a matching detach leaves the unresolved object
  with the helper, not an
  escaped pointer in the soon-to-be-freed Mali device.
- Use a separate remove error in init unwind, preserving the original failure.
  The actual model/cooling failure test also reproduced a leaked Rockchip
  power-model allocation. Its API explicitly transfers kfree responsibility to
  the caller. Return it on failed init; clear model pointers after normal/error
  release. Cooling/notifier services remain explicit host boundaries below.

This does not claim a fatal devfreq drain or change governor polling, rendering,
refresh, frequency limits, memory policy or userspace Mali. Existing reset PM/
module-retention barriers remain active.

## Source And Native Tests

`test_g17_devfreq_client.py` replays production patches and executes actual Mali
frequency-table generation, enqueue/worker and full devfreq init/unwind/term with
the independent helper together under ASan/UBSan. Thirty-nine candidate cases
cover thermal enabled/disabled, real descending OPP enumeration, queued work,
sync/late release, allocation/module/OPP/work/notifier/cooling/model errors and
unknown registration/removal retention. The legacy actual-client control
reproduces late embedded-profile use-after-free. Six source mutations reject
raw add, legacy exit, wrong error-table owner, skipped normal table return,
detach-before-work and stale child drvdata.

The helper's20 scenarios and four source mutations pass, including ascending
and descending input and rejection of nonmonotonic tables. Kernel OPP, clocks,
cooling/notifier teardown, scheduling, device-reference timing and RCU are
instrumented mocks. These tests exercise production C, not physical kernel
execution, and do not prove thermal-core synchronization on another firmware.

The pinned GCC/JM aggregate's native check verifies real add/detach calls,
arguments, child/client pointer clearing, table/model returns and normal
cooling/notifier/work/detach/free ordering. It inherits preceding PM/counter/
context checks. Private instruction templates are deliberately configuration-
specific; full error control flow remains the source tests' responsibility.
The helper separately passes its actual ARM64 core-LR/RCU tail transfer and
module-init/exit join checks. Twenty-nine client and18 helper native mutations
and wrong-parent-target refusal
are recorded under `devfreq-client-*` evidence, not treated as load admission.

## Matching Build Evidence

```text
Mali aggregate: /srv/wpe-build/research/mali-g17/compile-only-w4trbqar
object SHA256  f13700e5ad2ecf00850b00982ce0e542e5085231ea71a5919091c7790493204e
receipt SHA256 31060793280e6d6d3805034bf8cc445427a5bbffd587a3ad7b02cac8c2c2187d

Helper: /srv/wpe-build/research/mali-g17/helper-module-pvspxjwz
KO SHA256      55bc1b9fbbba65915d456045da62299a810d607d495a796ca08a664296bbb669
receipt SHA256 ec6c04d8963fccf62685bd3beafd15a78da99f4ac4c6d470615ca17471746050
```

Fixed non-Android source `acdf68dc443a7c9a68be769abc6cf4d85617f283`, GCC10.3,
six compile workers; both source/controller/toolchain postchecks pass. No
private kbase layout field is added. Mali's only import delta is replacing
`devfreq_add_device/remove_device` with `pen_gpu_devfreq_add/remove`.
The compile gate rejects missing helper APIs and any remaining raw registration.
The client header hash and matching helper's source inventory bind the API.

The updated helper is mandatory: the prior helper has the same API names but
rejects Mali's descending table. Do not pair modules by name/vermagic alone.
All102 strong imports remain present in the archived Orange/Y02 PREL32 export
tables. The coherent symvers is link scaffolding, not genuine stock CRCs;
export presence is not complete ABI/layout or export-license-class proof.

All new sources retain GPLv2 notices and the ARM source's existing attribution.
No vendor blob, source-kit archive, installed module or licensing claim is
silently replaced. Public corresponding-source delivery remains a cohort gate.

The stable-source `npm test` and `npm run check` runs both exit0, with the
existing optional cnpm advisory. The final binding checks current/staged source,
patches, both compiler controllers, the exact shared header, source/native
reports, import delta, actual aggregate/helper hashes and archived export reports.
Evidence is `/srv/wpe-build/chromium-pen/logs/devfreq-client-*`.
`devfreq-client-final-binding-20261028.json` SHA256:
`199124a8f9443c62865623401ebf89be18742f1baff5d7cf64d334fff8b98964`.

## Remaining Work

The [reference/queue follow-up](CHROMIUM_MALI_DEVFREQ_REFS_STATUS.md) now records
fallible core count changes and returns an owned suspend only after helper
callback closure. Its eight private bytes and new API require a new matched
cohort. Whole fatal lifecycle serialization and final reset return remain open;
neither artifact above is relabeled as that follow-up.

Account for devfreq suspend references even when core operations fail, close
and join the fatal queue/governor path, then finish reset-owned PM/module return.
Cooling's provided unregister path removes sysfs/bindings before releasing its
private state; retain that API contract and separately verify actual firmware
callback joins before declaring complete fatal retirement. Unknown add/remove
release stays bounded and explicitly retained, not falsely reported as cleaned.
The client must use the exact successful add pair once; wrong-owner API errors
are not detach permission. Full module/fatal lifecycle admission remains separate
from these devfreq component tests.

Only afterward link/admit the matching factory/helper/Mali cohort, build its exact
GPL source kit and native-supervisor admission, and test each online SKU. Y02
and Y07 are online at inventory, Orange offline; no driver load, package install,
input injection or browser launch occurred in this batch. Y07's stock Mali and
existing application, WPE and all user data remain untouched. Browser/fault/
sleep/performance and the complete Chromium/media/input goal remain unfinished.
