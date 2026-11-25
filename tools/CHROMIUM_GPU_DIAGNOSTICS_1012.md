# Chromium 1.0.12 beta startup diagnostics

This beta changes diagnosis, not GPU admission, driver selection or audio
routing. A successful Native Mali probe does not establish that Chromium
presented using Mali. Compare the owner/probe trace with the browser's
presented renderer. Long-battery and stock-boot variants still require
hardware evidence.

The first minute after the launch button records GPU route, boot admission,
probe stages, Weston readiness, first frame, retry and cleanup. Records are
private and bound to the browser session and generation; the original
generation is kept separately from a later CPU retry. Only fixed stage names
and bounded codes go on the wire. No kernel log, boot digest, local path,
process identity, URL, touch location or input text is uploaded.

The worker emits at most four reports sharing a feedback code: launch context,
GPU startup result, audio interfaces with an optional GPU follow-up, and a
reduced touch summary. Each carries its own version/build/schema/board fields.
GPU traffic takes precedence over lower-priority queued reports; already
started requests finish normally. Collection stops at 60 seconds and pending
uploads can continue until 120 seconds while the host retains the worker.
Undelivered queued packets keep their event IDs across restarts.

Audio reporting classifies existing ALSA output diagnostics and reads
`/proc/asound/pcm`, the corresponding PCM substream state and device-node
presence. It neither opens PCM devices nor samples playback or recording
data. A running system PCM is not evidence of audible output or a browser
microphone stream. The microphone report is capability only.
