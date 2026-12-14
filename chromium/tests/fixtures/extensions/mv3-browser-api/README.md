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
# Native Browser API Trial

Diagnostic-only MV3 fixture ID: `adnejjegmajmiillmjfmjflcmmpkjbjk`.
Preload this directory using the native owner's explicit absolute
`--load-extension=/absolute/staged/mv3-browser-api` argument. This fixture has a
different public manifest key from the core MV3 fixture; no private key is stored.
Do not change or rebuild the frozen production inputs for this test.

The host harness never starts browsers, preloads extensions, creates CDP browser
contexts, installs, forwards ports, or uses adb. The caller supplies fresh,
explicitly owned diagnostic contexts with one disposable `about:blank` target
each. At least two independent persistent Profiles are required. Give each its
own `--pen-workdir`, HOME/XDG and user-data roots; distinct tabs do not demonstrate
Profile isolation. Optional Guests must be explicitly marked with `--guest NAME`
and launched by their owner in native Guest mode. Explicit diagnostic CDP only;
no production hidden debugging port is enabled by this fixture.

After the matching engine/resources and fixture are staged and diagnostics
are already running, from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 chromium/tests/extension_browser_api_trial.py \
  --context p1=http://127.0.0.1:19221 --page "p1=$P1" \
  --context p2=http://127.0.0.1:19222 --page "p2=$P2" \
  --port 18081 --browser-origin http://127.0.0.1:18081 --timeout 45 \
  --output /absolute/private-evidence/extensions-browser-api.json
```

`P1` and `P2` are the actual disposable page target IDs from each caller-owned
endpoint's `/json/list`, not profile IDs or CDP browser-context IDs. Require exactly
one `type: page` row, with `url: about:blank`, in each fresh native context. When
using externally forwarded diagnostics, the caller must also prepare the browser's
route to the host HTTP server. `--browser-origin` is the browser-side loopback
origin; `--port` is the host listener port. Without forwarding they are identical.
The harness binds HTTP only to `127.0.0.1`; the output must be a new absolute path
outside this repository. It refuses to overwrite existing evidence.

For the four-context matrix add `--require-four-contexts` and these two contexts:

```text
--context g1=http://127.0.0.1:19223 --page "g1=$G1" --guest g1
--context g2=http://127.0.0.1:19224 --page "g2=$G2" --guest g2
```

The packaged worker calls actual native `tabs.query/get/create/update/remove/reload`,
action setters/getters and enable/disable, permission contains and missing-gesture
request denial, `storage.sync`, and `scripting.executeScript`. Static content
scripts only wake the worker: no page-message command forwarding exists. The host
does not create isolated worlds or patch `chrome` APIs. Native mutations must
produce real CDP page targets and nonce-bound HTTP document receipts. Reload
requires a fresh server-issued document ticket; executeScript requires actual
isolated-world observation and a main-world-visible DOM side effect without a
privileged website namespace. Native lifecycle events are observed by the worker.
Each Profile must start without the run-specific sync key and retain its own
marker after the other contexts have written the identical key.

On success, cleanup removes only nonce-bound tabs created by the trial, removes
and reads back the owned sync key, and returns the remaining supplied disposable
page to `about:blank`. The caller still owns stopping browsers and unloading the
fixture. Failure cleanup is best effort, with exact errors retained in evidence;
inspect a failed disposable context before reusing it. A pass with incomplete
cleanup is not accepted.

Host checks, suitable for source-only `npm test` integration:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 chromium/tests/extension_browser_api_trial.py --self-test
node --check chromium/tests/fixtures/extensions/mv3-browser-api/background.js
node --check chromium/tests/fixtures/extensions/mv3-browser-api/wake.js
node --check chromium/tests/fixtures/extensions/browser-api-site/page.js
```

Host checks always report `actual_runtime_accepted: false`. No live browser run
was performed while authoring these tests. Even a live pass does not certify
action UI presentation, permission approval, cloud synchronization, worker
eviction, restart, in-process Profile switching, DNR, devices, sandbox release
acceptance or a rebuilt binary's match to source; those need separate evidence.
