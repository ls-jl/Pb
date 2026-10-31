# Y07 Ordinary UI And Read-Only Primary Inspection

The later [current47 ordinary regression](CHROMIUM_CURRENT47_ORDINARY_STATUS.md)
records fresh Y07 GPU menu/keyboard/power, lifecycle, long-field and privacy
checks after the capture-clock repair. Older artifacts/results below retain
their original scope and are not promoted to the new engine.

## Candidate And Scope

This batch uses the unchanged ordinary CPU/Mali AMRs listed in
[Y07 lifecycle status](CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md): engine
`9996b05a161c...`, JSAPI `a0e243d31a82...`, native spawn/supervisor and app
`8001779591038450`. No frontend, driver, engine or media policy is changed.
The packages have configured touch, auto keyboard discovery, no fixture URL,
CDP, browser capture endpoint, WPE import or diagnostic timeout. They remain
authorized no-sandbox development packages, not public releases.

`ordinary_y07_ui_trial.py` refuses an occupied app/data directory in either
install root, non-AArch64 or unverified geometry. The real production Store
helper seeds **fresh owned test data only** with an offline `about:blank` Home,
zero tabs and disabled auto-hide. There is no web fixture server, debugger or
alteration of WPE data. The original first-SKU collector retains its device gate;
the new Y07 collector explicitly requires 568x1210, framework/touch 180, zero
offsets and the configured input device. Each injected contact first verifies
no existing contacts; remote command status is checked independently of ADB.

## Read-Only Static UI Tool

`tools/diagnostics/pen_primary_snapshot.c` is an optional diagnostic, not part of
the AMR or browser runtime. It replaces framework screenshot calls for these
Y07 tests; **no `miniapp_cli capture` is called**. The tool never modesets,
commits a plane, acquires/drops master or calls into the framework renderer.
It requires the kernel client table to show MiniApp as sole DRM master and the
new diagnostic client as non-master. This avoids relying on the vendor's root
AUTHMAGIC-based `drmIsMaster()` heuristic. Atomic client capability exposes
read-only binding properties; it does not perform a commit.

Only an unscaled primary ARGB/XRGB linear framebuffer matching the active mode
is accepted. DMA-BUF mapping is `PROT_READ`, CPU access has paired READ sync,
pitch padding is excluded and all imported GEM handles, mappings and FDs close.
Two pixel samples 40ms apart must agree. Binding, format, pitch and exported
DMA-BUF inode identity are rechecked, including same-FB-ID/other-buffer reuse.
Changed pixels/binding return 75 without output; other failures stop the test.
PPM publication is private, atomic and never overwrites an existing file.

The host verifies the actual MiniApp primary owner/geometry and unchanged
MiniApp PID/birth/crash counter/taint around every snapshot. Accepted images
are rotated 180 degrees into the native logical coordinates. Only static
launcher labels and the MiniApp keyboard action rail are inspected. The hole
itself is black in this layer: these images **do not prove browser pixels,
buffer leases, physical scanout stability or absence of tearing**.

Native ASan/UBSan executes the real tool with controlled DRM metadata and real
FDs/mappings/output. Cases cover client/capability refusal, formats, geometry,
sync failure, changing pixels, FB replacement/ABA, padding, no-overwrite output
and FD/GEM cleanup. Host tests exercise strict owner/status parsing and unsafe
device/data preflight refusal. The Store fixture tests run its real sanitizer
build, confirm zero ordinary tabs and reject existing data unchanged.

## Actual Ordinary Actions

The actor locates the actual green launcher control in the read-only image,
then physically clicks it. Each of two rounds requires a fresh presented
session and live supervisor identity. Native logs confirm Tabs, overflow,
History, Bookmarks, Profiles, Privacy, Settings and Appearance navigation.
Appearance must report the real renderer; process maps verify CPU or scoped
Mali rather than accepting a CPU fallback as GPU.

