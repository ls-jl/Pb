# Home Observer Native-Return Ownership

2026-10-19. This MiniApp-only change keeps engine9b0f and JSAPIa0e unchanged.
It does not repair firmware that ignores external `closeTextEdit(uuid)`.

## Reproduced Failure And Repair

Actual `SystemHomeObserver` tests inject synchronous reentry at the native
configuration getter and `getTopApp` boundary. The old return could overwrite
replacement configuration, set its ownerSeen/departure fields or clear its new
manager. The initial15-case suite fails10 cases on the original source. This
is deterministic production-controller evidence, not ten natural device bugs.

Operations now retain generation, exact session, manager and configuration
identity. Successful and throwing native returns must still own all four before
changing state. Stop/restart with the same session string is still a different
generation. Optional import checks ownership before loading, before reading
module exports and after export getters; old rejection handlers cannot affect
the replacement. Departure-time reads also revalidate ownership.

The final20 cases include both native/legacy departure paths, foreground proof,
stop/same-ID restart/replacement, throwing returns, cancelled imports and export
getter reentry. A follow-up red fixture separately exposes a late export getter
being read after stop; the final pre-access guard repairs it. Current valid
manager failures and the15-second slow-IME grace remain covered. No new timer,
foreground IO loop, private input-app signal or unscoped app closure is added.

Final source SHA256:
`a3d3aada3c37a31c376c8a6ddc2e7f366e319cec9fd828afc14449752e8e75a3`.
Test SHA256:
`00f139e7fabaa49f98ca6113c63fdaab7e5bf2405698f5df088f2d85f97c03c9`.
The new suite is part of `npm test`. Final frozen full log
`home-observer-ownership-final-npm-20261019.log` SHA256:
`241e75cabc87ea81fd0013abf7fb3af4cfd1aecb7b4aa9cddbf9f45f8dd6d3df`.
It passes all checks and existing native ASan/UBSan suites; this JavaScript
repair does not constitute a full Chromium sanitizer rebuild. `npm run check`
exits0 with the existing optional cnpm recommendation/Node warnings.

## Exact-Final CPU Physical Home

MEB serial `MEB0400008900794`, AArch64, native960x266. Final diagnostic package
`miniapp-7msr1hlc`, SHA256
`c0279c24ee589d6180924930d3299a1309e63012c5762419dbc09e0c976e3152`,
uses the final source, CPU runtime `pen-cpu-m150-9b0fccdf8731-90a49e17` and
JSAPI `a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.

Two consecutive sessions naturally confirm/cancel password, multiline textarea,
formatted contenteditable and closed-ShadowRoot fields, including rich-text
backspace. Each then opens a real keyboard and presses the verified hardware
Home key; no reboot or state reset separates sessions. Twenty real activations,
one request per activation and unchanged cancellations pass. Second-session
wrong/absent-session replies are rejected, using the actual first session ID;
normal physical input continues afterward.

Native orderly exits take0.833/0.844s, with one terminal per pending request,
storage completion and five passive seconds without restart. The terminals are
`cancelled/window_destroyed` and `cancelled/user_cancelled`, not two fabricated
identical reasons. Both Home images match inspected stock Home, SHA256
`39070457c1b294cafcdad8c1a20a7fdddccbbd942134bdb98c2e478f8d16a3ee`.

Private final receipt `home-observer-ownership-physical-cpu-20261019-b/receipt.json`,
SHA256 `1dd264f88d4a9183292606be89574de42a09090ffb35ada5bf81c7929cef2d06`.
It passes restored=true; independent reads confirm MiniApp2752/birth5863221,
crash0/taint0, no browser/compositor/supervisor/modules or app8450 roots. Owned
forward19381 is removed and unrelated19317 preserved. WPE and user data remain
untouched. The earlier `-a` receipt belongs to the intermediate source and is
not relabeled as final acceptance.

## Rebuilt Ordinary Candidates

Both final ordinary packages use auto keyboard, configured input, no test URL,
CDP, capture or session deadline, and the final source hash above. Native runtime
hashes/provenance, archive contents, ABI and static dependency closure pass.

| Variant | Directory Under `/srv/wpe-build/chromium-pen/packages/` | AMR SHA256 |
| --- | --- | --- |
| CPU-clean | `miniapp-fypedfpl` | `673a1c33e4707772607b3287bf0899ee216db0266b01e3cf7bd13512d65d5553` |
| Private GPU | `miniapp-_l1adgui` | `5acf7107f421af4cc7de79952eb72b95fe9953ec7eef463c32499b4256d8ad70` |

These ordinary candidates are host-built, not newly installed/accepted. GPU
keeps existing-device-only policy; no kernel candidate is packaged or loaded.
The first build correctly refuses a stale default JSAPI manifest; the successful
build explicitly selects the source-matching stage without editing its receipt.
Intermediate packages/logs are retained as intermediate evidence only.

Programmatic Home's firmware orphan editor, Y07/natural textarea terminals,
arbitrary selection/composition and full performance remain separate gates.
The expanded capture/encode objective supersedes the old receive-only target;
these existing packages still deny capture until explicit permission and real
capture adapters are implemented and validated.
