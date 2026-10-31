# CPU Alpha Reader Integration, 2026-10-22

## Decision And Scope

Explicit experiment only, **not promoted**. Default visibility remains direct.
Y07 functional checks pass, but the matched heavy physical-scroll trial fails
input delivery. Better animation numbers from that blocked-input run are not
a speedup. Do not repeat unchanged trials until one passes or relax gates.
The complete adaptation goal remains active; Orange is authorized but absent
from the final ADB inventory, so no second-SKU acceptance is inferred.

## Implementation

`pen-copy-client.[ch]` supports the separate alpha protocol using the existing
one-job, absolute-deadline, posix_spawn, neutral environment, source-FD pin and
pidfd retirement owner. The libc-only reader receives geometry and a source FD,
not input authority, pixels to write, or DRM operations. Wrong-protocol calls
cannot release a pending job. First/steady budgets remain 200/30ms.

`pen-visibility.c` retains the source mapping, READ lease and before-plane/scene.
A valid reply still requires READ END, fresh plane and exported-object identity;
the input owner rechecks permission, scene, session, geometry and expiry before
dispatch. Unknown linear format, timeout or malformed reply never grants input.
Retirement pins remain until confirmed exit. A disabled client denies later
jobs for that view rather than silently reverting to direct or spawning loops.
That policy has an unresolved availability cost demonstrated below.

Supervisor enables the fixed `alpha-v1` capability only on the actual GPU path,
rejects simultaneous RGA-copy/reader markers and strips inherited reader env.
No-follow descriptor checks plus fchmod restore HaasUI-lost execute bits.
Browser/Renderer/CPU fallback receive no reader root. Packaging binds worker,
backend peer hashes and actual compile units. The unpromoted experiment is
blocked from public archives, independently of generic release flags; this is
not a blanket Mali-private licensing rule. No engine/JSAPI/input-owner change.

## Frozen Build And Pair

Base `e107882e13d71afcf7482af7fde42e6ad64d1451`; 24 intentional code/test inputs
were frozen before the full test and independently rehashed after device work.
Existing unrelated production-status, Claude and Douyin files are excluded.
Nothing from Douyin is executed.

Paths under `/srv/wpe-build/chromium-pen`:

- Platform `platform-alpha-reader-20261022-b`; backend SHA256
  `79fd6a62f5c3315bbe65b3b1e614dbd9d8cee6c63e6b1b1f08f7f4ebb61e641e`.
- Candidate `build/alpha-reader-4dd7eaf32681c3b7`; reader SHA256
  `b9437a043910b9b3ef34770b23e070e948ec769a14219f93a8ad30d58442292d`.
- Direct runtime `runtimes/pen-m150-03f1c8d8fd6f-a83088ca63c71569`.
- Reader runtime `runtimes/pen-m150-03f1c8d8fd6f-90ead19ed994d242`.

Engine `03f1c8d8fd6f` and JSAPI `9bf573719253` are unchanged. ARM64 ABI,
dependency/source/overlay, license and no-test-dependency checks pass; these
do not grant public security or device acceptance. No Ninja is started.

Sealed AMRs and both receipts are archived under
`/home/ls-jl/dictpen/chromium-artifact-archives/alpha-integration-20261022-a`:

| Package | AMR SHA256 |
| --- | --- |
| functional-reader | `9edd906a9691379ac5ed798c9c3b23c047f54edb139f6d29fa17748e2983d7b6` |
| physical-direct | `b65b9bdc24bd0e67a3c1b8aed03018796f3ecced2322517384cb67f6833b29b7` |
| physical-reader | `614f711baf052ca7c69ecf2ac5a4ff2fbfb32a5edc2a243fe64d9f34643a0007` |

The physical pair has703 common files: only runtime/Falcon manifests differ;
added files are exactly the reader and marker. All other common bytes and
non-cert Falcon properties match. Every certified size/MD5 is checked against
the actual ZIP; cert changes are only the runtime manifest and added files.
The whole Falcon manifest is not arbitrarily excluded from the comparison.

## Y07 Results

Only AArch64 Y07 `7G12000010905426` is operated: stock5.10.160,568x1210,
framework/touch180, boot `a352f245-567b-49d6-a2a1-75a1a86c3b7d`,
MiniApp273/birth89, built-in Mali. No module loading is required.

