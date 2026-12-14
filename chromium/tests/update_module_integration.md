<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Update Module Acceptance

The production implementation is `pen_update_model.{h,cc}` and
`pen_update_archive.{h,cc}`. Parent code owns transport, HTML-directory parsing,
DiskIO, UI, BUILD/overlay integration, and private installer invocation.

## Network/Writer Contract

- Feed raw parsed hrefs to `Catalog`. Resolution must not erase traversal first.
- Construct `DownloadSchedule` with the parent's archive-size limit. Invoke
  `Poll(elapsed_ms)` at start, each second, and after completions. It owns the
  concurrency ramp, pending chunks, attempt IDs, retry limits, and cancel state.
- Send `Range: bytes=offset-(offset+length-1)` only when `request.range` is true.
  Send `If-Range` when `request.if_range` is nonempty. Require identity encoding,
  no content-transform, and final redirect destinations within the server scope.
- Call `OnHeaders` before writes. For `kAccept`, use `request(id)` to obtain the
  effective byte bound: a server can ignore the probe Range and return a full 200.
- `kRestartSingle` abandons the unvalidated probe, before any writes. Abort it,
  drain owned IO, reset/truncate the temp file, then Poll for the no-Range retry.
- Report received counts to `OnNetworkComplete`, and acknowledge drained writes
  with `OnWriterComplete`. Either callback order is supported. Only
  `kReadyToVerify` allows archive verification. A retry overwrites its full chunk;
  old attempt callbacks cannot complete the new attempt.
- After cancel/failure, abort loaders and drain all owned writes before deleting
  the temp file. Do not reuse a cancelled schedule for a different operation.

## Archive Contract

Post `VerifyUpdateArchive` to a MayBlock IO worker after writes are closed. Set
explicit `ArchiveLimits` appropriate to device disk/memory. Parent policy uses
1 GiB archive and 2 GiB total expanded limits. Keep its private file immutable
until handoff; installer must recheck returned archive SHA-256 and size. Recheck
operation/cancel identity on the reply sequence before showing install UI.

The verifier requires canonical app version/appid in Falcon `manifest.json` and
schema_version-1 `assets/browser-app.json`. It supports launch contract v3 with
exact `package_assets` bindings, including optional mode-0600
`assets/browser-log-upload.json`. No credential content is returned or logged.
Source/build bindings are compared within the bundle only, never against the
current device or host checkout. Runtime inventory binds shipped stripped files;
engine output receipts describe unstripped files and must not be confused.

It streams SHA-256/CRC for entries without filesystem extraction, checks raw ZIP
paths, duplicates, symlinks/special files, overlap, bounded sizes, ARM64 engine
and helpers, normal startup settings, inventory closure and launch bindings.
ZIP64, multidisk, SFX and non-ASCII entry paths are intentionally unsupported.
Bundled hashes are integrity facts, not a publishing signature. This module
does not authorize public release, sandbox acceptance or Mali redistribution.

## Reproducible Checks

```sh
python3 chromium/tests/test_update_model.py
python3 chromium/tests/test_update_archive.py
python3 chromium/tests/check_update_chromium_syntax.py
```

The first compiles the actual standalone model under ASan/UBSan. The archive
check compiles the actual verifier with explicit host API adapters and real ZIP
fixtures, using pinned Chromium minizip/JsonCpp and host OpenSSL. The syntax
check uses real Chromium base/ZipReader/crypto headers and existing GN flags
without writing the pinned build tree or running Ninja. These do not certify a
linked ARM64 binary, network integration, installer behavior or device launch.
