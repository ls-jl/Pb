# Diagnostic GPU Owner And Retained Thermal Resources

Follow-up: [typed-provenance repair and two-device injected-fault cleanup](CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md).
The failed control below is retained as historical evidence, not a claim that
the later fixed cohort still fails or that the original receipt was repaired.

2026-10-29. Extends the separately pinned
[diagnostic cohort](CHROMIUM_GPU_FAULT_COHORT_STATUS.md), not the production AMR.

## Closed Diagnostic Boundary

The compile-time diagnostic owner admits only the fixed diagnostic KO/source
cohort and measured Orange/Y02 board identities. It rejects borrowed Mali nodes,
production policy markers and arbitrary profile overrides. The normal owner
continues to use its original production pins and supports borrowed Y07 nodes.
The build controller validates all matched inputs before creating an output.

The fault client verifies owner PID/birth, boot, module identity and private
debugfs ownership. It draws an exact initial EGL pixel, requests one synthetic
reset-init failure, requires EIO plus consumed-arm/retirement evidence, then
exits without reusing the affected context. A receipt's close intent is not a
resource-release acknowledgement. Timeouts, skipped injections and stale exit
acknowledgements fail. This tests a synthetic init fault, not browser recovery
from every possible hardware fault.

## Actual Orange Failure

Evidence root:
`/srv/wpe-build/chromium-pen/logs/diagnostic-fault-orange-20261029-a`.
The original receipt remains `failed`, `restored=false`; SHA256:
`15f5baf26c8c2440f70159208dcd877c2e5e095744fb791789d6c264caafbac0`.

The injected request is consumed, retirement is observed, and the actual client
exits. Mali unloads, but platform/power helpers retain references. The owner
correctly refuses removal; it does not force an unload. Kernel evidence shows
the thermal worker treating a latched GPU-client EIO as a new provider failure,
changing the known domain/supply state to unknown and retaining ownership.

A normal reboot recovers Orange after capturing evidence, without modifying
kernel, boot or persistent DT. Only the identity-checked test staging directory
is removed afterwards. Reboot recovery is **not** normal owned-return success.
The known faulty injection is not repeated on Y02. Y07's stock driver is never
injected, replaced or unloaded.

Normal diagnostic-owner load/probe/reverse-return passes on Orange and Y02 in
`diagnostic-owner-{orange,y02}-20261029-a`; this does not approve fault cleanup.
The host real thermal/OPP/domain/supply implementation also reproduces the
failure under ASan/UBSan; kernel service boundaries are mocked, not hardware.
Its receipt is `fault-owner-thermal-parent-control-20261029.json`, SHA256:
`ec6439241dc895b34d03fbe7dbf6579594599c7ae57e9ff45b4ad3bfef29c4ba`.

## Checks And Next Work

Three diagnostic-profile, nine native-owner and four fault-policy/evidence
tests pass, along with the four normal reset-policy regressions. The final
frozen-code `npm test` and `npm run check` exit zero. An earlier test invocation
failed because its shell script was edited while running; that attempt is not
reported as a pass. No production runtime or AMR is replaced.

Next: propagate the exact domain operation's typed client-cancellation reason
through OPP and thermal handling, including the race between policy checking
and applying constraints. Preserve real sensor/QoS/provider errors even when
their errno matches a concurrent client error. Prove this with failing-source
controls and teardown tests, then build a new matched helper/cohort/source kit
and fixed owner before another hardware injection. Do not forgive EIO, clear
the GPU error latch, weaken physical-off proof or force module removal.
