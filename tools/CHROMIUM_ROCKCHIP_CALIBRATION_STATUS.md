# Rockchip Calibration Snapshot And Lookup Lifetime

2026-10-19, source-only kernel candidate0004, following
[initialization resource ownership](CHROMIUM_ROCKCHIP_OPP_RESOURCES_STATUS.md).
G17 integration, stock ABI closure and physical GPU/calibration remain unaccepted.

## Failure And Changes

The pinned old PVTPLL initializer allocates from a separate available-OPP count
and then copies the live list. A list change between those operations can write
outside the array. Successful repeated calibration overwrites its unowned
`kcalloc` pointer. Calibration later reacquires/counts the table and writes back
by live list index: a reorder assigns another frequency's voltage; an insertion
can read beyond the snapshot. Other SOC helpers treat error pointers as NULL.
The length helper also misses its phandle return on every post-lookup path.

Kernel0004 changes only `rockchip_opp_select.c`:

- Acquire/check the table before snapshot allocation; count and copy available
  entries under that same table mutex. Missing supplies reject the snapshot.
- Allocate through devres. Prepare a complete replacement before retiring the
  previous device-owned array. Failure preserves the previous valid pointer;
  normal replacement keeps at most one persistent array, two during preparation.
- The private initializer returns the captured count and one owned table ref.
  Its sole calibration caller keeps that exact ref until `out_put`, eliminating
  both the unprotected second count and redundant table lookup.
- Match available live entries to snapshot frequencies at writeback. Unknown,
  reordered, removed or newly added entries are not array indices. This protects
  memory and identity, not the electrical validity of changing OPPs mid-calibration.
- Propagate actual initializer/IR-drop lookup errno; void helpers return before
  dereferencing an error pointer. Length cleanup returns both table and DT node,
  including missing properties and invalid clock handles.
- Make the preexisting signed-step conversion and signed/u32 property pointer
  conversion explicit; do not change the calibration voltage search policy.

No public struct/API or kernel export changes. Callers must still serialize
calibration for each `opp_info`, exclude teardown and drain hardware users.
Holding a table reference is not an electrical-operation lock, a replacement
for provider fault recovery or proof against arbitrary external mutation.

## Actual-Function Evidence

`test_rockchip_opp_calibration.py` pins the same non-Android revision, OPP/SOC
source and public/private headers. The control replays kernel0001-0003; the
candidate adds0004. Host ASan/UBSan run actual snapshot, calibration, voltage/
clock wrappers, length, IR-drop and OTP bodies with real OPP construction,
registration, public count/lookup, reference return and final destruction.
The packed OTP struct is extracted with its actual `__packed` terminator.

Count results come from the **actual** public count implementation. A fixture
hook after it returns inserts entries or marks closing to reproduce the old
count-to-copy/count-to-lookup windows; it does not fabricate count values or
error pointers. Initial busy snapshot/calibration requests already fail safely
through that upstream count API and are not claimed as crashing controls.
The new single-lookup path removes those scheduling points. A separate hook
during the rate measurement changes live list order/membership after capture.
These are instrumented interleavings, not a live Linux concurrency soak.

There are76 invocations per variant:

- Twenty control processes expose expected sanitizer failures: late/ordinary
  erroneous lookups in the relevant helpers, stale dimensions, missing supplies,
  post-capture insertion and an invalid clock. They are failure witnesses,
  not twenty tests declared successful despite crashes.
- Thirty ordinary controls lose arrays, eight retain DT references, and both
  one/two-rail reorder cases write three wrong frequency rows. Categories can
  overlap and must not be added into an overall resource total.
- All76 candidates complete without sanitizer diagnostics, lost arrays, node
  references or misassigned rows. Snapshots keep/release the real temporary ref;
  caller/node refs remain balanced. One/two-rail normal/failure paths, six repeats,
  no available entries, parse/allocation failure and replacement failure are covered.

Device/DT/devres, regulator/clock values, PVTPLL measurement and metadata timing
are instrumented boundaries. The test checks attempted restore behavior for its
bounded values/provider model, **not actual rail restoration or analogue tuning**.
Device-owned arrays are released after actually freeing the containing `info`.
Old lost allocations remain reachable to report them, not secretly repaired.
The shared fixture optionally uses real `_get_opp_count`; older fixtures retain
their existing boundary by default and are independently rerun.

Strict warnings are enabled. Only unchanged control signed-step/property-pointer
warnings and the stock destructor signed path-count loop are locally exempted;
new calibration code has no corresponding exemption. Unused shared boundary
helpers are locally exempted. The kernel `abs` boundary is modeled only over the
tested signed64 rate/delta domain, not every possible kernel integer edge.

