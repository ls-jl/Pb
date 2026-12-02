# Poki Menu and Audio Follow-Up

## Scope

On 2026-12-02 the user distinguished three cases: Y02-1 becomes slow after a
collision returns Talking Tom Gold Run to its menu, ordinary Y02 does not show
that slowdown, and Y01 has variable perceived loudness. The user subsequently
reported ordinary Y02 losing sound after playing windowed for a while and then
entering fullscreen. Gameplay itself can remain smooth.

The current branch remains `feat/branding-launch`, version 1.1.2 and the
application identity/data paths are unchanged. This is not release acceptance.

## Read-Only Evidence

The first Y02-1 scene had exhausted its 512 MiB swap, approximately 39 MiB
MemAvailable, and a renderer around 435 MiB PSS plus SwapPss. Both the renderer
and GPU process were observed waiting in filemap faults. The subsequent process
exit coincided with the user's report of screen sleep; it is not classified as
an OOM crash from that observation alone.

A second user-labelled menu scene was less slow. A 42-second bounded collector
received 21 samples without errors and did not refresh, navigate or inject
touch. Over the first 40 seconds the same renderer's major-fault counter rose
by 176, CPU time by 4,795 clock ticks, and PSS plus SwapPss from approximately
421 MiB to 430 MiB. GPU frequency samples included 400 and 500 MHz. These are
resource observations, not physical FPS or a gameplay/menu controlled A/B.

Ordinary Y02 has 1 GiB configured swap whereas Y02-1 has 512 MiB; both report
about 1 GiB RAM. Their system unevictable-memory totals also differ. No swap,
kernel, driver, mixer control or game content was changed. The measured Y01
mixer volume/path remained unchanged during the short sample. Ordinary Y02's
PCM was closed at the reported silent scene, which does not by itself prove
whether the source, routing or device stopped first.

Raw private evidence is outside Git under
`/srv/Pb-build/Pb/observations/poki-audio-20261202`. Screen keep pulses use the
existing `hal-screen keep` interface and are bounded to the current session.

## Source Corrections

1. The pressure evaluator voted normal after hysteresis but did not notify
   listeners of recovery, leaving their previous pressure budgets in effect.
   Recovery now passes through the same voter/aggregator; another source's
   pressure remains effective. Constant critical samples do not create a loop.
2. The renderer cache bridge omitted the existing Skia and allocator reclaimer
   consumers. They now receive standard owner-controlled cache reclamation.
   This does not add V8 GC, change heap limits or enable the unused-upload trial.
3. A local PCM playback failure left the route unavailable with no automatic
   retry. A late successful reply could also mark that failed generation ready.
   Failure now invalidates the old generation. Speaker recovery is limited to
   three delayed attempts (250/1000/3000 ms), with current-generation and
   foreground checks; polling cannot bypass the delay or exhausted budget.
   User mute and Bluetooth loss protection never auto-unmute or auto-play.
4. Route results, playback failure, service loss and explicit application gain
   changes gain fixed-category logs without source samples, URL or Bluetooth
   address. They are event logs, not per-audio-buffer logging.

## Validation and Remaining Work

Production policy/sample and consumer-selection functions are extracted from
the actual replayed patch series and run with ASan/UBSan boundary fixtures.
Actual native route state and patched ALSA writer/guard tests cover retry
exhaustion, late replies, cover/return, user mute and protected Bluetooth loss.

These corrections are confirmed code defects; they are not proof that every
reported symptom has the same cause. No physical before/after game result,
fullscreen audio recovery or loudness comparison has yet accepted this candidate.
Y01's firmware default also contains an effects stage; its presence alone is
not a diagnosis, and the fix does not bypass it or alter global mixer settings.
No new package/install, main merge, push or release follows from source tests.

## Candidate Build

The engine-only build completed after `fac5c3a`. The first attempt exposed a
Chromium unsafe-buffer diagnostic in the new retry-delay table; it was fixed
with bounds-checked `std::array` access rather than disabling the diagnostic.
All 85 engine patches and both pinned dependency patch series replayed; the
production dependency gate passed. The completed engine receipt matches actual
source/overlay and output hashes. All three executables are AArch64 and their
versioned imports/dependency providers pass the Bullseye glibc 2.31 comparison.

Engine SHA256:
`4e7fabf67fd801d2f66095acbd25a210e353a273d8d92928da910ab8d9024cf9`.
Private build and validation receipts are under
`/srv/Pb-build/Pb/builds/pb-1.1.2-20261202`.
This is not an assembled AMR and was not installed on any device. In particular,
the less-slow second menu observation was still running the old package, not
this candidate. Game/menu and fullscreen-audio hardware A/B remain pending;
the reported Y01 loudness fluctuation is not claimed resolved.

## Packaged Three-Pen Retest

The subsequent explicitly requested trial built and data-preservingly installed
one ordinary `1.1.2` package on Y01, ordinary Y02 and Y02-1. Y07 was not operated.
The application identity remains `8001237796221269`; the installed name is
`元素周期表Pro`. No version bump, release, push or main merge occurred.

Final AMR:
`/home/ls-jl/.cache/Pb-trials/pb-1.1.2-20261202/miniapp-dns_p_5x/8001237796221269.1_1_2.amr`

