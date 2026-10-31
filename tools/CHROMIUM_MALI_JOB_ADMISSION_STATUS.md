# Mali Checked Job Power References

2026-10-27. Follows the [failed-power MMIO guard](CHROMIUM_MALI_MMIO_GUARD_STATUS.md).
This batch changes real JM scheduling and soft-job admission, not a standalone
helper probe. It remains compile-only pending fatal-job/drain and stock ABI
work. No new KO was loaded and no browser/runtime/user data was replaced.

## Actual Runtime Changes

Explicit target `g17-jobs` adds patch0019 after the stock PM/resource/thermal/
MMIO chain. The source of truth is the patch, not the temporary build tree.

- PM acquisition shares the existing suspend and active-count logic, with a new
  checked entry point for callers that can handle failure. Under the PM lock,
  check the owned power error before acquisition and after the power callback.
  Zero owns one reference; positive means suspend refusal; negative means a
  permanent power error and owns no reference.
- Failure after increment returns exactly that reference, wakes zero-count
  waiters when appropriate, and does not call hardware-idle/power-off against
  unknown DMA. Clock-active notification occurs only after successful checked
  acquisition. Other live references are preserved.
- `kbase_js_sched()` uses checked acquisition before marking an inactive
  context active. Refusal restores its queued context and releases scheduling
  locks without a fabricated idle. Fatal completion of queued/submitted atoms
  is deliberately not inferred from this step.
- `kbase_jm_next_job()` checks the IRQ-safe error gate before pulling each atom,
  including IRQ kicks on already-active contexts. Previously submitted atoms
  remain owned; this does not pretend to cancel them or establish quiescence.
- The CPU/GPU timestamp soft job distinguishes suspend from permanent failure.
  Suspend still enters the existing waiting list. Permanent failure completes
  this unsubmitted soft job as cancelled without reading counters, writing a
  fake result, entering the suspended list or returning an unowned reference.

Legacy void PM callers keep their old acquire/idle contract. In particular,
context destruction cannot be switched blindly to a negative return: it needs
real DMA quiescence and coordinated teardown first. The existence of the new
checked API does not establish that every driver path has migrated.

## Test And ARM64 Evidence

Four old actual-method controls fail as expected: pre-existing power error,
failure during activation, fatal timestamp soft job and fatal JM pull. Fourteen
candidate ASan/UBSan cases pass, including nested reference rollback, suspend,
successful jobs and the retained legacy accounting contract. Actual PM, soft-job
and JM bodies are extracted from replayed source; power, kernel scheduling,
layouts and bus services are explicit fixture boundaries. The whole scheduler,
hardware-submitted jobs and physical DMA cancellation are not sanitizer-tested.

Compiler guards pass35 cases. One new guard tests actual little-endian ELF64
ET_REL/EM_AARCH64 header fields and rejects wrong class/endian/type/machine,
version and truncated headers. The first build was rejected by the previous
locale-dependent `readelf` description check under systemd. Its failed receipt
remains preserved; the replacement does not skip architecture validation.

| Artifact | Location / SHA256 |
| --- | --- |
| Final Mali build | `/srv/wpe-build/research/mali-g17/compile-only-uc43bpqt` |
| Relocatable Mali aggregate | `c1429c1289d8243466bf2d1d922a2a0596a1cf1a17d8563a805bd34bcf9bbeb5` |
| Build receipt | `6a86ffb993db588526640e67aefde71dadeed5f30c8b3bb7837ea301808b7017` |
| Patch0019 | `d316c8b457421d333042ec2cd2da0a36a4baa408ba342915fc94e89d62081362` |
| Source test receipt | `2dedcf7ad0d6a0897f38a9b02f9be2a0e5b9b7e55fa21f8a933ad685a49b5112` |
| Call-relocation receipt | `084b81344ae72e1be33cdd113de202689b321ae7d21f53ad18042affc6e84aec` |

Receipts are under `/srv/wpe-build/chromium-pen/logs/`, named
`mali-jobs-source-tests-20261027.json` and `mali-jobs-object-calls-20261027.json`.
Real AArch64 call relocations verify the checked scheduler/soft-job calls and
the JM kick/MMIO guards. The preceding MMIO-only object is rejected when job
admission calls are required. This verifies compiled calls, not executed ARM64
control flow. Source, controller/patch and toolchain postchecks pass.

Full `npm test` passed in `pen-jobs-repo-test-20261027.service`, invocation
`38e61a05b9dd4f01bed087301c653d9b`, with terminal exit0 and
`check_repo: all checks passed`. Log: `mali-jobs-npm-20261027.log` under the
same evidence directory. Existing hardware-dependent skips are not acceptance.
`npm run check` exited0 with the existing optional cnpm advisory. Runtime/AMR
checks inspect the existing WPE rollback artifact, not a newly built browser.

## Fresh Stock Import Availability

All three authorized pens were online for read-only checks with explicit
serials. Y07 has its stock bound Mali node and is not a replacement-driver
candidate. Y02/Orange have no node/binding; their current boot hashes and kernel
versions match the independently extracted stock Images. Fresh live kallsyms
anchor their PREL32 export tables (Y02:7741 anchors/8565 records;
Orange:7699/8521).

For the actual312-import Mali aggregate,20 imports are provided by the matched
power helper and `__this_module` awaits normal module-object generation. Every
remaining import, plus actual power/platform helper kernel imports, is present
in both stock export tables; the five required dynamically looked-up platform
APIs exist in the paired helper. Referenced kernel namespaces are empty.
Reports bind the current object/helper hashes, stock Images, live kallsyms and
boot inventory:

- `mali-jobs-three-device-readonly-20261027.json`
- `mali-jobs-stock-imports-20261027.json`

This removes a missing-symbol hypothesis, not the stock ABI gate. It does not
prove embedded work/timer/QoS/device layouts, signatures, complete dynamic
dependencies, generated module metadata or export-license classifications.
Neither import presence nor matching release/boot authorizes loading.

## Next Work And Delivery Boundary

Complete fatal runtime handling: prevent resubmission, prove physical DMA has
stopped, drain only owned/shared-IRQ handlers and work, then complete retained
atoms and release buffers. Do not disable shared interrupt lines or use arbiter
GPU-lost/reset assumptions as proof that physical hardware is already stopped.
Update the remaining PM callers together with that lifetime contract, then
finish stock ABI/module admission and real GPU/browser/suspend/exit tests.

Future GPL source delivery must include patch0019, the preceding applicable
patches, canonical helpers/overlays, config and build scripts. Existing source
companions/runtime artifacts are unchanged and do not cover this candidate.
Full browser/media adaptation, per-SKU performance and public-release acceptance
remain unfinished; the goal remains active.
