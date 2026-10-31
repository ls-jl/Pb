# Thermal Client-Failure Provenance Repair

2026-10-29, parent `ef49743`. Follows the actual
[retained-helper fault](CHROMIUM_GPU_FAULT_OWNER_STATUS.md). This batch repairs
the shared helper source, not just the diagnostic client or its success check.

## Root Cause And Contract

The domain already distinguishes a pure GPU-client failure from indeterminate
provider/PM operations. A pure failure seals new transitions while retaining
known handle state; release still requires physical power-off/idle evidence.
Thermal sampling lost this distinction and reported any error as a fresh
provider failure. A second race occurred when the client failed between OPP
catalogue checking and constraint application: the OPP error path poisoned an
otherwise intact policy as well.

Helper-internal result variants capture `CLIENT_STOPPED` under the lock of the
specific domain operation. Both OPP checks and constraint updates propagate it;
an unperformed cancelled update does not publish OPP damage. Thermal latches
the terminal error and stops scheduling new samples, but does not quarantine
known providers for that cancellation. Stop/put still unregisters and joins
notifier/work, removes owned QoS and returns normal references.

Regular errors remain regular, including sensor, QoS, metadata and voltage
errors with the **same EIO** as a concurrent client failure. Unknown provider
state cannot be reclassified as a harmless client stop. Public Mali helper
method signatures and exports are unchanged. The GPU error latch is not
cleared, resume stays sealed and actual PMU-off proof is not relaxed.

## Real-Source Tests

Before the repair, the extended ASan/UBSan thermal/OPP/domain/supply fixture
fails both `gpu-client-failed` and `client-constraints-race`. Other injected
provider failures continue to retain resources. The candidate then passes the
whole thermal fixture, including a concurrent sensor failure, a QoS failure,
metadata/voltage failure, both provider/client orderings, no repeated sampling,
physical-off refusal, latched-error preservation and clean owned release.

`test_gpu_thermal_client_failure.py` compiles the actual copied sources and
rejects five unsafe implementations: unconditional abort, errno-only handling,
posthoc status inference, poisoning a cancelled OPP update, and forgiving
UNKNOWN state. Kernel services are mocked; this is not stock hardware recovery
acceptance. The domain regression also passes. Full-suite and build outcomes
are recorded below only after their processes terminate.

The frozen-code full `npm test` passes and is reaped; log
`thermal-client-npm-20261029-a.log` SHA256:
`fc5d148db4e62c323bd1999d054dc1cfc8f3fd1396acbc952bd599c3b1c55c79`.
`npm run check` exits zero with the existing cnpm recommendation (not a
warning-free environment). The original red test and mutation-control logs are
preserved separately, not relabeled as successful runs.

## Candidate Build

Helper root:
`/srv/wpe-build/research/mali-g17/helper-module-whrng2ov`.
Its build controller reports unchanged source/toolchain inputs and completes
ARM64 helper linking with natural `5.10.160 SMP mod_unload aarch64` metadata,
GPL v2 notice, expected imports and real thermal/devfreq implementation.

```text
receipt.json
0bd1d3b227b5cf1f74fb89358af262a533eb209026a432296ac1d8ad8d12fcbe
pen_gpu_power.ko
fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31
pen_gpu_platform.ko (unchanged)
f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a
```

No candidate is installed or loaded by this helper build. A matching diagnostic
Mali aggregate/link, corresponding source kit, fixed diagnostic-owner pins and
new hardware receipts are required before claiming the Orange failure fixed
on device. Do not mix the helper with the previous hash-bound runtime.

The matching aggregate completes in `compile-only-b9vaf4zr` and is byte-identical
to the preceding diagnostic Mali aggregate. Kbuild link
`stock-mali-module-l972t32z` verifies actual stock Image exports, matching helper
interfaces, natural metadata and every native function/direct relocation.
Its receipt SHA256 is
`f1130efadcfaf04e0c3c46d572820c147018de8e23fdefc406f4053a760f4950`.
The reference export dump is still not genuine stock MODVERSIONS metadata;
no CRC/vermagic rewriting or broader kernel compatibility is claimed.

