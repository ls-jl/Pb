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
