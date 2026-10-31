# Reconnected X7: Fallback And Global IME

## Scope

Base `b00bdbb`, 2026-10-20. Both ARM64 pens are connected. The new X7
acceptance below is separate from the earlier Y07 GPU/textarea results.
WPE8449 and user data are unchanged. No cloud game, Douyin, module loading,
firmware flashing or MiniApp suspension is used.

This batch changes Python artifact checks and test cleanup, not the Chromium
engine, native backend, driver, input geometry or memory policy. The synchronous
visibility-copy experiment remains opt-in; its landscape page-P95 admission
failure is not waived. No asynchronous input-admission repair is implemented.

## Device Boundary

The reconnected X7 reports Linux5.10.160, panel960x266, framework/touch270,
screen y-offset107, touch x-offset113, and DRM480x960. These are measured system
configuration values, not generic offsets for other models. Y07 remains
568x1210/framework180/touch180 with its existing Mali node.

X7 has no `/dev/mali0`; its GPU DT node is disabled. All three core interfaces
required by the managed-OPP source patch are absent:

- `dev_pm_opp_check_regulator_release`
- `dev_pm_opp_manage_regulators`
- `dev_pm_opp_finish_managed_regulators`

The managed G17 build also has a different kernel release. An equal numeric
5.10.160 version is not ABI admission. No force-load or rollback of the OPP
ownership repair is attempted. GPU success on X7 remains unaccepted; existing
Mali on Y07 does not establish X7 kernel compatibility.

Final preflight `x7-reconnected-preflight-20261020-b.json` derives these imports
from patch0011. The provisional `-a` probe guessed one wrong symbol; it is kept
as history, not exact ABI evidence.

## Source Repairs

`visibility_copy_policy.verify_inputs()` now requires both builder scripts,
the ABI checker, header COPYING, and compiler plus its sibling linker in the
input hash table. Exactly two compile commands must match the recorded flags,
worker/probe source units and outputs in one absolute staging directory.
Recomputing a fingerprint cannot conceal missing build inputs or inconsistent
commands. This is consistency checking, not a signed build attestation.

An actual old/current verifier comparison rejects six malformed receipts that
the old implementation accepted. Dedicated fixtures also cover malformed lists,
foreign compilers, relative outputs and an unrelated linker. The existing real
220-input ARM64 candidate and assembled runtime still validate; no worker was
rebuilt or output hash relabeled.

Ordinary lifecycle preflight and final process checks now include
`pen-vis-copy`. A live-worker fixture must refuse installation before mutation.

The first four-direction attempt completed its actions but Home raced with
the test's direct `kill -TERM`: the supervisor exited between the PID-birth
check and signal. Cleanup raised, so no final acceptance receipt was produced.
It is **not counted as a successful sample**. Its logs/exit record are retained;
the owned test installation, directory and forwarding were then cleaned.

The scoped stop helper now treats a disappeared/changed birth after a failed
signal as an already-completed exit. A failed signal to the same live identity
still fails. Real shell branch tests cover both cases and foreign ownership.
Rotation trials additionally save `trial-progress.json` before cleanup;
`restored=false, cleanup_pending=true` cannot substitute for a final receipt.

## Current Hardware Results

### Missing-node fallback

`x7-current-fallback-lifecycle-20261020-a/receipt.json` completes ten ordinary
auto-GPU frame/Home cycles. Actual profile is `cpu-unavailable` in all ten,
not GPU. No CDP, capture, fixture webpage or injected touch is used.

Eight logical tabs,32 navigation-stack rows, two Profiles, settings, bookmarks
and history remain exact. Ten distinct sessions have orderly Home receipts;
additional10/20-second waits find no stale restart. With the predetermined
two-cycle warm-up, observed host FD growth and PSS+SwapPss growth are both zero.
This is bounded lifecycle/data evidence, not sustained gameplay or leak proof.

### Natural global keyboard

`x7-current-global-four-direction-20261020-b/receipt.json` passes the repeated
trial and complete cleanup. The package explicitly selects GPU off and global
IME; this is not a combined auto-fallback/IME or CPU-clean-distribution test.

| Relative direction | Panel | Content | Toolbar |
| --- | --- | --- | --- |
| native |960x266|960x222|44px|
|90|266x960|266x880|80px|
|180|960x266|960x222|44px|
|270|266x960|266x880|80px|

Each orientation passes native corner touches, failed-candidate multitouch
replay, captured color markers and an un-stretched raster circle. Each also
has one physical global confirm and one physical cancel: `abc` becomes `abcq`
with exactly one trusted native input event; cancel retains it. Both keyboard
requests have natural terminals, foreground returns, and there is no spontaneous
reopen. Framework keyboard coordinates remain native, not web-rotated.
This does not renew Chinese composition, selected-range editing, OOPIF or
textarea-path acceptance on this X7.

The global AMR is `miniapp-0w7mngn4`, SHA256
`594b60363e1595c5be9fa6b7ab4aa83ea8dfe1d4090e20a93750d9032f0c2fc5`.
Its engine/runtime/JSAPI are the ones indexed in
[reader integration](CHROMIUM_VISIBILITY_COPY_INTEGRATION_STATUS.md), not new
native builds.

## Cleanup And Evidence

`npm test` completes with `check_repo: all checks passed`, including native
ASan/UBSan checks. `npm run check` exits0 with the existing cnpm advisory.
The latest lifecycle/cleanup fixtures are also run separately after their final
edits; the audit binds their current source hashes and logs. Existing skipped
platform tests are not relabeled as device acceptance. Runtime ABI/closure
validation and the real220-input worker candidate recheck pass without changing
any ELF. Full-suite log SHA256 is
`f3b8e5b359a44ee19e0f0fc688e88bfd828dd3d127db439e867e175627e9fbd8`.

Both original MiniApp PID/birth pairs remain. X7's **pre-existing** crash counter
is1 before and after; Y07's is absent. Both kernel taints are0. Each MiniApp is
sole DRM master, its primary remains active, and planes75/89/103 are disabled.
RGA request/import counts are0, MPP session summaries empty and all exposed PCM
endpoints closed. No owned browser/compositor/copy worker, test8450 or forward
remains. No system module was unloaded.

Only the new package's two archive-identical expanded runtime trees are pruned:
574,623,972 logical bytes. Its sealed AMR/receipt, source, SDK, rollback packages
and test evidence remain. This is not user-data or general cache deletion.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `x7-current-fallback-lifecycle-20261020-a/receipt.json` | `8f9911af5453a6dfa356e9148d71f9f8d435412a4d5b536b5ca872172624c5c9` |
| `x7-current-global-four-direction-20261020-b/receipt.json` | `18cde6947f6b076a400d791a52c61a5f28dda3124a778f96c740fd7d0ce8bade` |
| `x7-reconnected-final-devices-20261020-a.json` | `d89324634285a9878ba76833865389f75e0a45d292657541b5271ca8a329d408` |
| `copy-input-verifier-red-green-20261020-a.json` | `4d75b94203cfc00563a5f3f3796fc71f556515cf94893c9c71fa04b1dfd4c545` |
| `x7-reconnected-batch-audit-20261020-a.json` | `f995a14ee7e160d821f421ce436a862b50e34353e65061c14bebbe28f23de240` |

## Remaining Work

Keep direct visibility as default. Nonblocking active input admission, the
absolute pacing/input gates, X7 compatible GPU kernel, broader second-SKU media/
capture tests, composition SDK limitations and public/security checks remain
open. Bounded fallback/global successes do not complete the adaptation goal.