AMR SHA256:
`69d6b6982825f6e01412abc79552384ce322f25d4404839b7d57e34fd53d4e78`.
Engine SHA256:
`0e3c13be529907dea721e2b0beccdf71a508e19f687804d9e9c35cb593d0f664`.

| Device | GPU and game evidence | Focused result |
| --- | --- | --- |
| Y01 | Native GPU presentation, Poki running/menu/result images; owned kernel path; scoped process maps passed | Menu and run-to-result audio samples stayed RUNNING; no route/gain change observed. Physical loudness variation remains unconfirmed. |
| Ordinary Y02 | Native GPU presentation and actual Poki gameplay/result images; owned kernel path | Controlled WebAudio and real fullscreen transitions passed clock/RMS checks. The user confirmed audible sound and continuity entering/leaving fullscreen. This does not accept every long-running Poki transition. |
| Y02-1 | Native GPU presentation, Poki result and post-collision menu images; borrowed system kernel path | One 60-second quiet menu window completed. Memory pressure persists; the menu slowdown is not declared solved. |

The final Y02-1 menu window used stat/meminfo/PCM polling, with smaps only at
its boundaries. It collected 26 samples over about 59 seconds, renderer major
faults increased by 352, minimum MemAvailable was about 99 MiB, SwapFree reached
zero, and final owned-group PSS plus SwapPss was about 576.7 MiB. A GPU sample
showed 700 MHz. All 26 PCM snapshots were RUNNING. These are not physical FPS,
latency or a matched old/new performance comparison. Earlier detailed sampling
produced far more faults and cannot be treated as a repair-benefit baseline.

Y01's original Master Playback Volume was `0,0`. The system control-center UI
temporarily set `30,30`, which remained unchanged through the checks, then
restored `0,0`. Its menu window had 25 RUNNING PCM samples; a separate 30-second
run-to-result window had 13. Do not classify that mixed window as uninterrupted
gameplay. The pending listening question does not count as a physical-loudness
pass. Y01 is intentionally back at its original system mute setting.

One XRUN was seen and recovered during detailed ordinary-Y02 sampling. Smaps
and control polling can interfere with the measured work; this is not a proven
cause of the reported real-world loudness fluctuation. The later user-operated
fullscreen listening check was separate from that detailed sampler.

### Incidental Corrections Found During Packaging

- The new periodic table initially emitted unresolved CommonJS `require()`
  calls for its images. Falcon reported a ReferenceError and displayed black.
  ES asset imports now go through the actual native image plugins; the new
  regression executes all 118 bundled paths without CommonJS globals. The
  corrected table and five-Pb entry worked on all three pens.
- New fixed audio route/recovery events were missing from the bounded journal.
  The producer whitelist now retains their numeric/fixed-label fields, rejects
  console/sensitive text, and preserves canonical events through repeated
  sanitization. The production log/consent tests run under ASan/UBSan.
- A local test page closed its AudioContext after its bounded test interval
  and initially could not restart it. This caused the user's first silent
  Start-sound attempt. The page now recreates a closed context and reports zero
  rather than stale analyser data when stopped. After refresh, the user heard
  the tone and confirmed fullscreen continuity. This was a fixture correction,
  not evidence of a browser audio repair.

The Pb-root GPU source kit, helper and independent allocator were rebuilt from
their existing inputs. All four KO hashes reproduced byte-for-byte; only the
new source/receipt pins changed. Direct MPP, encoder, platform and JSAPI inputs
were regenerated rather than editing old receipts. Runtime checks covered 87
ELFs, current-source launch binding and actual glibc 2.31 dependency providers.
The pens themselves are not evidence of a glibc 2.31 firmware trial.

Focused pressure, audio-route/ALSA, log-store, native-asset, GPU ownership/reset
and allocator checks passed their exercised cases. Skipped host test cases are
not hardware acceptance. This was not the full npm/release regression suite.

### Cleanup and Remaining Work

Installation receipts confirmed unchanged data-file hashes before application
launch. Normal browsing during tests can update history, cookies and game state;
no Profile, Cookie or original tab was cleared. The ordinary-Y02 temporary
fixture tab was removed, leaving its original 11 tabs.

Final readback confirmed the same runtime and engine hashes on all three pens,
no owned browser/compositor/diagnostic processes, plane 75 detached with FB zero,
GPU module names restored to each pen's pre-trial set, unchanged MiniApp identity
and boot ID, and removal of this trial's tools. Borrowed system modules were not
unloaded. Keep-awake pulses were session-bound and removed; no power policy,
kernel, boot, device tree, swap or global audio configuration was changed.
The local fixture server and one interrupted-build token directory were removed.

Raw evidence and detailed scope/cleanup receipts remain outside Git under
`/srv/Pb-build/Pb/builds/pb-1.1.2-20261202`. Superseded expanded candidate payloads
were pruned only after equality with their retained AMRs. One superseded runtime
was moved byte-identically to an explicitly indexed archive on the other disk;
it is not a production fallback. All original AMRs, source and test records
remain available.

Remaining: a quiet matched baseline/candidate performance comparison for the
Y02-1 menu, physical frame-time evidence, the specific sustained windowed-to-
fullscreen Poki audio sequence, and confirmation of Y01's perceived loudness
variation. No claim that all three reported symptoms are fixed follows from
these checks.
