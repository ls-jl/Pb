# Current50 Ordinary Lifecycle On Two SKUs

2026-10-23. Same current50 engine and normal default-direct runtime as the
[four-direction Profile matrix](CHROMIUM_CURRENT50_PROFILE_ROTATION_STATUS.md).
No runtime, driver, rendering, memory/refresh policy, codec protocol or system
kernel is changed. This is native ordinary-package lifecycle/data evidence,
not complete browser, GPU-performance or public-release acceptance.

## Real Device Admission

Orange `MEB0400008900794` reconnects during the Y07 final audit. Fresh explicit
serial reads confirm AArch64 stock5.10.160/#5, DT `rk3562-orange-v10`, native
960x266/direction270, new boot `8dd91409-c40a-4cb9-93af-befdf8c4ea16`,
MiniApp2000/birth1295, crash counter1/taint0. The GPU DT node is disabled;
`/dev/mali0` and GPU modules are absent. Earlier retained ownership from other
boots is invalid. No known-unsafe legacy KO is retried and no stock module,
kernel, DT, boot or firmware is modified.

Y07 `7G12000010905426` retains its prior boot, MiniApp273/birth89, absent crash
counter/taint0 and built-in Mali. It receives the GPU-profile trial. Orange
receives the separately labelled **GPU-package auto -> CPU-unavailable** trial,
not a GPU success or permission to load a mismatched driver.

## Sealed Ordinary Artifact

One fresh AMR, archived under
`chromium-artifact-archives/current50-ordinary-20261023-j`:
`d0ba6c9f2e8498b919dc1e72efdf330d35d6b95415cec1155e22674e68958d9e`.
Raw engine4070 /50 patches, JSAPI9bf5 and normal runtime19a8 are unchanged;
packaging revalidates ABI, dependency/source bindings and one browser engine.
No WPE, KO, disputed decoder, diagnostic HTML or `run.sh` is included.

This package enables configured input/auto keyboard, but **no CDP, browser
capture endpoint, forced diagnostic lifetime, test URL or WPE import**. Native
supervisor/spawn and real UI-presentation ready remain in use. Development
no-sandbox is still explicit, not public security acceptance. The legacy
`gpu-private` name is not a blanket ban on the licensed driver's redistribution.

## Actual Ten-Cycle Results

The unmodified `ordinary_lifecycle_trial.py` installs once per device and uses
the production BrowserStore fixture only while stopped to seed eight logical
offline tabs,32 back/forward rows, two Profiles, settings, one history entry
and one bookmark. It never loads a live video/game site or creates hidden
WebContents per inactive tab. Each cycle requires a fresh presented session,
matching profile, live role/maps sample,640MiB protective group limit, orderly
Home/storage callbacks and exact offline data retention. Startup/active memory
headroom guards stay192/80MiB; they are not weakened to pass the test.

| Observation | Orange | Y07 |
| --- | ---: | ---: |
| Actual supervisor profile |cpu-unavailable|gpu|
| Fresh sessions / orderly Home |10 /10|10 /10|
| Ready observations |1.012-1.112s|1.359-1.886s|
| Home-and-audit observations |0.540-0.768s|0.639-0.674s|
| Host PSS+SwapPss growth after preset two-cycle warm-up |180KiB|16KiB|
| Host FD growth after warm-up |0|3|

These are different devices, sequential CLI observations and a blank seeded
workload, **not matched GPU/CPU startup or heavy-page memory/performance**.
All twenty cycles retain the same eight tabs/active tab and32 navigation rows,
Profiles/settings/history/bookmark. Each final30s passive wait observes no old
task restarting the stopped session. Both test installations/directories are
removed; WPE8449/user data are not imported, overwritten or deleted.

`--gpu` here checks the requested native GPU profile and actual Mali mappings
restricted to GPU/Weston. The ordinary collector has no browser-compositing
feature query, animation or WebGL workload. Do not substitute probe/maps alone
for browser GPU acceptance. The separate current50 Profile/data cases do query
the live feature report and progressing Mali WebGL; their scope is preserved,
not transferred wholesale into these twenty blank cycles.

## Retained Framework State And CPU Caveat

Orange starts with zero bridge backing objects, then retains one in this
installation. Y07 starts with336 older bridge backing objects and adds one;
the same337 remain through its ten cycles. Named bridge PSS is740KiB on Orange
and5732KiB on Y07. These classes are not all allocator memory. This validates
same-install stability, **not older reinstall reclamation, callback quiescence
or safe dlclose**. No framework restart or counter reset hides that baseline.

An independent two-second post-stop sample finds roughly35% one-core CPU in
Orange's framework and1.3% on Y07. Follow-up three read-only, non-atomic Orange
thread windows remain35.8-36.3%, mostly TIDs2198/2230, created at15.57/15.72s
after boot; the first owned supervisor starts at872.08s. This excludes newly
created browser threads as their identity, **not callbacks/tasks subsequently
running on existing threads**. There is no pretest CPU baseline or user-stack
attribution. Do not declare the residual heat cause fixed or blame Chromium,
the bridge, stock Home or a stock module from this evidence. No signal, ptrace,
thread kill, forced unmap, framework reset or unknown-module unload occurs.

CPU accounting uses the actual kernel `AT_CLKTCK` auxv scalar100 because this
firmware lacks `getconf`; auxv pointer values are discarded. Read-only thread
report: `ordinary-orange-idle-threads-20261023-n.json`. These short samples are
not temperature/energy, sustained or workload performance measurements.

## Independent Audit, Transport Failure And Cleanup

Under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
|`current50-ordinary-orange-fallback-20261023-j1/receipt.json`|`68987df0bcbff479590cf6f77db032d1662a2d9b226602ca6407f3151ef70278`|
|`current50-ordinary-y07-gpu-20261023-j1/receipt.json`|`1521fa0028dde98340c86da6dfb52061794e2de2939563709515204216fe6eaf`|
|`current50-ordinary-final-audit-20261023-m.json`|`98764baabb2b7ca04bc65c671a17b121a7900a06e0926f941629d613b41a313b`|

The m auditor recomputes source/fixture/package hashes, actual lifecycle
summaries and seeded data, then separately reads both live serials. It finds
no named or package-prefix browser/helper/interpreter process, no8450 or owned
directory/forward, unchanged host identities/counters/taint, sole framework DRM
master and detached75/89/103 planes. Y07 GPU is suspended/utilisation0; Orange
remains disabled/no node. Sequential proc scans are not atomic snapshots.

The first k read-only process audit has a30s observation timeout; a subsequent
process check finds no live old audit. The l audit completes but rejects its
strict output schema. A bounded harmless peer then demonstrates legacy ADB
stdin command echo/interactive prompts, while encoded command execution returns
only the requested marker. The m auditor uses encoded argv plus a local pipe,
an explicit shell exit, owned PID/birth and strict count records; its own argv
does not contain the literal package prefix. No browser trial is restarted,
cleanup predicate weakened, or failed audit rewritten. Original scripts/failure
notes remain. This is not a browser crash or a kernel failure.

Full host tests/CLI check from the frozen profile-display batch cover the
unchanged lifecycle/store/supervisor; the two ordinary packages and actual
per-device results are new, not a new Chromium build. After archive comparison,
602235168 logical expanded bytes and129877861 temporary duplicate-AMR bytes are
removed. Source, SDK, both sealed packages, rollback and evidence remain; root
reserve remains above20GiB.

Current ordinary UI/IME/media/physical quality, Orange GPU, residual host CPU,
reinstall/SDK reclamation, sustained/game performance, sandbox/security and
public-delivery gates remain open. The full adaptation goal is not complete.
