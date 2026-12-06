# CHERRY AudioService Descriptor Lifetime

## Failure (2026-12-06)

The source-bound 1.1.3 baseline reproduces `AUDIO_RENDERER_ERROR` on a local
synthetic H.264/AAC fixture, including a case without rotation. Physical PCM
open, HW/SW parameters, PREPARE and START succeed. The actual AudioService then
aborts rather than returning a normal ALSA device error.

An attached, bounded strace records descriptor operations and stderr only;
other write payloads are suppressed. The stderr says `FD ownership violation`.
Symbolization identifies `AlsaPcmOutputStream::Start` calling
`snd_pcm_prepare`, then the firmware LADSPA callback closing descriptor zero.
The configured firmware chain retains plug, soft volume, effects, hooks and
dmix. Its actual provider is the firmware ALSA 1.2.4, not bundled ALSA.

A separate public-API probe identifies the caller as the installed
`Equalizer_3566.so`. With readable null stdin, its first PREPARE closes that
unrelated descriptor. Once zero is reused, later callbacks can affect another
resource; Chromium's ownership enforcement correctly stops the process. No
proprietary binary is patched, disassembled or redistributed by this correction.

## Correction

Patch0960 adds an opt-in process-lifetime null-stdin reservation. Only the native
firmware/default ALSA AudioService requests it, before foreign PCM calls.
It creates stdin only if missing, or accepts an existing readable null device.
It never replaces a pipe, socket, writable-only descriptor or ScopedFD owner.

The libc-close interceptor retains only that reserved null stdin. All ScopedFD
ownership checks execute first, including for descriptor zero; actual PCM,
inotify, socket and file descriptors still close normally. Fork ownership reset
also revokes preservation. The new declaration is in a small dedicated header,
not the widely included ScopedFD header. No global audio config, EQ, volume,
driver, sandbox, proxy, memory or rendering policy changes.

The native guarded component probe completes32 PREPARE/write cycles with stable
bounded descriptor counts. This is component evidence, not browser acceptance.
The real-source host test covers13 cases under ASan/UBSan: repeated foreign
close, real closes, two mandatory owner-abort controls, unknown/writable stdin,
replacement, fork reset, EINTR, permission failure and a concurrent-open oracle.
The run journal admits only two fixed initialization outcomes from the audio
manager, rejecting console, unrelated producers and appended data.

## Acceptance

Browser rebuild, CHERRY repeated video/fullscreen/download cases and final
ownership cleanup remain pending the current candidate. A successful component
probe or one replay after reload does not close the observed browser failure.
Raw baseline traces, stderr, measured probes and immutable old AMRs are retained
outside Git in the December6 audio/input trial directory. Version remains1.1.3;
there is no release, main integration or push in this batch.
