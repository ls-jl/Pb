# Chromium Touch Response

## Change

2026-10-31: the native supervisor passes Chromium's existing
`--touch-slop-distance=8` switch. Aura's desktop Linux default is 15px; the
smaller touchscreen threshold starts short drags sooner. It applies to the
browser's native gesture handling, not kernel sensitivity or evdev coordinates.
Device scale remains 1. No engine rebuild, JS scrolling, fabricated input,
refresh-rate change or GPU fallback is introduced.

The only changed runtime payload is browser-supervisor, plus its source-bound
manifest. The Chromium/ANGLE, Weston, Mali and MPP bytes are unchanged from the
Poki rendering fix. UI/data/rotation/IME protocols are unchanged.

## Evidence

The original Y02 trace shows normal decoded DOWN-to-Weston-notify latency of
about 5ms, with a 13.4ms maximum in six samples. Full gate checks have 5.0ms P50
and 6.1ms P95; the transparent-plane pixel scan accounts for most of that cost.
Ordinary single-finger input already passes speculatively: there is no mandatory
160ms wait for a second finger. Do not remove the toolbar gesture or weaken
foreground/visibility checks to address this short-drag symptom.

Physical configured-device injection uses a 120ms, eight-step stroke on an
owned local page with passive listeners. Measurements below start at the DOM
touchstart timestamp and end at its first scroll event. They are not optical
input-to-presentation latency. Gate profiling is enabled on both sides.

| Device / stroke | Original median | 8px median | Samples per side |
| --- | ---: | ---: | ---: |
| Y02 /32px | 155.8ms | 104.8ms | 6 |
| Y02 /64px | 89.8ms | 68.0ms | 6 |
| Y02 /200px | 53.6ms | 37.8ms | 6 |
| Y07 /32px | 160.6ms | 137.9ms | 2 |
| Y07 /64px | 100.9ms | 79.1ms | 2 |
| Y07 /200px | 62.6ms | 43.9ms | 2 |

Y02 has three alternating configuration rounds; Y07 is a shorter second-SKU
screen, not equivalent statistical coverage. The page, duration, coordinates
and listener behavior are unchanged. All raw samples, including cold first
touches, are retained; no source-event timestamps are shifted in analysis.
This batch measures portrait layouts: Y02 rotate90 (280x936), Y07 native
(568x1210). It is not a new four-direction performance matrix.

Both installed candidates also pass trusted button clicks with 0/4/4px jitter
and zero page scrolling. Two physical double-finger-triple-tap trains yield
exactly two toolbar toggles, restoring the original viewport height:
Y02 856->936->856, Y07 1130->1210->1130.

## Regression Boundaries

- Actual supervisor tests record child argv under ASan/UBSan and require exactly
  one 8px switch, including controlled restarts and GPU/CPU startup paths.
- touch_latency_test.py compiles the production gesture/admission code and
  checks clean short drags, burst input, complete DOWN/UP lifetimes, ordered
  replay, cancellation and staggered/simultaneous triple taps under ASan/UBSan.
- A seeded 50ms admission/replay offset can persist during continuous queued
  contacts. That is a separately documented pacing tradeoff, not a device
  measurement or a fixed delay on normal touches. This batch does not compress
  replay timestamps or shorten inter-contact gaps to hide it.
- System-edge arbitration, control-center/IME visibility checks, permission
  generations, multi-touch decoding and native triple-tap limits are intact.
- Chromium's click/drag and pinch slop follow its standard switch. Movement
  beyond 8px can become a drag instead of a click; do not lower this further
  without jitter, text-selection and pinch regression evidence.
- Heavy-page main-thread work and frame presentation still affect responsiveness;
  this does not establish that every source of touch latency is solved.
- Full npm test passes in the managed host run (exit0), including ASan/UBSan
  fixtures, source, runtime, ABI and package checks. npm run check exits0 but
  retains the pre-existing cnpm installation recommendation.

## Delivery And Rollback

- Runtime: pen-m150-e6fc82ad5800-ce14d3ea684e1243.
- AMR SHA256: 588b3f72cdcc5809d6ca9ad66f133dea9fa703a94d1500655b94bc015b0050e1.
- Supervisor SHA256: dd8c0831e68eac1066e947961415f23169c7cfa619bbab7c58cfe0e404046a7f.
- Test app:8001779591038450; WPE default app is not replaced.
- Retained package/receipts:
  `/home/ls-jl/dictpen/chromium-artifact-archives/touch-response-20261031/`.
- Prior package/rollback:
  `/home/ls-jl/dictpen/chromium-artifact-archives/poki-webgl-barrier-20261030/`.

Private device traces, samples and SQLite backup snapshots remain under
`/srv/wpe-build/chromium-pen/logs/touch-latency-20261031/`, not Git. Framework
updates alternate slots a/b; verify the active payload instead of assuming a
fixed slot. Preserve labels, Cookie stores and all user data. Tests use only
the local page, not paid cloud games or Douyin. Orange is offline and pending.
Both device inventories match all419 packaged runtime files; original tabs,
order and active URLs are intact. No native browser process or owned scanout
plane remains after Home, no new kernel fault is observed, both owned forwards
are removed, and Y07's pre-test sleep state is restored.