```sh
python3 chromium/tests/test_rockchip_opp_calibration.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

This source-dependent suite runs explicitly, not inside npm. Original trees,
configs and previous reports stay unchanged.

## Compile And Delivery Boundary

The existing explicit `--target rockchip-opp` now replays0001-0004 in isolated
copies and compiles SOC plus companion OPP objects. Default G17 still replays
driver0001-0010; default OPP still uses kernel0001/0002. Fifteen compiler/staging
guards check this separation. No runtime builder selects the candidate and no
KO, kernel image, AMR or installed library is produced/replaced by this batch.

## Validation Receipts

Private evidence root: `/srv/wpe-build/research/mali-g17`.

| Evidence | Path | SHA256 |
| --- | --- | --- |
| Host control/candidate report | `rockchip-calibration-20261019-c.json` | `aa192bb44a8885e1da4fe9c22900c7fddb9b1e402810f12e4ca3c32b63416b72` |
| Clang18 SOC object | `compile-only-6eio5n4m/module/drivers/soc/rockchip/rockchip_opp_select.o` | `2bd607ea14f9513334ddc59a839c158d7f13c7fbc0c73ab269eb411e6b847be2` |
| GCC10.3.1 SOC object | `compile-only-l187b34f/module/drivers/soc/rockchip/rockchip_opp_select.o` | `0fd6c129b1eb9d7b9b397eac0cc9c448a01f87e8159e8c46aad25bead29fe48a` |
| Clang receipt | `compile-only-6eio5n4m/receipt.json` | `759163e97f2e26ad52065ae8ae174dd4fb7756e09f335f5572f06163ca6649eb` |
| GCC receipt | `compile-only-l187b34f/receipt.json` | `d7b46690ed353a20caa12f652005edd0cfbc44e5afaa2acac53f68116fa37d8b` |

Both verify unchanged original source/config/controller/patch/toolchain inputs.
Their companion core objects remain the previous Clang
`b8935d3d3d860c0ecf978296f3271678383457c7d76649e6de8be55d2da43b29`
and GCC `5b3bdebd0c0f0cd7375c9cb55ee1d2a3ffe98117767035a5f1a4a19dceb66a52`.
Kernel0004 patch SHA256:
`38e3cb9c3e03b07c1fda5325913febf36a69e20ce3ad0474caaf0508be118c25`.

Prior source suites rerun after the optional real-count fixture hook:
`opp-managed-count-fixture-regression-20261019.json` (224 cases), SHA256
`2a337817c153e773599a4365e8a9949dd206bd6f3f66fc2e7882713da25736a1`,
and `rockchip-resources-count-fixture-regression-20261019.json` (77 controls,
81 candidates), SHA256
`5a43f9a07d8140b4da55836c10a3d849d4d31f2a0b26118d406ba6a99432abeb`.
Their original patch scopes remain unchanged; the reruns do not imply0004
coverage in those older suites.

Full `npm test` exits0; private log
`/srv/wpe-build/chromium-pen/logs/rockchip-calibration-npm-20261019.log`, SHA256
`f0e32043ccc81b1802b2140b14fe781998aee16592e7a137c20729697cd31bc2`.
`npm run check` exits0 with existing optional cnpm/Node-deprecation warnings;
its log SHA256 is `f3e273cf8c60da3b1ab2267b5acb83c3e11c819ce4658e157f88674b88084861`.
No warning-free host claim is made. Initial a/b host runs exposed packed-struct
extraction, fixture/warning and reference-accounting issues; the first native
compile exposed an unused local after the lookup removal. These failures remain
recorded, not relabeled as the final passing artifacts.

## Remaining Work

The new snapshot owner still requires proper G17 initialization/error/teardown
integration and actual monitor/devfreq drain. Calibration provider failures and
their restore result, full matching-kernel link, affected clients, DT/config/
symbols, physical power cycles and browser GPU behavior require further work.
No module loading, capture, MiniApp pause, user-data change or phone operation
was performed here. GPU nodes on stock firmware are not created by a source test.

[G17 candidate0011](CHROMIUM_G17_MANAGED_OPP_STATUS.md) now starts that source
integration in an explicit combined compile target. The tests and receipts in
this report retain their original0004-only scope; physical calibration and
complete device lifecycle do not become accepted retroactively.

Rollback is a new replay ending at kernel0003, not hot counter edits or restoring
the old reference in place. Original GPL-2.0+ notices remain; supply the matched
corresponding source/build inputs before kernel/module distribution. Mali rights,
codec patents, sandbox, multi-SKU and complete browser release gates stay open.
