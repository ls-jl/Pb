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

The native guarded component probe completes 32 PREPARE/write cycles with stable
bounded descriptor counts. This is component evidence, not browser acceptance.
The real-source host test covers 13 cases under ASan/UBSan: repeated foreign
close, real closes, two mandatory owner-abort controls, unknown/writable stdin,
replacement, fork reset, EINTR, permission failure and a concurrent-open oracle.
The run journal admits only two fixed initialization outcomes from the audio
manager, rejecting console, unrelated producers and appended data.

## Acceptance

The rebuilt production engine passes patch/overlay replay, production dependency,
AArch64 and firmware-provider ABI checks. The ordinary 1.1.3 AMR SHA256 is
`0c4b5f4fdb42c1cb4a253c175935d28ed012e91ec4f7791535bfdada256368ac`.
The bounded observation AMR uses the same engine and a disposable Profile;
the ordinary AMR has no observation port or timed exit.

CHERRY completes six fresh local H.264/AAC players, twelve fullscreen entry/exit
cycles and twelve hot orientation changes. Video frames advance in every case;
the actual AudioService retains the same PID and birth, readable null stdin,
firmware ALSA/effects mapping and 70 descriptors in all six playing samples.
There is no AUDIO_RENDERER_ERROR. A native-confirmed 2 MiB download matches its
expected SHA256 and its test file is removed. An actual owned-plane DRM image
shows the advancing synthetic video, not a framebuffer readback substitute for
playback. Physical loudspeaker audibility is not independently confirmed.

An interrupted host test and a host stdout failure are kept as incomplete
windows, not counted as browser crashes or acceptance. The complete six-case
window above is separate. The ordinary corrected AMR is installed afterwards;
data hashes, MiniApp PID and boot remain unchanged, and owned processes, added
modules and scanout are released. Baseline traces, stderr, component probes and
immutable old AMRs remain outside Git in the December 6 audio/input directory.
There is no version bump, release, main integration or push in this batch.
