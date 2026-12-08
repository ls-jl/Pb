# Folder Upload And Download Validation

## Scope

2026-12-08, dev, application 1.1.4 and existing appId unchanged. This is a focused
native upload and LAN download validation, not a release or an acceptance of a
logged-in cloud-drive workflow. No website, model or firmware whitelist was added.

Implementation commits: `65db9fc`, `3185165`, `b65750c`.

## Native Folder Upload

- HTML `input[type=file][webkitdirectory]` uses the existing native Views picker
  rooted at `/userdisk/Favorite`. The user selects a directory, reviews a paginated
  file list, and explicitly confirms before Content receives the files.
- Relative paths preserve the selected top-level directory, nested directories,
  Chinese names and hidden regular files. Empty directories do not become files.
  Ordinary single/multiple file selection remains available.
- Scanning is off the UI thread, cancellable and bounded: at most 10,000 visited
  entries, depth 32 and 4 MiB of accumulated path bytes. Errors or limits never
  return a partial selection. The review constructs at most 48 rows per page;
  folder selection is separate from the existing 32-file manual selection cap.
- FD-relative traversal rejects links, non-regular files and hard-linked files.
  Confirmation revalidates directory and file identities, sizes and timestamps.
  Navigation, cancellation and stale document replies cannot complete a new
  request. No broader filesystem grant or writable directory handle is added.

### Chinese Filename Failure

The first candidate reached folder confirmation but terminated the renderer.
Bounded native tracing identified bad IPC reason 2,
`RFH_CAN_ACCESS_FILES_OF_PAGE_STATE`, not an OOM or GPU crash. The selected UTF-8
path was granted, but the later locale-dependent native/wide conversion produced
an empty path under the firmware's C locale. ASCII selections did not expose it.

Patch `1020-linux-native-utf8-file-paths.patch` selects Chromium's existing UTF-8
conversion for Linux native paths, without requiring installed firmware locales.
It does not change file grants, IPC validation or system libraries. The fix also
covers Chinese-named ordinary single/multiple uploads.

## LAN Download Matrix

The user requested a LAN reproduction attempt and no speculative fix if the
problem could not be reproduced. Tests use a real LAN HTTP/1.1 server, native
download confirmation and actual device files, not an injected download result.

The deterministic payload is 8,388,608 bytes with SHA256:

```text
7d212b9c884f5c77896de960ae17cc341cda43b14d6a971f34ca29ebd4badf7f
```

Five completed cases must match both size and hash: fixed Content-Length,
chunked transfer, HTTP redirect, gzip content encoding and Chinese suggested
filename. A sixth advertises 8 MiB but closes after 128 KiB: it must not publish
a completed file, and its task is explicitly cancelled through Downloads.
Completed test files are deleted through the native confirmation flow.

An early fixture incorrectly combined HTTP/1.0 and chunked framing. That result
is retained as an invalid fixture, not a browser defect; accepted runs use valid
HTTP/1.1. No small-completed-file defect has been reproduced, and downloader
production code is unchanged. Cross-session resume and real-site authentication
are not covered by this matrix.

## Validation And Artifact

Serial native-input validation:

| Device | Folder upload | Chinese single/multiple | LAN download matrix | Final installation |
| --- | --- | --- | --- | --- |
| Orange / Y01 | Pass | Pass | Pass | New ordinary package |
| Y02-1 | Pass | Pass | Pass | New ordinary package |
| Y07 | Pass | Pass | Pass | New ordinary package |
| CHERRY | Pass | Pass | Pass | New ordinary package |
| Ordinary Y02 | Interrupted, not accepted | Not accepted | Not accepted | Not rechecked after the user requested no further operations |

Each accepted folder run returned 65 files, checked every relative path and byte
of content, and completed a real LAN multipart upload. Default orientation and
one quarter-turn hot rotation both passed. Review pagination, cancellation, empty
folder cancellation and navigation invalidation also passed. Native evdev taps
opened and operated the picker; DevTools assertions did not inject file lists.

Ordinary Y02 is excluded from further operations at the user's request because
another task is using it for Android/ramboot work. Its interrupted run, including
the earlier diagnostic installation and retained evidence, is not a functional
pass or fail; no further restoration or cleanup was attempted on that device.

For the other four devices, ordinary Profile databases, Cookie keys, Cookies and
site-storage file hashes matched before/after. The MiniApp host and boot identity
were unchanged. There were no new kernel issues or retained owned modules.
Temporary tools, fixture files, test downloads, forwards and owned processes
were removed, with prior screen timeouts and sensor state restored. CHERRY's
pre-existing diagnostic directory was renamed aside and restored by inode,
rather than deleted. One earlier truncated-fixture partial was removed only
after checking its exact deterministic bytes, creation window, inode and absence
of any normal Profile task reference.

Actual filesystem code, production folder-reply logic and the patched native
filename branch have focused ASan/UBSan coverage. Mocked boundaries in the reply
and encoding tests do not certify the complete Views controller; real native
selection and multipart upload provide the device-side evidence.

ARM64 build, patch/dependency replay, source binding, firmware provider closure,
dependency and license/package checks passed. No full release suite, version
bump, main merge, push, release or OTA publication is part of this task.

Qualified ordinary test AMR SHA256:

```text
a739fbc4fa7b99f4bc15cc15d23438e88ab996c25f6ecbde51640d2859c299b5
```

AMR (138,821,195 bytes):

```text
/srv/Pb-build/Pb/builds/upload-folder-download-20261208/packages/normal/8001237796221269.1_1_4.amr
```

This local test package has log uploading disabled. It is not a public-release
artifact. Build records and private device evidence are kept outside Git at:

```text
/srv/Pb-build/Pb/builds/upload-folder-download-20261208/
/srv/Pb-build/Pb/acceptance/upload-folder-download-20261208/
```

Writable File System Access (`showDirectoryPicker`), camera capture and a full
123 cloud-drive account upload are not claimed as implemented or verified.
