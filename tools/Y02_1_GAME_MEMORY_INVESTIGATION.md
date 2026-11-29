# Y02-1 Game Memory And Application Removal Investigation

## Scope

2026-11-28, `refactor/browser-platform`, allocator baseline `8616f66`, app
`8001237796221269`, version `1.0.13`. This is focused development qualification,
not a release, push, firmware modification or all-feature acceptance. Device
credentials are not saved in this repository, reports or upload payloads.

Private, local-only evidence:
`/srv/chromium-build/chromium-pen/observations/heap-cross-model.YVlMbc1J/`.
Raw device logs, packages and screenshots remain outside Git in the private
directory. None is sent to a diagnostics server by these offline test packages.

## Established Causes, Not Assumptions

The reconnected Y02-1 has neither Chromium's nor PStore's package directory.
Its persistent kernel console and firmware application logs establish two
separate events:

1. At 14:10:19 the system runs out of memory: free swap is **zero** out of
   524,284 KiB, with about 7 MiB free RAM. Weston faults in a file page and
   invokes the OOM killer; that does **not** by itself mean Weston leaked or
   caused all memory use. The selected victim is the MiniApp host (PID 288),
   not a GPU MMU exception. Its recorded resident anonymous memory is 142,452
   KiB, shared memory 218,496 KiB, and its task entry also has substantial swap.
   The host restarts afterward. The trace includes the browser and renderer,
   so browser load is part of the system pressure; it does not attribute all
   host or system memory to this project.
2. At 14:10:53-54 the system Home app's **AppWhitelistCleaner** fetches enabled
   whitelist configuration, explicitly selects Chromium and PStore by app ID,
   uninstalls both, and reports two removals. This is actual package deletion,
   not a missing desktop icon or browser GPU cleanup.
3. A full system reboot is recorded later. The retained kernel console ends in
   device shutdown callbacks followed by `reboot: Restarting system`, rather
   than a retained GPU panic trace. This narrows the observed path to an orderly
   restart, but does not identify who requested it or prove no earlier fault.
4. At 14:41:04-05 the cleaner explicitly removes a reinstalled PStore after
   another MiniApp initialization in the current kernel boot. **A full system
   reboot is not necessary: a host restart can trigger this policy.** The two
   observed cleaner runs are in different MiniApp processes; they do not prove
   periodic cleaning within one unchanged host process. The cause of the second
   host initialization is not established by the retained OOM trace.

The ordinary Y02 comparison has about 1 GiB configured swap; Y02-1 has about
512 MiB. Firmware versions, existing host memory and workloads differ, so this
is a measured capacity difference, not sole proof of a graphics speed deficit.
No swap or system VM settings are changed to manufacture a better result.

## Safety Boundary

Do not hide or rename the app to impersonate a whitelisted system application,
modify the Home package, disable the cleaner, rewrite its server configuration,
patch boot/DT/kernel, or set immutable bits on another application's directory.
Browser-side memory containment can reduce host OOM exposure; it cannot promise
to override independently scheduled firmware uninstall policy. Permanent
retention requires an authorized firmware/user policy exception. This remains
a separate unresolved platform constraint, not a claimed browser fix.

After preserving evidence, the admitted ordinary Chromium package and the
user-supplied PStore 1.2.4 archive are reinstalled only where their package
directories are absent. PStore ZIP paths and manifest file checksums are
checked. Its code and application identity are not altered. No app data or
unrelated package is deleted to restore them.

## Allocator Baseline Regression

All cases use the current-source admitted allocator package, ordinary SHA256
`66b9fc7769ff7f4e468141dd364025370cc1c515a3ed9d0e8f56779924b7abd7`.
Temporary capture package SHA256
`fce3f227954cdd0de71035e9452f96692dc38638d3f18b8740d572dea2ac7824`.
The package uses g29p1; no g13 rollback, manual KO insertion, exclusive modeset
or fabricated host input permission is used.

| Device | Route | Current observed scope |
| --- | --- | --- |
| Ordinary Y02 | Owned Mali bundle + independent heap | Dense-page and WebGL retained DRM pixels pass, 32/32 16 MiB native allocations succeed, ordinary GPU first frame and owned cleanup pass |
| Y02-1 | Borrowed system Mali + owned independent heap | Same pixel/allocation/first-frame checks pass; borrowed KMD stays loaded, owned heap and plane released |
| Y07 | System Mali + system heap | Dense-page and WebGL retained DRM pixels and ordinary GPU first frame pass; no independent heap loaded; original system modules/heap and owned cleanup verified |