Address editing requires a session-bound request, request-specific textarea
panel evidence and no global-backend request. The first round clicks the
MiniApp-owned **Done**, using the public getter to submit the unchanged
`about:blank`; only this verified terminal learns textarea. The second round
uses the learned backend and clicks owned **Dismiss**. Both wait for native
completion, removal of the request and actual Weston gate recovery. Merely
focusing/showing or initially cancelling is not sufficient backend evidence.

Overflow power then requires native `user_shutdown/code=74`, storage completion,
child exit and MiniApp's actual "browser closed" return notification. A second
snapshot verifies the launcher button label matches its pre-start label even
when the status line shifts its position. A new physical click, not CLI frame
navigation, starts the second session.

This does not retest character input, deletion, Chinese, OOPIF, noncollapsed
selection, composition or a natural system-IME terminal. In particular, the
known Y07 natural Confirm limitation is **not** relabeled as fixed. Wider
settings/data operations, rotations, heavy-page performance and the previous
firmware Skia fault remain separate gates. Failed setup/collector attempts are
retained separately and never counted as complete hardware runs.

## Results

- CPU: `y07-ordinary-ui-cpu-20261017-g/receipt.json` verifies both rounds;
  presented-start times 1.205/1.252 seconds, power child-exit 0.739/0.743 seconds.
- Mali: `y07-ordinary-ui-gpu-20261017-a/receipt.json` verifies both rounds;
  presented-start times 1.866/1.939 seconds, power child-exit 0.747/0.742 seconds.
  Actual renderer is `gpu/essential=1/hardware=1/compositing=enabled/mali=1`;
  Browser/Renderer/Zygote/services do not acquire Mali mappings.

Both receipts match the current collector inputs and the same package hashes
as the existing hard-linked ordinary delivery. CPU receipt SHA256 is
`cb0a28b0944e8158a7dd063d510b8559e0d3c9a312ac423c1d32e05e3226e852`;
Mali is `cca94dc86d9ce04dfb61dc9109b6419bdf51f8d0bc3541b407b98a272de670cb`.
No new AMR or engine rebuild is needed for this diagnostic-only batch.
Complete `npm test` passes, including the new native sanitizer/host tests;
`npm run check` exits zero with the existing optional cnpm recommendation.

These are functional timings, not matched startup/performance comparisons.
The actor removes its fresh test app, helpers and processes, restores registered
Home, preserves MiniApp 3037/birth 2040343 and verifies the owned overlay is
disabled. The original crash counter remains one, not reset to manufacture a
clean baseline. Full adaptation and public release are still unaccepted.

## Current 9b0f Ordinary Delivery (2026-10-18)

The later engine9b0f adds the default-off sync-file experiment. The **default**
sync path is separately checked here; none of the opt-in timing/media results
promotes that feature. CPU and private Mali ordinary packages retain the same
a0e JSAPI, frontend, official direct MPP and native spawn/supervisor. They have
no CDP/capture endpoint, test URL, WPE import, GPU override or session deadline.
These are fresh packages, not renamed9996 archives or inherited receipts.

Unstripped engine SHA256:
`9b0fccdf873146fe60f66d264f7b9b925e1baa8b882c94fd1921930684a413bb`.
CPU runtime is `pen-cpu-m150-9b0fccdf8731-90a49e17` (manifest
`2a5209db7c9fb8598a5b3b07e62a1d20470cbec03fb53fe69308263e256cf2a2`);
private Mali reuses `pen-m150-9b0fccdf8731-bb23b99d` (manifest
`777a5604b5041dd7568b4b0d58f98a2a2cb8c4319b2498d365aa27befe2f46a4`).
Both exclude the disputed plugin; CPU excludes Mali and KO entirely.

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU/VPU | `miniapp-psjm5b7i` | `47d0845784d91f420e67c8a893687353c1c21fa91e458bd9eefca038e4c53a0e` |
| Private Mali/VPU | `miniapp-4ghjvqmh` | `6373ee692d593c39d9754a2d2eb8941f3ddba4d6a9980318857e24c54c797926` |

### Actual Scope

