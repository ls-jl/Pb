# Performance settings and host OCR model lease

Branch: `feat/performance-npu-background`, based on `fd711643` (app 1.2.1).
No application ID, database schema, kernel, firmware or system library changes.

## Ownership

- Settings live at `pb://settings/performance` and
  `pb://settings/performance/background`. NPU release defaults off; background
  behavior defaults to close. Both are device-global application preferences.
- The MiniApp native bridge owns the OCR lease on a background worker. The
  browser owns neither firmware object pointers nor firmware queue locks.
- `BrowserOcrQueue.h` is a version-bound adapter for the ordinary Y02 firmware
  actually measured here. Four existing library digests, exported symbol
  offsets, object shapes and live engine pointers must match before access.
  Unknown firmware reports unsupported; it is not admitted by a model name.
- Stop new capture through the owner's existing gate, then obtain the same
  dispatch mutex held throughout capture processing. Check capture, active,
  recognition and produced/processed counters under their own locks before
  releasing models. A scan-trigger flag is not a drain acknowledgement.
- Hold dispatch exclusion until models are reloaded through the owner's own
  configuration path and the owned gate is restored. Respect another client's
  gate. Partial release, failed reload or failed gate restoration must not
  unlock dispatch against absent models. Recovery attempts are bounded; an
  explicit state change or new session permits another recovery batch.
- Retain the already-drained OCR/stitch worker threads. The vendor uninit
  wakes outer task semaphores only and hangs joining workers at inner image
  or OCR waits after a scan. A failed second browser session exposed this;
  bounded debugger calls to the two missing sem_post operations recovered the
  host without a restart. Production does not use the debugger or this uninit.
  It releases the models only and lets owner reload reuse the parked workers.
- Reload requires at least 256 MiB MemAvailable for the measured model pair
  and scratch space. Insufficient headroom retains the lease and reports
  recovery failure rather than forcing allocation into the shared host.
- Native session cancellation survives Vue page disposal. A closing browser
  finishes resource teardown before the worker reallocates its models.
- `performance-preferences.v1` and `performance-state.v1` are bounded, private
  application files. Replies are session-bound. Host focus observations expire;
  a previous session cannot retarget a replacement browser.

## Background behavior

Close uses the existing save/exit path. Freeze hides and freezes Chromium pages;
it does not SIGSTOP the shared MiniApp or browser process group. Reduced activity
hides pages and uses Chromium's ordinary background throttling. Destroying the
outer page still stops its owned browser, regardless of the selected policy.
Input/display permissions remain independent and are revoked while covered.

## Focused validation (2026-12-10 to 2026-12-11)

Only ordinary Y02 was mutated. All other connected devices were left alone.
Private raw evidence is outside Git under:

- `/srv/Pb-build/Pb/acceptance/performance-npu-20261210`
- `/srv/Pb-build/Pb/observations/ocr-release-y02-20261210`

Source checks passed for policy/lease ownership under ASan/UBSan, actual
preference callbacks, browser lifecycle background modes and internal-page
in-place rendering. ARM64 engine, platform, native bridge and GPU helpers were
rebuilt; runtime admission retained firmware ABI, dependencies and source binding.

First actual browser session:

| Host measurement | Before release | Released | After browser exit |
| --- | ---: | ---: | ---: |
| PSS, KiB | 340370 | 86630-86634 | 330562 |
| SwapPss, KiB | 36896 | 14700 | 30488 |
| RKNPU mapped PSS, KiB | 212492 | absent | 212492 |

Combined host PSS+SwapPss dropped by about 269.5 MiB in that session. This
includes reclaimable CPU allocations; the NPU mapping itself was about
207.5 MiB. Samples are sequential, not an atomic whole-system memory saving.

Screen-off checks retained the same owned process identities for freeze and
reduced activity, restored foreground operation on wake, and closed normally
for close mode. Models were restored while hidden and released again on return.
The MiniApp host identity and system boot identity remained unchanged.

After browser exit, a separate temporary observer ran synthetic inference on
both restored host models without loading replacement models. The real host
capture queue then completed one capture: produced=1, processed=1, all busy
flags returned to zero. The observer did not retain images or recognized text
and was uninstalled. This is not a paper-text recognition accuracy result.

The final packaging and data-restoration receipt is recorded separately in the
same private acceptance directory; first-pass measurements must not be relabeled
as a different package's measurements.

The revised model-only lease passed three host cycles, each followed by
successful inference on both restored models and a completed real capture.
Produced/processed counters advanced 1 -> 2 -> 3 -> 4, all busy flags cleared,
and NPU mappings disappeared during release. The temporary observer was removed.
This result is in `models-only-three-cycles-v8`, not the earlier failing AMR.

Full measurement ordinary 1.2.1 AMR SHA256:
`4147b32ae0a004f3c89fd1ef1497d62f4134f8043828facbc5185ab75891fa18`.

On this measurement AMR, the same browser session and performance page measured
445303-445535 KiB combined host PSS+SwapPss with models resident versus
198991-198999 KiB released. Conservative paired reduction: 246304 KiB
(240.5 MiB), with essentially unchanged SwapPss. RKNPU mapped PSS changed from
212492 KiB to absent. Model release retained the worker threads as designed.
The final AMR also passed screen-off freeze, reduced activity and close checks.
After its exit, both restored host models passed inference and real capture
advanced 4 -> 5, with all queue busy flags cleared. See
`final-memory-pair.json`, `background-final-*.json` and
`final-browser-recovery-v9/result.json` in the private evidence roots above.
First- and second-pass AMRs are diagnostic history, not usable rollback builds.
The final device cleanup restored the original browser data inode and verified
persistent file hashes. No owned browser processes, added kernel modules or
application swap remained; host and boot identities matched the initial census.

Current-source delivery AMR SHA256:
`cece6893940dfb0e8aadca3f5b31e4ad5e0c7852893b23e6354f9bf629ad47e5`.
This also includes a recovery-only guard: returning to foreground cannot skip
an already pending gate restoration. It passed browser entry, actual model
release (NPU mappings absent), normal exit and restored two-model inference;
real capture then advanced 5 -> 6. Receipts are `current-final-smoke.json`,
`memory-current-final-release.json` and `current-final-browser-recovery-v10`.
The quantitative pair and three background cases above retain their own AMR
identity instead of being relabeled as this final smoke window.

## Cleanup and limits

Approved cleanup retired old AMRs and obsolete expanded engine payloads only.
All 1.2.0/1.2.1 AMRs, current and rollback runtimes, SDK, source, licenses and
test records were retained. The retirement index is outside Git at
`/srv/Pb-build/Pb/observations/performance-npu-cleanup-20261210`.

No release, server upload, branch merge or push is part of this task. Other
firmware layouts, paper scanning accuracy, and exhaustive background Web API
behavior remain outside the ordinary-Y02 focused acceptance.
