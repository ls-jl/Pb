# Loopback OOPIF Natural Keyboard Trial

## Changes And Boundary

The first-SKU diagnostic keyboard actor now shares its measured readiness gate
across cancel, confirm, backspace and Chinese entry. It supports prefilled
requests without mistaking them for empty Profile names. Every physical key
checks request/session identity and system input ownership. Captures use a
request-ID digest to avoid overwriting evidence from separate sessions.

The isolated HTTP server explicitly admits only the parent and child fixture
files. Parent `127.0.0.1` uses child `localhost`, so the actual cross-site child
does not depend on public wildcard DNS or a host HTTP server. The runner admits
only the exact declared loopback URL/query with an explicit fixture directory.
Parent reports still require the expected window source and origin.

These are diagnostic actors/fixtures, not production screenshot polling, a new
keyboard backend or a JS value-setter input bridge. Production native focus
cancellation remains unchanged: this run does not reproduce a reason to relax
document/node ownership checks.

## Actual Evidence

Evidence root: `chromium-artifact-archives/iframe-natural-20261025-da/` under
`/home/ls-jl/dictpen/`; trial `orange-oopif` uses engine `d274a0153ca9...` and the
sealed explicit-global CPU package, SHA256
`aec947b505bad3ff64b94da5022e439ad0a19df2b66fe7ba8dacc88493a7caa1`.

CDP confirms a target of type `iframe`, not merely a differently named origin.
Physical controls perform four separate requests: unchanged cancellation,
confirmation adding one literal character, deletion of all three characters,
and pinyin/candidate confirmation producing exactly two Chinese characters.
The latter checks require trusted native input events reported by the child.
Each action checks one new request, the exact resulting value, cleared request
files and returned browser input. The retained native log has one cancellation
and three verified confirmations, including zero and two UTF-16 units.

The original runner does not admit `--require-orderly-stop` for this basic
keyboard-only combination. Acceptance therefore additionally inspects the real
exit receipt (`host_stop`, `shutdown=orderly`) and retained database/storage
callback barrier, not a relaxed exit criterion. The fresh test app, HTTP server,
owned browser processes and forwarding are removed; MiniApp identity and kernel
health remain unchanged.

Actor, fixture parser, allowlisted HTTP server, capture and URL preflight tests
pass, including ASan/UBSan over the actual HTTP implementation. The complete
repository suite also passes in the following dark-outline batch.

## Remaining Scope

This is first-SKU/global final-text input, not textarea incremental, arbitrary
selection/composition SDK support, all four directions or Y07/Mali acceptance.
The native TextInputClient route is unchanged. No microphone/camera, live-site,
cloud-game, KO, WPE-data or user-Profile experiment is performed.
