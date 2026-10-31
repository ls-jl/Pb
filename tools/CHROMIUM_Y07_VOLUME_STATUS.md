# Y07 System Volume And Control-Center Evidence

## Candidate

Engine remains `9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
New session-host JSAPI:
`a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.
It preserves a positively observed keyboard/control-center block even when
another observation capability is unsupported. Previously the unsupported
fallback could win that combination. The actual production writer's new
ASan/UBSan test fails before the three-line repair and passes afterward; private
red/green logs are retained. This is boundary hardening, not a claim to reproduce
that exact combination on firmware or fix the earlier framework Skia fault.

The local six-job JSAPI build, source manifest and AArch64 ABI check pass.
No Chromium/Weston, driver, decoder, input thresholds or memory policy changed.
The private single-engine test AMRs are:

| Path | AMR SHA256 |
| --- | --- |
| `miniapp-f9fa0g4x` CPU | `78ae1be722eb64ed6e87390d02f20f4644969de343f248c19f76e3b99761d2b3` |
| `miniapp-n_niuzgw` Mali | `f99f560313c7d781d25f8d6acb0afa3b56d353d528b15023c8a62e2459e0c5cc` |

Both retain native spawn/supervisor startup, no WPE import, auto keyboard and
an explicit 180-second diagnostic session limit. Assembly verifies runtime
manifest, dependency closure and JSAPI provenance/ABI. Neither replaces WPE.

## Independent Device Results

After the user confirms pausing manual input, fresh receipts
`y07-cpu-system-volume-20261017-d` and `y07-gpu-system-volume-20261017-a`
pass native-direction local H.264 plus local receive-only H.264/Opus/DataChannel.
CPU retains actual MPP/cached-SHM and exact NV12 header checks; Mali retains
MPP DMA-BUF, actual scoped mappings and progressing WebGL. Both retain decoded
color/letterbox checks and eight DataChannel messages each way.

During actual RTC playback, public control-center touches change the measured
Master Playback Volume `134,134 -> 109,109 -> 134,134`. No direct mixer write is
needed. The test follows `/proc/asound`'s real playback owner through Tgid,
then verifies canonical owned executable, process birth, AudioService role,
bundled ALSA and exactly one playback PCM FD before/after the GUI interaction.
No device capture, PCM reopen, raw audio or process-memory sampling is involved.

| Observation | CPU | Mali |
| --- | --- | --- |
| Same live AudioService throughout volume steps | yes | yes |
| Physical playback PCM FDs | 1 | 1 |
| RTC callbacks before/lower/restored/after | 100 / 153 / 163 / 200 | 94 / 148 / 159 / 196 |
| Received audio packets at those points | 323 / 498 / 523 / 648 | 298 / 473 / 521 / 646 |
| Trusted page-input count at all four points | 5 | 5 |
| Scene clear/blocked/clear | 1 / 0 / 1 | 1 / 0 / 1 |
| Effective Weston gate enabled/blocked/enabled | yes | yes |

The positive trusted Start tap proves the input counter is live; opening,
sliding and closing system UI adds no webpage input. MiniApp's visibility
request correctly remains `1` while this same-page overlay is open. It is not
the effective input gate: the fresh session-bound native scene and actual Weston
gate independently block and recover. The test never writes admission files.
System audio route is the measured firmware `default -> speaker -> spk_softvol
-> resample_spk -> hw:0,0`, not the other SKU's `rockaa` plugin. The helper
requires its exact configuration hash and measured original volume/coordinates;
unknown firmware/state is refused before system touches.
Post-run checks of all twelve raw RTC samples per path also retain input count
five, including the remaining samples after closing, rather than accepting a
momentary absence of delayed replay.

This verifies route/control continuity and input arbitration, not acoustic gain,
hardware-ring amplitude, every output device, rotated system UI, sustained
media or all-frame physical stability. The older four-direction media receipts
remain tied to their `c442...` JSAPI; this new pair is explicitly native-only.

## Failed Samples And Tests

- Early calibration's command-only `closed` flag is invalid: its saved image
  still shows the control center. The measured bottom-system gesture from
  y=1208 to y=400 actually dismisses it; a fresh image confirms Home.
- Trials a/b mix human/test interaction and incomplete initial system-UI state;
  one fails page touch and one has WLAN disabled/network navigation failure.
  The user confirms concurrent operation. Do not attribute the WLAN transition
  to either actor or browser. No corrective Wi-Fi toggle is issued; connection
  is independently confirmed restored before the fresh trials.
- CPU trial c reaches real RTC and actual AudioService/PCM, but wrongly requires
  the Page visibility request to become zero. Native logs already show blocked
  input. The failed sample remains failed; the collector now requires native
  scene and effective Weston gate, not a relaxed or forced admission flag.
- A full host run exposes an undeclared Pillow dependency in the prior menu
  diagnostic test. The failure path no longer imports an image library; the
  control-flow test uses an explicit fake image boundary. Actual device pixel
  checks still use the real image library and are not certified by that fake.

Host tests execute the real audio-owner and GUI restoration helpers: foreign or
changed owner, wrong role/library, extra PCM FDs, media failure, leaked page
input, partial opening, stuck native gate and emergency-restoration failure.
Original-only emergency mixer restoration is tested but cannot make a failed
GUI gate pass. It was not used in either passing device trial. The fixture's
passive trusted-input audit is explicit opt-in; ordinary media installs none.

## Remaining Scope

Read-only code provenance finds three retained native-extension instances whose
entire `.text` matches the newly linked JSAPI. Full SDK-generated ELF hashes
differ, so full-file equality is not claimed. There are 45 observed retained
test-extension instances; no forced dlclose or framework restart is performed.
Framework retention across ordinary launches still needs separate resource
acceptance, not an assertion that all DSOs disappear after uninstall.

Both passing actors restore MiniApp 3037/birth 2040343, remove test app 8450,
processes and forwarding, disable owned plane 75 and retain taint zero/crash
counter one. The old framework fault, native range/composition SDK gap, natural
Y07 terminal, current complete UI/data/performance and first-SKU regressions
remain open. No paid game, Douyin, system-volume policy change, user-data deletion
or permanent WPE switch is involved.

`y07-volume-final-cleanup-20261017.json` confirms WLAN connected, original mixer
and amplifier values, no owned process/forward/module, released plane and removal
of the separate calibration directory. Primary owner/CRTC are preserved, not an
incorrectly frozen framebuffer ID. The two passing raw receipt SHA256 values are
CPU `b55388cd47d868c760bab695ec84991ba9433d0cadc58d598eef9629c7b47d10`
and Mali `633f0ab825b1f5519c4374e727c1643482652134ed7c84d46c5b1e167a2986db`.
Archive-verifying only eight generated assets/libs trees reclaims 1096933020
logical bytes with zero mismatches (`y07-volume-stage-prune-20261017.json`).
AMRs, canonical runtimes, new JSAPI/manifests, sources, SDK and raw evidence remain.

`y07-volume-stable-npm-20261017.log` passes the full host suite, including native
module ASan/UBSan, after the collector changes are frozen. The earlier failed
Pillow host run and failed device receipts remain retained. Those full checks
do not constitute a fully sanitized Chromium or public security acceptance.
`npm run check` exits zero with the existing optional cnpm/Node warnings.
