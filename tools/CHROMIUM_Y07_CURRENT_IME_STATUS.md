# Current Y07 Native IME, 2026-10-17

## Identity And Method

Fresh evidence for engine `9996b05a161c...`, JSAPI `a0e243d31a82...`, not a
promotion of the earlier 657b/c442 input receipts. Runtime, frontend, drivers,
memory policy and native editing protocol are unchanged. New isolated diagnostic
AMRs use app 8450, auto keyboard, configured touch, capture/CDP and a **120-second
deadline**. They are not ordinary packages or public/no-sandbox security approval.
WPE and user data remain untouched.

`second_sku_platform_trial.py` now uses the read-only primary inspector described
in [ordinary UI status](CHROMIUM_Y07_ORDINARY_UI_STATUS.md). It never calls the
framework screenshot interface. The helper is built and ABI-checked separately,
with source/binary hashes in each receipt. Browser images still use the distinct
owned-plane retained-buffer lease. Primary snapshots inspect MiniApp/keyboard,
not browser pixels or physical tearing.

Actual input is injected only after zero held contacts, a live current request
and matching browser session. No DOM value setter, synthetic JavaScript event,
forced gate enable, private IM_PANEL protocol or firmware/editor patch is used.
Only public keyboard controls and Chromium's native TextInputClient route apply
the text. Fixture serving is bounded **device loopback**, independent of Wi-Fi.
Cross-site `localhost`/`127.0.0.1` frames must have an actual OOPIF target.

The collector validates archived bridge/manifest hashes and rejects other device
geometry or occupied data. Host tests exercise those refusal paths before any
mutation. Home uses the registered Home app; the old camera-opening Y07 hardware
key injection is removed. Install replies have a 180-second bound and unconfirmed
outcomes cannot certify cleanup. Source/fixture/native helper hashes are retained.

## Cross-Site Iframe Results

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU | `miniapp-wgignmdz` | `ca024d0961648d21f2d87c64cc3da250cf424903c088a7fbd79afcb160ea861e` |
| Private Mali | `miniapp-4r2cvr3b` | `c5d36214d7edb21c5b954f8dc125ea8dc3784c73751eae06a5a84a3caf1583b6` |

`y07-current-oopif-{cpu,gpu}-20261017-a` each verifies three real focused-field
requests: increment/commit, delete to empty/commit, then increment/Dismiss.
Native request text and collapsed UTF-16 selection match the actual child field.
Input is trusted, parent value remains `parent` with zero parent input events,
and no second/global keyboard opens. Dismiss retains already-applied preview;
it does not promise to undo native edits. Mali additionally requires actual GPU
compositing and process-map scope; CPU fallback cannot satisfy GPU acceptance.
This particular fixture is not a new WebGL or media probe.

Both natural system Confirm attempts still fail to produce a terminal callback;
the explicit MiniApp-owned Done completes instead. The collector also accepts a
genuine future native confirmed terminal if observed, but never fabricates one.
These receipts therefore keep `natural_keyboard_confirm_accepted=false` and
`composition_accepted=false`. Noncollapsed ranges are not tested or claimed.

CPU raw receipt SHA256:
`298e77282e79aca0475192d71c3f0e0dcd346822a7feb3ece1a9f146eced36d3`.
Mali:
`11d88d882ef16b1418cbb510aef88aabca69495e959878085be57bf5b63dd75c`.
Each matches its current collector and exact archived JSAPI/runtime identity.
Both restore MiniApp 3037/birth 2040343, original crash counter one/taint zero,
remove the owned loopback server, forward, package and native session resources.

## Chinese Candidate And Empty Deletion

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU | `miniapp-ln0z9syv` | `1ab1d297b15d4e6db2f0ec49d3816d5cd25dc2c039f9deddee48519e570707dd` |
| Private Mali | `miniapp-ujuge6zg` | `7bb4caa637c59988db6c3af246f5932e7dc6d2e0b6fa98ed8c26816c143357ae` |

`y07-current-chinese-cpu-20261017-b` and
`y07-current-chinese-gpu-20261017-c` both pass physical pinyin/candidate commit
of `U+4E2D`, trusted native webpage increments, owned Done and subsequent deletion
to empty/Done. The public language button restores the original measured English
layout before closing the editor. The request really asks `ZhCNPreferred`; the
test does not pretend that preference forces a firmware language change.

The initial CPU comparison refuses **before typing**: old framework capture and
raw-primary RGB differ in 264 pixels at the display's bottom rounded edge. All
letter/space/confirm keys and the language button match exactly. The checker now
uses two explicit measured control regions, with no color tolerance: the full
letter/control rows and the public language button. Changed actual keys or an
unknown size/mode still fail. Host tests exercise these actual region rules;
real reference images additionally reject the known Chinese layout as English.
This removes display-edge noise, not keyboard-language verification.

