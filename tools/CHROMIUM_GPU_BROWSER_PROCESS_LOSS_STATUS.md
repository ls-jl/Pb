# Native Browser GPU Process-Loss Recovery

The [2026-10-30 two-device follow-up](CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md#orange-and-y02-process-loss-follow-up)
qualifies Orange and independently repeats Y02 using the newer normal cohort
and a fully visible measured canvas. The earlier Y02-only record below remains
historical evidence for its original artifact, not a current Orange limitation.

2026-10-29, parent `76edf53`. This qualifies one current-cohort Y02 browser
process-loss case. It is **not kernel-fatal reset, media recovery, endurance,
performance or public-release acceptance**. No engine, driver or AMR is changed.

## Implementation And Delegation

An independent worker audited normal versus diagnostic admission, then added
the isolated `--gpu-process-loss-actions` mode to `miniapp_rotation_trial.py`.
The parent reviewed the change, registered its focused test and ran hardware.
A separate reviewer fixed the unrelated MPP source-snapshot race in the prior
commit; these two workers had disjoint write scopes and no device access.

The new mode requires the existing native stock-GPU guard, Y02's explicit
serial/profile, AArch64, fresh app/data/registry, normal package policy and
owned loopback fixtures. It cannot be combined with rotation/lifecycle/media
actions or used on occupied Y07. It navigates to the recovery fixture before
the baseline, then issues exactly one `Browser.crashGpuProcess` request against
the test browser. No kernel debugfs reset/fault interface is invoked.

The shared actual checker now accepts measured geometry; its existing Y07
default remains compatible. It requires unchanged page token, Browser,
supervisor, Weston, session and module owner; a distinct GPU child PID/birth;
real pending/restored renderer packets; continuing Mali WebGL; fresh retained
DRM pixels; trusted post-recovery input and usable settings. Orderly Home and
matching complete/released native ownership are part of success, not optional
cleanup. CPU fallback, reload, stale observations/ACKs or missing pixels fail.

## Host Checks

28 focused tests pass, including seven new tests with negative subcases against
the real checker, CLI admission and cleanup functions. CDP/device IO are mocked:
these tests do not themselves qualify GPU rendering. Run with the project
Python environment satisfying `chromium/requirements.txt`:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=chromium/tests:chromium \
  /srv/wpe-build/chromium-build/venv/bin/python3 -m unittest \
  test_native_stock_gpu_loss test_native_gpu_loss_checks.LossTests \
  test_native_stock_gpu_guard test_native_stock_media \
  test_native_stock_lifecycle test_rotation_fixture_cleanup -v
```

Private host log `normal-y02-gpu-process-loss-host-20261029-a.log` SHA256:
`add7af59ecbf6e359432451ea313a2a241a449c1e13cff4730a55d0fc0cc5695`.

After both workers' changes freeze, full source-enabled `npm test` exits0,
including the new real-checker tests and all five MPP source runners, applicable
sanitizers, ABI/runtime/manifest and patch/overlay checks. Optional external
source suites retain explicit skips; this does not create whole-engine or
additional hardware acceptance. Private final log
`gpu-process-loss-integration-npm-20261029-a.log` SHA256:
`9cafedc86ffa68d34a7e779f09a944d067df5d35b458f2381c8a32a1efef6ed6`.
The earlier `npm run check` exits0 with existing Node HTTP-parser/cnpm advisories,
as recorded in the MPP source guide. All parent test/build sessions and workers
are finished; no background device trial is left running.

## Actual Y02 Result

The native normal runtime/owner from
[the repaired cohort](CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md) is reused.
AMR SHA256:
`bd8e505d933440ad58798734d89013cb249fdc3a0d3c0cab20b3fcc2aafab43c`.
The helper builds pass AArch64/ABI checks; those individual checks do not claim
a fresh whole-runtime dependency build.

| Evidence | Observed result |
| --- | --- |
| Device | Y02 `MEA2300009007113`, unchanged recorded boot; MiniApp218/birth85. |
| Geometry | Native936x280, rotation270, content936x236; startup-ready3.303s, not a startup benchmark. |
| Identity | Browser2695, Weston2660, supervisor2534 and native owner2539 stay unchanged. |
| GPU child | PID2781/birth15134969 replaced by1268/birth15137023. |
| Actual status | Three finite records: GPU epoch1/sequence1, busy epoch2/sequence2, GPU epoch2/sequence3; JSAPI observes the joined state. |
| WebGL | One lost/restored pair, same page token; Mali-G52 continues from restored frames444 to461 and reaches657 after trusted input. |
| Scanout | Fresh retained framebuffer points change from RGB51/153/229 to229/153/51, within the fixture's tolerance; no cached before-image accepted. |
| Loader scope | Before/after maps show Mali only in GPU and Weston, not Browser/renderer/zygotes/utility. |
| Home | Orderly host-stop143, same native owner ends complete/uncertain0 and matching release ACK; baseline module/node/platform/rail state restored. |

Private directory:
`/srv/wpe-build/chromium-pen/logs/normal-y02-gpu-process-loss-20261029-a`.
Its `receipt.json` SHA256 is
`174031b79cee38be458598a4622bc6ad6d4f03b97e21969bfbaf88f2a2819ce9`.
It binds checker/fixture/helper hashes and retained before/after/settings PNGs.
These local diagnostic artifacts are not committed or packaged.

All owned processes, fixture/observer, forwarding and temporary app8450 are
removed; the framework and primary plane remain. The guard finds no new
matching kernel faults, not an assertion that all system logs are warning-free.
Post-test named-browser census and forward inventory are empty. WPE8449 and
user data are unchanged; Y07 is not launched or modified, Orange is offline.

## Remaining Gates

Do not infer kernel-fatal recovery from killing a userspace GPU process. The
diagnostic kernel cohort still needs separately qualified browser admission,
not an expanded allowlist. Active video/MPP/WebRTC recovery, sustained faults,
bound active-context suspend and matched performance/endurance remain open.
Orange and Y07 have no new process-loss acceptance from this Y02 result. Do not
repeat the identical successful run as a substitute for those requirements.

The worker's read-only next-step audit identifies the existing
`GpuMediaRecovery` hook as reusable for active seekable H264 loss. Its current
video y330 and hardcoded Y07 capture geometry are outside Y02's236px content
height. The next batch must parameterize the actual probe/layout, verify a
fresh composite fixture, pass the probe through this checker and close it on
every outcome. Existing normal runtime metadata binds recovery patch0490;
no engine rebuild or diagnostic-driver admission expansion is indicated by
that audit alone. The retained `fixtures-gpu-rtc-recovery-20261023-ae` input
has the current HTML and a640x360/15fps silent MP4; its manifest/oracle still
must be verified by the executing test. Require new-owner MPP FD/maps/progress,
DMA-BUF output, advancing callbacks/time/snapshots and retained video pixels
across two post-fault color phases, then explicit decoder stop and owned return.
That future file-playback case must not be presented as RTC, audio or encoding
continuity. No media trial or code change is part of this batch.
