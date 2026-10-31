# Read-Only Mali Reset Retirement Status

2026-10-29, parent `c2b1fd6`. This advances the observable failure boundary after
the [normal same-context resets](CHROMIUM_GPU_RESET_CONTEXT_STATUS.md). It is
source/ARM64 compile acceptance only; no new driver or package is loaded.

## Interface And Ownership

Patch0039 adds the explicit `g17-reset-status` compile target, extending all
38 patches and ownership gates of `g17-reset-refs`. The existing target, linked
cohort, source kit and native-supervisor admission remain unchanged.

The new target defines `PEN_GPU_STOCK_RESET_STATUS` and registers root-readable,
read-only debugfs `mali0/reset_status`, mode0400. Its protected debugfs attribute
has a getter but no setter. The existing write-only reset operation is not
changed; no fault injection, GPU power transition or new module symbol is added.

| Integer | Meaning |
| --- | --- |
| 0 | No pending reset; not a browser-ready or healthy-rendering assertion. |
| 1 | Prepared, committed, happening or silent reset. |
| 2 | Terminal FAILED, retirement not published; owners must remain held. |
| 3 | Terminal FAILED with the existing drained-owner retirement publication. |

The getter acquires `pen_reset_retired` before reading the reset state. A race
can conservatively report2 just before retirement, never promote failure alone
to3. Unknown state and inconsistent retired/non-FAILED publication return
`EUCLEAN` without returning a new value. Reading causes no wait, MMIO, PM
acquisition, latch mutation or reference return.
Each observation must open/read/close the file afresh; the simple-attribute
buffer and file position are not a persistent polling subscription.

**This snapshot is not a release or unload token.** Publication precedes the
reset worker's final module return, and foreign contexts/FDs/fences may still
exist. Existing file/context barriers, owner identities, actual child exits and
native reverse-removal ACKs remain mandatory. Status3 is not successful reset,
successful redraw, successful unload or browser recovery.

The callback uses the driver's existing debugfs protected-attribute machinery;
debugfs removal gates active callbacks and open files pin module text. No
guessed private pointer, foreign driver lookup or standalone unsafe exported
diagnostic entry is introduced. Y07's stock driver is not altered.

## Actual Implementation Tests

`test_g17_reset_status.py` stages the clean pinned non-Android source and the
production patches, then executes the actual reset worker, fatal coordinator,
PM return and new getter with mocked kernel services under ASan/UBSan.

Six cases cover normal reset, failed-retained, failed-retired, retired with
foreign owners, unknown state and invalid publication. It checks every pending
state, repeated non-destructive reads and acquire-before-state ordering.
Four negative mutations must fail: failure interpreted as retirement,
retirement interpreted as success, ignored retirement and missing acquire.
The parent control confirms there was no read-only retirement interface; the
pre-patch full run fails because the new patch does not yet exist. That missing
artifact is not reported as a hardware regression. Early fixture compile and
mutation-expectation failures are retained in the local evidence logs.

The independent pinned GCC10.3 ARM64 aggregate build uses6 jobs and produces
no KO. `test_g17_reset_status_object.py` calls the shared native verifier against
the actual aggregate, including inherited reset/reference/lock checks. It
checks the acquire/classification instructions, NULL setter, getter relocation
and `simple_attr_open` call. All36 checked instruction replacements and two
wrong-getter relocations are rejected; the parent aggregate is rejected too.
This is evidence about these compiled paths, not universal control-flow proof.

Reproduction:

```sh
python3 chromium/tests/test_g17_reset_status.py --source-root <clean-pinned-tree>
python3 chromium/tests/test_g17_reset_status_object.py \
  --candidate <g17-reset-status>/receipt.json \
  --control <g17-reset-refs>/receipt.json
```

The first test is included in `npm test` when `PEN_G17_SOURCE` is supplied;
otherwise the explicit invocation above is required. The object test requires
the built aggregate and pyelftools, not an ADB device.

## Bound Artifacts

Local evidence root: `/srv/wpe-build/chromium-pen/logs/`.

- Aggregate: `/srv/wpe-build/research/mali-g17/compile-only-wuk2n7nq`.
- Aggregate ELF SHA256:
  `4c17b8f1fcc9a9842a188605fe4ed8d751617410869d7920e69eeeef286d36bf`.
- Compile receipt SHA256:
  `d2d77e8c027e93a10a36cf771a41094eb3dc4b3c1832aed6f6b71a873896287e`.
- Source test `reset-status-sanitizer-20261029-e.json`, SHA256:
  `0d542427e4b4e5c52c4b4651c4a9143bef0ac3f309adc0b3ee4c2a6af5c056dc`.
- Final native test `reset-status-object-20261029-b.json`, SHA256:
  `e3d14378b566b2f54c474263d7e42d8f1363948942af84f68a5fea770429e677`.
  It additionally binds the checker sources and rejects extra unchecked code
  around either complete status function. The earlier `-a` result is retained.

Source, compiler and controller inputs are verified unchanged by the build.
The original kernel tree, admitted runtime, three existing KOs, user data and
device state are not replaced. No hardware success is inferred from these
records; `hardware_accepted` and `driver_loading_allowed` remain false.

The complete repository `npm test` finishes successfully; its process has been
reaped. `reset-status-npm-20261029-a.log` SHA256 is
`6313431cc2bc1845948c124edfa5efde2fc614074fce2ba6deb620e96dd897e5`.
The57 build-entry guard tests also pass. `npm run check` exits0 with the existing
cnpm recommendation and Node deprecation advisories, not a warning-free report;
`reset-status-check-20261029-a.log` SHA256 is
`efe53c0adf4f1bd5a40453833f4f1d7324b309d2ab7e3d1d05c5e526d6cc1a15`.
The explicit source and native-object runs above cover the new target that the
default environment-independent repository suite does not build.

## Next Required Acceptance

Add a separately gated, bounded diagnostic fault using actual reset-worker
error handling, not clock cuts, global allocation failures, guessed domain
pointers or userspace termination presented as kernel failure. Test it against
the real source first. A matching cohort/source kit and explicit admission are
required before hardware tests; never relabel the current38-patch package.
Then verify failed-retained versus failed-retired observations, actual client
closure, native owned return and browser/Viz recovery. Normal reset results do
not close these gaps. The complete UI/input/capture/MPP/WebRTC goal stays active.