The first Mali attempt refuses a continually changing primary binding. A later
host-only retry change varies its bounded backoff to avoid phase locking to a
periodic flip; all native sync, identity, pixel and no-overwrite rules remain.
The successful Mali keyboard image needs seven of ten attempts. Busy retries
retain before/after framebuffer IDs and refusal stages on final failure. A host
regression executes the ten-attempt failure path and verifies no image pull or
fallback. One intermediate host diagnostic-variable error is also retained as
failed, fixed and tested; it is not reported as a browser/input failure.

CPU Chinese uses the earlier fixed-backoff primary reader; Mali uses the later
backoff/diagnostic reader. Their receipts retain distinct source hashes, rather
than being relabeled as identical collectors. The OOPIF actor is pinned by
commit `b12c27e`; adding the later layout check does not rewrite those receipts.
No performance claim is made from these instrumented functional tests.

CPU Chinese raw receipt SHA256:
`af40e5ba788c1bcbe55e04e02da5f345a43e7a855771403d69bb2016356f2baf`.
Mali:
`b8bb772421b3a79485eb20d8a1252f56b6cdeaf31252a38003cc384cf414023e`.
Both keep composition/natural-system-terminal acceptance false. Chinese in an
OOPIF is not tested by combining two separate fixtures' results.

## Remaining Work

[Stale replies and Home](CHROMIUM_Y07_IME_STALE_HOME_STATUS.md) adds current
CPU/Mali file-protocol faults followed by continued real editing, plus a separate
active-editor Home test. These do not turn file injection into real successful
keyboard input or prove every possible late native callback safe.

Rotated/current ordinary webpage IME, native range/composition metadata, all
firmware terminal behavior, broader data/performance and the earlier framework
Skia fault remain separate. Full browser adaptation is still active.

## Regression And Cleanup

Final `npm test` passes (`y07-current-ime-final-npm-20261017.log`), including
native ASan/UBSan, strict layout controls, bounded snapshot failure and device/
archive refusal tests. `npm run check` exits zero with its existing optional
cnpm recommendation. This is not a sanitized full Chromium build.

`y07-current-ime-final-cleanup-20261017.json` verifies all seven successful and
failed trials: their session IPC roots absent, no owned processes/modules/forward,
fresh test app removed, MiniApp still 3037/birth 2040343, crash counter one,
taint zero, MiniApp primary/master preserved and plane75 disabled. Master volume
remains 134/134 and amplifier zero. The successful Chinese images additionally
verify actual restoration of the original keyboard controls, not just a boolean.

Sixteen generated assets/libs trees from these four packages are removed only
after every file matches its receipt-verified AMR: 2193866040 logical bytes,
zero mismatches (`y07-current-ime-stage-prune-20261017.json`). Archives, receipts,
canonical runtimes, source, SDK, old WPE rollback and raw evidence remain intact.

## Owned Done Return Race, 2026-10-24

This later batch uses current53 engine
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`,
runtime `pen-m150-d0872365bfb8-fba76b0262865ab9` and JSAPI
`fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
Only the shared MiniApp bridge's implicit-return cancellation is repaired;
engine/native input protocol, driver, memory and refresh policies are unchanged.

### Reproduced Race And Fix

Owned Done permits a public getter to reply within1500ms. The old onShow/blur
path could create an800ms cancellation while that getter was pending, sending
cancel first and ignoring the later valid value. The regression executes the
actual old JS implementation extracted from `de16159`, not an independent
model. Native getter and clocks are deterministic mocked boundaries. Running
both800ms callbacks produces a real cancellation response before the getter;
the original implementation fails the new no-response assertion.

The fix retires a previously queued implicit-return timer when confirmation
starts, and prevents creating/executing another while the getter is pending.
The1500ms getter deadline, bounded stale-snapshot retries and explicit user
Cancel behavior remain unchanged. Getter failure still offers Retry rather
than fabricating text or a terminal. This is not a claim that every SDK
terminal/focus race is solved.

The repaired normal package completes
`owned-done-return-y07-20261024-bn1` with
`native_gpu_profile_management_passed`, restored=true. Eleven physical
committed-text editor terminals, duplicate/20/21/empty-name checks, two capacity
checks and two orderly Home/reentry audits pass with actual scoped Mali.
This verifies the normal hardware path; a slow native getter is **not injected
on the device**. Unit timing proof and hardware functional evidence stay distinct.

### Uncommitted Word Controls Remain Failed

