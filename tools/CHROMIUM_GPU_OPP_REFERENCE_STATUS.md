# Mali OPP Reference Ownership Candidate

Started2026-10-18, host validation completed2026-10-19. This is a source-only
continuation of the original-driver reproduction, not a new device/AMR release.
No device, module, browser process, firmware or user data is changed in this batch.

Later0010 addresses rollback metadata surviving actual heap destruction of its
owner; see [the independent retention report](CHROMIUM_GPU_OPP_QUARANTINE_STATUS.md).
The original evidence below is fixture-lifetime acceptance, not that later
repair. A separate committed-enable teardown failure in old Linux OPP remains
explicitly unaccepted; neither rollback nor platform quarantine fixes it.

## Repair And Invariants

Candidate `0003-g17-own-opp-regulator-enables.patch` targets the pinned g17
source after0001/0002. It repairs the missing OPP-consumer enables without
borrowing platform references or inspecting the kernel's opaque table state:

- Embed a small private state at the end of kbase_device, preserving existing
  field offsets and avoiding a separate allocation. Publish initialization after
  mutex setup; reject requests before initialization or after closing.
- Serialize the real OPP API and nominal-frequency update. The tracked target
  no longer trusts the old unlocked nominal-cache shortcut; OPP handles actual
  clock equality, including a first same-nominal request and monitor changes.
- Bind the callback to the current transaction/task and permit it once. Acquire
  the OPP-owned regulator handles after voltage/clock setup; transfer them only
  after the entire OPP API succeeds. Kernel teardown then returns its own enables.
- Return first-transition enables on voltage, clock, required-OPP, regulator or
  bandwidth failure; preserve already committed references on later failure.
  Subsequent successful transitions do not acquire another stable enable.
- Accept only nonzero rates in this private DVFS broker. The production target
  already normalizes through devfreq_recommended_opp; GPU setting/exit is not a
  rate-zero operation. The stock kernel's public rate-zero behavior is unchanged.

Each transaction obtains a temporary try_module_get reference before IO and
returns it after unlocking. MODULE_STATE_GOING is rejected, not resurrected.
On rollback-disable failure, retain the failed handles and transfer that same
module reference to quarantine. Future frequency requests fail closed. Teardown
retries those exact handles; persistent failure keeps the regulator-table/device
references but unregisters the helper callback, avoiding callback into freed
driver memory. Normal cleanup and fixture-lifetime recovery return every owned
reference; persistent quarantine is explicitly **not** successful cleanup.

Committed OPP references live until table teardown, as expected by this old API.
This is not an idle-rail power optimization; a dedicated supply may remain
enabled while its table exists. Physical power/idle behavior remains unmeasured.
Temporary module references can briefly make unload busy; the future owned-loader
path must boundedly drain real users, never force removal or hide quarantine.

## Actual-Source Tests

`test_g17_opp_references.py` copies pinned source into a temporary tree and applies
the series sequentially. It compiles actual driver callback/broker/teardown and
OPP core functions together under strict warnings, ASan/UBSan and pthread IO
boundaries. The state definition is extracted from the real patched header.

Two controls use0001/0002 and the old direct OPP call. Both intentionally fail
the missing-consumer-enable assertion; sanitizer failures do not count as those
witnesses. Expected controls disable core dumps only in their test process.

Forty-five patched scenarios cover one/two supplies, first same-nominal request,
early/late and required-OPP/bandwidth failures, failed first/second enable,
successful retry, uninitialized/going-away rejection, same-task duplicate and
foreign-task callbacks,128 interleaved calls, and close overlapping a paused API.
Maximum parallel OPP calls is1; final nominal frequency matches the last actual
clock update. Close waits for the in-flight transaction and later calls perform
no table lookup. Persistent and partially recoverable rollback cases preserve
explicit quarantine accounting rather than reporting zero leaked resources.

The same45 scenarios and extracted function hashes match in the accepted local
and pinned-reference trees. Kernel lookup, regulator/clock/module/device APIs
are fixtures; this is not Linux module-resolution or physical power evidence.
Tests begin after modeled registration/preparation: actual power_control_init,
device probing, full devres and delayed-work teardown are **not executed** here.

Private reports under `/srv/wpe-build/research/mali-g17`:

- `g17-opp-references-20261018.json`, SHA256
  `bd134fd9db05466b957600597ac15ef7f9cfc7628e9d035e7dc090884fbd7d89`.
- `reference-opp-references-20261018.json`, SHA256
  `bfb4a3aa00de3149b0f5b344d57012be495daa5f9cd3d3640f2732957e7ad97f`.
- Patch SHA256
  `44a0da58be71f64f067fd05363528fe293d46fe849f34e60c5c5619efb0f0950`.

## Real ARM64 Compilation

Final GCC10.3/historical-config output is `compile-only-n3icrzlw`:
object SHA256 `492b8bb330eda52583d49cd842f1f54a4d8ad9f45fe86bd4882cadae28190fb9`,
receipt SHA256 `855388a7e8e202eeb461899c37254f811820c3aeda1196d8084215d814fe3ed5`.
Final default Clang18 output is `compile-only-ko2sh50u`:
object SHA256 `08e42527d2a7f14a2e172f2850f919d3843abf510440dc9fc8390ec1fe64be3c`,
receipt SHA256 `2ac0fe969296177ebe5b7e0094e9a1b8fc666f44aed20205d319472812982de7`.
Both compile the full Bifrost source against real headers, with six jobs/one
aggregate link, unchanged inputs and no KO/modpost/staging. The only added
undefined symbol versus the unmodified control remains the0001 helper-unregister
API; embedded storage and try_module_get reuse existing dependencies.

The initial draft's late unconditional module pin and separate devm state are
replaced before promotion. Earlier compile snapshots are retained prototypes,
not assigned the final patch or receipt. Kernel-doc reports the same eight
preexisting missing-description warnings and no new one.

Repository regression completed with `NPM_TEST_EXIT=0` and `check_repo: all
checks passed`. Private log `g17-opp-references-npm-recheck-20261019.log` records
the complete run. `npm run check` exits0 with the existing optional cnpm
recommendation and Node HTTP-parser deprecation; no framework version changed.

## Remaining Deployment Gates

Runtime autoload remains contained; these objects are not renamed or installed
as modules. Source ABI assumptions are stronger after original-code reproduction,
but final module descriptor/import resolution and device acceptance are open.

Before a hardware candidate, repair and test:

- Pending platform power-off ownership: cancelling work must not discard a
  powered state or leave its runtime-PM/clock/regulator references behind.
- Successful Rockchip monitor registration: g17 cleanup has no corresponding
  unregister, while the kernel registration uses a normal global list, not an
  automatic devm action. If registration succeeds, its profile/devfreq pointers
  must not outlive those objects; drain users before freeing monitor state.
- Initialization unwind is addressed in the following source-only batch,
  `CHROMIUM_GPU_POWER_INIT_STATUS.md`; actual kernel probing remains unaccepted.
- Owned-module cleanup must handle valid transient transaction references and
  persistent quarantine without removing the helper early or forcing unload.

Performance, real regulator/PM state, public GPU delivery and full Chromium
adaptation remain unaccepted. WPE/default packages and prior user data stay intact.
