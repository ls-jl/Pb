# Unready GPU Probe Recovery

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-probe-timeout-20261025-de`.
Baseline is `c671410`. This repairs the native supervisor, not the GPU driver,
Chromium compositor, memory policy, keyboard or media protocol.

## Reproduction And Repair

The actual baseline supervisor under ASan/UBSan waits20s for a GPU profile, then
another8s for a command ACK that a still-running probe cannot read. It exits93
without launching a CPU browser. `baseline.json` retains the28.048s failure.
The previous retry condition required an already selected GPU profile and
therefore missed this pre-selection timeout.

The new per-generation timeout state applies only while the owner is alive,
no accepted profile was observed, the probe deadline expired and Home/lifetime expiry
has not stopped the session. It terminates and confirms the entire owned group
before allowing one `auto` CPU retry. An unfinished probe cannot acknowledge
normal owner commands; this path does not require a zero exit status from the
deliberately terminated process. Published owners retain the existing ACK and
zero-exit requirement. No helper here loads or unloads kernel modules.

`required`, invalid published profiles, Home, presentation-complete failures and
unproven resource cleanup do not gain a CPU retry. The original URL and session
restoration rules remain unchanged. CPU retry does not change the saved GPU
preference. No running GPU session is downgraded for a slow frame.

## Tests And Artifacts

`test_native_supervisor.py --gpu-probe-only --output <new.json>` executes the
real supervisor/deadlines/process groups, with fixture children instead of EGL
or Chromium. Candidate source SHA256 is
`e044cc1462b72f12f2159f9706ee59b1b54994f1481e985ace0227daa2160367`.

| Fault | Result |
| --- | --- |
| `auto`, unpublished hanging probe | One CPU launch, original URL,20.181s total |
| `required`, same hang | Exit91, no browser/retry,20.038s |
| Home before publication | Host-stop143 in0.041s after the request, no restart |
| Invalid published profile | Exit91, no browser/retry |

All cases check process-group retirement and IPC removal. These are host fault
tests, not measurements of a real stuck Mali ioctl. The full suite also retains
the existing presented-GPU failure and owner-cleanup-failure refusal cases.
Its first run catches a fixture isolation error: new trials overwrite an older
test's exit receipt. That failed log remains; the final fixture restores its
prior owned state and waits for a complete PID marker before signaling Home.
`npm-test-final.log` passes the whole suite; native sanitizers do not certify a
fully sanitized Chromium/vendor driver. `npm run check` exits0 with the existing
optional cnpm/Node warnings.

Runtime: `pen-m150-9abf1675f72c-35f347c0ef85f4aa`. Its regenerated manifest and
`payload-diff.json` prove the only payload change is `browser-supervisor`, SHA256
`195951007ae053e453b461de16374d26f198edbcb4d237774c8b961171b90c60`.
Engine `9abf1675f72c...`, platform, scoped Mali, official MPP and JSAPI remain
unchanged. Source/overlay, ABI, dependency closure, notices and AMR checks pass.
Ordinary AMR `packages/miniapp-iphqpw7r/8001779591038450.1_0_0.amr` SHA256:
`6aefb42c6c9b9759d4ccbb3be5b5cc2a762fa54b4754cfd59f9e29942dbcd496`.

## Device Regression And Limits

Orange's `orange-ordinary` and Y02's `y02-awake-ordinary` each complete ten
same-install native-layout sessions/Home exits with actual `cpu-unavailable`,
eight preserved tabs/navigation stacks and other seeded metadata, orderly
storage shutdown and the additional10+20s no-restart wait. Post-warm whole-host
PSS+SwapPss growth is4/0KiB; FD growth is0/0. These are functional samples, not
GPU, frame-rate or library-unload acceptance.

The first Y02 attempt refuses its sleeping display before installation.
Independent read-only discovery confirms its `rk805 pwrkey`/KEY_POWER and
`backlight` nodes. The existing ABI-checked helper verifies device name, key
capability, released state and observed transition, performs one short wake,
then restores sleep after the accepted run. The actor's Y07-only wake option
is not relaxed. Wake/sleep JSON, helper hash and the refused attempt remain.

Both receipts report restored resources. Final health preserves both boots,
MiniApp identities, crash-counter states and taint0; owned processes, app8450,
helpers, planes and forwards are released. WPE8449, foreign apps and user data
are not changed. Neither online pen has Mali; Y07 is offline. Real Mali probe
faults, GPU/PM, sustained media/performance and public-release gates remain
unaccepted. Development packaging is not a blanket ban on licensed GPU release.

## Bounded Disk Handling

The superseded expanded `pen-m150-d274a0153ca9-ba200e01d8ba57d9` is replaced by
a complete retained `.tar.zst`, SHA256
`fadd06195fb4b34134c70ff4a7bce88b630aace82e638e1b99c1d4646517fa70`.
All699 files, contents, modes and inventory are compared with the sealed runtime
before removing292072969 generated bytes. The original seal and full manifest
remain recoverable; source, SDK and rollback packages are not removed.
Assembly uses explicit external scratch while preserving the20GiB build-disk
reserve. After device tests, sealed-AMR comparison removes602740676 duplicate
package-stage bytes, including native-library copies; AMR and evidence remain.