Unlike the preceding Orange trial, **Y02-1 actually exercises recovery**:
1,060,864 bytes recover after one retry (12,082 us), and 16 MiB recovers after
two retries (62,948 us). Final counters show two recoveries, three retries and
zero failures. The longest complete native allocation ioctl is 66,717 us,
including work before recovery began; the 64 ms recovery deadline is not a
hard cap on a complete syscall. No new allocation warning or GPU fault occurs.

The isolated WebGL2 resource-streaming fixture makes 64 ordinary/instanced draws
per frame, changes UBOs and textures, orphans/recreates resources and uses the
normal swap/presentation path. Three 20-second Y02-1 windows submit 44.04,
43.76 and 44.19 fps; completed DRM commits in separate seven-second windows
measure 43.69, 43.38 and 44.18 fps, with P95 intervals about 33.65 ms. There is
no per-frame readback. GPU sampled frequency is 300 MHz (700 MHz max), CPU
1,416 MHz; no device frequency is forced. This is **not Poki gameplay FPS** or
proof of physical scan timing. Final same-binary comparisons are below.

## Session Memory Containment

The platform supervisor now samples standard `/proc/meminfo` at most twice a
second, outside Chromium's UI/input/rendering threads. This is last-resort
termination policy, **not** a second cache/GC voter, a smaller JS heap, reduced
resolution, extra swap, or a claim of improved game FPS. Existing Chromium JIT,
site isolation, GPU/codec and memory policies remain unchanged.

- RAM available below 48 MiB **and** swap free below 64 MiB, continuously for
  two seconds, requests an orderly stop of this owned session. Below 24 MiB
  with the same swap condition stops immediately. Missing, malformed, stale or
  backwards samples cannot fabricate zero memory or a sustained condition.
- One latched decision per session: no restart, reload or CPU fallback loop.
  The existing control channel saves/drains the browser, then retires Weston,
  capture routes, planes and owned modules. Explicit save or cleanup failures
  retain their real error code instead of being overwritten with a benign stop.
- The supervisor raises **only its unreaped browser child's** `oom_score_adj`
  to at least 800, never lowers a higher existing value, and never sets negative
  scores on MiniApp or other applications. This is an OOM victim preference,
  not a guarantee against all possible kernel/global memory failures. If writing
  that interface is unavailable it is logged; the emergency reader still runs.
- Successful controlled pressure termination produces `memory_pressure` / 137
  with the real shutdown result. The MiniApp shell displays a memory-specific
  message rather than silently reopening the game. The special 72/73/74/75
  restart/exit semantics are unchanged.

Normal and ASan/UBSan tests run the production reader/state and real child
priority writes. A link-time-only meminfo fixture exercises the **whole real
supervisor**: sustained/immediate pressure, ample swap, unknown samples, control
drain, terminal latch, no fallback/restart and save failure. No fixture switch
exists in production. One initial candidate incorrectly overwrote save error
76 with memory stop 137; the new failing test caught it and the final candidate
preserves the error. The existing session-lifetime test's outdated ready marker
was updated to the current session/generation/PID presentation receipt and waits
for the supervisor's actual promotion before asserting readiness; no production
readiness gate was relaxed.

## Final Same-Package Qualification

The engine, GPU driver, allocator KO, JSAPI and graphics platform are unchanged;
the affected supervisor and MiniApp status text are rebuilt. Engine/source,
patch/overlay, AArch64, glibc 2.31 provider, dependency, licensing, corresponding
source and content-bound launch checks pass. No Ninja or engine rebuild is run.

| Artifact | SHA256 |
| --- | --- |
| Final ordinary AMR | `e7a362774651fdf0ad50415d6455ca929f1159c3409c5c85581cb871478befde` |
| Final temporary capture AMR | `f4adb936fdc5a909bbea3302034038260ff983f9a01df4952558a4aa1c7b09da` |

Final device records are under the private root's `final-validation/`. Packages
are in `/home/ls-jl/.cache/chromium-ydp-trials/heap-cross-model.YVlMbc1J-final/`;
the explicit scratch/output path avoids exhausting the build filesystem reserve,
without weakening the reserve checks or moving any SDK/upstream input.

