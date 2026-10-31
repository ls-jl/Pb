# Global Keyboard Long-Text Compatibility

2026-10-20, based on `1b4fbe8`. This batch repairs the shared MiniApp global
keyboard wrapper, not Chromium constraints, the native engine, drivers or IME
selection/composition. Full adaptation remains active.

## Reproduced Failure

`KeyboardSession.open()` silently reduced every positive maxlength above4096
to4096. Native Chromium correctly requested8192 for a field containing5000
valid ASCII characters, but the external editor could not append another key.
Two ordinary X7 control trials reproduce this: no-edit Confirm retains5000,
then physical Q/Confirm still leaves5000 and zero input events. This firmware
blocks the edit; **silent truncation or data loss was not observed**.

The actual old production source (`1b4fbe8`, SHA256
`0aa6a315cf6ce54938488b5bbe3520008728d8404c54fdb5e9174a2e27b8dffc`)
also fails the new host regression with actual4096 versus expected8192. An
earlier host test had a helper-return TypeError; that failed fixture log is
retained separately and is not the product reproduction.

## Fix And Test Boundary

- Preserve positive integer hints up to32768, matching the native bridge's
  surrounding-text bound. Keep defaults, small limits and unlimited `-1`.
- Log only forwarded maxlength and UTF-16 unit count alongside the existing
  UUID. Do not log input text or add undocumented keyboard API fields.
- Native HTML constraints remain authoritative; this is not an unlimited-input
  policy or certification that every firmware supports every32768-unit value.
- The ordinary local fixture publishes bounded metadata through the normal
  saved tab title. Only fixed test strings are compared; input bodies are not
  persisted in its title or report. Physical touches and natural system
  Confirm/Cancel drive the test, without CDP, a browser capture endpoint,
  protocol-peer replies or injected DOM setters.
- The fixture deliberately places the caret at the end. These ASCII tests do
  not accept interior selection, Chinese composition or arbitrary Unicode.

New host tests cover the actual production wrapper, typed/owned fixture
metadata, blocked/clipped edits, natural cancel checks, fresh-store URL
allowlisting and refusal of mixed/unmeasured device workloads. The real
BrowserStore fixture helper passes host ASan/UBSan tests. This does not mean
the proprietary system input method ran under sanitizers.

## Hardware Results

Only measured ARM64 X7 `MEB0400008900794`, CPU/native960x266, global backend:

| Action | Before | After | Native input events |
| --- | ---: | ---: | ---: |
| No-edit Confirm | 5000 | 5000 | 0 |
| Physical Q, Confirm | 5000 | 5001 | 1 trusted |
| Physical Q, Cancel | 5001 | 5001 | unchanged at1 |

Both fixed trials pass all three actions. Every exact request has page-hide
display evidence, one natural terminal and forwarded maxlength8192. The matched
control/fixed collector hashes are identical; older failed controls stay failed.

The new archive separately passes two ordinary launcher/menu/address-keyboard/
power rounds, including remembered global selection, Confirm/Cancel and restored
launcher text. Ready1.286/1.244s, power cleanup0.759/0.739s are observations, not
a comparative performance claim. Ordinary camera/PDM Deny/retry, Allow, native
Stop, control-center revocation and Home also pass without debug flags. The
previous four-direction cross-process capture matrix belongs to its older
frontend archive; it is not relabeled as a matrix for this new archive.

## Artifact And Receipt Identity

Private evidence is under `/srv/wpe-build/chromium-pen`.

| Artifact | SHA256 |
| --- | --- |
| Control AMR `packages/miniapp-2yadanl9` | `36216b8f1d52aa76d3b29bc49ed3e7990bdd38f2d40b8608da833c0030bb94f0` |
| Fixed AMR `packages/miniapp-_6suv0e1` | `e5dc4e873b453070d8db14935910951aca7543163e195976511ddd44bed00e6a` |
| Fixed keyboard.js | `cacb56974d5c684be26f5289387c895328c6b00e935740399880f286572f4a65` |
| Unchanged JSAPI | `d143554fbc8e27b1d90f190be0f6af8e166c4dee20971b4906ca4b1e56523be2` |
| Unchanged packaged engine | `7c05a57fe7abc41503d8f9d532622c2a8680f46aa7d2f2e57de54ea8311d6223` |

