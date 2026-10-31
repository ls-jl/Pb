# Mali Platform Regulator Ledger

2026-10-19. Source-only follow-up to monitor lifetime; no device, module, AMR,
browser runtime or user data is changed in this batch.

## Real Failure And Repair Boundary

The platform still used a single boolean for multiple regulator consumers.
Enable rollback and normal disable ignored return errors, then discarded the
state. A later retry could enable a still-enabled consumer again, and repeated
cleanup could return a consumer it no longer owned. Looking at a physical rail
or a kernel-private counter cannot establish ownership of these handles.

Candidate `0008-g17-account-platform-regulator-enables.patch`, SHA256
`84a521f0c2bf7b73e798e81b55160d74cdc03aa0bdefb89df6cc2f8fc622e435`:

- Append an owned-bit ledger and error latch to the private platform context.
  Old fields retain their offsets. The boolean is derived status, never the
  authority for skipping resource acquisition or cleanup.
- Set each bit after its enable succeeds; clear it only after its disable succeeds.
  Failed returns remain owned. Do not disable another consumer or alter counters.
- Report newly acquired references to power-on explicitly. Clock/PM failure
  rolls back only those, leaving an earlier valid hold intact.
- Attempt all requested returns in reverse order, retaining each failed bit.
  A new power-on after a failed return must first normalize those uncertain
  references; repeated persistent failure returns an error before new clock/PM
  or enable work. Successful recovery starts fresh without duplicate enables.
- Existing normal teardown retries retained bits. This fixes the observed
  one-shot disable failures without adding timers or force-suspend behavior.

This does **not** solve persistent-error lifetime. The current platform term can
still logically free a context with a nonzero ledger, and real core term later
puts enabled handles. Those remaining cases are explicitly failed deployment
gates. Safe retention/quarantine must outlive kbdev and prevent those final puts;
it must not acquire a late unconditional module reference during unload.
No source-only compile/test authorizes restoring runtime module autoload.

Follow-up0009 adds outliving platform retention with an enable-time module
guard; see [the quarantine report](CHROMIUM_GPU_REGULATOR_QUARANTINE_STATUS.md).
The evidence below describes0008 alone, not that later candidate. Permanent
failure containment still does not mean the regulator recovered or that OPP,
kernel ABI and device deployment are accepted.

## Actual-Function Regression

`test_g17_regulator_ledger.py` pins the matched migrated source, replays0001
through0007 for the control and adds0008. It compiles actual regulator helpers,
power-on/off, platform term and later power_control_term, under strict warnings
and ASan/UBSan. Multiline definitions are extracted from the real definition
region, not forward declarations. Original notices remain in generated source.

There are68 executions per variant. Zero/one/two supplies, first/second enable
failure, clock/PM failures and rollback failures, each disable failure, bounded
retries, preexisting valid holds and repeated power-on are covered. Handles and
clock preparation are seeded at the post-init boundary; real driver init/OPP
registration and physical PM/voltage are not executed. OPP state is deliberately
inactive here; its separate consumer/table ownership is tested in the earlier
OPP suite, not borrowed to make platform counts balance.

All repaired per-consumer peaks stay at most1, all ledger bits match actual
fixture-held enables, and no invalid disable occurs. Three one-shot-disable
cases without an intervening power-on now finish later core cleanup without
active puts; original controls still reproduce that bug. Stable earlier holds
survive a failed new clock acquisition. Repeated persistent failures do not
start new enable/clock/PM acquisition.

Thirteen permanent-failure/no-recovery cases still expose active puts after
logical context free. The logical-free fixture snapshots ownership but keeps
stack storage available for observation; it does not prove absence of UAF or
successful native heap disposal. Regulator put records this violation instead
of correcting counters or treating it as an expected sanitizer crash. Control
ledger fields are null, not fabricated zero ownership. These cases remain
`persistent_teardown_accepted=false`, not successful resource release.

Private report `/srv/wpe-build/research/mali-g17/g17-regulator-ledger-matched-20261019.json`,
SHA256 `ed0fcea748b5fd03998ef923478bc1f7956923876c54eab386a4cb9fb411627e`.
The source and actor hashes are bound in the report. The sparse reference's
different thermal layout remains unsupported. Current WPE/default packages,
the existing-device-only Chromium delivery and prior user data stay intact.

## ARM64 Compile Boundary

Fresh isolated replay through0008 completed for Clang18 and the verified
historical GCC10.3.1 toolchain. Both receipts confirm source, patch/controller
and toolchain inputs remained unchanged. These are aggregate object builds,
not modules: no modpost, KO generation, packaging or device installation.

| Compiler | Private build | Object SHA256 |
| --- | --- | --- |
| Clang18 | `compile-only-6ft0e8nz` | `0340974fe129c25029fcc87a42f4d9a98ab7ce5115fa31140f708fd7da9eacef` |
| GCC10.3.1 | `compile-only-1_0mfqms` | `af4ec253812573500025772815ea06e5f866e42e1359a72fd68d4e82130b045f` |

Receipt hashes respectively:
`dc807ef3254b9cfa3f6665e7237bb7f0073195d04a19caf1f9286ffc5cda4c8f`
and `a62cdaf4503b5dcda62ac663bbb9d26fc82fa3077952f188adda49c1439dc4ec`.
GCC comparison against0007 adds the local mask helper and no new undefined
symbols. Comparison report SHA256:
`a5cced3d492333dd34535b42b6281decb2413db0d6db6c3d5802bab16f3a9067`.
Neither result accepts kernel ABI compatibility or persistent teardown.

The complete `npm test` finished with `check_repo: all checks passed` and
exit0. Private log `g17-regulator-ledger-npm-20261019.log` SHA256:
`cf72d01e3b8d9bb77bec58bd54e48457844c4bca6a23b87c66293c9581684f9f`.
The externally sourced driver fixture above was run separately; the repository
suite does not download or implicitly require that local kernel source.

`npm run check` exits0 but reports its existing optional global `cnpm`
recommendation and Node deprecation warnings; that is not a clean environment
check or a device result.