All controls use a fresh owned test app/database, measured public English keys
and `qa`, without Space/candidate selection or protocol text injection:

- `public-blur-word-y07-20261024-bn1`: a finite experimental branch attempting
  `blur()` enters Retry before any confirmed terminal. The later capability
  observation reports `public_blur=false` for this component. Do not treat this
  failed invocation as proof of composition behavior after a successful blur.
- `public-defocus-word-y07-20261024-bn1`: public `focus=false`,800ms settling and
  getter read still produce a confirmed zero-length value, not the intended
  word. This is a negative result for that bounded method, not a universal
  statement about all firmware/APIs. The experimental flush branches, state,
  builder option, Frame property and their tests are removed from production.
- `system-confirm-word-y07-20261024-bn1`: the measured system Confirm flow
  allows at most a second press only with the same request/keyboard ownership
  and exact keyboard pixels. It delivers a2-unit nonterminal native update but
  no confirmed terminal in the bounded observation window. This is the native
  Profile editor's present configuration, not every numeric/URL/web input.

Every receipt remains failed/restored. Original experimental AMRs and exact
frontend/collector sources are retained privately; all source copies must
match their original receipt hashes. No pending word is guessed, no private
IM_PANEL protocol is added and no preview update is promoted to confirmation.
Natural terminal, unreadable preedit and range/composition metadata remain
unaccepted. These negative cases do not invalidate the separate committed-text
path or prove the complete keyboard goal achieved.

The opt-in `--profile-direct-word-actions` is separate from the eight-user
management matrix. It tries just a fresh DEFAULT plus `qa`; adding
`--profile-system-confirm-actions` uses only the guarded system terminal key.
Neither option is enabled in ordinary packages. A failed direct-word case must
not be reported as a successful capacity/privacy/IME-composition test.

### Bound Evidence And Cleanup

Canonical AMRs/source bindings are under
`/home/ls-jl/dictpen/chromium-artifact-archives/`; private receipts/logs are
under `/srv/wpe-build/chromium-pen/diagnostics/` and `logs/`.

| Artifact | SHA256 |
| --- | --- |
| Actual original-JS red receipt | `a4e449f07b25cd4a1a3f45c60b6ed4b218a24db3246f2eeb4054c85ca11755b8` |
| Repaired normal AMR | `508f06e39d425e796d0bef2c9592f14325f351af0758c7f800b5f290745a3880` |
| Repaired normal hardware receipt | `8c0c62c55b9ecd5c04a9ffe848605de6be646d930e9bd3ff56d2cc78a5e2be59` |
| Retained normal source/summary replay | `1692cd78c5ed6e6c8a403bb8e3ea4af591b8e52d2cfff36bf6ca05234af2f555` |
| Failed blur receipt | `b3cc0855d1205804433618c74521b072c14e7e6c56206958458f97834245c626` |
| Failed defocus receipt | `5668e6f29ae4de12599f3259631026dffd3b5623eba5cf848a9565155e8438d9` |
| Failed system-key receipt | `ba5691d79d12900b8b4bb5ec9ca6b4d813c3af61dbe00d799082c4cc88c0b779` |
| Failed-probe source preservation | `d648a50231c627c55cb032e0b818b0fac49f3d668b048751ea9c752c649ac040` |
| Frozen full host regression log | `8f4eb5e204820983cef65ac7a18eb9014357aba086c0d176f1667c3af696b423` |
| Environment check log | `e2193538bfbb8a919ecca713657a005d4a4b3776b4b35c73c1bcb08d6c4dbfec` |
| Independent final dual-SKU resource check | `524fdb6ca545355462f4720ae09adc6ed164ba4f20b04d7809c720acb0b3691a` |

The full frozen `npm test` passes; `npm run check` exits0 with its existing
optional cnpm advisory. Existing native sanitizer tests are not a sanitized
whole Chromium build. The retained normal replay checks bound sources,
recorded native lengths/mappings and orderly exits; it does not reconstruct
removed SQL rows or add timing/physical proof.

All four installations restore the original Y07 host/taint/crash state. Final
independent checks find both original MiniApp PID/birth/boots, taint0, no test
slot/owned children/forwards, plane75 disabled, Y07 GPU suspended/PDM closed and
foreign Orange PenChat preserved. No stock module/kernel/system setting is
changed; WPE8449 and user data remain untouched. Three verified stage prunes
remove1807715454 logical bytes and duplicate AMRs379717049B; canonical
packages/sources/evidence/SDK/rollback remain and root retains20GiB reserve.
This is not Orange hardware IME, ordinary/rotated/performance or public/security
acceptance; the complete adaptation goal remains active.
