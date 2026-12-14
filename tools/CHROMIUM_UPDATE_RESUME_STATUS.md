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
# Update Resume And Dual-Source Limits

## Production Behavior

Current source (2026-11-30): eight tasks per server and twelve tasks total.
The diagnostic `--update-connections 8|12` is a TOTAL limit, default twelve;
it cannot raise the eight-per-server cap. Counts are asynchronous HTTP tasks,
including checkpoint-pending streams, not OS threads or TCP connections.
The historical 2026-11-04 measurements below used the former twelve-per-server,
twenty-four-total trial and do not describe the current dispatch limit.

The updater retains its hostname/TLS/Host/SNI and independent network context.
It still probes at most two DNS-provided nodes and normally uses the faster
successful node first. Two low-bandwidth windows permit the second node only
when both prove the same strong ETag, identity encoding and total size.

`UpdateDownload` now uses 512 KiB chunks. Ranged concurrency ramps from one,
with a ceiling of 8 requests per eligible node, 12 total. A failed
primary can fail over to the already validated secondary; secondary failure
does not corrupt healthy primary transfers. Counts denote asynchronous HTTP
requests, not twelve blocking threads or necessarily twelve TCP connections.

429/503 honor bounded `Retry-After` and exponential delay before new requests.
Per-chunk attempts remain bounded; a server asking for more than five minutes
stops the operation rather than retrying before its deadline. Individual ranged
requests have a 120-second deadline; the whole operation is bounded to45 minutes.
Single/full-file fallback remains one connection and is not resumable without
an admitted strong ranged identity.

## Durable Resume

The private download directory is keyed by SHA-256 of the exact vetted URL.
`ResumeFile` owns a nonblocking file lock and mode0600 `.part`/`.resume` files
inside a mode0700 directory. No two downloads may write the same cache.

Only complete chunks are reusable: data is fsynced, hashed with SHA-256, then
the bounded identity/bitmap/hash journal is atomically replaced and its parent
fsynced. A crash before checkpoint loses reuse of that chunk, not correctness.
Incomplete chunks are downloaded again. Recovery checks URL, strong ETag, size,
chunk geometry, file type/owner/mode/link count and every saved chunk hash. A
same-sized corrupted chunk is rejected independently of good chunks.

The first chunk is always fetched again with `If-Range`, even for an apparently
complete cache. Unexpected200,416, incorrect Content-Range, changed entity/size
or encoding stop without mixing bytes. Rejected primary identity invalidates
the journal; the next explicit retry starts clean. Weak/no ETag or ignored Range
uses a fresh single transfer, never splices cached bytes into a full200 response.

Cancel, Home, network loss and process restart preserve durable progress but
never install in the background. Completion atomically publishes the candidate
with no replacement of a foreign destination. Full existing ZIP, application,
architecture, engine and payload binding checks still precede installation.
The pre-existing native installer handoff remains unqualified/unavailable; this
work does not claim that download success implements or qualifies self-install.

## Diagnostics And Evidence

`--update-download-trial` is an explicit diagnostics-only package input. It
permits a same-origin real AMR transport/verification trial without changing the
application version, fabricating a catalog or providing an installer callback.
It forces already validated dual sources and immediate full concurrency solely
to exercise the caps. `--update-connections 8|12` chooses the trial total cap.
Ordinary packages retain latency/bandwidth selection and progressive ramp.

Diagnostic metrics distinguish dispatched loaders from accepted, still-live
response streams and retain per-node peaks. Neither is described as a TCP
connection count. Normal production code does not emit per-frame transfer logs.

Validation commands:

```sh
npm run test:updates
python3 chromium/tests/check_update_chromium_syntax.py
node scripts/test_display_resolver.mjs
```

The storage/model/source/IO/integration suites run actual production code with
ASan/UBSan and documented transport/task mocks. Controller tests use real pinned
Chromium base; mocks do not certify real HTTPS or device performance. The ARM64
engine, JSAPI, notice/dependency/runtime and current-source test-package builds
are recorded under `/srv/wpe-build/chromium-pen/logs/update-resume-*-20261104*`.

## Y02 Evidence, 2026-11-04

