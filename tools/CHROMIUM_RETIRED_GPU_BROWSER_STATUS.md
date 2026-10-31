# Retired GPU Browser Shutdown On Orange And Y02

The subsequent [normal-cohort requalification](CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md)
rebuilds and tests the non-injectable sibling. This diagnostic report remains
evidence for its own hashes and failure mode, not a normal-policy promotion.

2026-10-30, parent `4e22a34`. The repaired **diagnostic** cohort now passes the
named injected-failure shutdown case on both stock-kernel pens. The former
`owned GPU power-off failed=-5` is absent, without a new error exception.
This is fatal shutdown/resource-return acceptance, **not** same-session GPU
recovery, normal-cohort promotion or completion of the whole GPU goal.

## Matched Build, Not A Relabelled KO

The source fix and actual stock-target link are recorded in
`CHROMIUM_GPU_RETIRED_POWER_OFF_STATUS.md`. This batch derives the diagnostic
module/note/source pins from that verified export, rebuilds/seals the owner,
binds the control actor and assembles a fresh runtime/AMR. Normal policy and
normal KO pins are unchanged. Ordinary admission continues to reject diagnostics.

| Artifact | Path / SHA256 |
| --- | --- |
| Diagnostic kbase | `e9c380d4a8ae88b5547a5a37af2aaf7690b3ca513912ef0f6619a230a3a1f4b3` |
| Kbase GNU-note hash | `3c7c1887bd337581d90dba8cec6facc4ee3284628bc273d534b85537bab6ac65` |
| Source-kit manifest | `5dd3af9cb6f33f9ff791e26709c87eb462979c8878b0e3de76d8715cd1e1127d` |
| Source archive | `83c38f3dd343d1f8f06e364616414953849d454b81dbdeceddabae3bb6ace130` |
| Owner build | `/srv/wpe-build/chromium-pen/native-gpu-owner/owner-kv4x6hfg` |
| Owner ELF | `3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0` |
| Original owner receipt | `953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a` |
| Recorded historical build-glue hash | `6b56393eb2f76e78648ba3cc6336a32d10cb41e044a72876952f6b5a2e914504` |
| Fault actor, `kernel-fault-control-20261030-e` | `e358f2f526cbb08a8f15d4242a8648c8ce6ba90cc84a4c5e898a292b5ab0d63d` |
| Runtime | `/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-939f02acb37c709f` |
| Runtime manifest | `9f86f74c38791a74c5967bf4b69808aee98c73cd1b8eea374ab258d4be0ffc09` |
| AMR, `packages/miniapp-gpu-retired-off-20261030-a` | `4dd0459ee5cf9bda2e7f342d177e76559f4906bdbb06508513d5af5acf5c4c00` |

The owner receipt stays byte-exact; its historical Python hash is not rewritten
to match current assembly glue. Actual compiled C++/headers/compiler provenance
and new original receipt are verified. The unchanged paired power/platform
helpers, licensed Mali userspace, engine, Weston/backend and media inputs are
retained. No Ninja task or full engine rebuild was needed. Source/ABI/dependency/
inventory and actual AMR payload checks pass. Source-kit diagnostic/unpackaged
and original false public/build-acceptance fields remain historical build facts;
device evidence is separately bound here, not forged into those receipts.

## Actual Device Cases

Private trial roots under `/srv/wpe-build/chromium-pen/logs/`:

| Target | Trial | Session | Result |
| --- | --- | --- | --- |
| Orange `MEB0400008900794` | `diagnostic-orange-browser-fatal-20261030-e` | `ae95619eb9f36b4a5801865c316a206a` | verified fatal shutdown; restored |
| Y02 `MEA2300009007113` | `diagnostic-y02-browser-fatal-20261030-a` | `ccf0446fdb70185942869e443395b1aa` | verified fatal shutdown; restored |

Both start without a Mali node or preloaded GPU modules. Native supervision
loads the owned cohort; real Mali-G52 probe, Chromium WebGL/readback, scoped
maps, renderer packet, trusted input and retained DRM pixels pass before the
one injected failure. The fresh pre-fault snapshots have509/440 animation frames;
these are liveness observations, not FPS/performance benchmarks.

