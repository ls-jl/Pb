# Browser Bridge Context Lifetime

## Report And Evidence

2026-11-29, branch `dev`, application `8001237796221269`, version unchanged
at `1.1.0`. Read-only inspection of the identified Y02-1 finds repeated
`this object js call is disabled` errors in Chromium's framework console.
They accompany keyboard-profile reads, frame departure and browser-stop calls;
this is not a GPU admission or application-whitelist error.

The SDK's `JQObjectTemplate::Caller` rejects a wrapped native object when
`JQBaseObject::isJSCallDisabled()` is true. `createBrowserPlayer` previously
returned one function-static `JSBrowserPlayer` with an extra permanent `REF()`.
HaasUI can retain the DSO while retiring its application JS context. Re-exporting
that same native object therefore crosses a context/attachment boundary that
the SDK intentionally protects. Its attachment path also preserves revocation;
forcing an old object back into service is not a safe recovery mechanism.

## Change

Create a fresh native player for each module construction and let the SDK own
its references. Ordinary imports still use their module export; this does not
create an object for each method call. Public methods, session files, process
ownership checks and the SDK's disabled-object guard are unchanged. This follows
the existing fresh-object creator pattern used by PenChat's native launcher.

No vendor SDK guard, firmware whitelist, kernel, GPU policy or permissions are
changed. No restart of the system host is used to hide the error. The pending
touch-ID/inertia work remains separate.

## Focused Verification

- `test_browser_bridge_context.py` executes the actual export factory and SDK
  context/attach/disable method bodies under ASan/UBSan. A retained old object
  remains revoked, the next context gets a distinct callable object, and 1,000
  context cycles leave no fixture-owned players or permanent reference pins.
  Restoring the old singleton is a required failing negative control.
- These tests mock the VM, template registration and reference-owner boundary;
  they are not a complete Falcon runtime or device reentry test.
- `test_host_input_state.py`: four production observer/state tests pass,
  including replacement, cancelled/late work and teardown boundaries.
- `test_browser_lifecycle.mjs` and the 35 `test_frame_hidden_return.mjs` cases
  pass. Their native API boundaries remain fixtures.
- Fresh AArch64 JSAPI compilation passes. The target-provider check against the
  fixed glibc 2.31 sysroot reports no missing dependencies, symbol versions or
  required versioned symbols. This is JSAPI-only ABI evidence, not AMR admission.

## Pending Device Acceptance

No package/version update or device installation is performed in this batch.
The installed pens do not yet contain this fix. A future source-bound qualified
package must check repeated app exit/reentry without restarting MiniApp, actual
startup, keyboard profile access, Home shutdown, and absence of lingering owned
processes/planes. It must also verify diagnostic and foreground ownership across
page changes. Do not overwrite a mapped installed `.so`, merely suppress the
exception, remove the SDK guard, or call a new app launch while an old session
is still being torn down.

## Same-Day Ordinary-Package Follow-Up

The focused `dev` trial now installs a same-source ordinary `1.1.0` AMR containing
this creator fix, the bounded client touch-ID fix and the About-row removal.
AMR SHA256:
`0e26e3a82a8410ae56179bb43850ffdc4416e0a34dbee064388b0600a23b2acd`.
The current-source standalone launch, installed bridge binding, AArch64 and
glibc 2.31 provider checks pass; this supersedes only the earlier installation
status, not the fixture limitations above.

Y02, Orange, Y02-1 and Y07 each completed normal startup, four Home/launcher mode reentries,
real built-in address entry, web input cancellation/confirmation, live tab
replacement and final shutdown without restarting MiniApp or rebooting. Bounded
new framework-log windows contain zero disabled-object, keyboard-profile-read
or browser-stop failures. Read-only final database checks preserve their original
logical tabs and active item; owned processes, overlay and owned modules are
released. No SDK guard or foreground permission is forced.

Y02-1's original one tab and active item are preserved as well. Y07 initially
was offline; after user reconnection, the same archive passed its focused trial,
including retention of all eight original tabs and the active item. Normal Home/reentry cycles do
not prove every firmware's arbitrary context retirement, OOM, or module-eviction
path; the real factory/SDK-body sanitizer fixture and old-singleton negative
control remain separate evidence for that boundary. No system-host restart,
whitelist change, forced context resurrection or release is used as a workaround.
