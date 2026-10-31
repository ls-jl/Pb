# Independent Devfreq Registration Owner

## Scope And Existing Failure

2026-10-28, based on `8e2b131`. This batch implements the helper-side owner
needed before Mali can safely detach from delayed devfreq release. It is **not
yet wired into the Mali client** and does not replace or authorize a runtime.

The supplied `drivers/devfreq/devfreq.c` calls `device_unregister()` during
remove, but its later device release still reads `profile->exit`. The current
Mali profile is embedded in `kbdev`; clearing parent drvdata does not protect
that first profile dereference. The actual core release body reproduces a
heap-use-after-free under ASan when the fixture releases the client allocation
before a simulated retained core device reference. Its synchronous control
passes. Device-reference timing and kernel services are explicit test boundaries,
not a new kernel/device failure injection.

## Independent Owner

`kernel-compat/pen_gpu_devfreq.c/.h` provides GPL-only add/remove APIs for the
existing simple_ondemand governor. The helper owns a copied profile, frequency
table and governor data; none of those core-visible pointers borrow Mali storage.
The caller profile's exit must be NULL. Only the target/status/frequency callbacks
temporarily point into the attached client.

Each callback acquires a registration reference and serializes client access.
Remove closes callback admission and joins active client execution before calling
core remove without owner/registry locks. Later callbacks return `-ENODEV` without
touching client code or drvdata. A wrong parent/device or duplicate remove cannot
consume the original client lease.

Registration owns independent client and core leases, plus transient lookup
references. The parent device and helper module remain referenced until both
long-lived leases and all lookups are returned. The platform factory uses a
kernel-allocated parent with a kernel release function; this does not authorize
retaining an arbitrary client's custom module-owned device release callback.
The eventual client integration must retain that audited factory contract.

Core exit closes client callbacks and ARM64 assembly restores the original core
LR before tail-branching to `call_rcu`. Once a last core release becomes possible,
there is no helper return address left in that trampoline. The RCU callback
returns only the core lease. Final release runs on a private ordered worker:
parent `put_device()` can sleep, so it never runs in RCU. Helper exit joins RCU
and then that worker before freeing its queue or module text. These contracts
require normal devfreq users to retain their core device reference through
callbacks; this is not a fix for foreign callers using freed devfreq pointers.

An add error alone cannot distinguish never-registered from asynchronously
unregistered. The client lease is dropped and all client callbacks are cleared;
unknown core ownership remains retained. A single outstanding registry slot
prevents unbounded retry allocation, including another parent. Remove failure
also retains the core owner rather than pretending release succeeded. These are
explicit controlled retention states, **not successful cleanup**. No guessed
100ms timeout, refcount zeroing or forced module removal is introduced.

## Build And Evidence

The default helper is unchanged in behavior. Explicit `--devfreq-helper` requires
the existing pinned GCC/historical-config/supply-bridge/link-helper gates and
enables `PEN_GPU_OWNED_DEVFREQ=1`. The import allowlist remains unchanged without
that flag; new imports and real owner/trampoline entry points are required with
it. A guard regression verifies the optional allowlist never mutates the old one.

```text
/srv/wpe-build/research/mali-g17/helper-module-fgl6xl9b
pen_gpu_power.ko SHA256 4a10235b656c2bf9399e84131159c3cb1b3ad57089ecdb27d14910e19c384aba
receipt SHA256          7e768abffd0e95e4929a5289d52e03af910651fc7c499b5483f1b5893d295cbf
```

Pinned GCC10.3 ARM64, six workers; thermal owner is included. All source,
controller and toolchain postchecks pass. The coherent reference symvers is
link scaffolding, not genuine stock CRC metadata. All102 strong imports appear
in the archived Orange and Y02 Image PREL32 export tables, with7699/7741 live
function anchors respectively. This is export-presence evidence, not full stock
ABI/layout, export-license-class or load admission.

`test_gpu_devfreq.py` executes the actual helper with ASan/UBSan:18 cases cover
copied data, sync/late release, an actual competing callback/close lock attempt,
wrong owners, optional callbacks, allocation/module/queue errors and unknown
registration/removal retention. Four source mutations reject borrowed governor
data, unclosed callbacks, dropped unknown core ownership and reentrant remove.
ERRORCHECK mutex spies turn the latter real lock-order deadlock into a bounded
assertion; kernel workqueue/core devfreq/RCU services remain mocks.

`test_gpu_devfreq_object.py` inspects the real helper ELF's core-LR restoration,
prepare/callback/tail relocations, root module init/exit hooks and
RCU-before-workqueue exit joins. Eighteen
native instruction/relocation/join mutations are refused. It does not replace
source control-flow tests or establish runtime module lifetime on hardware.
The helper and all added code carry GPL-2.0-only notices; no new vendor blob is
introduced. Exact source-kit/runtime admission remains a later cohort step.

Private evidence: `/srv/wpe-build/chromium-pen/logs/devfreq-owner-*`.
Stable-source `npm test` and `npm run check` both exit0; the latter retains its
existing optional cnpm advisory. No AMR or installed runtime is replaced.
The final binding checks every current/staged helper input against the build,
the actual-core/source/native tests, both archived export reports and final test
logs. `devfreq-owner-final-binding-20261028.json` SHA256:
`adede8cf086a59c34cb2ad8ba1ae9abc51fa69d0301a5711fa38dac09c19dcee`.

## Next Required Work

The [subsequent actual-client integration](CHROMIUM_MALI_DEVFREQ_CLIENT_STATUS.md)
wires these APIs and corrects the ascending-only helper gate after executing
Mali's real descending-table initializer. Its matching helper has a new hash;
the build above remains historical, not relabeled. Fatal queue/reference work
below and runtime admission still remain open.

Wire Mali's add/remove and frequency-table ownership to these APIs in an explicit
new driver target; prove init unwind, delayed core release and module-init failure
with the actual client methods. Audit remaining cooling callbacks separately,
account for suspend_count changes even when the core operation fails, and join
all fatal devfreq producers before returning reset-owned PM/module references.

Then build and admit a matching helper/factory/Mali cohort, corresponding GPL
source kit and native supervisor. Neither the old source kit nor old admitted
KOs can be relabeled as this owner. No new module/package was loaded or installed
in this batch. Y02/Y07 are online at inventory, Orange offline; Y07's stock Mali
and occupied application remain untouched. GPU/browser/fault/endurance acceptance
and the full Chromium/input/capture/MPP/WebRTC goal remain open.