Every archived payload is compared: only frame.js and its corresponding
manifest size/MD5 certificate change. All other manifest fields and payloads
are equal. No new engine/native build is claimed. Comparison receipt
`diagnostics/ime-long-package-comparison-20261020-b.json` SHA256:
`882e41e4cf1f0424c3e2e76da2bd77bd2b813f549b48bd73205ddd02eb081c19`.

| Receipt under diagnostics/ | SHA256 |
| --- | --- |
| `ime-long-baseline-meb-20261020-b/receipt.json` (expected failure) | `17b3ebedf23e1c2ea43edaae1048da615270520aa22d852b50987ed389fe0274` |
| `ime-long-fixed-meb-20261020-a/receipt.json` | `a3ed0e4ccda26ae9d6c7fa108c92e8df50b0f3e962e979a63c4b9cfb16d85fbc` |
| `ime-long-fixed-meb-20261020-b/receipt.json` | `4107a4f2813e6122e7fef7a2152c5943279dd369b6c2a29040ec2094669f788a` |
| `ime-long-ui-regression-meb-20261020-a/receipt.json` | `84fb5ba6db6c3493c3865bcc26aa023b1afa25c2fb0289fea1e466278bd6ff5d` |
| `ime-long-capture-regression-meb-20261020-a/receipt.json` | `dea3bd5aa3b398ad2991d2d07951a1554e742332784d337c345f8412e7ea1bc6` |

`npm test` passes, including existing keyboard lifecycle and cleanup coverage.
`npm run check` completes with the existing cnpm recommendation/http_parser
deprecation; AMR packaging retains the existing theme/native-module warnings.

## Cleanup And Open Gates

Independent final audit confirms all six trials restored, old fixture identities
gone,8450 absent, owned plane75 disabled, no browser/Weston/supervisor/WPE,
closed PDM/camera/encoder resources, MIC OFF and no forwards/owned listeners.
MiniApp/CaptureFrame/rkaiq identities are unchanged; crash count0 and kernel
taint4096 retain their baseline. There is no Mali node or browser-loaded module.
Audit `diagnostics/ime-long-final-cleanup-20261020-a.json` SHA256:
`bf22f92a3c706351de99a21507d13a534a3419baf2982db89d30e3d5ebdea78c`.
Xiaomi6 was inventory-only; WPE8449/user data were not replaced.

Before packaging, only eight byte-verified duplicate expanded-runtime subtrees
were pruned, reclaiming1946777120 logical bytes. Sealed AMRs, canonical runtimes,
SDKs, source and rollback evidence remain. Receipt
`diagnostics/ime-long-staging-prune-20261020-a.json` SHA256:
`18ffa68f33b68cb3467f0ef5f82c029ed23c6fc8ef2366a4672167043b106980`.
Do not assume those historical expanded staging paths still exist.

Y07 textarea, GPU/rotated long-input behavior, noncollapsed range/composition,
full performance, matched-kernel hardware and license/sandbox/public-release
gates remain open. See `CHROMIUM_IME_CONSTRAINTS_STATUS.md` for the actual public
SDK limitation. No private IM_PANEL protocol, unknown vtable or fake composition
event is substituted for that missing interface.

## Current45 Ordinary GPU Follow-Up, 2026-10-21