| Device | Dense / WebGL retained DRM pixels | Ordinary GPU first frame | Ownership and cleanup |
| --- | --- | --- | --- |
| Y02 | Pass / pass | Pass, g29 | Owned KMD bundle and heap released; plane 75 free |
| Y02-1 | Pass / pass | Pass, g29 | System KMD retained; owned heap released; plane 75 free |
| Y07 | Pass / pass | Pass, g29 | System KMD/heap retained; no owned heap insertion; plane 75 free |

All three preserve original boot and MiniApp identities/module sets, restore
screen state, remove only the new test Profile/tools and leave the ordinary
package installed. Mali maps appear only in GPU/Weston, not other browser
processes. The running browser's actual OOM adjustment is 800 on each. No new
allocation warning, GPU fault, Oops or host restart is observed in these windows.

Final Y02 and Y02-1 each complete three identical 20-second resource-streaming
windows with the **same final AMR and engine**, without readback in the timing
window or frequency overrides:

| Device | DRM commit rates (fps) | DRM interval P95 (ms) | CPU / sampled GPU / maximum GPU |
| --- | --- | --- | --- |
| Y02 | 39.50 / 40.43 / 40.41 | 33.68 / 33.68 / 33.72 | 1,416 MHz / 300 MHz / 700 MHz |
| Y02-1 | 42.71 / 42.99 / 43.28 | 33.67 / 33.67 / 33.65 | 1,416 MHz / 300 MHz / 700 MHz |

This workload does **not** show a general Y02-1 GPU throughput deficit. It is
not a claim of equal memory headroom, all-game performance, physical scan timing
or completed Poki gameplay. Initial host states differ; the framework
`memoryApp` diagnostic unexpectedly also invokes one host allocator trim on
Y02-1. That side effect is recorded, not treated as read-only or credited as
browser memory savings. No repeated trim policy is added.

## Actual Game Entry And Memory Window

An initial 100-second public Poki load remained on the cover, with no Play
control invoked and no game iframe. It does not qualify gameplay or game-load
memory behavior. The next screenshot-grounded cover-click attempt begins real
loading, but the test actor's separate 96 MiB RAM floor stops it at about 28 s:
MemAvailable is 77,608 KiB, while **268,796 KiB swap is still free**. That is a
protective test interruption, not a crash or proof that no useful memory remains.

A final bounded attempt keeps production memory containment active, adds
birth-checked process PSS/SwapPss/ticks/fault sampling, and uses combined RAM/swap
headroom for its separate emergency floor. It does not allocate artificial
pressure or change swap. It completes approximately **100 s including load**;
the 75 s browser screenshot shows the actual 3D runner scene. The host and boot
remain unchanged, the game is exited, and the final ordinary package presents
again and releases owned resources. No allocation warning, GPU fault, OOM kill
or new application removal is observed in that window.

The same-window resource summary records:

- Sampled Browser/renderer/utility/zygote/Weston/supervisor group peak
  **PSS 350,092 KiB + SwapPss 232,877 KiB = 582,969 KiB**, about 569 MiB. The
  independent GPU owner is outside that observer's group; driver/kernel memory
  is not inferred from anonymous mappings or added again to the PSS total.
- At that sample the MiniApp host separately has PSS 228,023 KiB and SwapPss
  124,268 KiB. These are concurrent sample-window observations, not the sum of
  unrelated maximum values.
- Minimum sampled MemAvailable is 74,504 KiB; minimum free swap is **2,904 KiB**.
  These independent minima are not claimed to occur simultaneously. Memory
  pressure is real even though this run does not repeat the previous host OOM.
- GPU reaches **700 MHz**, with sampled utilisation up to **93%**; the sampled
  process group reaches about **242% of one CPU core**. This is not evidence of
  a CPU renderer or a GPU permanently stuck at its idle 300 MHz clock.

The observer is diagnostic, with process sampling overhead, and does not prove a
continuous active gameplay phase or calibrated Poki FPS. No gameplay frame-rate
improvement is claimed. The extra local WebGL2 correctness case passes 8 frames,
512 draws, 1,782,144 checked pixels and one context restore, then checks the final
shader cells in the **retained DRM framebuffer**. Its slow per-pixel readback
timing is correctness-only, never a performance result. The post-game native
allocation stress is deliberately skipped for insufficient headroom; the 32/32
allocation qualification comes from the separate primary trials above.

