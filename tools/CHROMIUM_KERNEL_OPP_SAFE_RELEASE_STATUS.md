# Kernel-Owned OPP Release Contract

2026-10-19, source-only. Continues the explicit committed-enable failure from
[the OPP rollback report](CHROMIUM_GPU_OPP_QUARANTINE_STATUS.md).
No installed kernel/module, browser runtime, AMR or WPE/user data is changed.

## Why A New Kernel Contract

The pinned old void `dev_pm_opp_put_regulators()` ignores disable errors and
puts still-enabled handles. A driver cannot infer successful return from that
void API or fix it by adjusting opaque counters. Its module may already be going
away, so taking a late self-reference is not an acceptable recovery mechanism.

The source candidate adds new checked, exclusive APIs in `pm_opp_safe.h`:

- Check retirement before new acquisition, preserving real lookup errors.
- Require one matching, non-shared consumer, no remaining OPP nodes and no helper
  callback. Caller-side IO draining/serialization remains mandatory.
- Return an explicit `consumed` output. Preconditions leave it false and ownership
  with the caller; once release starts, complete cleanup or quarantine consumes
  the owned table reference even when a provider returns an error.
- Return every member in reverse order, preserve the first error, and clear
  each slot only after successful disable/put. Inactive groups are put without
  inventing enable references; failed members remain enabled and owned.
- Register the retiring table on built-in OPP storage before provider IO. Hold
  the device, not a GPU module callback. Complete success removes that record and
  frees ordinary resources; failure keeps the remaining group until reboot.
- Block new rate, bandwidth, supply/helper registration and OPP additions;
  duplicate safe release performs no IO or reference transfer.

`CONFIG_PM_OPP` is a bool in the accepted Kconfig. This root can outlive a GPU
module, unlike a list stored in that module. It is still **containment, not a
repair of faulty hardware or successful power-off**. There is no retry worker,
force-disable, private enable-count change, swap tuning or runtime CPU fallback.

## Stable Identity And Storage

Reference/generated configurations do not enable `OF_DYNAMIC`; their `of.h`
node-get/put functions are dummy references. Therefore the final candidate does
not rely on a retained raw node pointer. It copies the OF path into fixed table
storage before IO, rejects paths exceeding255 bytes with `-ENAMETOOLONG`, and
keeps the original device alive. The public bound is256 including NUL.
This trades bounded table space for no failure-time allocation; it is not a
measured memory optimization. Paths are never truncated into a different key.

Same-path reconstructed nodes/devices are blocked during release and after old
node destruction. Non-OF devices use bus/name; different known OF paths are not
treated as equal merely because a name matches. This is a defined identity
boundary, not proof against arbitrary firmware aliases for the same registers.
Already-admitted concurrent consumers and caller violations require separate
review; the API does not promise one record across all possible kernel clients.

## Actual-Function Evidence

`test_opp_safe_release.py` pins exact core/private/public-header/Kconfig hashes,
replays the patch in a temporary copy, and extracts the **actual private structs**
and function bodies. Host ASan/UBSan execute checked release, legacy release,
lookup, rate/bandwidth, supply/helper registration and OPP-add gates. Kernel
reference/resource/string/clock/DT boundaries are instrumented, not real Linux IO.

The final run has44 legacy controls and117 candidate invocations:

- Zero through three supplies, enabled/inactive groups and every failure mask.
- Mixed provider errno values, first-error ordering and partial successful return.
- Active OPP/helper, actual or declared sharing, wrong/null/error arguments and
  mandatory-output rejection, all without consumption or hardware IO.
- 255/256-byte identity boundaries, no allocation during failure retention,
  normal cleanup and lookup failure propagation.
- A paused disable with concurrent gates, duplicate release, fresh OF objects at
  the same path, non-OF reconstruction and a different OF identity.
- Real heap disposal of returned handles/table/device and independent retained
  state after caller lifetime ends. A detached old node is actually freed while
  its copied identity still blocks new work.

Controls reproduce22 active-put cases. The candidate has zero;68 invocations
explicitly retain failed resources rather than report them freed. Normal paths
return every modeled reference. These are per-process fixture cases, not68 live
GPUs or a hardware soak. No full kernel probe, devres, regulator provider,
platform/OPP interaction or physical driver module removal is executed.

Strict warnings remain enabled. Only the pinned stock setter's existing
`int i < unsigned count` warning is locally suppressed around that unmodified
function; new API code is not exempted. The CONFIG_PM_OPP-disabled **actual header**
is separately compiled with a host type/errno shim and returns unsupported with
`consumed=false`; that is not a whole off-config kernel build.

Final private report `opp-safe-functions-20261019-i.json`, SHA256
`e0ba00e6eb2fc1bdebb8f0dd3a58909600bfe0f430cd50a653fde944a76cb595`.
Earlier runs remain historical: a/b expose fixture build warnings, c/d are the
first release checks, and e-h predate final identity/path handling. They are not
reassigned the final hashes or device acceptance.