The ordinary collector now admits one explicit measured Orange/native GPU
long-field path through the existing retained-module guard. CPU behavior is
unchanged; unknown ownership, an autoload-capable archive, a packaged KO,
unmeasured device/rotation or mixed capture workload remains rejected. Shared
renderer checks are extracted rather than copied: the GPU trial opens native
About, requires actual hardware renderer state and PID/birth-checked scoped
maps before entering the unchanged long-field workload. A new preflight test
admits this combination only up to a deliberately failed host boundary, without
device access. Existing blocked/truncated-edit and cancellation tests remain.

Two independent fresh8450 installations use the unchanged current production
engine/runtime/MiniApp archive from `CHROMIUM_ORDERLY_SHUTDOWN_STATUS.md`:
`packages/miniapp-4q_cnrvx/8001779591038450.1_0_0.amr`, SHA256
`ef7d9c51725aade2fe71a0a30a7c321e871880ed7729a755b8e02eab91a2459c`.
There is no new native/engine build or keyboard behavior patch in this batch.

Only Orange `MEB0400008900794`, native960x266/page960x222, receives input.
Both cases show actual Mali GPU, scoped loading and exactly three distinct
web-input requests with natural system terminals:

| Action | Before units | After units | Trusted input count |
| --- | ---: | ---: | ---: |
| No-edit Confirm |5000|5000|0|
| Physical q, Confirm |5000|5001|1|
| Physical q, Cancel |5001|5001|unchanged at1|

Each observed UUID forwards maxlength8192 and the complete initial unit count.
Field content equality is checked inside the fixed test page; only bounded
metadata is retained in its normal saved tab title. Raw input text is not logged,
and no DOM setter, protocol-peer response, CDP or browser capture lease supplies
the result. The caret remains collapsed at the end. This does not newly accept
Unicode, interior/noncollapsed selection, composition, rotated fields or the
Y07 textarea backend. The earlier CPU receipts keep their original hashes/scope.

Home exits are session-matched orderly143,0.674/0.659s. Browser/Weston/supervisor,
owned fixture server and test8450 are removed. MiniApp3045/birth1391209, crash0,
taint4096 and the explicitly retained legacy module rows/users remain unchanged;
GPU returns to suspended/zero. Existing modules are not an accepted unload cycle.
WPE8449 and user data stay untouched. No cloud-game or Douyin test occurs.

Private receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `ime-long-orange-gpu-current45-20261021-a/receipt.json`.
- `ime-long-orange-gpu-current45-20261021-b/receipt.json`.

Receipt SHA256 values, in that order:

```text
c17ea7ccf43044900c90d9800265dd008e1e1dd34975eb1530d90147afca9436
4b0c555b7b75e4b20e04b97b6c7fdefcd2cd9542638c89dcd9d7bea83906d767
```

The final full `npm test` passes with the tested collector unchanged. Private
log: `logs/ime-long-gpu-host-tests-20261021-a.log`, SHA256
`f9034885fcf7a6cc70249b8750267de87c2eece326b75950b4df6f07fb236fa8`.
`npm run check` finishes but still reports the recommended missing `cnpm` tool;
this is not recorded as a clean environment check. Final read-only Orange
verification finds no browser/Weston/supervisor process, browser plane75 disabled,
MiniApp primary54 still active, and Mali suspended/utilisation0 on the same boot.
No kernel, boot, recovery, DTB or module state is changed by this verification.

The same sealed AMR/canonical runtime is reused without creating an expanded
package cache. Current driver work is constrained by the user's explicit
no-system-kernel-modification instruction in `CHROMIUM_GPU_PRIMARY_GOAL.md`;
this input evidence neither installs nor clears a replacement-kernel candidate.

## Current45 Ordinary Y07 GPU Textarea, 2026-10-21

The ordinary Y07 collector now admits a separate explicit native/GPU long-field
workload, with no capture, compositor-loss or visibility experiment mixed in.
It requires the restored measured public-keyboard reference before device
access. The same bounded metadata decoder accepts only its explicit568x1130
content viewport or the existing960x222 viewport. The diagnostic page moves its
field inside narrow screens; normal controls and the packaged browser are
unchanged. Five real-actor fault tests cover direct input, measured literal
candidate selection, foreign sessions, unknown layout and truncated returns.
Preflight tests reject foreign/mixed scopes before archive/device mutation.