Final bound analysis:
`/srv/wpe-build/chromium-pen/diagnostics/update-resume-final-analysis-20261104.json`.
Its device receipt is
`diagnostics/update-resume-y02-12-final-20261104/receipt.json` under that work root.
The receipt links earlier, same-boot/same-package network and Browser fault
cases. This is composed evidence across several executions, not a claim that
the entire four-stage harness passed uninterrupted on its first run. Failed
runs and raw logs remain intact.

Actual NetworkService SIGKILL was followed by reuse of40,894,464 bytes. Browser
SIGKILL then left another durable cache; the final session reused56,098,816 bytes,
downloaded the remainder and passed the real native ZIP/payload verifier.
The130,667,808-byte file SHA256 is
`4135b736cf412dac748e0f6847112dbdb0e8d79d263113156bc345dab1ed566d`.
Native final transfer time31.551s excludes probe/recovery setup; the observed
final phase including verification/hash checks took40.96s.

| Phase | Peak Sampled PSS+SwapPss | Mean CPU, One Core=100% | Min MemAvailable | RAF P95 |
| --- | ---: | ---: | ---: | ---: |
| Local RAF baseline | 277.35MiB | 94.4% | 442.69MiB | 16.9ms |
| Network interruption | 277.28MiB | 98.8% | 415.11MiB | 17.0ms |
| Browser interruption | 268.42MiB | Unknown: one snapshot | 468.41MiB | Not measured after kill |
| Final resume + verify | 267.07MiB | 127.4%, peak192.5% | 447.14MiB | 17.0ms |

CPU is the owned browser process group, not all system busy/idle utilization.
On four cores, its final mean/peak correspond to31.8%/48.1% of total capacity.
PSS excludes some kernel/GPU allocations and the permanent MiniApp framework;
system headroom and per-process RSS/VmHWM/ticks are also retained, not summed as
physical memory. No observed SwapPss growth occurred.

Both nodes were actually used. Each had12 dispatched/checkpoint-pending tasks;
the largest simultaneous accepted-live response count in logged samples was18,
**not24**. Per-role high-water12 was seen for primary and secondary in different
phases, not proved simultaneous. Owned IPv4 TLS socket peaks were1 toward
31.57.172.10 and2 toward69.8.136.166; asynchronous requests are not independent
TCP connections. PC curl's independent-TLS concurrency tests are not equivalent.

The historical run retained its12-per-node/24-task ceiling for this Y02 cohort;
the current source uses the8-per-node/12-total limit documented above. No predeclared memory,
repeated slow-click or RAF threshold fired, so8+8 was not hardware-tested or
silently substituted. Final seven end-to-end touch observations ranged129.7 to
418.7ms, including332.8/346.2ms; these fluctuations are not hidden. The one
>350ms result did not meet three consecutive slow clicks, and RAF remained17ms.
ADB/observation overhead and small sample sizes prevent a claim of unchanged
physical input latency or universal suitability.

The ordinary cached Falcon page did not create a fresh presented session after
Home, even with a positively captured launcher button. That reentry issue remains
unfixed/unaccepted. The successful resume cases explicitly use preserving-data
reinstallation of the exact qualified test AMR to recreate its application
context; this is NOT ordinary Home/reopen acceptance or a production fallback.
No onShow/frontmost state or native admission check was forged.

An independently observed renderer shutdown assertion was fixed: extension tab
identity publication now rejects invalid/unregister IDs and de-duplicates by
frame/process lifetime. Its actual-source ASan/UBSan regression includes an
unconditional-publication negative control; upstream renderer checks remain.
Fresh transfers also establish their entity on primary before secondary
preflight; a pre-header network failure can promote the validated backup.

Tests include the update suite, new actual-body/IO/resume/source/controller/frame
identity cases, ARM64 build, ABI/dependency/notices/runtime and source-bound AMR
admission. There is no fresh uninterrupted full npm exit0: a live script edit
affected the first run; later changing engine/overlay inputs invalidated one
fixture. The12-case failed group and the bound remaining tail were rerun and
pass; cumulative coverage is not mislabeled a single full run.

Original ordinary1.0.6, exact user data, sleep state, boot, framework PID/birth,
modules and taint are restored. Owned browser/Weston/GPU-owner processes and the
test forwarding/fixture are stopped. Original1.0.7 AMR/notes remain unchanged.
No commit, push or release was made. Y07/Orange and the native automatic installer
handoff remain outside this acceptance.