All three final installations independently pass the 1,014-file runtime SHA256,
JSAPI code/data/symbol binding, no-browser-process, free-plane and removed-test-
Profile checks. Installer SONAME/RUNPATH rewrites are validated, not ignored.

## Game-Time Clock And Frame Attribution

The apparent low-DDR lead is **rejected by live observation**. At rest/sleep DMC
reports `userspace` at 324 MHz. During the game, on both Y02 variants, firmware
automatically selects `performance`; devfreq current/target and the SCMI debug
clock readback all report **1272 MHz**. The ordinary Y02 additionally records
CPU 1416 MHz, four online cores and about 50 C at the end of its window. The
firmware `freq_adj` script has a Y02-1 low-battery branch, but the observed pens
report full battery and no super-power-save marker. No clock, governor, voltage,
thermal setting or power-save flag is written, and no QoS module is added.

Separate seven-second diagnostic traces, with process/PSS sampling suppressed
during the trace and screenshots taken afterward, show:

| Loaded tutorial-scene sample | Completed commit rate | Interval P95 | Longest interval |
| --- | --- | --- | --- |
| Y02-1 | 18.30 fps | 67.28 ms | 1427.54 ms |
| Y02 | 17.57 fps | 100.87 ms | 974.55 ms |

These mixed/tutorial windows are **not qualified active-run performance
comparisons**. They do not show a large Y02-1-specific degradation. In the
longest Y02-1 interval, about 1424 ms precedes the next recorded repaint; its
native render/fence/atomic path is only a few milliseconds. Across that trace,
native render max is 6.36 ms, fence wait max 0.172 ms and atomic max 22.68 ms.
The corresponding Y02 maxima are 6.31, 0.262 and 17.12 ms. The trace timestamp
`client_ns` is taken in Weston's client-commit callback, **not inside Chromium**;
the unaccounted gap cannot alone distinguish late client submission, delayed
compositor event dispatch or intentional game/tutorial inactivity. No blind
fence, barrier or DRM timing change is justified by that gap.

An additional bounded read-only probe selects the game's **unique default-world
execution context** within the page's Renderer. Looking only for separate OOPIF
targets missed this context; no site isolation setting is changed to find it.
The observed PlayCanvas engine counter initially reports 2-8 fps during load,
then 20-26 fps, reaching **31 fps at about 92 and 98 seconds**. Canvas dimensions
are 936x280 and the page remains visible. This is engine-reported rendering in
a tutorial observation, not a proved continuous active run or an FPS improvement
caused by memory containment. No game state or website implementation is patched.

Both additional clock/context cases restore the ordinary package, retain their
original host/boot/system modules, release plane 75 and owned heap/KMD resources,
and record no new allocation warning, GPU fault or OOM kill. Current evidence
therefore rules out an obvious g13/CPU downgrade or idle-clock lock as the cause
of a supposed large variant-specific throughput deficit. The independently
proven host OOM/firmware uninstall chain remains the concrete destructive fault
addressed by this batch's containment and reporting.

## Bounded Gameplay Actor And Real Emergency Stop

Additional attempts use the same final package and a separately fingerprinted,
bounded diagnostic actor. They are not additional driver-admission requirements.
One attempt loses a default-world context during navigation; another incorrectly
checks PlayCanvas `enabledInHierarchy`, which is absent in this game build.
Those are observer failures, not GPU faults or gameplay passes. The latter is
stopped early, with the normal package and original device state restored. The
actor is corrected to check the live entity ancestry, matching the existing
sampler; no game implementation, resource or state is changed.

In `final-validation/device-MFB0500010603813-rphase4`, the fresh-profile load
remains on the loading screen and exhausts swap. **Production** memory safety
then trips at MemAvailable **27,544 KiB**, SwapFree **0**, generation 1. This is
not a fault-injected meminfo value, artificial allocation stress, diagnostic
runtime expiry or the actor choosing to stop. The retained supervisor log shows:

- The browser receives orderly host shutdown and acknowledges its database
  barrier and storage callbacks.
- Process exit exceeds the existing grace period. The supervisor escalates
  termination of its owned browser child; it must not be described as an entirely
  graceful shutdown or proof that every renderer completes its normal exit.
- Browser, compositor and GPU owner are retired; the owned independent heap
  is released. The generation-completion record has `released=1`; the final
  receipt is `memory_pressure`, code **137**, with `shutdown=timeout` and
  `everReady=true`.