Only Y07 serial `7G12000010905426` passes these ordinary actions. The collector
now records the explicit serial, architecture, hostname and real screen/touch
configuration in each receipt rather than relying on the spoofed `Nexus_4` model.
A host test executes the actual receipt initializer and asserts serial-bound ADB
commands; the three unsafe architecture/data/geometry refusal fixtures remain.

Each variant completes two physical launcher/Tabs/overflow/History/Bookmarks/
Profiles/Privacy/Settings/Appearance rounds. Renderer tuples are actual
`cpu-off/1/0/disabled_software/0` and `gpu/1/1/enabled/1`; process maps independently
verify no Mali in CPU and scoped GPU/Weston-only mappings in Mali. The first
unchanged address uses owned textarea Done, the second learned-backend Dismiss;
request-specific panel evidence, no parallel global request, native terminal
and real scene-gate recovery are required. No character input, noncollapsed
selection, composition or natural system-IME terminal is certified here.
Power exits with74, waits for storage completion, restores the actual launcher
label and permits a fresh click/reentry without CLI frame substitution.

| Variant | Presented-Ready Seconds | Power Child-Exit Seconds | Receipt SHA256 |
| --- | --- | --- | --- |
| CPU/VPU | 1.243 / 1.272 | 0.739 / 0.728 | `f165cfccc239c6122d3bea7e8881d2c1f5b25f83e527f5a42e246168dd897529` |
| Mali/VPU | 2.263 / 1.937 | 0.931 / 0.729 | `33e5ba784bd755d5cbbe78dc44579f6ff9eb3b42221aff436475e3f6aeb080b6` |

Raw receipts remain in `y07-current-ordinary-{cpu,gpu}-20261018-a/receipt.json`.
These are functional timings, not matched startup/performance comparisons.
Parent3037/birth2040343, crash1/taint0 remain unchanged; owned apps/processes,
plane75 and modules are released. WPE/default/data are not touched.

The separate MEB CPU attempt `meb-current-ordinary-cpu-20261018-a` stops **before
browser startup**: a foreign `PL-HISTORY-3 / PL-HISTORY-2` MiniApp floating menu
obscures the launcher. The original screenshot and failed/restored receipt
SHA256 `06f81d7b8a75d691fed436f9676fa6084760c993ea21f3c4db1d99eb69db82b9`
remain. The controller does not close that foreign UI, relax image recognition
or assign Y07's pass to MEB. No MEB GPU module is loaded and ARMv7 is excluded.
The source/owner of that floating menu is not established by its label.

### Sealed Artifacts And Tests

Private delivery:
`/srv/wpe-build/chromium-pen/deliveries/ordinary-y07-9b0f-20261018/`.
Its `cpu-clean/` and `gpu-private/` directories hard-link their sealed AMR,
package receipt and actual device observation. The generated delivery manifest
has SHA256 `5bbea7ff4c8123778787a922709d5ddcc3853acbe0c5d0bb462c915f65c88e0d`.
Before publication, the sealer rehashes every runtime ZIP entry, verifies source/
collector inputs, device identity, actual outcomes and archive/receipt binding.
It explicitly leaves full-adaptation, public-release and sandbox acceptance
false. Choose one variant; both use the independent app8450 ID and must not
overwrite an existing8450 installation/data. WPE rollback remains separate.

The full frozen suite passes in `current-ordinary-frozen-npm-20261018.log`,
SHA256 `75b0daaa9679bdf015058a8d026589e476f266d3be04b1664cf246966c4f0417`,
including native ASan/UBSan. `npm run check` returns0 with the existing cnpm/
Node warnings. Archive-verified pruning removes only12 generated assets/libs
trees from the three new package stages:2400 files,1601012064 logical bytes,
zero mismatches. Archives rehash unchanged. The receipt
`current-ordinary-copy-prune-20261018.json` SHA256 is
`36d7eeac60910713a3bb1c8fcca7ab2efa8b9f7c44f35e7077e457d8cde925d6`.
No physical disk-saving, permanent installation, full browser, other-SKU or
public-release acceptance follows from these bounded observations.