The new source kit is
`/srv/wpe-build/research/mali-g17/stock-thermal-client-source-kit-20261029-a`:

```text
SOURCE-MANIFEST.json
d607630423c806b0d69fbc2365c8e5e6862a5874e9fea480a0c2e70ac1907184
stock-gpu-source.tar.gz (253392217 bytes)
dbe44b7c8c6b3f3925f89d30f4a39500db915dbf39bd08133f6db1c05cea4ab3
```

Preferred driver/helper sources reproduce the actual staged build inputs;
standalone source verification passes. Independent rebuilding from this new
archive and binary/hardware/public-release gates remain unaccepted. The
previous archive is unchanged. The old diagnostic owner rejects this helper
as `Unpinned stock module`, before creating a new owner build directory; this
is an expected negative control, not a reason to bypass identity validation.

## Device State

The normal, non-diagnostic owner passes an isolated `--existing-only` Y07
trial, restores resources and leaves its stock driver and occupied MiniApp data
unchanged. Receipt `normal-owner-y07-20261029-a/receipt.json` SHA256:
`b82163b8965d2459c998e0c535654301f453d77856a73b7ee90ed0935e839b0d`.
This is borrower/probe/return acceptance, not browser or injected-fault proof.

Final read-only checks find MiniApp running on all three pens and no test owner,
pen_browser or Weston process; Orange/Y02 have no candidate modules. Y07 keeps
its built-in Mali. No WPE AMR, user data, boot/kernel or persistent DT is changed.

## Subsequent Fixed-Cohort Hardware Gate

The diagnostic header now pins the new power KO and its actual ELF build-note
hash, plus the exact new source manifest/archive. Production owner/module/source
pins are **not** changed. The policy marker and measured board boundaries are
unchanged; there is no configurable module allowlist or foreign-node borrowing.
The updated profile's three tests and real owner's nine ASan/UBSan tests pass.

New ARM64 diagnostic owner:
`/srv/wpe-build/chromium-pen/native-gpu-owner/owner-4tggzzv7`.
ELF SHA256:
`f1b298be65bc1c9ff920985645c01cde6543994274799dcdd4bae0512083f6d5`.
Build-manifest SHA256:
`ff0044c21ac478158d52ecf777192bba38528b15224dc15a3b3302ebabeb497d`.
The builder validates the exact matched cohort and reports unchanged inputs.

Both isolated actual faults pass, with all test processes reaped:

| Evidence under `/srv/wpe-build/chromium-pen/logs` | Receipt SHA256 |
| --- | --- |
| `thermal-client-fault-orange-20261029-a` | `dc78fbebff568a90e815736eca2c1314f399fecd8ac6c8c153ef1cc8a7b1a606` |
| `thermal-client-fault-y02-20261029-a` | `24c662e3af24262ad195b5791e3023917bbe635a900eab1289de8572cb522cac` |

Each test consumes the one-shot injection (`arm=2`, `status=3`, expected EIO),
observes client retirement and actual exit, then receives the current owner's
matching `complete/released` acknowledgement. Mali and both helpers unload
normally. Boot, MiniApp PID/birth, complete module inventory, Mali node,
platform/override and rail-users all match the respective pre-test snapshot;
rail users return to four. Both receipts say `component-passed, restored=true`.
No reboot or forced unload is used for either repaired-cohort test. The old
failed Orange receipt remains failed; its recovery reboot is not reclassified.

This proves **synthetic reset-init failure, client retirement and owned module
return** on these two measured stock kernels. It does not prove recovery of a
running Chromium/Viz/WebRTC session, arbitrary physical GPU hangs, active-job
endurance, or public binary-release safety. Y07 receives no fault injection.

At that checkpoint, archive-derived rebuilding and the normal cohort were still
pending because storage was below the 20GiB reserve. The next section records
their subsequent completion without lowering that reserve. Browser/Viz/media
fault recovery and full public delivery remain separate gates.

## Normal-Cohort Integration Follow-up