- An immediate readback after containment has MemAvailable 539,408 KiB and
  SwapFree 260,020 KiB. These are recovery readbacks, not a measured game memory
  optimisation or an estimate of which process owned all recovered memory.
- Kernel boot and the MiniApp host remain unchanged; both Chromium and PStore
  package directories still exist. Final ordinary-package restoration and
  post-trial checks are recorded separately.

The ordinary-package restart after this pressure event presents through g29;
its allocator records one recovery with one retry and zero failures. All three
devices subsequently pass `final-validation/final-phase-checks/`: each installed
runtime's 1,014 payload hashes and JSAPI binding match the final ordinary AMR,
no browser processes remain, plane 75 is free and the new test Profile is gone.
The independent `physical-emergency-verification.json` checks the production
termination record against the same session and confirms retained Chromium
1.0.13/PStore 1.2.4, unchanged host/boot and no new OOM kill or GPU fault.

The actor sees its CDP socket close and correctly marks its gameplay attempt
failed; it does not turn this into a qualified active-run FPS result. This
provides physical evidence for emergency containment, **not** evidence that the
cold-load memory demand has been reduced or Poki can now always finish loading.
No new gameplay/synchronisation/driver performance change is justified by a
window which never reaches a verified active game phase.

## MemoryInfra And Host Mapping Attribution

Private cases `device-MFB0500010603813-rinfra2` and
`device-MEA2300009007113-rinfra2` use the same final ordinary/capture package,
with non-deterministic allocator dumps. No forced GC, response bodies, texture
contents, clock changes or artificial allocation pressure are used. An initial
detailed trace reports lost events and is rejected; it also never clicks the
cover because of the site's `/en/` to `/zh/` redirect. That attempt is not used
for game attribution. The corrected actor accepts only the inspected public
title in those two language paths, clicks its cover normally, and uses at most
two light snapshots in a 16 MiB trace buffer. It still rejects event loss.

The Y02-1 trace exports 2,161,165 bytes without reported loss. At approximately
37 seconds, the public page has one game iframe and a 936x280 viewport. The
birth-checked Renderer has approximately 191.4 MiB PSS immediately before the
dump. Selected allocation counters are:

| Reported Renderer category | MiB | Interpretation |
| --- | ---: | --- |
| V8 main heap | 28.26 | Not the whole Renderer footprint |
| V8 worker heap | 1.63 | Separate isolate accounting |
| malloc size / allocated objects | 57.14 / 45.81 | Nested allocator accounting, not two independent allocations |
| Parkable original source | 11.50 | Original source size, not additive to malloc or PSS |
| Web resource cache | 6.48 | Not all discardable or guaranteed reclaimable |
| GPU mapped-memory pool | 10.00 | Includes an 8 MiB chunk reported completely free at this snapshot |
| GPU transfer buffers | about 32.25 | One nearly 16 MiB buffer reports fully free; another has pending/used space |

Counters contain suballocation/shared ownership relationships and must **not**
be added together as a new PSS total. Light snapshots do not prove every live
object's allocation stack, all Wasm backing-store ownership or peak-game usage.
The transfer/mapped pool metadata identifies a targeted future reclamation
experiment, not permission to release stale addresses, pending GPU work, active
frames or foreign allocations. Reclamation must execute through the live owning
context, its lock/sequence and existing token-based release rules. No such new
policy is silently enabled by this investigation.

The subsequent disabled source candidate, its real production-logic regressions
and the remaining engine/runtime A/B gates are tracked separately in
[GPU upload reclamation status](GPU_UPLOAD_RECLAMATION_STATUS.md). Passing those
host regressions does not change the installed three-device acceptance above.

The same actor on ordinary Y02 reaches the game iframe, but MemAvailable is
89,568 KiB at the loading snapshot, so it skips the expensive second dump under
the same 96 MiB diagnostic floor. SwapFree is still 717,820 KiB. This is neither
a failed GPU nor a matched allocator/phase performance comparison; real-site
loading advances differently between runs. Both cases restore the ordinary
g29 package, preserve host/boot/module sets, release owned resources, and record
no new allocation warning, GPU fault or OOM kill.

Read-only host `smaps` accounting supplies another concrete background cost:
**both pens** have 44 mappings of `/dev/dri/card1`, totalling 212,492 KiB PSS
(about 207.5 MiB), with zero SwapPss for those mappings while browsers are
stopped. Y02-1 sysfs identifies card1's driver as **RKNPU**, whereas card0 is
rockchip-drm. This fixed host/NPU footprint is not browser scanout memory or
proof of a Chromium leak. Do not free those mappings, reset NPU, modify another
app or invoke firmware allocator trim to manufacture browser memory savings.
Metadata does not identify which model or higher-level feature owns them.

