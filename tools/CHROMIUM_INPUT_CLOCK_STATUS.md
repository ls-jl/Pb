# Chromium Input Clock Failure Handling

## Scope

This batch starts from `c08b028`. It fixes real cooperative-seat clock-error
paths; it does not change GPU repaint, full upper-plane alpha coverage,
scene authority, the 50ms clear dwell, swapchain release or frame pacing.
The full GPU-primary adaptation goal remains open.

## Reproduced Defects

- `read_gate()` accepted an unchecked monotonic sample before admission.
- Gesture expiry/replay and the legacy evdev clock fallback also used
  unchecked samples. Failed, malformed or backwards time could retain
  permission or expire buffered input.
- `receive()` retained its initial permission throughout an evdev batch,
  including events after an intermediate revocation.
- A first repair exposed another real boundary: cancellation from inside an
  edge callback could be overwritten by the decoder's remaining SYN_REPORT
  dispatch. Its next fresh contact was then suppressed by stale edge state.

The first five actual-C regression selectors fail against the original
implementation. A sixth selector rejects the intermediate repair. These are
assertion failures, not compiler failures. The private original binary,
five logs and `diagnostics/input-clock-negative-20261020-a.json` retain the
original test/source hashes; later expanded tests are not mislabeled as those
earlier results.

## Implementation

- `pen-time.h` validates syscall success, normalized timespec fields,
  representable nanoseconds and positive microsecond resolution.
- Seat authority and decoder timestamps separately reject backwards samples.
  Kernel timeval fields are validated before multiplication; legacy devices
  still use the checked monotonic fallback.
- Any authority/decoder clock failure revokes permission, scene hints, pending
  admission, gesture replay and quiet-period toggle. Existing contacts receive
  cancellation; their raw state is still drained rather than replayed later.
- A previously trusted timestamp is used only for cancellation. Recovery
  requires fresh authority/visibility and the existing clear dwell; a held
  contact must lift before becoming eligible again.
- Batch dispatch rechecks current permission for every event. Reentrant
  cancellation aborts the rest of SYN_REPORT without restoring delivered
  contacts; the outer edge callback is reset after it unwinds.
- No device clock, kernel configuration, unrelated input device or firmware
  is modified. Browser and MiniApp data directories are unchanged.

## Tests And Evidence

`chromium/tests/test_evdev_seat.sh` builds the actual seat, decoder, edge,
admission and gesture implementations with ASan/UBSan. Weston, visibility and
clock boundaries are mocked, not replaced with an independent policy model.
The clock fixture is part of `npm test` and covers:

- Active contacts, pending admission, triple-tap quiet time and delayed replay.
- Single transient fallback failure followed by further events in one batch.
- Clock failure inside double-contact dispatch and subsequent fresh recovery.
- Zero, sub-microsecond, negative/invalid fields, overflow, backwards kernel
  timestamps and an initial failure without any trusted previous sample.

The frozen full `npm test` exits0 in287.69s; all910 source/test inputs remain
unchanged. `npm run check` exits0 with the existing cnpm recommendation. The
isolated runtime and both AMRs pass84-ELF AArch64/ABI/dependency checks and the
42-patch replay check. Chromium itself is not rebuilt or relabeled.

Y07 `7G12000010905426` alone is tested; the connected Android phone is not
operated. The GPU actor completes all four layouts, trusted corner taps,
failed-candidate double-touch replay, eight advancing WebGL observations and
orderly Home shutdown. Three untraced20-second native dense-page windows
match the retained same-engine/configuration baseline:

| Metric | Before | After |
| --- | ---: | ---: |
| Content updates/s, median |28.7295|28.7374|
| Content frame interval P95 |50.7ms|50.8ms|
| KMS completions/s, median |28.8719|28.9074|
| KMS interval P95 |67.5391ms|67.5308ms|
| Stable PSS + SwapPss |312.017MiB|311.497MiB|
| Peak sampled PSS + SwapPss |333.261MiB|334.071MiB|

Relative5% regression gates pass. The baseline is retained, not an interleaved
randomized run. Absolute pacing tails remain unaccepted. AMR payloads differ
only in the backend, derived runtime/ELF metadata and package checksums.

The ordinary package has no CDP endpoint, capture lease or deadline. Two
actual launcher/menu/keyboard/power rounds pass: request-specific textarea
display, owned Done/Cancel with unchanged address, backend memory, input-gate
restoration and return to a non-busy launcher. Native process shutdown takes
0.749s and0.734s. These owned actions are not natural IME character-input,
selection or composition acceptance.

Final independent audit confirms MiniApp273/birth89 remains sole DRM master,
primary54 live and75/89/103 disabled, no owned app/data/transfer/forward or
process residue, stock Mali preserved, taint0, crash counter absent, capture
closed, MIC OFF, MPP sessions empty and Master134/134 unchanged. No retained
kernel error-pattern matches occur. Archive-verified cleanup removes1648
duplicate expanded runtime files,1148246100 logical bytes, preserving both
AMRs, canonical runtime, source, SDK, predecessor and evidence.

The default platform stage now matches the tested backend
`5dfa0cc8db9da63a2d2575a153883d3264b012975bd62ce7a9c65351d68112ec`.
The measured predecessor is retained in the rollback directory. The first
backup assertion and busy-lock cleanup attempt stopped without modifying
their targets; the explicit predecessor copy and later locked cleanup are
separately recorded rather than rewriting those failed-attempt receipts.

Private receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `input-clock-fixtures-20261020-a.json` | `357f5690484487239dd6214e5a3cc806ec6022e7c2a5f182faefc0e605c073aa` |
| `input-clock-host-tests-20261020-a.json` | `a0fa8b307ce9604aa4586e11711ab94a8929bbaf933ca2540fa0f9e2fec789c5` |
| `input-clock-comparison-20261020-a.json` | `44e092a379b397c9ae8cf6d80070f310e2f9792136d49549ced639c154d6c21d` |
| `y07-input-clock-gpu-20261020-a/receipt.json` | `7615476aa4f78c5dd29a51a7f60e00e9b8329e9c95b0b6c4e3450c78a48629ae` |
| `y07-input-clock-ordinary-20261020-a/receipt.json` | `1e778065b8ee5420dda52a0a78a8c728682882df2afbc7b65cf97886822e4e4f` |
| `input-clock-final-audit-20261020-a.json` | `c922df29b1e5b4fa95e1d813f6f7cb45bf4a6e2ec038a4c4e3cfe1d3913579ba` |

Process-local injected clock failures do not constitute hardware clock-fault
injection or physical tearing acceptance. WPE8449 and user data remain intact;
no cloud-game or Douyin session is used.

## Remaining Boundaries

This correctness fix does not remove the measured full-alpha read bandwidth
cost, PaintTree delay or remaining input-to-presentation tails. It does not
renew second-SKU, complete IME selection/composition, public security,
dependency/license or full-adaptation acceptance. See
[visibility cost status](CHROMIUM_VISIBILITY_COST_STATUS.md).
The later [authority-completion repair](CHROMIUM_AUTHORITY_COMPLETION_STATUS.md)
separately handles files/scenes changing during pixel reads and samples scene
validation time after byte transport; its coverage is not inferred from these
clock-failure fixtures.
