# Native Process And Lifecycle Evidence

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/native-census-20261025-dc`.
The browser/runtime remains engine `9abf1675f72c...`; this batch changes
diagnostics, not GPU, memory policy, input authority or renderer code.

## Findings And Changes

The earlier multi-RPC census can lose a process between its identity and maps
reads. New explicit `--native-proc-observation` uses the existing source-built
resource and map-files observers. It requires renderer/session evidence, verifies
uploaded helper hashes and records source/toolchain/ELF inputs. Resource identity
is checked twice; map-files requires two consistent passes and explicitly reports
`atomic=false`. Missing/reused/stopped actors and incomplete results still fail.
No peer pause, empty-map substitution, browser restart or blind retry is added.

`orange-native-quiet` reaches seven completed rounds, then has valid renderer
bytes and a complete census but reports a missing MiniApp observation. The
exact matching session/generation/epoch/sequence line is present in `.log.0`,
not the current log. `rotated-matching-renderer.txt` retains that narrow evidence.
The actual-caller regression fails before the fix and passes afterward using
real host rename rotation and the unchanged renderer validator.

Every observed round now captures `AppLogWindow` before starting Frame. Its
inode/prefix/size checks follow bounded rename rotation without resetting to0;
preexisting matching lines, truncation, changed prefixes and missing rotation
links cannot become new evidence. Receipts store cursor metadata, not raw logs.

An independent earlier native-observer trial receives a real `onHide` and system
Home transition before its eighth readiness check. Its cause remains unknown;
this is not relabeled as the log-reader defect or a fixed production bug.
`orange-native-window` separately fails at a resource read after three rounds.
Both failed trials and orderly cleanup remain retained.

## Passive Input Observation

`pen_evdev_activity` is an optional read-only diagnostic, never packaged in the
runtime. It verifies exact evdev names, opens at most four explicit by-path
devices, never grabs/writes them, and reports counts without coordinates/text.
Duration is 1--600s; dropped records, disconnect, short reads or interruption
cannot report a complete quiet window. Actual counters/read paths run under
ASan/UBSan; the ARM64 ELF passes ABI validation.

Two complete 180s Orange windows observe zero meaningful/contact/key/dropped
events from `hyn_ts`, `adc-keys`, `rk805 pwrkey` and `fake-keys`. This is a bounded
observation, not attribution of a UI transition or proof that another process
could not grab input. No positive physical-input calibration is claimed here.

## Actual Same-Install Results

Both final trials use ordinary app8450: no CDP, capture, test URL, fixture server,
evdev injection, user data or module operation. Only disposable browser metadata
is seeded: eight logical tabs/stacks, two Profiles, history/bookmark/settings.

| Trial | Actual Renderer | Rounds | Post-Warm PSS+SwapPss Growth | FD Growth |
| --- | --- | ---: | ---: | ---: |
| `orange-cpu-window` | `cpu-off` | 10 | 0KiB | 1 |
| `orange-gpu-native-window-final` | `cpu-unavailable` | 10 | 8KiB | 0 |

All twenty Home exits finish the native storage/database barriers and audit the
same data. Another10+20s passive wait finds no restarted session. Both receipts
report restored MiniApp identity, absent test app, unchanged taint and no owned
modules. These are CLI frame/Home cycles, not physical launcher-button tests.
The final runs do not cross a log rotation; rotation correctness is established
by the separately retained real-device failure and real-file regression, not
by claiming those final receipts saw it.

GPU AMR SHA256 remains `7b874a4943ad75675f941cbfe9b1971a1f4e95a2e4cdbc53f2518cbee8c99320`.
The ordinary CPU control is `cpu-packages/miniapp-e6wughr3/8001779591038450.1_0_0.amr`,
SHA256 `cbbd97a3b2d85d40969634c1bad6613f24827ec5e493c5f19e25410e8837ff27`.
Verified cleanup removes515,332,712 duplicate staging bytes, retaining the AMR.

Full `npm test` passes in `npm-test-final.log`; the earlier test run is explicitly
interrupted before editing inputs and is not called passing. `npm run check`
exits 0 with existing optional cnpm/Node warnings. No engine rebuild is needed
for these diagnostic-only changes.

## Remaining Scope

Current Orange/Y02 have no usable Mali node; Y07 is offline. GPU acceleration,
PM/load/unload, sustained media/performance and public-release acceptance are
not inferred from this fallback result. The earlier unexplained Home transition,
legacy multi-RPC sampling failures, SDK composition/range limits and other SKU
cycles remain separate. WPE8449, its data and all original failures are preserved.

## Measured Y02 Follow-Up

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/y02-lifecycle-20261025-dd`.
The ordinary actor now admits Y02 only with its recorded serial and independently
measured936x280/direction270/touch configuration. It uses the measured `backlight`
node, not Y07's `dcs-backlight`, and refuses Y07's wake-key option. Receipts bind
the geometry oracle source and observed display configuration. Negative tests
reject wrong serials, each changed screen/touch field and other touch paths
before mutation. No production engine, platform, driver or package bytes change.

| Trial | Actual Renderer | Rounds | Post-Warm PSS+SwapPss Growth | FD Growth |
| --- | --- | ---: | ---: | ---: |
| `y02-gpu-fallback` | `cpu-unavailable` | 10 | 0KiB | 0 |
| `y02-cpu-control` | `cpu-off` | 10 | 0KiB | 3 |

All twenty distinct sessions finish orderly storage/database shutdown, preserve
the seeded eight tabs/navigation stacks and other metadata, and pass the extra
10+20s no-restart waits. Ready observations range0.878--1.016s and Home exits
0.435--0.642s; these include actor RPCs and are functional samples, not matched
cold-start or performance promotion. Existing bridge mappings stay constant
within each installation; retention across upgrades/dlclose remains unresolved.

The CPU control's ninth round (index8) crosses a **real** app-log rename rotation.
The before-launch cursor follows its inode to depth1 and validates the exact
session/generation/epoch/sequence event. The later independent narrow read in
`real-rotation-round-8.txt` finds that event only in `.log.0`, not the current
log. `renderer-8.bin` and its hash remain alongside the receipt. This adds device
evidence for the reader repair; it does not claim an engine lifecycle fix.

Receipt SHA256 values are
`e99cf8400b2c6c75df1d20fcb8381c65653c20a56ebc7700f11e4bfc965d58a3`
(`y02-gpu-fallback`) and
`843d5d0cdbe9d141576fdd80e9a3b61c4db72bc8abcf2d1bd60d586b504bb0f3`
(`y02-cpu-control`). The same GPU/CPU AMRs listed above are reused, not rebuilt.
Full `npm test` passes in `npm-test.log`; native module sanitizer tests are part
of that suite, not a sanitized whole engine. `npm run check` exits0 with the
existing optional cnpm/Node advisories. The unsupported-profile red test is
retained separately. No new expanded runtime or packaging cache is generated.

Both trial receipts report `restored=true`. Final checks confirm the same
Y02 MiniApp216/birth89/boot, absent crash counter and taint0; owned processes,
test app and forwards are absent and its browser plane is detached. Orange is
read-only in this batch and retains its identity/crash counter. No module is
loaded/unloaded, no foreign process is killed and no WPE/user data is changed.
This is Y02 native-layout CLI lifecycle/fallback scope, not physical launcher
button, keyboard, media, four-direction lifecycle, Mali or public acceptance.
Y07 and the full GPU/PM/performance/release gates remain separate.