## Post-Trial Firmware Removal Recurrence

The completed independent checks still find both applications at 16:57. Later,
without a kernel reboot, the host reinitializes at 16:58:41 and system Home's
`AppWhitelistCleaner` explicitly removes Chromium and PStore at 16:59:14. This
precedes the upload-reclamation device trials. The raw evidence remains local
under the upload experiment's `uninstall-recurrence/` directory, not in Git or
the upload service. Both missing user-authorized packages are restored without
overwriting an existing application/data directory.

The cause of this additional host exit is **unknown**, not another proved OOM.
Read-only inspection finds the firmware's `runDictPen` wrapper clears dmesg
before starting MiniApp, deletes old standard-output logs, and disables core
dumps in the current configuration. Thus absence of a new OOM/GPU-fault line
afterward is not negative proof of the previous process's failure mode. Do not
enable credential-bearing core dumps, alter the wrapper, or patch the whitelist
to conceal this evidence gap. The wrapper also has separate crash-loop and
filesystem-error reboot paths; their existence does not prove either caused
the earlier full restart.

The new same-engine upload work is described in
[GPU upload reclamation status](GPU_UPLOAD_RECLAMATION_STATUS.md). Its ordinary
configuration retains emergency containment and leaves reclamation disabled.
Injected cache retirement alone is not a solution to the firmware's independent
uninstall policy or a measured reduction of the game's cold-load peak.
The final current-engine ordinary package, SHA256
`db3416acaa374da40f023d2e3a316567df1924aa6cde95ca77ded445a34c6143`,
passes focused GPU/WebGL/cleanup checks on Y02, Y02-1 and Y07. Each has 1,015
installed runtime hashes and its JSAPI binding verified; the experimental
setting is absent, no browser process remains and plane 75 is released. This
extends the earlier allocator evidence without repeating artificial allocator
exhaustion or claiming full-game FPS, real glibc 2.31 firmware, a new release,
or a fix to the vendor whitelist.

## Remaining Limits

- Common cold-load stalls, tutorial pacing and long-run active gameplay remain
  separate performance work. Obtain phase-qualified windows before changing
  JIT/compiler, cache, synchronization or rendering policy; do not equate general
  WebGL throughput or tutorial frames with proved full-game performance.
- Do not artificially exhaust RAM/swap to provoke a global OOM. The earlier
  100-second load did not trigger the native guard; the later natural cold-load
  case above does. One observed containment is not a guarantee against every
  sudden allocation burst, kernel failure or unrelated host restart.
- Where automatic real-game execution is unreliable, retain deterministic local
  workload results as such; do not label a loading screen as successful gameplay.
- Firmware whitelist retention remains unresolved without an authorized policy
  exception. This browser change cannot prevent that independent system action.

## Launcher Whitelist Decision Investigation (2026-11-29)

This follow-up is read-only on the devices. It does not modify the factory Home
archive, registration flags, policy responses, networking, firmware or installed
applications. The pending, unrelated inertia changes remain separate.

### Newly Established Firmware Difference

Both verified pens register factory Home ID `8080222437664451`, but their
installed preset archives report different versions:

| Device | Factory Home version | Preset JavaScript observation |
| --- | --- | --- |
| Ordinary Y02 | `2.9.10` | A scan of all preset `*.js.bin` entries finds no `AppWhitelistCleaner`, `cleanUnofficialApps` or `appWhitelist` atoms |
| Y02-1 | `2.33.0` | `indexPage-93f7cf6e.js.bin` contains the actual cleaner |

The Y02-1 Home archive SHA256 is
`755d7c6eaa10d001e9f072d4374fcca177484bccbbda4c1c4a5a025803e89f45`.
These observations concern these two firmware builds, not every Y02 batch or
every possible native firmware cleanup mechanism. Do not copy the complete
older Home onto a newer firmware as a compatibility fix.

The relevant module was inspected locally using the matching SDK-era QuickJS
2020-07-05 bytecode reader/disassembler. The inspection only reads objects; it
does not evaluate the module or resolve its imports. Vendor bytecode, complete
disassembly and device logs are not included in this repository.

