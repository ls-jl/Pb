# Mali Platform Regulator Quarantine

2026-10-19. Source-only continuation of
[the per-consumer ledger](CHROMIUM_GPU_REGULATOR_LEDGER_STATUS.md).
No installed driver, browser runtime, AMR, device, WPE or user data changes.

## Failure And Ownership

The0008 control can still free `rk_context` with a nonzero platform enable
ledger. Later `power_control_term()` then puts those enabled handles. A failed
disable is not evidence that the enable reference was returned. Regulator
ownership follows successful, balanced consumer operations, not rail voltage or
another consumer's count; see the
[kernel regulator API](https://cdn.kernel.org/doc/html/latest/driver-api/regulator.html).

Candidate `0009-g17-retain-failed-platform-regulator-returns.patch` keeps those
failed platform references reachable beyond `kbdev` lifetime:

- Before the first platform enable, acquire a checked `try_module_get()` guard.
  A going-away module rejects new IO. Zero optional supplies need no guard.
- Reuse that one guard across owned supplies and repeated power-on. Return it
  only after the last ledger bit has been successfully disabled. Failed rollback
  and persistent retry keep it; no late unconditional reference is added by term.
- Remove sysfs, cancel/drain work, finish owned power-off, disable runtime PM,
  destroy the worker and clear its pointer and `kbdev` pointer as before.
- If enables remain, move only those platform regulator handles out of the
  soon-to-be-freed core owner, take a device reference, and retain the context
  on a module-owned, mutex-protected list. Later core cleanup cannot put them.
  The context has no callback into the detached GPU and no scheduled retry.
- Once any context is quarantined, reject new platform initialization before
  allocation and reject new power acquisition. This prevents repeated rebinds
  from accumulating failed contexts. Already admitted concurrent GPU devices
  are a finite separate population; no global one-device claim is made.

The earlier guard also prevents normal module unload while an enable remains
owned. Normal idle power-off can return it; permanent failure deliberately keeps
unload blocked until reboot. Never force removal or manually change counters.
This follows the checked-reference semantics documented by
[kernel module lifetime APIs](https://www.kernel.org/doc/html/v6.16/driver-api/basics.html).

**Containment is not recovery.** A quarantined supply can remain enabled and
consume power. There is no timer that pretends to repair it, no physical-rail
disable on someone else's behalf, and no claim of complete cleanup. Reboot is
the current recovery boundary, not a runtime action added by this patch.
Independent OPP-consumer retention/teardown, actual PM/voltage and module/kernel
ABI still require their own acceptance. In particular, this platform fixture
does not certify0003's embedded OPP state after core-owner destruction.

## Actual-Function Tests

`test_g17_regulator_quarantine.py` pins the matched migrated source and replays
0001 through0008 for the control, then0009 for the candidate. It extracts and
executes the actual platform initialization, regulator/clock helpers, power
callbacks, platform term and later core term, retaining original source notices.
The complete source/controller/actor/patch hashes are bound in its report.

Each variant executes126 cases under strict warnings and ASan/UBSan:

- Zero/one/two supplies; both enable/clock positions; resume failure.
- Each disable-failure mask, one-shot failure, permanent failure and recovery.
- Repeated valid power-on, eight blocked retries and preexisting valid holds
  surviving a new clock failure without another module/enable acquisition.
- Module-going rejection before IO; repeated platform and core term.
- **Real heap disposal** of unretained context and `kbdev`, followed by inspection
  of the retained list. This replaces the earlier fixture's logical-free-only
  observation for this tested path.
- Sixteen rejected reinitializations after quarantine, with no new allocations.

The0008 control reports29 active-put cases. The candidate reports zero, with25
explicitly retained cases; normal/transient/recovered cases return all platform
guards and handles. The retained object/device/module references remain visible,
not reported as freed. Every consumer peaks at one owned enable; seven foreign
consumer references remain unchanged. Driver platform init is real extracted
code; resource APIs, work execution and module state are instrumented boundaries.
Core acquisition, active OPP transactions, Linux probing, full kernel races and
physical hardware are not executed here. ASan coverage is this isolated module,
not the vendor driver running in the kernel.

Run without modifying the reference source:

```sh
python3 chromium/tests/test_g17_regulator_quarantine.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Private report `g17-quarantine-20261019-b.json`, SHA256:
`e755d078309cdbfcba4dd04e7d5f2e03f25b73ad30fe26d6f6263b40e2a84dbc`.
Earlier report a retains the smaller110-case run; it is not overwritten.
The independent0008 ledger recheck reproduces its previous68-case-per-variant
report byte-for-byte, SHA256
`ed0fcea748b5fd03998ef923478bc1f7956923876c54eab386a4cb9fb411627e`.

## Compile Evidence

The compile-only controller now applies0001 through0009 sequentially in a new
isolated output. The original non-Android kernel tree remains clean at
`acdf68dc443a7c9a68be769abc6cf4d85617f283`. Both toolchains revalidate all source,
config, patches and toolchain inputs unchanged after the build.

| Compiler | Private output | AArch64 aggregate object SHA256 |
| --- | --- | --- |
| Clang18 | `compile-only-moxh08p_` | `f7dabc9c395822e773f239c9b0638b1c843a592b7ed3fc280664c4dc385e0c2a` |
| Matched GCC10.3.1 | `compile-only-d26hdq4c` | `47c2838fdd3a9b9fedf2456e6a6e27cddaffacca6336cd1bf37396c4fce1147c` |

Receipt hashes respectively:
`ef7b25f4007fdc99cca9becbca9c64a6e0ef0e0aae07089b71726ebcda4f265c`
and `5d72ce64f13e5215fa3fca2e40e49388c9a7e4c6f0cbc7da77133d3e18652637`.
Patch SHA256:
`fc9db78e8caa85c058c05c77d2add53ca7a725b2b6318778b16c61fd47ac1956`.

GCC comparison to the previous0008 object adds/removes no undefined imports or
sized function-name groups; its changed instructions, relocations and allocated
sections remain recorded, not treated as full binary equivalence. Comparison
`quarantine-object-comparison-20261019.json`, SHA256:
`cba2344776fc51c742ce78e723c73f662e3f3b2f8355a8349240b3768e26d560`.

These are **aggregate objects only**, not KOs: no modpost, stock export/ABI
closure, module metadata acceptance, installation or driver cycle occurs.
Do not rename an object to KO or restore auto-insmod. The current X7 lacks a
Mali node; matching `5.10.160` alone does not authorize installing this candidate.
Runtime remains existing-device-only. Full browser, other-SKU and public-release
gates remain open.

The complete `npm test` exits0 with `check_repo: all checks passed`; private log
`/srv/wpe-build/chromium-pen/logs/g17-quarantine-npm-20261019.log`, SHA256
`cc6f8c68f42ed87a24bbb98d7831f7c8b19833bd016ac22b9670767f3f598d7f`.
The external-source regulator tests above were run separately, not implicitly
downloaded or included in npm. `npm run check` also exits0 but retains its
existing optional `cnpm` recommendation and Node HTTP-parser deprecation;
it is not a warning-free host/environment acceptance.

## Source And Rollback

The changes are delivered as a replayable patch against existing GPL-2.0
Rockchip platform files, with their original notices intact; no new driver blob
or changed license text is introduced. This does not by itself clear userspace
Mali redistribution, codec patents, corresponding-source or sandbox gates.

Rollback is source-only: use the series ending at0008 in another isolated build.
Do not edit the original tree, overwrite installed modules, or change the saved
private evidence. Existing browser packages and the WPE rollback remain usable.
