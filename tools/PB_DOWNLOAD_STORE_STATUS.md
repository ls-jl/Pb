# Pb Downloads And Extension Store

## Scope

Development remains on `dev`, application version `1.1.3`. The feature uses
`/userdisk/Favorite/Pb-Downloads` for public finished files and a separate
Profile-local `downloads.sqlite3` for private task metadata. Neither the
application ID nor the existing browser database schema changes.

Web downloads use Chromium's DownloadManager with an asynchronous consent gate
before file creation. The custom DownloadFile owns directory-FD-confined writes,
publication and cancellation. Chromium's pathname deletion/copy/rename and
automatic interrupted-request replay are disabled only for an embedder which
explicitly owns those operations. Resume requires a user action, retained-file
identity/hash verification, a strong ETag and a matching full Content-Range.

Store downloads use a separate cookieless network context and the same download
file owner. Store metadata is not allowed to supply scripts, arbitrary internal
URLs or operation tokens. Artwork is decoded in the isolated decoder, reduced
to bounded thumbnails and presented through document-bound internal resources.
Actual prepared archive bytes, identity, version and permissions are checked
before activation. Updates retain their original source binding.

## Delivered Candidate

The ordinary, non-diagnostic ARM64 candidate is built from `c02bfd0` on `dev`.
Application version and ID remain `1.1.3` and `8001237796221269`.

- AMR: `/srv/Pb-build/Pb/builds/download-store-20261203.M201qz/packages/miniapp-50xi81bb/8001237796221269.1_1_3.amr`
- SHA256: `e3e8af9b9ec60183125b8cb2ed49d183b0ea0181d25f48b59ca3c50deed503f4`
- Size: 136,957,125 bytes.
- Engine SHA256: `62269e5f1f0050a3c84958195d44e6e9957cf5243456e2c3dfa73f9f68430172`.
- Private evidence: `/srv/Pb-build/Pb/builds/download-store-20261203.M201qz/`.

Subsequent queue-test and documentation commits do not alter production inputs.
The package's original receipt and manifest are not rewritten. No main merge,
push, release or AMR publication to either OTA channel was performed.

## Host Verification

- Directory operations and separate SQLite state passed real syscall/SQLite
  tests under ASan/UBSan, including links, replaced roots, collisions, locks,
  persistence, Guest isolation and transaction rollback.
- Production resume-reply and internal-page presentation methods passed
  ASan/UBSan with native network/DOM boundaries mocked. These are state-machine
  tests, not HTTP, rendering or device acceptance.
- The real Chromium CRX3/ZIP preparer and native catalog parser passed eight
  host tests under UBSan. ASan cannot start with the existing non-ASan host
  PartitionAlloc archives because their reservation overlaps ASan shadow memory;
  this combination is not recorded as an ASan pass.
- Updated extension UI regressions passed, including the existing local picker
  and explicit permission confirmation. ARM64 object compilation of the new
  embedder units and Blink internal-row patch has passed during development.
- The actual queue scheduler passed ASan/UBSan with transport/modal boundaries
  mocked: at most two starting/running transfers, one confirmation, stale
  documents, paused-slot reuse, queued resume and stopped/not-ready gates.
- Production modal-close logic passed ASan/UBSan against targeting/focus
  boundary doubles. Profile path spelling, publication-name consistency and
  internal scroll anchoring also have focused regression coverage.
- Full ARM64 linking, 94-patch replay plus pinned dependency patches, overlay
  validation and the 12,267-target production dependency gate passed. Runtime
  assembly, AArch64/glibc 2.31 provider closure, notices, ordinary-package and
  current-source launch checks passed. This was not the complete release suite.

## Real Device Results

All four devices received the same AMR. Installation readback checked the
engine and supervisor bytes and launch contract. Each installation preserved
the complete browser database. Tests used a temporary Profile or Guest, native
evdev input, actual browser network transfers and physical DRM captures; no
diagnostic port, injected extension result or preseeded download replaced the
user flow.

