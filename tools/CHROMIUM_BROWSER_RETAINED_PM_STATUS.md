# Browser-Retained GPU PM Qualification

2026-10-30. This completes the distinct **retained-browser PM** gate on Orange
and Y02, not the whole GPU goal. The
[normal cohort report](CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md) records
four directions, kernel resets, GPU-service recovery and repeated Home;
the [actor report](CHROMIUM_BROWSER_PM_ACTOR_STATUS.md) records protocol,
source binding and failed controls. Sustained load/performance remains open.

## Actual Failure And Fix

The normal Mali driver successfully suspends/resumes, but MiniApp's temporary
system-sleep `onHide` immediately calls `stop()`. This legitimately terminates
the old browser after its PM actor returns. A missing DevTools port or old PID
is therefore not evidence of a Mali crash. Firmware logs and graceful native
shutdown ordering expose this cause; failed cases remain failed.

The Frame fix applies only to an already-ready Chromium session:

- Publish hidden visibility, preserving native input/capture denial.
- Cancel pending startup; retain the existing session for a bounded15-second
  natural-return interval, fenced by timer handle/session/start token.
- Natural `onShow` observes the old session and republishes its real visibility;
  it never starts a replacement for an exited retained browser.
- Configured system Home still uses the existing native-proof/fast-exit
  observer. Unload/destruction stops immediately; terminal hidden timeout
  leaves Frame rather than enabling a later automatic restart.
- WPE's immediate hide-stop and the existing keyboard path remain intact.

No foreground flag or deliberate MiniApp SIGSTOP/takeover is used; normal
system PM freezes/resumes userspace. No GPU/renderer/kernel code changes are
made for this fix. Actual post-resume trusted touch and real
MiniApp status are required, not a manually enabled input gate.

## Diagnostic Corrections

- Keep exact authentication and Go in one RPC, but hash complete record bytes
  instead of embedding large base64 records. The worst-case legacy ADB command
  is1792 bytes including its service prefix. Go/request are never replayed on
  observation-only reentry.
- USB reenumeration may discard port forwards. Check original Browser/GPU/
  Weston PID/birth/executable and native owner before recreating only the
  selected pen's `19381 -> 9222` route with `--no-rebind`. HTTP retries are
  bounded, read-only and cannot navigate/reload. Final maps, page token,
  context and actual scanout still have to match.
- Network namespaces are absent on these stock kernels. Optional socket
  diagnosis reports `null`, not invented namespace proof; ownership/maps and
  actual GPU/render checks are not relaxed.
- Unlink only the authenticated, actual-returned actor FIFO before uninstall.
  The stock uninstaller leaves special files behind. Keep the operation
  directory and immutable evidence until ordinary package removal. Pending
  PM/probes forbid this cleanup; replacement/foreign inodes are rejected.
- `debug:`/`ramoops:` are not BUG/Oops banners. Token-boundary tests preserve
  all real WARNING/BUG/Oops/SError/trace/underflow/GPU-fault rules, without an
  error allowlist. The original false-positive receipt is not edited.
- Publish resource-return evidence before package/forward cleanup, so a later
  host transport error cannot discard actual native terminal proof.

## Qualified Cases

Each case starts without a Mali node/owned modules. Native supervision loads
the paired normal cohort. Browser, GPU, Weston, owner/session/generation,
page token and one original WebGL context survive. Every case verifies a
fresh post-PM shader phase/readback, continued frames, actual retained DRM
pixels, scoped Mali maps, trusted input, settings UI and real foreground
recovery. Home then returns all owned resources and removes the fresh8450 app.

| Device | Gate | Actual Sleep | Receipt SHA256 |
| --- | --- | ---: | --- |
| Y02 | devices callbacks | not physical sleep | `b1f018f8d61d5b65059c34b33635db2d522633322e9e54a80efbf8ff44cc3bbd` |
| Orange | devices callbacks | not physical sleep | `bffd27ce68e8ed82ea0c19a6919221868360491e5e5a25753151f7cc3238d2f7` |
| Y02 | RTC-backed deep | 13.732966842s | `43ec07c8f9a14d5f05cb59b2f4fc10d87b772a9edacd6e064254f3fa592034f4` |
| Orange | RTC-backed deep | 14.930248226s | `4b8b9196e6a64454f63e20b4d4c4109ea4aad9a064044ca7facd47e50d089988` |

Private directories below `/srv/wpe-build/chromium-pen/logs/`:

```text
normal-y02-browser-pm-devices-20261030-e
normal-orange-browser-pm-devices-20261030-f
normal-y02-browser-pm-deep-20261030-a
normal-orange-browser-pm-deep-20261030-a
```