- `alpha-reader-hostscene-y07-20261022-a` correctly refuses the asleep device
  (dcs-backlight power4/brightness0, stale Home pixels), before admitting work.
  A separate validated power-key helper sends one DOWN/UP only while off,
  observes power0/brightness20, and is removed. No backlight setting changes.
- `alpha-reader-hostscene-y07-20261022-b` passes retained hole pixels, trusted
  corners/multitouch, advancing Mali WebGL, triple-pair toolbar hide/show and
  control-center revoke/recovery without page-event leakage. Actual reader maps
  contain no Mali; only GPU/Weston do. Bounded functional evidence, not speedup.
- `alpha-physical-direct-y07-20261022-a` passes four basic directions and native
  heavy scrolling. Twelve fixed injections produce12 starts/12 ends/zero cancels
  and16,246px range. Page19.77fps, page interval P95=100.3ms, KMS interval
  P95=67.50ms, main gate P95=17.70ms. One traced, edge-sampled run is not promotion.
- `alpha-physical-reader-y07-20261022-a` fails in native mode: all12 guarded
  injections complete on cadence but the page gets one start, one cancel and18px
  range. First swipe logs `io-error fb=127 read_us=32293`, then keeps denying
  input. Deadline failure is consistent with this duration, but generic IO logs
  cannot distinguish dispatch lateness, worker execution or another error.

Failed reader metrics (page30.10fps, KMS P95=50.72ms, gate P95=1.27ms) are
confounded by the missing11 contacts. They are not a paired latency benefit.
No worker shutdown scan-duration summary is retained; do not invent that cost.

Both physical trials remove8450 and restore MiniApp; functional trials also
report restoration. Independent final reads show sole MiniApp DRM master,
no owned Browser/Weston/reader, taint0, no crash counter and suspended/zero GPU.
WPE8449/user data, kernel/firmware, refresh, swap and original modules are intact.
No cloud game, paid time or live-site test is used.

## Tests And Evidence

Actual client/worker sanitizer tests cover persistence, source pins, neutral env,
deadline/clock/EOF, malformed/stale replies, FD counts and unconfirmed retirement.
Actual visibility tests cover FB/object reuse, covering planes, READ END failure,
unknown modifier and destruction. Existing copy/seat/authority/readiness,
supervisor and packaging tests pass. Full `npm test` exits0 with all checks
passed; `npm run check` exits0 with existing cnpm/Node advisories.

Evidence under `/srv/wpe-build/chromium-pen/{diagnostics,logs}`:

| Evidence | SHA256 |
| --- | --- |
| `alpha-integration-source-inputs-20261022-a.json` | `3478ed73ffc4d7c20224fb54933cc481debbc4471b81b4e22bd48c520971834b` |
| `alpha-integration-pair-audit-20261022-a.json` | `53393d0a06572fa568e134bf64e95cac6588a10d467a4d3a9647d1e8142ccbde` |
| `alpha-integration-host-tests-20261022-a.log` | `da40bfd54b70956adabddeb535595f7df2986a26492bb4e35fdeab3fd39acb27` |
| functional-b `receipt.json` | `e842250245c58e2fcbd0f4869d29fda8ca1d26cc245a20bac4839a35ce219b9a` |
| physical-direct `receipt.json` | `ed14107fe7ae1ae5d2a06fa06aa7c89e022966ee476da68a0effb3c0c6d92f5d` |
| physical-reader `receipt.json` | `ce00b3894367ee623d8352af480f06590352055f894e6819802c911c263b202f` |

## Next Work And Rollback

Add bounded client failure attribution (deadline/transport/protocol/child-exit)
before choosing recovery. Do not accept expired replies, skip alpha, relax
scene/freshness, extend budgets without evidence or silently fall back. Rebuild
peer-bound artifacts after a source-backed fix; then rerun the failed fixed
gesture train and matched functional/physical checks, including connected Orange.
Its retained modules require the existing same-boot ownership guard: never
unload them. System kernel modification remains prohibited.

Rollback is the sealed direct package without helper/marker. Only verified
sealed-AMR-identical expanded staging is pruned after archival; canonical
runtime/source/SDK/evidence and rollback AMRs remain. No default was promoted.

## Failure Attribution Follow-up

At `7a0cff7`, add numeric first-failure state to the actual process client:
reason, sequence, send/observation/deadline clocks, received length/rights,
worker scan duration when received, errno, and zero-time socket/pidfd readiness.
These observations do not read expired packets, reap children or change input
authority. They are returned through visibility and logged on a visibility
state transition in Weston, not written every successful frame. All retirement,
source pin, CPU READ and200/30ms rules remain unchanged in this diagnostic batch.