Two fresh app8450 installations reuse the sealed current45 GPU AMR above,
SHA256 `ef7d9c51725aade2fe71a0a30a7c321e871880ed7729a755b8e02eab91a2459c`.
There is no new engine/JSAPI/runtime build or production behavior change. Y07
`7G12000010905426` uses its existing built-in GPU on its unchanged stock kernel;
no module is loaded/unloaded and no boot/recovery/DTB is written. Native About
reports actual hardware GPU and the collector checks scoped Mali process maps.

| Real action | Initial units | Before terminal | After terminal | Trusted input total |
| --- | ---: | ---: | ---: | ---: |
| Unchanged, owned Done |5000|5000|5000|0|
| Q, measured literal candidate, owned Done |5000|5001|5001|1|
| Backspace, owned Dismiss |5001|5000|5000|2|

Append and deletion are observed in the webpage's ordinary saved title **before**
the terminal tap. Every request carries maxlength8192, the complete initial
value and an end-collapsed UTF-16 caret. The title contains bounded metadata,
not text. Each system-key tap rechecks the current request/session and blocked
browser input gate. Exact public-key images are checked before character taps;
the candidate is separately verified, not guessed via a predicted Space word.
No global backend opens, no extra request appears, and fresh clear scene
authority returns after each terminal. Dismiss intentionally retains the already
applied deletion; it does not promise transactional rollback of live previews.

These are MiniApp-owned Done/Dismiss, **not** a new natural firmware-terminal,
composition, arbitrary selection, Unicode-long-field, OOPIF or rotated-long-field
acceptance. Earlier Chinese/short/OOPIF receipts keep their original scope. The
missing public native range/composition interface remains explicit.

Private receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `ime-long-y07-gpu-current45-20261021-a/receipt.json`, SHA256
  `a174587d84f638d3febedf031b31bc1be294bc92b40880da0b98a0bba3ddc193`.
- `ime-long-y07-gpu-current45-20261021-b/receipt.json`, SHA256
  `9dab58eab983735afe1f6c2d0307f0ba8c01029712634920e7540a8b38da1640`.

First-ready observations are2.523/2.365s and orderly Home cleanup0.628/0.636s;
these instrumented functional observations are not performance promotion. An
independent audit verifies all recorded collector/helper/page hashes against
the frozen current inputs, distinct sessions and exact edit/terminal counts:
`ime-long-y07-gpu-final-audit-20261021-a.json`, SHA256
`7fffb089e7b8cdae2ecfa1b226be94c77f0b62cf27e0e91c8fecc409b09120a4`.
It also independently checks no owned processes/app8450, plane75 disabled,
MiniApp primary preserved, MiniApp273/birth89 and the same boot/taint0. Built-in
Mali returns to suspended/utilisation0. The owned loopback fixture is removed;
WPE8449 and all user data remain untouched. No cloud-game or Douyin test occurs.
No expanded AMR/runtime staging cache is created in this batch.

Final full `npm test` passes, including the actual native ASan/UBSan suites,
new five actor fault cases, five shared metadata/admission cases, sixteen Y07
preflight/cleanup cases and the executable page fixture. Private log:
`logs/ime-long-y07-gpu-host-tests-20261021-a.log`, SHA256
`bf8379003da48ffd0a198f68a5407970e6cabf596af79417fdf67c9c958ca48f`.
This is not a sanitized full Chromium build or whole-browser performance result.
After completion, six script-declared `/tmp/pen-*-test` executables
(session-policy, wake-key, capture-discovery, frame-metrics, frame-trace,
gate-trace;1449992 bytes total) are removed after owner/type and no-user checks.
Raw receipts, snapshots, source, SDK, canonical runtime, AMR and rollback remain.
