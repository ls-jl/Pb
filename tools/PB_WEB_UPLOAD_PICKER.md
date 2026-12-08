# Web Upload Picker: Integration And Remaining Site Layout Issue

## Scope

Initial application 1.1.3 integration on dev, with the existing Kimi Badging API
fix retained.
No model, firmware fingerprint or website whitelist was added. Any proposal
requiring a new whitelist must be presented to the user before implementation.

The independent Window delegate previously did not override RunFileChooser.
The pinned Content implementation immediately calls FileSelectionCanceled in
that case. Registering a website's click does not supply an upload picker.

## Implementation

- pen_file_chooser.{h,cc} connects the real Content FileSelectListener to a
  native Views picker. It supports input-file single/multiple selection,
  accept-type filtering, an explicit all-files filter, confirmation and cancel.
- Navigation starts from /userdisk/Favorite. No webpage-supplied default path or
  requestor string determines the filesystem root or displayed security origin.
  Directory listing and final file checks run off the UI thread. At most 48 rows
  are constructed per page, with at most 32 selected files.
- pen_upload_files.{h,cc} opens path components relative to directory FDs,
  rejects traversal, links and non-regular files, and rechecks the selected
  file's identity, size and modification timestamp before returning it.
- The pending listener belongs to its initiating document. Navigation, frame
  deletion, hidden contents, host input loss, restart and shutdown cancel it.
  Replies use request epochs; a canceled request cannot complete a later one.
- The picker blocks underlying web/chrome input while visible, retains the
  existing system input arbitration and uses native callbacks rather than
  injecting page scripts. Only the explicit Open action returns selected paths
  to Content; the site's normal file-input/upload semantics remain in control.

Folder upload was not implemented in this initial integration. The subsequent
1.1.4 dev implementation adds reviewed `webkitdirectory` selection and repairs
locale-dependent native filename conversion; see [Folder Upload And Download
Validation](PB_FOLDER_UPLOAD_STATUS.md). Writable File System Access pickers and
camera capture remain outside this picker. It does not grant arbitrary device
filesystem access or implement a website-specific attachment menu.

## Verification

- Actual filesystem operations passed ASan/UBSan tests covering nested files,
  traversal, symlinks, special files, replaced files/directories and file changes.
  This is not a claim of sanitizer execution for the full Views controller.
- ARM64 compilation/linking, 94 engine patch replays, dependency patch checks,
  production dependency graph, licenses, glibc 2.31 provider closure and ordinary
  AMR source admission passed. No release regression suite was requested/run.
- The same ordinary AMR was installed with data preserved on Y02 and Y02-1.
  Both opened the native picker and returned a single test file and a two-file
  selection to an actual local HTTP page. That page read and checked the file
  contents. Both also delivered a real cancellation result. Only disposable,
  non-personal test files were selected; no real-site account upload was made.
- Installation database snapshots matched before/after installation. Test-tab
  URL/navigation was subsequently restored from its pre-test snapshot, with the
  browser stopped and a transaction guarding the exact current row. Existing
  tabs, bookmarks and preferences were checked; Cookie/website stores were not
  cleared or replaced.
- Temporary files/tools and owned browser resources were cleaned up. The host
  and boot identities were unchanged and no newly retained module was observed.

## Kimi: A Separate Short-Landscape Layout Limitation

On Y02-1 at 936x280, the real Kimi plus button changes to a cross, but the
attachment menu is not visibly usable. A fresh, unauthenticated standard host
Chrome session with the same mobile UA and viewport reproduced the same visual
result. DOM inspection of that separate host session found the toolkit menu at
x=84, y=262, width=768, height=10 with overflow:hidden. Its text includes the
file/image action. This supports a site layout limitation for that very short
viewport, not a missing native DOWN event. It does not establish equivalence of
every browser feature/version or certify a device-side DOM inspection.

The native file picker therefore fixes a real missing browser capability, but
does not by itself fix this Kimi landscape menu. No CSS injection, menu relocation,
domain exception, automatic zoom or automatic canvas resize was introduced.
Portrait real-site attachment selection was not completed/accepted in this run;
the navigation actor encountered malformed URL entry, and a later observation
window ended on screen-off. These are not accepted site results.

Doubao's real page was opened on Y02-1, but its complete attachment action was
not verified. Do not describe either site's full attachment workflow as fixed
solely because the local input-file fixture passed. Site-specific work, if
proposed, remains subject to the user's decision rather than an implicit whitelist.

## Artifact

- Production source revision: 41d89e0 (after initial integration 3439419).
- AMR: /srv/Pb-build/Pb/builds/upload-picker-20261204.PdCRmY/packages/miniapp-mhs9gkct/8001237796221269.1_1_3.amr
- SHA256: 6cec81f34331e734b132c455776172c031bd8fc8511e756542f680e91b2e5f68
- Private evidence: /srv/Pb-build/Pb/observations/file-chooser-20261204.dFkY0E/.

No version bump, main merge, push, release or OTA upload.
