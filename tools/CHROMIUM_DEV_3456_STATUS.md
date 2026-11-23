# Chromium dev 3–6 follow-up

## Candidate

- Private 1.0.9: `/srv/chromium-build/glibc231/dev-3456/packages-with-encoder/miniapp-49ynqmts/8001237796221269.1_0_9.amr`.
- SHA256: `5aaf464b2fdcb3e6e5d06ca8f60906ee194849ca05732796ce4fa31385a540d0`.
- AArch64 JSAPI, pen_browser and 86 runtime ELF files: declared dependency closure and Bullseye 2.31 provider check passed. Native UI presented under ARM64 Bullseye/QEMU on headless Weston. This is not physical Mali, sound or VPU evidence. The candidate retains direct MPP decode and the prior H.264 encoder. The earlier encoder-omitting assembly is not the trial candidate.

## Verified changes

- Session-bound shutdown consumes the durable marker without needing delivery of SIGTERM. Stale markers do not stop the new owner. The PID-status query is read-only and the host retries the exact stop session within a finite budget.
- CookieKey short-write recovery, missing-key/old-Cookies protection, malformed files and FIFO rejection passed. Session persistence tests cover 8, 50 and 100 tabs among other sizes, unrelated-tab write rejection, invalid recovery and transaction rollback. The Views list renders a bounded visible range; host geometry is not a physical scroll benchmark. Graphics-cache failure no longer blocks an otherwise valid Profile. The known cache directories are cleared on the next launch, before the new cache factory is published.
- Capture discovery uses read-only PCM/DT and media graph evidence with the existing narrow fallback, plus format and ambiguity checks. Existing firmware playback routing was not changed.
- The update controller passed 86 host cases, including a newer valid release surviving an older directory's 404. Source policy, partial-resume, launch-diagnostics HTTPS fixtures and 47 sanitizer installer cases passed. Download probes are bounded; ordinary download concurrency is capped at eight. Diagnostic production, persistence and confirmed delivery no longer compete for one stage number.

## Device scope and gaps

The same AArch64 test executable ran the production read-only discovery call on
these pens. It did not start Chromium, recording, streaming or touch injection.
Its SHA256 was `e91c54e007bcce80d66af2672b777ebba414198c2f5ae0026f9db219532bd973`.

| Device | Microphone | Camera | Result |
| --- | --- | --- | --- |
| Orange (Y01) | `plughw:0,1` | `/dev/video30` | Unique; probe removed |
| Y02 | `plughw:1,0` | `/dev/video30` | Unique; probe removed |
| Y07 | `plughw:1,0` | `/dev/video30` | Unique; probe removed |

No new AMR was installed. The existing rotation/media collector requires a
vacant app ID and uninstalls its test app. The three registered pens already
have Chromium at that ID; the collector was not reused against occupied data.
The preceding native-direction GPU smoke in CHROMIUM_GLIBC231_STATUS.md remains
evidence for its **older** package only. Four directions, system takeover,
end-to-end P95 A/B, natural system IME, physical audio and browser MPP/WebRTC
remain pending for the new package. The default input path is unchanged.

The verified download still stops before automatic installation. The helper
fixtures do not constitute a parent-supervisor handoff or Falcon cohort
qualification. Remaining work includes the native prepare/reap/commit path,
installer implementation and stale-reference evidence, a general firmware
ALSA playback provider path and user-facing capture failure distinctions, and
bounded pruning of obsolete download directories. No server reports, update
publication, version bump, release or remote push were performed.
