# Direct Visibility Object Identity

2026-10-23, based on `aa59efd`. The complete Chromium adaptation goal remains
active. This changes actual input admission, not the rendering clock, driver,
memory policy, codec or kernel. WPE and user data remain unchanged.

## Reproduced Defect

The ordinary direct reader held an exported MiniApp buffer, scanned its alpha,
and compared plane properties before and after. Unlike the async/copy paths,
it did not revalidate the underlying object. A recycled numeric FB_ID with the
same plane properties could therefore admit the old transparent buffer even
though that number now designated a different object.

The regression executes `pen_visibility_read()` itself with real file mappings
and distinct backing objects; only DRM/syscall boundaries are controlled.
The old reader returns CLEAR where CHANGED is required. Before log:
`logs/direct-visibility-before-20261023-m.log`. Original production source
SHA256 `5574b1ceb58c1c18bdb6bacadc3c3ff162a2a533c2635987da88f17d25c51fd6`.
This is a deterministic host counterexample, not an observed malicious webpage
or permission to replace the framework's live framebuffer on the device.

## Repair And Regression

Every otherwise-CLEAR direct result now freshly exports the current FB object
and compares device/inode, pitch, offset and layout to the retained source.
Lookup/export/stat failure or changed identity/metadata rejects admission.
Existing full-pixel alpha coverage, host authority, input enable/foreground,
before/after plane checks and DMA-BUF READ START/END remain required.

The identity-only import does not mmap or scan another source. Async/copy
revalidation uses that same import, removing its unnecessary second mapping.
All transferred GEM handles and temporary exported FDs still close, regardless
of validation failure. No cached CLEAR result, stale authority, new worker or
additional polling is introduced.

The final ASan/UBSan reader tests include replacement with an opaque backing
object under the same FB number, failed second lookup/export, changed stride,
changed modifier, exactly one pixel mapping and FD/GEM balance. Existing GPU,
async copy, source expiry, cancellation, late destruction and input-clock suites
pass in `logs/direct-visibility-after-20261023-o.log`.
Two intermediate harness failures (missing real mmap declaration and an
unscoped fixture metadata override) are preserved in m/n logs; neither is a
passing result or an additional device failure.

## Bound Runtime

The current50 engine remains SHA256
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.
No Ninja job or engine rebuild occurs. Fresh backend SHA256:
`fc1faa3b37db6af58f0f6b034681c81c5d39524d22db92a40d4cb8b86580ef75`.
Runtime `pen-m150-4070eafb34be-a8d569b479bb79a4` manifest SHA256:
`38e3f06cb1450a4d7eb0b60e0bd3ce499d93ca68bef1223d736edd7439faaa26`.

This retains ordinary direct visibility, scoped Mali GPU tiles/WebGL, official
MPP, CPU startup fallback and native supervisor. There is no RGA output,
experimental visibility, explicit-sync-file, repaint or CPU-tile marker.
ABI, dependency closure, source/notice and sealed ordinary-package checks pass.
The package has no CDP, browser capture endpoint, diagnostic lifetime deadline,
startup fixture URL or WPE-data import. Development no-sandbox use remains
separate from public security/source/license acceptance.

## Hardware And Remaining Gates

Only Y07 `7G12000010905426` is operated. All four ordinary cross-origin cases
pass with actual scoped Mali, per-document consent/denial, iframe removal and
recreation, native Stop, real control-center revocation/reconsent and Home.
All 36 requests are bound to requester processes and document tokens; closing
the control center never automatically resumes the stopped sources.

| Relative mode | Panel / page viewport | Home cleanup |
| --- | --- | ---: |
| native |568x1210 / 568x1130|0.736s|
| rotate90 |1210x568 / 1210x524|0.781s|
| rotate180 |568x1210 / 568x1130|0.726s|
| rotate270 |1210x568 / 1210x524|0.764s|

Each exit is `host_stop/143/shutdown=orderly`, not a signal-assisted substitute.
Matrix `diagnostics/visibility-identity-y07-capture-20261023-o/receipt.json`
SHA256 `f0e7e16cd3d1820433f38129cf131f9ab34db3dee6e4fb5283b5a06f32762556`.
Sealed ordinary AMR SHA256:
`89f148832fb7d9e13f51bde291d5c84af0f81a57cd43944b599d6e8b23303a13`.

The independent final audit replays all four case validators, compares current
platform sources with actual build inputs, and hashes all 696 packaged payloads.
It preserves MiniApp273/birth89, boot and taint0; only MiniApp holds DRM master,
planes75/89/103 are detached, GPU is suspended/utilisation0, and RGA has zero
buffers/requests. PDM is closed/MIC OFF, camera remains960x720 NV12/stride960,
and all four owned device directories,8450 data and forwards are gone.
Audit SHA256:
`bc1af3022972528abc584c0bcd5f9cc495fb18dcd59d8a35d53d285c63a2602e`.

Full `npm test` passes; log SHA256:
`98a966b2212f613de70214a7911568ac43fa73953883c485e1a8a5a43fe7764b`.
`npm run check` exits zero with the existing optional-cnpm advisory. Qualified
AMR/receipts remain in the home artifact archive. AMR-identical expanded staging
is pruned, removing602234828 logical bytes; source, SDK, rollback and private
evidence remain. Root free space stays above20GiB.

These functional checks do not inject framebuffer-number reuse, establish
physical media quality or prove all input-authority races impossible. There is
no new performance acceptance. Orange remains absent from ADB, and broader
performance, IME, media, multi-SKU and public-release gates stay open.
