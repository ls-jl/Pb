# Isolated Child Renderer And Native IME

## Scope

`child-crash-cpu-20261016-a` and `child-crash-gpu-20261016-a` verify an actual
cross-site OOPIF failure on the first aarch64 SKU, native 960x266. Both use the
unchanged `276cb069530f...` production engine. This batch adds a collector and
fixture, not a speculative production fix or a new rendering/memory policy.

The fixture is served by the owned, bounded device loopback HTTP helper. Parent
origin is `127.0.0.1`; the child uses `localhost`. Before injecting failure, the
collector also requires an actual `type=iframe` DevTools target with the exact
owned URL and exactly two owned renderer processes. Different origins alone
would not establish process isolation.

## Actual Checks

1. Physically open the parent field's global system keyboard and type Q/confirm.
   Its native input event is trusted and its value survives the following fault.
2. Physically open the child field's keyboard. Dispatch Page.crash only to the
   verified child target; no Page.enable/dialog interception is used. Process
   sampling confirms only one renderer disappears, the remaining renderer keeps
   its birth identity, and Browser/Weston/GPU identities do not change.
3. The child keyboard finishes superseded/focus_changed. Naturally Cancel the
   still-visible firmware IME if needed, and await authoritative scene/input
   permission. No external-close retry or forced permission file is used.
4. The parent document's time origin and edited value remain unchanged. The
   parent does not show whole-page renderer recovery or automatically reload
   the child. A physical parent-field tap opens a different native request.
5. A negative protocol peer sends old-request update/confirm with the valid
   current browser session. It neither replaces the active request nor changes
   the new target. Physical Q/confirm still yields exactly the expected trusted
   input on the parent.
6. A trusted fixture Reload child button navigates only the iframe. A fixture
   epoch rejects old postMessage results, and a new OOPIF target is required.
   Physical child input/confirm succeeds under another request ID while the
   parent retains its edited value.

The child field remains a password control in this fixture. This verifies
native frame ownership and secret-field recovery, not arbitrary caret transfer,
Chinese composition, textarea firmware or a real third-party login page.

## Evidence And Artifacts

Private receipts, DRM captures and logs are retained under
`/srv/wpe-build/chromium-pen/logs/child-crash-{cpu,gpu}-20261016-a`.
Both receipts report verified recovery, the stopped fixture helper, restored
MiniApp and orderly Home cleanup: 0.795s CPU, 0.954s Mali. Those individual
measurements are not comparative performance acceptance. Mali feature/WebGL
progress and scoped process maps pass before and after failure.

- Unstripped engine:
  `276cb069530fce100166659f947cef0b54311c23ef2f1ebb59964d023f685318`.
- CPU AMR:
  `68afa439c0cda8ae723ee1350436c5ecac392042a3e7d6dee04a8822fd46259b`.
- Mali AMR:
  `014e9a2bdff63401cbcbc6c0fc390bf175f0976ad8bdc12d95415021f8f89dd2`.
- Served fixture:
  `176850c1d1b0b881323df8865c57a800c957e5356a1ccca819489228fe986a6e`.

`child-crash-npm-20261016.log` records the passing complete host suite, including
production-helper ASan/UBSan, fixture stale-message checks and collector refusal
of existing CPU/Mali data before installation. Runtime ABI, closure, manifest
and single-engine package validation are reused and checked during packaging;
this batch does not claim a newly rebuilt Chromium binary.

`child-crash-gpu-cleanup-20261016.json` verifies all owned children, modules,
plane75 framebuffer, test installation, IPC and forwarding are released before
normal recovery; stock MiniApp and taint zero are verified afterward. Eight
duplicate staging trees are checked against retained sealed AMRs and removed:
1093918868 logical bytes, zero mismatches. SDK/source/runtimes/archives remain.

WPE, its database/Cookie and default package remain unchanged. Neither Douyin
nor paid games are used. OOM, GPU/decoder faults, another SKU, the full rotation/
theme/locale/performance matrix and general IME composition remain separate
gates; the full adaptation and public-release objectives are not complete.
