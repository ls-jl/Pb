# Native History Navigation Target Repair

## Reproduced Failure

The isolated CPU app8450 trial `history-target-baseline-20261016-a` reproduces
real history corruption, not only a source-level suspicion. After local HTTP
`Library HOME` has a persisted visit, navigating to `about:blank` and setting
an owned sentinel title updates the saved logical tab. Its 300ms title-save
callback also overwrites the preceding HTTP visit. The visit count stays one;
count-only library checks cannot detect this defect. Baseline cleanup succeeds,
stock MiniApp survives and kernel taint remains zero.

Baseline AMR SHA256:
`a9faded2c21bb7aed30988d2afefb3960e0c4371b0dca6b96cd78cf80b80508b`.
Raw receipts remain private under `/srv/wpe-build/chromium-pen/logs`.

## Repair And Boundaries

`Window::DidFinishNavigation` now advances `navigation_epoch_` and clears
`visit_id_` for every committed primary navigation, before UI/title callbacks.
Normal HTTP/HTTPS visits still use `BrowserStore::RecordVisit`; file/about,
committed error pages and Guest do not acquire a history-writing target.
Asynchronous record replies must match the current epoch and a non-closing,
non-exiting Window before attaching a visit ID or scheduling a title save.

`CreateContents` retains its existing invalidation. Subframe and uncommitted
navigation remain ignored. SQLite schema, migration, Profile isolation,
Cookie/site data, engine memory/GPU policy and WPE behavior do not change.

## Device Regression

The existing library collector adds about/file cases before its native menu
matrix. The file is a copied allowlisted diagnostic fixture under the trial's
owned remote directory, not a user/system file. It waits for document completion
and a real saved-tab title before checking the original visit ID/title and count
through read-only SQL. HTTP navigation back to Home must recover its normal title
before the next case. No production DOM writeback or live database mutation is
used; only the fresh diagnostic document's title is changed through CDP.

`history-target-fixed-20261016-a` proves both title-isolation cases, but the
whole receipt remains failed: added HTTP returns increase history length, and
the old collector clicks Previous at a fixed location before its footer is
visible. The collector now scrolls page two to its footer before that click.
Browser pagination code is unchanged; the failure is not relabelled success.

`history-target-fixed-20261016-b` passes the complete two-round native library
trial on the same AMR. Both about/file cases retain `Library HOME` and add no
history records, while their own changed tab titles really persist. The native
menu matrix also verifies:

- History deletion Cancel/Confirm, clear-history Cancel/Confirm, page turns and
  restoration of the parent's actual 230px scroll after an async rebuild.
- Seven bookmarks without an empty next page, native open/add/remove/delete,
  and bookmarks unaffected by clearing history.
- Eight logical tabs, ninth rejected, one actual WebContents; all eight restored
  across Home, inactive close preserving the page, adjacent active close and
  last-tab close creating Home.

Both Home exits are orderly (0.714s and 0.607s), with distinct browser sessions
and the same live stock MiniApp. These are functional observations, not cold
startup or comparative performance acceptance.

## Build Identity

The pinned Chromium revision remains
`d3091a1912a6669eb7bf4afac17352c9c314b04d`. Local jobs6/link1 builds replay all
26 patches and pass the 11023-target production dependency gate. This is an
actual engine rebuild, not a hand-edited runtime manifest.

- Unstripped engine SHA256:
  `d14ca5f52376a8211f3148a30742657f900e45414415d510578bf525b24f2fea`.
- Stripped engine SHA256:
  `bc69405064b9d5c13331fdc84b378a1e1d8f8dfd0ab7b2158c061a091da16098`.
- CPU-clean test AMR SHA256:
  `715ab2c7dd282ddc87a3091a8a406ea1ebdfd711be481d2440d2c116ec710dba`.

Assembly verifies source/overlay/patch identity, AArch64 ABI, dependency closure
and archived file hashes. The development CPU/VPU runtime excludes Mali/KO and
the disputed plugin; this history trial does not itself test video decoding.
Final `history-target-final-npm-20261016.log` records a complete `npm test` pass,
including existing native module ASan/UBSan; this is not a Chromium Window
sanitizer build. Current preflight tests refuse existing app
data/import before mutation. No new JSAPI, run.sh path or public-release claim
is introduced.

`history-target-final-device-20261016.json` independently confirms no owned
browser/Weston/supervisor, plane75 framebuffer, Mali module, forwarding, IPC
namespace or test app remains. MiniApp PID/birth and boot ID stay unchanged;
taint stays zero, with no reboot required. The staging-prune receipt records
eight duplicate asset/library trees removed only after matching their contents
to retained AMRs: 1005130864 logical bytes, zero mismatches. Engine/runtime,
source, SDK, rollback packages and both failed/passing receipts remain intact.
`npm run check` exits zero with the existing optional-cnpm recommendation and
Node deprecation warning, not a warning-free environment check.

## Remaining Scope

The device checks above target ordinary committed about/file transitions and
real title timers, not an artificially delayed database callback or a committed
network-error page. Those asynchronous/error cases, the new engine on GPU,
another SKU, sustained performance, rich IME and release/security/license gates
remain separate. WPE remains the default and its original data is untouched.