All four exit0 with `restored=true`, no new kernel faults, one context build,
zero context-lost/restored events, two trusted button clicks and no CPU retry
or page reload. Fresh readbacks occur after continued asynchronous drawing.
Deep cases additionally require their own actual awake RTC IRQ preflight,
RTC wake event, ordered CPU-off/on/kernel callbacks, boottime-minus-monotonic
sleep interval, one kernel suspend-success increment and no failure increment.
Original PM/RTC selections and alarm API state are restored. The shared low
level verifier retains its historical `bound_idle_deep_cycle_verified` key;
retained-browser/context/pixel proof comes from the separate browser checker.

Y02 has a new boot before these cases; each case's before/after boot is
unchanged and independently admitted. Earlier boot ownership is not reused.
Y07 receives no PM/fault/reset/module test. No system kernel, boot image,
firmware or persistent DT is modified; WPE8449 and existing user data remain.

## Bound Artifacts And Source

Normal driver/source inputs are unchanged from the normal-cohort report:
kbase SHA256 `f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670`.
The source is the supplied **non-Android** kernel:
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
base `acdf68dc443a7c9a68be769abc6cf4d85617f283`, with the existing production
patches/configuration and matching GPL source kit. Licensing/source manifests
and original actor build receipts are not rewritten as hardware acceptance.

Runtime remains `pen-m150-e6fc82ad5800-179532b7ac4d6ff1`; no engine/backend/driver
rebuild is performed. UI-only package directory:
`/srv/wpe-build/chromium-pen/packages/miniapp-browser-pm-20261030-c`.

| Artifact | SHA256 |
| --- | --- |
| AMR | `f797e938a909fb8a5746bb503b21f455fd23ef5bd2c28efd48285797bb0ba2d1` |
| AMR receipt | `7acb5e0b1edd4eb7216f896ec8fc6d160c6a373d081f3e13124c716d67d504f4` |
| Portable runtime source binding | `8dd58177beca162b3ea6644d1c7843c8d608e61e63b6598fe01b67e759794f61` |
| Actual AMR `frame.js` | `d84cd9e28924f34584dda2303fd67bfcd7d118cc82d1701baa48431f8dadf0f7` |
| Frame Vue source | `c66dfde3cf5645e78a8e5b6ee3ff186628011e7ba169082ea537fa8c50ff95ab` |

The archive's actual compiled Frame and every runtime payload/source binding
are checked. The package remains development/no-sandbox, not a public security
or distribution qualification. Expanded diagnostic939 is retired only after
full seal/archive/source-binding comparison; its canonical4dd045... AMR,
source kit and receipts remain. Baselineb08 and current normal runtime remain.
Build-disk reserve stays above20GiB; tmpfs package duplicates are prunable.

## Host Verification And Remaining Work

- Production Vue/controller/keyboard/Home code runs in12 fake-timer boundary
  tests; six existing related regressions pass. These do not substitute for
  the actual sleep/input cases above.
- 38 controller controls include real generated-shell FIFO transactions,
  once-only/reentry, replacement rejection and returned-resource cleanup.
- 14 normal-owner tests retain actual fault detection; latest transport and
  retained-page checks run separately against their actual implementations.
- Source-enabled full `npm test`, including matching normal/diagnostic artifact
  fixtures and actual kernel/MPP-source controls, exits0. Log
  `browser-pm-frame-integration-npm-20261030-c.log` SHA256:
  `3645433b5783bbf80710ba9b972131fb1e3ad7750d3ace383f0e5e6b9f62a379`.
  The last optional-namespace change also passes its focused transport tests.
  Prior failed logs remain. This is not whole-engine/proprietary-driver ASan.

Final explicit-serial census confirms no test processes, owned modules or Mali
node on Orange/Y02, empty owned plane75, MiniApp still owning primary54,
original power/DT and selected PM/RTC settings, empty alarms and no forwards.
Test8450 is absent on both; occupied Y07 is inventoried read-only and preserved.
Census SHA256:
`d2973905e9db498e0371d8810f69defcfcaa77044bcdbcd77793e81775619d5d`.
Final `npm run check` exits0 with existing CLI advisories; log SHA256:
`62690e68b492fd4d4e1e5bcbe933c398bef887806a9f1b383ca639d0ce201bda`.

Next qualify sustained GPU load, same-device performance/input-to-present
latency and final resource/endurance audit. Simple shader continuity, four
PM cycles and earlier reset/Home tests cannot prove all complex-page tearing
or heavy-game performance. Do not mark the entire GPU goal complete yet.
