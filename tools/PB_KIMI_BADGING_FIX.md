# Kimi Renderer Exit: Optional Badging Binder

## Reproduction

The ordinary 1.1.3 download/store build (`e3e8af9b...`) reproduced the reported
failure on ordinary Y02 in Guest at `https://www.kimi.com/`. About 19 seconds
after navigation, Browser terminated the page renderer and displayed the
existing stopped-page surface.

A bounded local stderr/process trace established the first failure:

```text
No binder found for interface blink.mojom.BadgeService for the frame/document scope
Terminating renderer for bad IPC message, reason 123
```

`123` is the pinned Content `RPH_MOJO_PROCESS_ERROR` category. The Browser
process itself sent SIGKILL. The latest pressure sample before termination was
normal, with 312,604 KiB available; free swap was 863,316 KiB. No corresponding
kernel OOM was observed. This is not evidence for increasing memory limits or
weakening process isolation.

## Fix

The independent embedder exposed Blink's Badging API without registering its
optional OS-integration interface. Register typed handlers in both the frame
and Service Worker binder maps, retaining the existing extension binders.

Pb has no installed-web-app badge manager. The handlers therefore consume and
close the receiver, matching the pinned Chrome `BadgeManager` bind path when
no manager exists. This avoids the broker's unknown-interface termination;
it does not implement desktop badges or give websites access to the MiniApp
icon. Fenced-frame and fenced-ancestor worker requests retain Chrome's explicit
bad-message rejection. Other unknown/invalid IPC remains subject to normal
Chromium checks.

The implementation is in `chromium/embedder/pen_badging.{h,cc}` and the existing
BrowserClient binder hooks. No website-specific condition, page script, UA,
memory policy, JIT, site-isolation or GPU-driver change was made.

## Verification

- Actual binder implementations and registration bodies passed ASan/UBSan with
  Mojo/RFH boundary doubles, including fenced rejection, extension-hook
  preservation and receiver descriptor closure.
- ARM64 linking, pinned patch/overlay replay, dependency graph, notices,
  glibc 2.31 provider closure and ordinary-package source admission passed.
- A loopback-only ordinary-browser fixture passed secure-context main-page,
  same-origin iframe, cross-origin iframe and Service Worker badge calls. It
  exercised flag, number, zero/clear and JavaScript range rejection, then kept
  reporting live heartbeats. An initial fixture DOM-name collision was corrected;
  only the corrected fixture's four-scope results are accepted.
- The real Kimi homepage loaded with the normal package and no tracer attached.
  Further timed checkpoints over about 103 seconds still showed the page;
  its input opened the built-in keyboard. No account login or message submission
  was performed. This is correctness/availability evidence, not a performance
  benchmark or acceptance of logged-in chat, uploads and voice.
- Original Profile/tab IDs and launcher selection were restored. Browser,
  Weston, owned plane, tracing/fixture processes and temporary tools were cleaned
  up; MiniApp host and boot identity were unchanged, with no newly retained KO.

The focused installation/test was on ordinary Y02 only. Orange, Y02-1 and Y07
were inspected read-only, not upgraded or counted as hardware acceptance for
this package. The fix is not conditioned on a model or hostname.

## Candidate

- Production-input revision: `7c33d14` (later fixture/doc changes do not alter it).
- Application version: `1.1.3`, unchanged. Ordinary non-diagnostic development
  configuration; existing sandbox/distribution status is unchanged.
- AMR: `/srv/Pb-build/Pb/builds/kimi-badging-20261204.exyQHY/packages/miniapp-xm5br8oj/8001237796221269.1_1_3.amr`
- SHA256: `56e47351d677f044177d3a7ae7b27012d40d7a810962567b11e6a938b7cd0663`
- Private evidence: `/srv/Pb-build/Pb/observations/kimi-20261204.4hNjKi/`.

Changes remain on `dev`; no main merge, push, release, or OTA upload.
