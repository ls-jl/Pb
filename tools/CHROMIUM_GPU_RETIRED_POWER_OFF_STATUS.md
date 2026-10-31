# Retired GPU Power-Off Candidate

Follow-up: `CHROMIUM_RETIRED_GPU_BROWSER_STATUS.md` records the newly bound
diagnostic runtime and passing Orange/Y02 fatal-shutdown cases. The candidate
stage below remains the historical host-build record, not a production promotion.

2026-10-30, parent `d6ab244`. This source fix follows Orange's actual
`owned GPU power-off failed=-5` after failed-reset retirement. Host production
tests and a new diagnostic aggregate/KO link pass. **The new KO has not been
loaded.** No new runtime, browser-fatal acceptance, Y02 acceptance or public
release is implied. The GPU goal remains active.

## Evidence And Fix

The original Orange failure is retained in
`CHROMIUM_GPU_NATIVE_QUIESCENCE_STATUS.md`. Physical-off/software-drain0 occurs
before the power-off message; native cleanup later completes with baseline
resource return, but the final kernel guard correctly fails the trial.

The staged platform teardown sets `pen_closing`, cancels delayed work and calls
the power-off function. That function previously returned the original client
error before reaching domain cleanup. Later module-root cleanup calls the
domain helper independently, explaining eventual resource return without making
the earlier callback successful. The source ordering supports this diagnosis;
the hardware log itself contains no call trace.

Only the failed-error branch in `pen_mali_pm_power_off_locked()` changes, under
`PEN_GPU_STOCK_RESET_REFS`. It requires, in order:

- Negative client error and acquire-observed `pen_reset_retired`.
- Reset FAILED and GPU backend not powered.
- This client owns runtime-PM disable; PM is actually disabled and suspended.
- No client power, PM usage or wake reference remains.

With the existing platform lock held, it takes the target lock and invokes
the **real** `pen_gpu_domain_power_off()`. Frequency is published as zero only
after success. It returns the helper's actual error, including EAGAIN or a
distinct provider error, not the already-latched original EIO. Closing is
allowed because the teardown deliberately sets it first.

The domain helper is unchanged: ACTIVE plus a failed client can clean up only
after fresh PMU off-and-idle proof; UNKNOWN/provider errors remain errors.
It releases only owned clock references, vote and supply. The change neither
clears client/domain errors or FAILED nor resumes, re-enables PM, deactivates
to standby, releases storage or forges retirement. Repeated successful cleanup
uses the existing OFF idempotence. No error allowlist or callback-log suppression
is added.

## Host Tests And Review

The worker first reproduced `cleanup-active` failing against the unchanged
production source, then made the four-file patch. Actual PM/domain/supply/policy
sources run with explicit core/hardware boundaries under ASan/UBSan:

- 32 variants/77 executions, including29 expected control/mutation assertions.
- 23 new cleanup scenarios: active/prepared/closing, each missing guard, PMU
 on/unstable/read error, clock/provider UNKNOWN, vote/supply-disable errors,
 exact owned release order, repeated cleanup and permanently rejected reuse.
- Acquire-before-state and target-lock checks are instrumented; removing guards,
 locks, error propagation or sealing causes the intended assertion failure.
- Existing PM and domain suites also pass. Independent read-only review found
 no definite safety/ownership/order/idempotence defect in this patch.

Limit: retirement publication and kernel services are fixtures; staged callback/
reset-coordinator coupling and concurrent ARM ordering are not executed by
those tests. Whole-engine/device validation is not inferred. Full npm/check
passed at `d6ab244`; this subsequent kernel batch has focused tests, not a new
full-repository run yet.

Private client-test record SHA256:
`e5a9da37e47a9eb2c0a5dc4b7a120d4a0e912a202e00741fdb696171826251cf`.

## Actual Build And Matching Source

Use the non-Android source at
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
clean revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`. Original config SHA256
is `be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`;
the pinned GCC10.3 archive SHA256 remains
`1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84`.
Only isolated copies are built with6 jobs. No shared source, kernel Image,
device boot/DT/firmware or stock module is overwritten.

| Candidate | Path / SHA256 |
| --- | --- |
| Preferred PM source | `52f59c33a0ae752096a89e685a9581c268242533b7eed5666418cbe2cdc2f27c` |
| Correct diagnostic aggregate | `/srv/wpe-build/research/mali-g17/compile-only-cthwni5g` |
| Aggregate ELF | `069f178e0ec35f5db5a6d005355d4e4875a3b8eedd70689f79e02e50d43d2d4f` |
| Aggregate receipt | `3e3c6a6a86fbf649ac12896c5a0f6fa526e93d055d3296ec408283ebb3b9b9d9` |
| Stock-target link | `/srv/wpe-build/research/mali-g17/stock-mali-module-8p_4_jhu` |
| Diagnostic kbase KO | `e9c380d4a8ae88b5547a5a37af2aaf7690b3ca513912ef0f6619a230a3a1f4b3` |
| KO GNU-note SHA256 | `3c7c1887bd337581d90dba8cec6facc4ee3284628bc273d534b85537bab6ac65` |
| Link receipt | `a406315a884f27b075a4ae2abc3f79c207c6cfbf13c7f91ed0cb0f1dd042dbdb` |

The corrected receipt uses GCC103 with **historical_config=false**. An initial
compile-only candidate `compile-only-bl6lrd_u` used the historical flag and was
correctly rejected by link admission before Kbuild. It is not the linked
candidate; no receipt was rewritten to bypass that gate. The actual aggregate
bytes happen to match, which does not make the receipts interchangeable.

Link checks retain actual stock Image/export/GPL class, natural scaffold and
all native functions/direct-relocation comparison; CRC/vermagic rewriting is
false. Source/config/controller/toolchain post-build checks pass. This is still
diagnostic compile/link evidence, never general5.10.160 loading permission.

Matching source export:
`/srv/wpe-build/research/mali-g17/retired-off-source-kit-20261030-a`.
It includes preferred sources, existing patches, configs, original receipts,
reference material, reproduction instructions and notices. Export and explicit
read-only verification pass. Its diagnostic/unpackaged designation and false
rebuild/binary/public-release acceptance fields stay intact.

- Manifest: `5dd3af9cb6f33f9ff791e26709c87eb462979c8878b0e3de76d8715cd1e1127d`.
- Archive: `83c38f3dd343d1f8f06e364616414953849d454b81dbdeceddabae3bb6ace130`.
- Paired helper stays `helper-module-whrng2ov`; its two modules are unchanged.

## Next Admission And Device Work

Do **not** put this KO into an existing runtime or loosen its hash checks.
Current diagnostic profile/source/owner/actor/runtime/AMR still bind the older
cohort. Derive new module/note/source pins from the verified export, rebuild
and separately seal the owner, bind the actor, assemble and verify a fresh
runtime/8450 AMR. Preserve previous receipts/packages. The normal cohort needs
its own rebuild/export; a diagnostic binary must never become normal by naming.

Source export leaves only about122MiB above the20GiB build-disk reserve.
Before more large staging, retire **verified archived duplicates** only; do not
lower the reserve or delete source inputs, user data or rollback AMRs. There is
no Ninja task or incomplete kernel operation to restart.

Then test the same controlled fatal case on Orange and Y02 with actual GPU,
no unexpected power-off error and complete natural return; follow with normal
startup/reset/PM/endurance gates. Both pens are currently back at their prior
framework/module state. Y07 remains excluded from faults, and no paid game or
Douyin was used.