Parent `aa12dfc`, 2026-10-29. The normal profile now admits the same repaired
power helper but keeps the non-diagnostic `g17-reset-refs` Mali module
`9085dfd6ad7e1f50cf4ac3ada7ef9917cf721ca085295287ebce973dc9cae26c`.
No diagnostic fault macro or generic profile override enters the runtime.
A new regression first fails against the old normal pin, then rejects the
known defective parent helper in both current profiles. Measured board/boot,
module ownership, physical-off proof and public-release gates are unchanged.

Normal aggregate `compile-only-_no79b_4` and link `stock-mali-module-o3_mvh2k`
complete with unchanged inputs, natural metadata and matching native bodies.
Both independent archive-derived rebuilds reproduce all three KOs byte for
byte, using only verified archive sources and a clean fixed-revision sparse
checkout; they do not reuse compiled production objects:

| Rebuild under `/srv/wpe-build/research/mali-g17` | Receipt SHA256 |
| --- | --- |
| `stock-thermal-client-source-rebuild-20261029-a` (diagnostic) | `e4c15fd830c3c618e9e4fa3a3fe9b6ae97c1d3997e5502b618dddf46f1011ee7` |
| `stock-normal-thermal-source-rebuild-20261029-a` (normal) | `e4eca41cd754639d02a2d1eaa3482ca1f145596942448780af0c71ba3cd055eb` |

Normal kit: `stock-normal-thermal-source-kit-20261029-a/source-kit`, with its
253390641-byte archive beside it. Manifest/archive SHA256 respectively:

```text
7d9bd58b01731a3337971e2cbfadca3445779b6769164ba56345101b65c5a4b5
367bdec0c25fc4f400b45d51b728649588967b21e57edc6a361125ee7bae482b
```

Normal owner build: `chromium-pen/native-gpu-owner/owner-rkqmcm82`.
Runtime: `chromium-pen/runtimes/pen-m150-e6fc82ad5800-b08e647d59bdfa06`.
AMR: `chromium-pen/packages/miniapp-kmz8h6yv/8001779591038450.1_0_0.amr`.
All paths above are under `/srv/wpe-build`. AMR SHA256:
`bd8e505d933440ad58798734d89013cb249fdc3a0d3c0cab20b3fcc2aafab43c`.
The source manifest and actual three KO hashes are checked inside the AMR,
not only in the assembly directory. The package has one Chromium engine,
official-API direct MPP and its encoder, no WPE runtime, disputed plugin or
production `run.sh`. It is a bounded development test package, not public
release approval or a permanent WPE replacement.

The browser, state tool, supervisor, licensed Mali userspace, Weston backend,
MPP decoder/encoder and memory policy are unchanged from the preceding normal
runtime. Only the owner/cohort binding changes. Engine/source/overlay, ARM64
ABI and dependency checks pass; no Ninja build is repeated. The first assembly
selects the old default `platform-stage` and is rejected before staging because
its protocol provenance is absent. The successful command explicitly selects
`CHROMIUM_PLATFORM_OUTPUT=/srv/wpe-build/chromium-pen/build/platform-acquire-fences-final2-20261025-cs`,
with its matching existing capture tool. No old manifest is rewritten.

Full frozen-code `npm test` passes and is reaped; log SHA256:
`06f1eb61dbae8e7b3e10e6ea22013354fa66b28c4a3e9fcd84ce90040e33c1bc`.
`npm run check` exits zero with the existing cnpm advisory. Build warnings about
native MiniApp modules/deprecated Node APIs are not described as warning-free.

## Normal Hardware Evidence

Evidence directories below are under `/srv/wpe-build/chromium-pen/logs`:

| Device / scope | Receipt directory | Result |
| --- | --- | --- |
| Orange / same EGL context, three synchronous resets | `thermal-normal-reset-orange-20261029-a` | Three disjoint counters and distinct exact post-reset pixels; actual client exit and owned return pass. |
| Y02 / idle bound-driver deep sleep | `thermal-normal-deep-y02-20261029-a` | RTC fires, 13.850702299s suspended, actual driver callbacks return zero, success count 3 to 4 with failure count zero, PM settings/resources restored. |
| Y07 / borrowed system Mali | `thermal-normal-owner-y07-20261029-a` | Probe/return passes; stock driver and occupied8450 app/data preserved, no replacement/injection/installation. |
| Orange / actual four-direction browser | `thermal-normal-browser-orange-20261029-a` | Real Mali/WebGL, scoped maps, retained DRM markers/aspect, trusted touch and rotation72; normal cleanup and test-app removal pass. |
| Y02 / actual four-direction browser | `thermal-normal-browser-y02-20261029-a` | Same checks with independent936x280 calibration; normal cleanup and test-app removal pass. |

