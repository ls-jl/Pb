# Current GPU Package And Missing-Node Evidence

## Bound Product

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/dark-border-20261025-db`.
The GPU main candidate includes the dark-outline repair, not just the CPU
comparison package. Engine SHA256:
`9abf1675f72c6a4b0f79be6cc5a91da86f44c3b6be06052633aee8e4f56d984a`.

- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-9abf1675f72c-029df24ed9a32500`.
- Ordinary AMR: `gpu-packages/miniapp-xbm60saf/8001779591038450.1_0_0.amr`.
- AMR SHA256: `7b874a4943ad75675f941cbfe9b1971a1f4e95a2e4cdbc53f2518cbee8c99320`.
- Packaged manifest: `9a5ef2eb3be7f2a735bdcc5c79e7944f1268ef46955fb6a08ba7491047efabc7`.

GPU preference is auto. This ordinary package has no CDP, capture socket,
diagnostic timeout, test URL, KO or disputed `libv4l-rkmpp` plugin. Direct MPP,
scoped Mali and the native supervisor remain unchanged; no run.sh path is used.
Runtime/source/ABI/dependency verification passes. Sealed-AMR verification removes
602,740,060 duplicate staging bytes, retaining the archive and receipt.

## Licensing And Runtime Availability Are Separate

`mali-input-verification.json` verifies the exact pinned driver, ABI facades,
original EULA, copyright and provenance. The archive release check independently
recognizes `conditional-redistribution`. It does not reject the package merely
because it contains Mali. Its current blockers are development no-sandbox,
unaccepted scoped/platform/input declarations and incomplete whole-release
source/license/security acceptance; those declarations are not manually changed
to green. User-space authorization does not cover a kernel module.

Read-only Orange/Y02 checks find no `/dev/mali0` or Mali module. Their renderD128
and renderD129 drivers are Rockchip DRM and RKNPU, respectively. The stock kernel
does not expose the required new managed-OPP exports. Neither the old unsafe KO
pair nor the new kernel-dependent candidate is loaded. A matching5.10.160
release string is not ABI/DT/PM admission. Y07/Mali remains offline and untested
with this candidate; CPU fallback cannot replace that requirement.

## Ordinary Missing-Node Trial: Not Passed

`orange-gpu-auto-fallback` and `orange-gpu-auto-fallback-observed` each complete
two ordinary frame/Home rounds with the GPU-capable package actually selecting
`cpu-unavailable`. Actual browser renderer evidence is returned through MiniApp
JSAPI, without CDP. Ten-cycle acceptance fails in the third round in both runs.

The first mapping sample reports a Browser identity/liveness change but lacks
the detailed observation file. The second preserves an independently visible
zygote before read, an unreadable maps result and an unavailable subsequent
identity. It does not prove a Mali leak or establish why that process exited.
The final orderly host shutdown can include test cleanup, so it is not by itself
evidence of an unsolicited Home event. Both failed receipts report successful
test-app/process cleanup, unchanged kernel taint and no module ownership.

The ordinary collector now requests a private exclusive observation file for
every round, including failure, and records its name before invoking the child.
Identity/liveness errors include before/after birth and state. Tests execute the
actual caller statements for success/failure and the real collector rejection
paths. Fifteen lifecycle tests and33 distribution tests pass. No missing maps,
partial census, recycled PID or stopped process is accepted; no blind retry is
added. The full repository suite passed before these diagnostic-only edits.

Next census work must distinguish a confirmed departed child from a lost main
owner, preserve failed attempts and obtain a complete fresh owned snapshot.
It must not skip an unreadable process to manufacture a scoped-Mali pass. The
full ten-cycle trial and real Y07 GPU/PM/media/performance gates remain open.

Follow-up: [native process/lifecycle evidence](CHROMIUM_NATIVE_CENSUS_STATUS.md)
adds an explicit strict native observer and fixes the demonstrated current-log
rotation false failure. The same ordinary GPU-capable AMR completes ten
missing-node fallback cycles; the CPU control also completes ten. This does not
accept Mali acceleration, explain the separate early system-Home event or erase
the original failed samples above.
