# Active WebRTC Home Shutdown, 2026-10-25

## Missing Evidence And Observer

The preceding Y02 four-direction media collector navigated away from RTC before
cleanup, then sent supervisor TERM after requesting Home. Its `signalled`
receipt remains valid cleanup evidence, but cannot prove that Home alone stops
an active stream. That historical result is not relabelled.

The opt-in `miniapp_rotation_trial.py --media-actions --media-native-only
--media-home-actions --fixture-directory <owned-fixtures>` now leaves RTC
playing. It requires two progressing video/decoded/audio observations, connected
H264/Opus peers, eight DataChannel echoes, current input permission and the exact
supervisor executable/birth/session. Only then does it switch to the registered
framework Home app. It does not navigate, stop JavaScript media, close the
fixture server or signal the supervisor before observing completion.

Success requires all known browser/Weston/helper processes to disappear within
15 seconds, one matching `host_stop/code=143/shutdown=orderly` native receipt,
completed database/storage barriers, and two further seconds without process
restart or session replacement. A transport/read error is not process absence.
Timeout/failure stays failed; the outer controller may perform identity-checked
emergency cleanup, never turn that cleanup into a Home pass.

`media-seat.html?mode=webrtc&color=1&home=1` explicitly extends only this external
fixture's guard to90s. Default media remains40s. The production engine, packaged
browser lifetime, drivers, codecs, display/input rules and UI are unchanged.

## Exact Artifact And Device Results

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/active-media-home-20261025-cl/`.
Both fresh diagnostic8450 trials reuse AMR SHA256
`4be90e6c950cea46ea52457e66bc65bd81ae0241ed6985bf71ffae087ad9817e`,
raw engine `bef1fb786de1...`, bridge `5abc793e...` and the existing cooperative
CPU/VPU platform. No new engine build or binary promotion is implied.

| Device / Native Layout | Local Video Callbacks | RTC Frames / Decoded At Home | Audio Packets | Home Stop | Quiet Observation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Orange,960x266/270 |631|385/384|1272|0.523s|2.172s|
| Y02,936x280/270 |598|354/353|1172|0.411s|2.216s|

Each row also retains actual direct-MPP context/FD/library progress, cached SHM
output, no-Mali mappings and source/retained-frame color/letterbox checks. RTC
uses canvas/oscillator and two same-browser peers, not real camera/microphone or
an independent host. DataChannel sends/echoes eight messages. Audio graph RMS,
packet growth and native playback observations are not physical sound quality.
Both Home observations report zero agent signals and no emergency stop.

Y02 was normally asleep before the run. The existing verified rk805 power-key
helper emitted one60ms DOWN/UP, observed wake and was removed; no sysfs or
persistent setting was changed. It is left awake, not falsely restored to sleep.
Final read-only health confirms original MiniApp identities/boots, taint0,
removed test apps/forwards, empty readable MPP `sessions-summary`, no playing
PCM and no owned DRM clients/framebuffers. Foreign `penchat-lvgl` remains.
A mistaken `rkvdec0/sessions-info` query failed and is recorded as an observer
error; that missing path was never accepted as idle. User/WPE data is preserved.

## Validation And Remaining Scope

Tests exercise the actual Home observer and media runner: stalled/finished
media, stale ownership, rejected CLI reply, timeout, missing IO, bad/duplicate
exit receipt, log replacement and restart/session changes all fail. The default
runner still returns to its fixture; only explicit Home mode changes that path.
The first full suite exposed an older WebCodecs dispatch fixture missing the
new argument; its failed log is retained and its explicit default is corrected.
The corrected full `npm test` rerun passes, including the twelve actual-observer
tests and existing native ASan/UBSan checks; these are not a whole-engine
sanitizer build. `npm run check` exits0 with the existing optional cnpm
recommendation and Node deprecation warnings. No expanded runtime/package is
created this batch; existing AMRs are reused, temporary device helpers removed,
and the small source-bound evidence is retained rather than pruned.

This accepts one native-direction diagnostic active-receive Home transition on
each of two CPU/VPU devices. It does not accept GPU media shutdown, four-direction
or ten-cycle active Home, sustained media, capture, codec encoding, optical
flicker, performance, ordinary-package equivalence or public release. Y07 is
still offline; its interrupted GPU soak cleanup remains unverified. The last
qualified GPU artifact is unchanged; the full adaptation goal remains active.

| Evidence | SHA256 |
| --- | --- |
| Orange receipt | `a967860bd5b462cccc0341e817c03f3ba15b272bcebb40de3ca47980d9da91cc` |
| Y02 receipt | `ac09c42ee85a648b1b6ecbb9007c61077a657ad8656e8a12cf6f492455941ae3` |
| Final health | `69d51e71856067c520214abd19b8f8f681d82be5590fbf357d7fe47b59e06428` |
| Full passing npm test log | `219e5a5ee1b7bac1df9b7a379afa61b7bbb098c976a8262a70e759729ee7c4c3` |
