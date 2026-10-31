# Mali Diagnostic Reset Result And Retirement Barrier

2026-10-28. Patch0021 separates observable reset failure from permission to
release resources. This is a compile-only source milestone, not a working
stock-kernel Mali driver or complete fatal-context recovery.

## Actual Implementation

`--target g17-result` replays the preceding owned PM/resource/thermal/MMIO/job/
reset chain, then adds `0021-g17-separate-reset-result-from-retirement-wait.patch`.
The original vendor tree is not edited.

- New JM `kbase_reset_gpu_wait_result()` waits for NOT_PENDING or FAILED. FAILED
  returns the latched negative power error, or `-EIO` if no negative error exists.
  It does not alter reset state, complete jobs or release module/PM references.
- The actual debugfs reset-write handler uses this result for diagnostic waits.
  The CSF branch retains its existing API and is outside this JM candidate.
- Legacy `kbase_reset_gpu_wait()` remains byte-for-byte unchanged. In particular,
  `kbase_jm_wait_for_zero_jobs()` still uses that resource-retirement barrier;
  a failed reset cannot unblock context destruction while DMA ownership is
  unknown. Pending reset work can still block either API indefinitely.

Simply returning EIO from the old wait would be unsafe: its caller proceeds
with context teardown. Returning from file release while retaining the context
is not a complete alternative either: `kctx->filp` is a weak pointer also used
by memory-view/shrinker/migration paths. Coordinated physical quiescence and
context/callback teardown remain necessary; this patch does not fake them.

## Source And ARM64 Evidence

Actual extracted debugfs handler, trigger, worker, admission, slot and wait
methods run under ASan/UBSan. Two old diagnostic controls reproduce missing
terminal-error delivery. Ten candidate cases pass: healthy, reset/power/async
error, retained generic/specific/missing/positive error, pending and happening.
Kernel waits, scheduling, reference primitives, layouts and hardware are explicit
fixture boundaries. The previous fourteen reset-ordering cases also pass.
Compiler guards pass37; `npm run check` exits0. Full repository test status is
recorded separately below, never inferred from a running systemd unit.

| Artifact | SHA256 / location |
| --- | --- |
| Compile directory | `/srv/wpe-build/research/mali-g17/compile-only-d2xbnmye` |
| ARM64 aggregate | `5a478db4b4afa815e61fe21c165147c0b77f360e3110e2d98c13593dd3a98df2` |
| Compile receipt | `2d2f0f9e879f2f99de89fe1f6bb275a338f312422517bbdcc3ffd5002498136f` |

`verify_g17_mmio_object.py --reset-result` inspects real AArch64 CALL26/JUMP26
relocations. Diagnostic call63408 selects the new wait; result call165972 reads
the PM error; job-cleanup call164496 still selects the strict wait. It also
retains preceding MMIO/job/reset checks. Linear call locations are not proof
of executed control flow or physical DMA completion.

`test_g17_result_object.py` passes the candidate, rejects the preceding actual
object and rejects three corruption controls made from real call relocations:
diagnostic/retirement wait substitution in both directions and missing error
read. A mismatched object digest is rejected independently. These tests do not
execute ARM64 code or authorize module loading.

Local receipts under `/srv/wpe-build/chromium-pen/logs/`:

- `mali-result-source-tests-20261028.json`
- `mali-result-reset-regression-20261028.json`
- `mali-result-object-tests-20261028.json`
- `mali-result-build-20261028.log`
- `mali-result-check-20261028.log`
- `mali-result-npm-20261028.log` (managed repository test; check terminal status)

The managed full test `pen-result-repo-test-20261028.service`, invocation
`acca6808750848359bf4f93b1e8607c7`, reached terminal exit0 at2026-10-28 01:10:37
CST. Compiler build `pen-result-mali-build-20261028.service` reached terminal
exit0 at01:03:14. The subsequently added real-object corruption test also
exits0; it uses explicit local artifacts and is not implied by `npm test`.
Existing hardware-dependent skips remain unaccepted.

## Remaining Gates

Physical fatal-path quiescence, shared IRQ/work draining, coordinated context
release, complete stock ABI and actual GPU/browser qualification remain open.
The compiler still refuses linking/loading this target. No new KO, AMR, browser
or device acceptance is claimed; Y07's stock driver remains untouched.

Future corresponding source must include patch0021, the selected preceding
patches, canonical helper/PM sources, config and exact build inputs. Historical
source companions do not automatically cover this candidate. See the
[active full goal](CHROMIUM_GPU_PRIMARY_GOAL.md).
