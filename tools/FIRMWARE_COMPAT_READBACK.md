# Firmware compatibility readback

This follow-up starts from the 1.0.12 beta. It does not change the default
driver, system-heap preference, audio routing, or the shipped board/boot pins.
The admission tables can now represent multiple reviewed boot images for one
board. The owner still requires an exact board and full boot digest match, and
the packaging policy requires a matching heap policy entry. Duplicate pairs
and ambiguous board identities are rejected.

## Interpreting a report

- `launch-context`: `legacy_ion_node` and `mali_bound_module` supplement the
  existing Mali and DMA heap inventory. A node's presence is not proof of a
  usable allocator. A GBM `ENOENT` with no system heap does not identify the
  path that failed.
- `boot-evidence` (segment 4): available only after a confirmed CPU first frame
  following `stock-boot-mismatch` in auto mode, while the same authorized
  persistent session remains active. Manual CPU does not read boot. `sha256`
  is the owner's measured full partition digest, not a device identifier.
  `fit_default_kernel_declared_sha256` is an unverified declaration from the
  FIT directory. Compare it offline against a known image; it cannot qualify a
  KO. Export and version marker names do not establish CRC values or a matching
  ABI. No symbol addresses, boot arguments, or raw boot bytes are sent.
- `playback_readback`: the owned Chromium AudioService had a playback PCM open
  during sampling, or the route could not be established. Multiple endpoints
  at one sample are ambiguous. The three mixer values are read-only flags;
  `null` means unavailable, not muted. A PCM open does not establish audible
  sound. Microphone reporting is inventory only, not a capture test.

Readback runs once in the diagnostics worker, within the existing collection
window. It skips additional readback under memory pressure, caps the boot
directory at 64 KiB, and bounds the live symbol scan to 4 MiB and a short time
budget. There is no binary fragment upload: a safe extraction range has not
been reviewed for the affected firmware. The low-priority packet uses the
existing authorized HTTPS queue. In-flight evidence is discarded if the launch
generation or consent changes before queuing.

## Remaining hardware work

- X7 Pro long battery: reproduce GBM failure on the affected stock firmware.
  Keep system Mali borrowed; compare only the confirmed allocator path first.
- Affected Y02 and Orange: compare observed hashes with independently obtained
  stock images. Add a pin only after board, kernel ABI, DT state, sources,
  module ownership and real output/cleanup have been verified.
- Silent Y02: capture the playback readback while the owner confirms whether
  a known tone is audible. Do not choose an alternate PCM or change global mixer
  state based only on enumeration.