| Device | Observed results |
| --- | --- |
| Y02-1 | Consent/cancel, collision-safe filenames and task records, Cookie redirect, POST, blob, portrait data URL, Home stopping writes, manual strong-ETag Range resume, stable progress position, source warning/artwork, ZIP permissions and running content script, repeated deletion confirmation and portrait file list. |
| Y02 | Guest HTTP download/hash, source configuration, ZIP installation and running content script, Home removing the partial while retaining finished files, portrait list/deletion. Original Profile and direction restored. |
| Orange | Guest HTTP download/hash, source configuration, ZIP installation and running content script, portrait list/deletion. Original Profile and direction restored. |
| Y07 | Portrait and landscape download consent, artwork/gallery, ZIP permissions and enabled extension, content script on the declared URL, manual update 1.0 to 1.1 with added `tabs` permission. A corrupted update was rejected and the installed 1.0 manifest remained. The public HTTPS default source displayed its valid empty catalog. |

The 16 MiB resumed file matched
`341aacac661ccb210720bedaa9ead5d668fe5ea41a73532fc147c71e34040df1`;
the actual request resumed at byte 11,796,480 with the same strong ETag.
Every device's ordinary 512 KiB transfer matched
`33bc8aab40703678c3ebe94d2dd8f2afff285dd901f9234e841e4679f8204fd5`.

Three defects found by the real flows were fixed before final acceptance:

1. Native DownloadItem metadata did not adopt the suffix chosen by atomic
   no-overwrite publication. Patch 0920 now updates the owned target and display
   name without permitting another parent directory.
2. Repeated separators in Falcon's private data path made extension staging
   reject the same directory. BrowserContext now normalizes separator spelling,
   not symlinks; traversal and existing filesystem checks remain enforced.
3. Cancelling a native modal could leave internal-page targeting disabled.
   Opening/closing the modal now synchronizes page targeting and focus.

CRX3 signature/identity and malicious archive cases were executed with the real
host Chromium libraries; device store installations used ZIP fixtures. Network
failure, disk-exhaustion and filesystem-race combinations were not each replayed
on all four devices. There is no claim of exhaustive extension compatibility,
new sandbox acceptance, or glibc 2.31 hardware acceptance from these 2.36 devices.

## Cleanup

The temporary persistent test Profile was deleted; Guest source configurations
and extensions were not retained. Each original Profile, active page and display
direction was restored. Completed test files were removed only after hash and
inode checks, using the production directory-FD file owner in a source-bound
ARM64 helper. User files were not selected for removal.

All four browser/supervisor/Weston processes stopped. The owned plane had no CRTC
and `fb=0`; there were no newly retained modules. Test helpers and screen keepers
were removed, and no ADB forwarding was created. The firmware's normal idle
policy was restored. Private LAN fixture serving was stopped.

Disk cleanup retained sources, original/rollback AMRs, license text, receipts
and screenshots. Only verified duplicate generated resources, completed object
caches and two superseded failed candidates from this task were retired. Their
hashes and reasons remain in the private cleanup receipts.

## Public Source Documentation

The server-maintenance task published only the empty index, HTML/Markdown
specification and two JSON Schemas. Its primary/backup public GET checks passed with
matching hashes and no redirects. No extension entry, AMR, release or OTA path
was published or modified.

- Index: <https://cdn.ls-jl.cn/pb-extensions/index.json>
- Specification: <https://cdn.ls-jl.cn/pb-extensions/source-format-v1.html>
- Markdown: <https://cdn.ls-jl.cn/pb-extensions/source-format-v1.md>
- Schemas: `schema/v1/index.schema.json`, `schema/v1/detail.schema.json`

The tracked canonical files are in `docs/extension-source/`; the static HTML is
generated by `tools/build_extension_source_docs.py`. Validate a source directory
with `tools/validate_extension_source.py`. Test packages remain in private local
fixtures, never in the public default catalog.