### Actual Deletion Decision

The callback for `httpGetOvermindConfig({key: 'appWhitelist'}, callback)`:

1. Returns without removal when `response.code !== 0`.
2. Returns when `response.data.value` is absent or its `enabled` value is false.
3. Returns when `allowedApps` is absent/empty.
4. Builds a Set from `allowedApps` and enumerates `pm.getInstalledPackages()`.
5. Skips packages when `flag & 1`, `flag & 2`, or an exact appId Set match is
   true; otherwise calls `pm.removePackage(appid, callback)`.

The previous concrete removal records show Chromium and PStore with flag
`16384`, which satisfies neither bit exemption. Chromium's stable application
ID is `8001237796221269`; the observed PStore ID is `8001782559140681`.
The callback contains no Chromium memory, GPU, kernel-boot or display check,
nor a separate user-retention list. Changing a browser GPU admission whitelist
cannot affect this decision. Do not invent meanings for the two flag bits or
grant them to third-party applications without a supported installer policy.

`dataLoadOnMounted` schedules the cleaner callback with a 30,000 ms timeout.
There are separate call sites for the normal/secondary-startup initialization
paths; host reinitialization is enough to re-enter this workflow. The inspected
cleaner does not implement its own retry/cache fallback, but the native
Overmind provider's cache behavior is not established. Consequently, offline
startup or waiting 30 seconds is not qualified as a reliable protection scheme.

The Home manifest has `props.supportUnInstall=false`. This alone is not a
browser solution: the cleaner decision above does not read that property, and
this inspection does not establish that putting it in a third-party manifest
changes native uninstall authority. No supported user-retention interface was
identified by this bounded inspection; this is not proof that none exists in
all firmware components.

### Remediation Choices And Admission

- **Policy-owner exception:** add the stable real application IDs to the
  authoritative `allowedApps` configuration, or provide an authorized
  device/developer policy exception. This directly satisfies the existing
  decision and covers future application versions without masquerading as a
  factory app. The browser project does not possess authority to update that
  service. A remotely fetched default response would not by itself prove the
  policy effective for a specific device.
- **Explicitly authorized local Home retention adapter:** if a device-side
  solution is chosen, place a user-controlled retain-list check at the cleaner's
  deletion decision, limited to selected real IDs. Keep normal user-requested
  uninstall available, preserve the original policy for other apps, and do not
  replace the global package manager or mark these apps as system apps. This is
  a feasible design target, **not an implemented or device-qualified patch**.
  It requires separate authorization to adapt the system Home component and
  evidence that its package validation, extraction/cache and restoration path
  work on this exact firmware. The earlier trial's no-Home-modification boundary
  remains in force until that authorization is given. No kernel/boot/device-tree
  change is required by this design.
- **Browser containment remains secondary:** keep the existing memory guard to
  reduce host OOM exposure and preserve recoverable user data. This cannot
  prevent cleanup after an unrelated host restart and is not retention proof.

For a local adapter, first run the actual policy decision against failed,
disabled, empty, protected-flag, allowed-ID and unlisted-ID cases. Then use a
disposable owned test application before risking real browser/store data; check
normal and secondary Home initialization, online/offline behavior, restoration
and manual uninstall. Do not deliberately cause OOM, enable automatic
reinstallation, block the entire vendor domain, set immutable package files,
reuse another app's ID or copy a foreign Home version as a shortcut.

This follow-up supplies the intervention point and its boundaries. It does not
claim that Y02-1 application retention is already fixed.

### Alphabetic Application IDs

The inspected Home 2.33.0 cleaner does not parse application IDs as numbers,
check decimal digits, or skip nonnumeric IDs. It inserts `allowedApps` values
into a JavaScript Set and calls `has(package.appid)` directly. Therefore an
installed string ID containing letters remains subject to the same decision:
an exact allowed string is retained; an unlisted string is removed unless a
flag exemption applies. Matching is case- and type-sensitive; a number is not
equal to a string containing the same digits. Changing Chromium to an
alphabetic ID would not bypass this client-side cleanup condition.

This is bytecode/control-flow evidence, with a host JavaScript Set type check,
not a device installation experiment. It does not establish whether the native
installer, navigation/registry layer or remote policy publishing service accepts
alphabetic IDs. The Chromium package/update/session contracts retain the existing
numeric application identity. No alternate-ID application is installed and no
server policy is changed to test this observation.