## Build And Tests

The existing controller gains explicit `--target opp`; default g17 still replays
only driver patches0001-0010. OPP copies its own module inputs and uses a real,
empty include staging directory for the new uniquely named header. The original
header tree is never patched through g17's read-only search symlink. Twelve
source-independent guards test target validation, staging rejection and actual
`git apply` isolation; source/patch/controller/toolchain receipts revalidate
unchanged inputs after every successful build.

All builds use the non-Android `acdf68dc443a7c9a68be769abc6cf4d85617f283` reference
and inventoried config, six jobs/one object target. New header plus patched OPP
core compile against real ARM64 kernel headers, not host substitutes. These
are `core.o` compile checks, not a linked kernel, KO, modpost or stock ABI closure.

Final private outputs under `/srv/wpe-build/research/mali-g17`:

| Profile | Output | AArch64 object SHA256 |
| --- | --- | --- |
| Clang18, final copied path | `compile-only-poh_g9i2` | `82cc742ed3834d4456fca77a5f603c3ae65557fe5f9caa402b800cd775ca2127` |
| GCC10.3.1, final copied path | `compile-only-81yhzgir` | `5055c2c5ea2b47ac1ebc0da33fe08308e460de2a5f770d796bb608ffa5e7dac8` |
| GCC10.3.1, unpatched control | `compile-only-pd20ox92` | `da9fe12fb6b51fdd0a16860fc76589642b3b95904c4d7861181632c974156f09` |

Corresponding receipt hashes:
`660e6dbba70c8a212277dc839c221dffdd3402db4ede425ce0870ffaabef39d4`,
`b3527c5be23884ccc215fd41af8c3a82fa4d74bfeaaa86a56b392d0567a40a8a`,
`dfcb658047136a7da1fa26e7a1aced417de943ee0d7debceb4e6895d48bcb305`.
Final kernel patch SHA256:
`d98c75ad9b57aa1d244f8b0784f6e7e5a461ee83537dca5d3788f251880e7037`.
Earlier compile outputs remain draft contracts, not relabeled final binaries.

Read-only GCC comparison records the two new API functions, internal query
helpers and new `get_device/put_device/strcmp/strscpy` imports. These are expected
kernel functions, not accepted stock-module import/ABI closure. Complete changed
instructions, relocations and data remain in
`opp-safe-object-comparison-final-20261019.json`, SHA256
`9fcc0ead1f74a957f601ac8d7dc72c733601065656f9e706ce18b9b977f7db8c`.

Default g17 was independently rebuilt with the generalized controller:
`compile-only-9lk5csmh` still produces exactly the prior Clang object SHA256
`018e257d7fd37b41461462c25eeb5bb9d0dc1cc2ec79ca9ed6f95aead890ed60`.
Receipt `6da39f48b32f1e2c3f8bc6175c590d60f0cda8345dc8adc27ff5736aca59ca15`.
This proves the compile-entry regression boundary, not a G17 safe-API integration.

Full `npm test` exits0, including12 staging/compiler guards; the explicit local
kernel fixture above runs separately and is not downloaded by npm. Private log
`/srv/wpe-build/chromium-pen/logs/opp-safe-npm-final-20261019.log`, SHA256
`dedc4a854d1313352e8fa60cb98cede4a9a7015f83ea0fee6fadcb0c21c397c5`.
`npm run check` exits0 with existing optional cnpm/Node-deprecation warnings;
it is not a warning-free environment acceptance.

## Remaining Integration Gate

Follow-up: [managed registration candidate](CHROMIUM_KERNEL_OPP_MANAGED_STATUS.md)
adds a fresh-table, kernel-owned initialization/close contract. It avoids handing
a new driver an unconsumed reference during teardown; it is not yet wired into
G17 and does not supersede this report's v1 test/build hashes.

G17 still calls the legacy void API. This kernel interface alone does **not** fix
that call site, certify the installed GPU driver, or authorize a replacement KO.
Next integration must require the matched new header/exports, check retirement
before acquiring resources, drain actual users, and handle `consumed=false`
without freeing its still-owned state. A log-and-continue branch is not sufficient.
Outstanding custom-helper rollback enables remain0010's separate ownership;
they must not be mislabeled committed and handed to this API blindly.

Rebuild/review the complete matching kernel and affected OPP users, final module
metadata/imports and identity/DT variants before any bounded device cycle. Do not
fall back to the void API if the running kernel lacks these exports, force-load
a KO, infer ABI from uname, or flash without separate authorization. No runtime
builder selects this candidate. WPE/default and rollback packages remain intact.
GPL corresponding-source, Mali distribution, codec patents, sandbox, multi-SKU
and complete Chromium acceptance remain open. Rollback is a separate source
replay without the kernel patch, never edits to the original tree or live module.
