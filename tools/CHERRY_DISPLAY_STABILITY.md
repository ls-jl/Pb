# CHERRY Display Stability Work

Status: active investigation, not a completed display fix.
Branch: `fix/cherry-display-stability`, forked from `dev@1bc1606`.

## Rollback Baseline

- App ID and version stay `8001237796221269` / `1.1.4`.
- Ordinary AMR:
  `/srv/Pb-build/Pb/builds/portal-1.1.4-20261207/packages/miniapp-n1gt6g9j/8001237796221269.1_1_4.amr`
- SHA256:
  `0d6260b1bf0205a328f561b4419ce34de7e353044ba9812cce7f72a0595f9cd0`.
- Preserve user data, known-good GPU provider, original firmware, kernel, boot,
  device tree and system libraries. Operate CHERRY only.

## Evidence To Resolve

The user confirmed white/black flashes while a page was static or scrolling,
not only during transitions. Earlier sampled plane pixels and ordering were
correct; they did not measure final emitted light. The flip-event comparison
and parent-compositor v3 experiment have no completed optical acceptance.
Do not mark either as a successful fix just because its protocol or snapshots
passed. See `CHROMIUM_CHERRY_PLANE_FILM_STATUS.md` and
`CHROMIUM_PARENT_COMPOSITOR_STATUS.md`.

## Stages

1. Freeze the baseline and retain exact source/build/archive identities.
2. Reproduce using one controlled colored page, native scrolling and no pixel
   readback during the first observation windows. Separate CPU/GPU, display
   revocation, commit/completion and producer-buffer lifetime evidence.
3. Compare the unchanged direct KMS path with the existing fenced DMA-BUF
   parent-compositor path, using the same current engine and driver bytes.
   Keep the system compositor as sole KMS submitter in the latter comparison.
4. Fix only demonstrated ownership, synchronization, scheduling or surface
   integration defects. Keep experimental policy isolated until accepted;
   no model-name fallback, permanent firmware change or silent CPU switch.
5. Validate static output, scrolling, keyboard, hot rotation, fullscreen,
   system takeover and cleanup. Correlate physical-panel observation with
   session-bound evidence. Record unavailable observations as pending.

Keep implementation and acceptance commits separate and individually
revertible. Do not merge dev/main, push, publish or increase the version as a
side effect of this goal. Restore the baseline ordinary package after an
unaccepted comparison and remove only this task's processes/tools/resources.
