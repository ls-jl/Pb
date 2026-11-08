# Chromium Extensions

## Scope And Acceptance

The production embedder now contains a native Manifest V3 extension integration,
not a `chrome.*` JavaScript polyfill or registry-only mock. It uses the pinned
Chromium clients, dispatcher, keyed services, registrar, isolated-world injection,
worker machinery, resource factories and permissions. Installation UI, CRX/Web
Store installation and automatic extension updates remain outside this batch.
NPAPI, Pepper and binary plugins are unrelated.

**Source integration is not device acceptance.** The extension-enabled engine,
matching resources, notices, runtime manifest and AMR must be rebuilt together.
The previously installed audio-fix package does not contain this implementation.
See [extension runtime acceptance](CHROMIUM_EXTENSION_RUNTIME_ACCEPTANCE.md).
Do not claim arbitrary Chrome Web Store compatibility, Manifest V2 support,
native-messaging host installation or cloud account synchronization.

## Components

- `chromium/embedder/pen_extensions.h/.cc`: trusted browser-process management,
  bounded dispatch, context tokens, result validation and exactly-once completion.
- `pen_extensions_system.*`: actual per-context services, package validation,
  persistent registration, activation, reload and native management adapter.
- `pen_extensions_clients.*`, `pen_extensions_extra_api.*`: common API features,
  permissions metadata, renderer dispatcher and document/worker hooks.
- `pen_extensions_browser_client.*`, `pen_extensions_content.*`: browser API
  delegates, context ownership, frame/worker Mojo, process isolation, navigation,
  resource loading and network interception.
- `pen_extension_value_store.*`: diskless Guest stores using Chromium's real
  value-store API; persistent Profiles use their own upstream store factory.
- `pen_extension_surface.*`: native Views popup/options surface and native IME;
  it does not replace or persist the user's logical tabs.
- `pen_window_extensions.cc`: existing Material-style menu integration for
  managing and invoking loaded extensions. There is no installation screen.

Engine modifications remain in `chromium/patches/series`. Guest storage permits
only an independent memory-only Guest root, never a redirect to persistent data.
The production GN graph excludes browser `chrome.test` implementation and test
function registration. Do not reintroduce Content Shell or test-support IPC.

## Loading And Management

Trusted native callers use `BrowserContext::extensions()`. For development,
`--load-extension=/absolute/canonical/directory` supplies a local MV3 package;
comma-separated directories are supported. The loader rejects symlinks,
nonregular resources, noncanonical roots, oversized manifests and unbounded trees.
Loading an unpacked package authorizes execution with its declared permissions;
do not accept web-supplied paths or expose management to ordinary pages.
`--disable-extensions` disables activation.

The overflow menu's Extensions page lists the current Profile's registrations.
Details offer enable/disable, reload, action, options and confirmed removal.
Removal unregisters the extension; it does not delete package files or unrelated
Profile data. Actions use actual action state, active-tab grants, popup URLs or
`action.onClicked`. Options use the registered manifest URL.

```cpp
auto* service = context->extensions();
if (!service || !service->capabilities().runtime) return;
pen::extensions::Request request;
request.request_id = next_request_id++; // Nonzero, strictly increasing.
request.context = service->context();
request.operation = pen::extensions::Operation::kList;
service->Execute(std::move(request), [](pen::extensions::Result result) {
  // A callback can be synchronous. Inspect status before using its payload.
});
```

Operations are `List`, `GetInfo`, `LoadUnpacked`, `Enable`, `Disable`, `Unload`,
`Reload`, `GetPermissions`, `GrantPermissions`, `RevokePermissions`,
`InvokeAction` and `OpenOptions` (`k` prefix in C++). Capability fields describe
implemented backend paths, not successful tests of every extension.
Unsupported operations and unavailable UI return errors, not fake success.
Only declared optional permissions may be granted/revoked through this layer;
native management is a trusted-host interface, not evidence of user consent.

The embedder supplies native tabs/windows reads and bounded logical-tab actions,
action state, optional-permission confirmation and core management metadata.
`management.setEnabled` and Chrome App installation/launch/shortcut methods are
explicitly unavailable; use the native Extensions menu for user enable/disable.
Management flows requiring an unavailable confirmation decline, never grant
silently. Additional desktop-window operations return explicit errors. The
`storage.sync` namespace is isolated local storage with upstream quotas, not
account/cloud synchronization. These are integration boundaries, not claims of
complete Chrome desktop API parity.

Chrome and Edge extensions using the shared MV3 APIs are the compatibility
target, not vendor-store/account integration. Unsupported browser-specific
APIs may require changes in an extension. External `protocol_handlers`
manifests are rejected rather than pretending OS registration succeeded;
each context still owns a real disabled protocol registry for core lifecycle
services. Navigation scheme restrictions are unchanged.

## Isolation And Lifecycle

Each BrowserContext owns a fresh session/generation/context nonce. Persistent
registration and extension storage live inside that Profile's site-data path.
Guest neither restores persistent registrations nor writes extension preferences
or storage to disk; explicit development packages can run in that Guest only.
Guest's native context path is a fresh `0700` tmpfs directory, so backends such
as dynamic DNR rules cannot bypass the memory-only value store. No persistent
directory fallback exists. Normal teardown drains the native extension file
sequence before removing that tree; a shutdown-rejected barrier is quarantined
instead of racing an in-flight write. Guest eligibility also respects the
manifest's incognito restrictions through its memory-only preferences.

All service calls and completions belong to the browser UI thread. Blocking
package reads run on a background task runner. At most 16 management requests
may be pending; asynchronous mutations are serialized. Accepted IDs cannot be
reused. Stop/restart suspends admission and cancels pending callbacks; shutdown
destroys the adapter before context storage teardown. Late completions cannot
reactivate a cancelled load or mutate a new Profile.

Extension URLs pass upstream origin, permission, resource-access, process-map
and navigation checks. Scheme registration alone grants no access. No extension
management binder is exposed to websites, GPU or utility processes. Development
`--no-sandbox` remains a separate security limitation.

## Verification

```sh
python3 chromium/tests/test_extensions.py
python3 chromium/tests/run_pen_extension_value_store_tests.py
python3 chromium/tests/extension_runtime_trial.py --self-test
python3 chromium/tests/test_extension_ui_review.py
python3 chromium/tests/test_extension_worker_policy.py
python3 chromium/tests/test_extension_permission_registration.py
npm run build:engine
```

The first test executes the production facade under ASan/UBSan. The second uses
actual Chromium value stores and host archives. The trial's `--self-test` checks
only its protocol and explicitly does not certify an extension runtime. A real
trial needs explicit diagnostic CDP endpoints, independent Profiles, native MV3
worker execution, isolated content scripts, messages and storage across reload/
restart, with website privilege negatives. See the acceptance document for the
opt-in live procedure and remaining limitations.
