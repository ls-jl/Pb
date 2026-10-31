# Current47 Y07 Native GPU Toggle, 2026-10-22

## Production Change And Bound Artifact

The native supervisor now emits one bounded generation-completion record after
child, capture-route, GPU-owner and IPC cleanup. It records session/generation,
actual Browser exit code, supervisor result, presented state and managed release
result. No URL, input text or Cookie is logged. Restart policy and deadlines
are unchanged. `released=1` means those managed checks pass, not universal
kernel-resource or leak proof.

The actual-supervisor ASan/UBSan regression first fails with no records, then
passes exact73/75/74 records after the change. Existing startup fallback,
cleanup failure, owned stop and neutral-environment cases still pass. Collector
tests reject stale readiness, replacement supervisors, skipped/duplicate
generations, unchanged child identities and failed cleanup.

Fresh runtime: `pen-m150-47cd4c81511f-c5b8a076b989b756`.
Compared with the preceding current47 runtime, all694 payload names are equal
and only `browser-supervisor` changes SHA256:
`5c271e08c9f4138d62176cf699a40874eb9baea7a35e55ffdc6e12127c3333a9`.
The engine47cd, JSAPI9bf, backend, Mali, media and original notices are unchanged.
Native ARM64 assembly revalidates source/build inputs, ABI, dependency closure,
scoped Mali authorization and274 engine components/282 original notice files.
No Ninja or full Chromium rebuild occurs.

Diagnostic AMR SHA256:
`62481615ea8b32db3dbc4fa8e24961c3ff2ef652fbb800704499f5cf528c3690`.
It retains explicit CDP/capture, local fixture startup URL and600s deadline;
this is not ordinary-package, matched-performance or public-release acceptance.
The legacy development `gpu-private` name is not a blanket Mali license ban.

## Physical Y07 Test

Evidence: `diagnostics/current47-gpu-restart-y07-20261022-a/receipt.json` under
`/srv/wpe-build/chromium-pen/`, SHA256
`2eec8f23db2b1f24647eba13bce969dd2133956630a1ebf5b5c93194383d035b`.
Only the measured ARM64 Y07 is online. Fresh app8450 is separate from WPE8449
and all user data. No KO, system kernel/boot/DT, media capture or cloud game is
operated. Three logical tabs are created through native UI; diagnostic CDP
navigates owned fixture cases. Site-data writing is a real trusted touch.

| Completed generation | Browser exit | Supervisor result | Presented/released | Following actual path |
| --- | ---: | ---: | --- | --- |
|1|73|73|yes/yes|CPU OFF, generation2|
|2|73|73|yes/yes|Mali GPU, generation3|
|3|0|143|yes/yes|orderly Home stop|

Both settings toggles are physical, not sidecar/DB edits. Supervisor3311/birth
27111739 and the host session stay fixed; Browser and Weston each acquire new
PID/birth identities, IPC generations and presented readiness. Old children are
gone. Database preference and GPU mirror match OFF/auto, and both resumed
Browsers carry `--pen-resume-session`.

Live reads compare all three tabs/order/active URL, navigation stacks, default
Profile, bookmark and distinct fixture-history URLs with the pre-toggle state.
Cookie/LocalStorage/IndexedDB markers remain `base`. The native restore-tabs
preference was deliberately switched OFF:73 still resumes all tabs. This does
not test a subsequent cold launch with restore-tabs OFF.

Actual CPU maps contain no Mali. Initial/restored GPU feature status and maps
require hardware Mali scoped only to GPU/Weston. Restored WebGL reports Mali-G52
and advances227 to245 frames; the native Appearance screenshot shows Mali-G52
and an enabled switch. Whole transition-plus-observer times are4.407/5.607s,
not isolated restart latency or a matched performance comparison.

## Verification And Cleanup

Independent replay checks native records, transitions and raw site observations,
collector/fixture hashes, all694 sealed runtime hashes and the single changed
payload. Table equality is enforced by live actor queries; the receipt retains
the baseline, not a second exported database after uninstall.

Full `npm test` passes, including actual-supervisor and other existing module
ASan/UBSan. Log `current47-gpu-restart-tests-20261022-a.log`, SHA256
`7793d689e9bfc5ea6b3d201cac52b54272595e003de1feaaa694396a3b97dc2d`.
`npm run check` exits0 with the existing optional cnpm advisory. This is not
whole-engine sanitizer, new900s testing or broad release approval.

Independent live audit `current47-gpu-restart-final-audit-20261022-a.json`, SHA256
`7788a6440feb8ad6ece489eec951de10ae33db7344a7633e9874d21c702051a1`,
finds unchanged boot/MiniApp273/birth89/taint0, no owned browser/compositor/
supervisor/fixture/injector/app8450/forwards, GPU suspended/0, PCM closed/MIC OFF,
camera still960x720 NV12, plane75 disabled and MiniApp sole DRM master.
Normal Home/storage shutdown is verified before uninstall, not substituted by
the actor's fallback TERM cleanup.

Byte-identical AMR/receipt/source binding is retained in home archive
`current47-gpu-restart-20261022-a`. Verified staging pruning removes602016904
logical duplicate bytes; source, SDK, both canonical runtimes, rollback and
evidence remain. Root free space stays above20GiB.
Orange, other directions for this changed supervisor, natural Y07 IME metadata,
wider settings/media/performance and public security/source/license gates remain
open. Chromium is not permanently substituted for WPE; full adaptation continues.