Both actors observe EIO/fault2/status3 and close every control: Orange11/11,
Y02 9/9, with no close error. Retirement does not itself authorize storage
release. Browser and Weston groups actually exit, then supervisor sends `stop`.
Browser raw status15/code143 and Weston status6/code134 are decoded, not unknown
or fabricated. The owner removes all three owned modules normally and writes
the exact complete/released ACK. A single presented generation reports
`released=1`, result93/crash/not_requested. No reload, CPU retry, replacement
generation, supplementary unload or reboot is used as recovery evidence.

The strict guard permits only the exact consumed synthetic reset error. Its
unexpected-kernel-error list is empty on each pen. The former extra power-off
error does not occur; error matching was not widened to forgive it.

Orange preserves boot414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c, MiniApp1903/birth1310,
disabled DT and original absent platform; its temporary platform disappears.
Y02 preserves boot93a6d3fb-aeb5-46c2-bd8b-c1fbf63b8d3a, MiniApp218/birth85,
DT `okay`, original platform inode4743 and override `(null)`. Both return rail
users to baseline4 with taint4096 unchanged. Browser overlay75 is detached
(fb0), MiniApp primary remains active, and test processes, app8450, remote
staging and forwards are gone. WPE/user data and other apps are untouched.
Y07 and phones receive no fault/reset/module-removal test.

Receipt SHA256: Orange
`fcd548e01cb4e6675197ee18cfefe9742fa7da2f5ea5f5b9b7a1bfc6c95b267b`;
Y02 `65d359fd0df557bff9f2b5dddfb49c4d6d8f699e15429b32cbace02c8db5bf2c`.

## Callback, Host And Packaging Checks

A new integration fixture stages the pinned non-Android source and applies all39
diagnostic patches. It invokes the actual extracted Rockchip callback through
the real PM/domain/supply stack:23 cleanup cases plus two negative controls
pass ASan/UBSan. Old source reproduces the extra error; suppressing callback
logging is rejected. Existing direct-client tests retain their ownership,
release-order and sealing assertions. Retirement publication/core services are
still fixture boundaries; this is not a host execution of the reset coordinator.
Record SHA256 `f82e40cdf6c7d52351f63d15b8676308ab8bfa372b9e92695c4bffc81d03c4d2`.

Full `npm test` exits0 with the build venv, explicit new owner/AMR and both
`PEN_G17_SOURCE`/`PEN_MPP_SOURCE` set to the pinned local source. This includes
the new callback suite and applicable sanitizers/source/ABI/patch/license checks;
it is not whole-engine or proprietary-blob sanitization. Independent binding
review caught an obsolete expected KO hash in one test; its explicit current
hash and old-cohort rejection were corrected before the full run. `npm run
check` exits0 with existing CLI advisories.

Full-test log SHA256:
`e107fe9f7bddd39aba0b70888d24b744fa721e84685ba0633d38a954f3f0747b`.
Check log SHA256:
`d950aab4dc0e09a3cb059f67e26da40c7c3742ddb4fe64cac73a871fa5105443`.

## Cache Retirement And Remaining Gates

Two old diagnostic unpacked runtime caches were proved byte-for-byte against
their preserved AMRs, portable source binding, original manifest and content
seals, under the build lock, before removal.576996099 logical bytes were retired;
AMRs, original manifests, source kits, receipts, seals, events and normalb08
runtime remain. Prior cache paths in historical reports are no longer live.
Protected host processes could not all be inspected; this is explicitly recorded,
not reported as whole-host non-use. These are reversible host cache unlinks:
existing mappings/FDs remain valid, and canonical bytes are retained in archives.
No device resource-release permission is inferred from host unlink semantics.
The initial census-denied dry/apply attempts removed nothing. Final receipt:
`6c70c47540bf7c788f8e62e48a9492e93740ee6c1b90ae746befcb47f33efa7b`.

New packaging uses tmpfs and keeps byte-exact AMR/receipt/export; verified expanded
copies and owned scratch are removed. Build reserve remains above20GiB.

Next rebuild/export the **normal** sibling with the PM fix, bind its owner/runtime
and qualify current-cohort startup, four directions, normal reset, active-context/
browser PM and sustained load on each pen. Preserve distinction from unretired
fault paths and do not turn terminal shutdown into same-session recovery.
Existing old-cohort evidence remains evidence for its own bytes. Public source/
license/security acceptance stays separate; development no-sandbox and two named
fatal cases do not complete the full GPU objective.