The Y02 deep cycle temporarily disconnects USB and logs the stock DWC3
`warn once in __dwc3_stop_active_transfer` messages; reconnect and same-boot
verification complete. This is not a warning-free system claim, active-browser
sleep or arbitrary fatal recovery. It does not explain the older unexplained
Y07 transport-loss case. Normal-reset pixels likewise do not prove browser
fatal recovery. The source archive's original false acceptance fields remain
unchanged; later evidence is recorded separately.

## Storage Discipline

Only15 old temporary AMRs with independently SHA256-verified rollback copies
are removed, freeing2789913634 bytes. Unique temporary packages, all rollback
copies, sources, SDK and evidence stay intact. The cleanup record is
`/srv/wpe-build/data-cleanup-20261008/stage-amr-dedup-20261029.json`, SHA256
`75650df31a40121a10846b3207f123b2460b3b52d3ee2916bd81c385c5864410`.
The sealed new AMR is retained while its byte-identical expanded runtime/native
staging copies are pruned with the repository verifier, freeing595573630
logical bytes; `thermal-production-stage-prune-20261029-a.json` records the
validated cleanup. No source archive, compiler, old build or user data is
removed to bypass the build reserve.

## Repeated Native Lifecycle And Final Cleanup

Both new normal-package lifecycle runs finish with
`verified-native-stock-gpu-display-home-lifecycle, restored=true`:

| Device | Evidence directory | Receipt SHA256 |
| --- | --- | --- |
| Orange | `thermal-normal-lifecycle-orange-20261029-a` | `0e84012fdf50e62cf38923d81b368076dac6bc18c89e0f786d31f041f5637bf1` |
| Y02 | `thermal-normal-lifecycle-y02-20261029-a` | `14ea2e53073c7dc19d29c7e6eec8a541de43cf935debb26f09b64eda6ee130a6` |

Each run observes three physical display sleep/wake cycles and ten orderly
Home/launcher/frame cycles, yielding14 distinct ready sessions. The collector
never signals browser children or performs module operations. Every old session
gets its matching native `complete/released` ACK and baseline resources before
the next start. During each dark interval, three separate observations find no
browser work or resource resurrection. Wake uses the real key and natural
onShow, not a synthetic frontend resume. The launcher alone starts no browser.
These are display/Home lifecycle checks, not bound-driver deep sleep, active
media recovery or performance/endurance acceptance. Readiness times are
instrumented observations, not cold-start benchmarks.

All collector processes are reaped, both fresh8450 test apps removed and local
fixture servers/forwards stopped. Final explicit-serial census finds MiniApp
1840/218/273 on the same respective boot identities, no test process or owned
module, and Y07's stock GPU `suspended`. Census SHA256:
`70e0bc0c116f9948aa63aaef7c0cad2a0c7e85ef075a4ebf4008ec7554037963`.
Fresh DRM state separately confirms owned plane75 has `crtc=(null), fb=0` on
Orange/Y02 while plane54 remains allocated by MiniApp. The verified report is
`thermal-production-final-drm-verified-20261029-a.json`, SHA256:
`f2b3a1c3f49ac34659a09c81174dc48f94056f361d93b700fa785b3d8a3396d5`.
No WPE package, user Profile/Cookie, system kernel/boot or persistent DT changes.

Still required: full current-cohort browser/Viz/media fault recovery,
active-workload endurance/performance, broader UI/IME/capture/MPP/WebRTC matrix,
and lawful public distribution/sandbox gates. Y07's occupied app/data remains
preserved, not overwritten to manufacture new-package acceptance. The complete
GPU-primary adaptation goal remains active.