Actual worker/client sanitizer cases now distinguish each malicious peer and
clock failure. Ready-packet cases at the exact deadline, both before receiving
and after receiving/validating, remain rejected with source pins retained until
confirmed child exit. First-failure state survives repeated completion/retire
calls. The actual visibility result/seat tests verify metadata propagation and
that repeated same-state IO errors do not produce repeated failure log lines.
The preliminary seat compile missing its test-only `poll.h` is fixed before
the successful `alpha-failure-seat-tests-20261022-b.log` run; it is not hidden as
a device or runtime failure. Existing copy-worker regression also passes.
Full frozen-input `npm test` exits0 with all checks passed; log
`alpha-failure-host-tests-20261022-a.log` SHA256
`76942ff2ba982069e5fd467cf79a4175022ef8784ed9643157ecb4cbd477f12c`.
`npm run check` exits0 with existing cnpm/Node advisories. All eight bound code
inputs remain unchanged after the complete run and device collection.

Fresh isolated platform `platform-alpha-failure-20261022-a` has backend SHA256
`af229187ec59bcc889faf42a8740b4abb1b192f17dd1cd2c23617aa3a133ba55`.
Peer-bound candidate is `build/alpha-reader-0c8a89b800f41bea`; reader bytes and
engine remain unchanged. ABI/closure/source/manifest checks produce runtime
`runtimes/pen-m150-03f1c8d8fd6f-30d1119a27bda87d`. The sealed diagnostic AMR
SHA256 is `23e0eccd131fbfd1e08b3974061f76e57d2ec189aa9f2105ffe1ec028c6c1596`,
archived with its receipts under
`/home/ls-jl/dictpen/chromium-artifact-archives/alpha-failure-attribution-20261022-a`.
No installed/shared library or older manifest is patched in place.

One changed-source diagnostic trial on the same Y07/boot/MiniApp fails before
the timed gesture train, in native Appearance navigation. At sequence42:

```text
reason=deadline-before-receive
sent_ns=252796906959410 observed_ns=252796939908122
deadline_ns=252796936959410 bytes=-1 fds=0 errno=0
socket_events=1 process_events=0
```

Thus handling occurs32.949ms after send,2.949ms beyond the unchanged deadline;
the socket reports readable while pidfd does not report exit. The packet is
not consumed, so **neither its validity nor arrival before30ms is proven**.
This is stronger than generic IO-error evidence but does not prove scheduling
alone caused the delay or that the worker finished safely. Subsequent input is
denied by the existing permanently-disabled-client policy. The trial's missing
Settings panel is not a completed physical performance window or a pass.

Receipt `diagnostics/alpha-failure-physical-y07-20261022-a/receipt.json` SHA256:
`8712358d1c60c07614ad6b569fa740eacaeac62238c1844f7e833ba67707ef34`.
Eight frozen source/test inputs are bound by
`alpha-failure-source-inputs-20261022-a.json`, SHA256
`40f33264a7238b2310f9fc1ab5ed6dd83c42708e0e12b7bb8c21ffb7943263ed`.
Archive-copy binding SHA256:
`e21b3f374c440b68a53fa04288a8973128fbe0e68afb53a62a218c34f131d9ba`.

The actor removes8450/restores MiniApp; independent final reads verify unchanged
boot/MiniApp273, taint0, sole MiniApp DRM master, no owned process/forward, and
GPU suspended/utilisation0. Orange remains absent and receives no command.
After archive/hash verification,602,128,814 logical bytes of duplicate expanded
staging are removed; source, SDK, evidence, canonical runtime and AMRs remain.

The next behavioral batch must test **discarding**, never accepting, a fully
validated expired alpha result: only protocol/sequence/READ-END completion can
end that source lease without killing a healthy worker. It must not make the
expired result CLEAR or dispatch the expired gesture. Missing, malformed or
unknown completion still requires bounded retirement. A subsequent fresh check
must repeat scene/object/permission/freshness gates; no timeout extension,
cached CLEAR, silent direct fallback or automatic respawn loop is authorized by
this observation. This follow-up does not implement or accept that recovery.

That statement is historical to the diagnostic commit. The separate
[resource-only expired-disposal batch](CHROMIUM_EXPIRED_VISIBILITY_STATUS.md)
implements and tests it, but retains a failed physical gesture result and does
not promote alpha visibility or claim complete input recovery.
