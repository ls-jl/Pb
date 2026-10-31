# First-Party HTTP Cookie Verification, 2026-10-22

This batch closes a bounded testing gap, not a production Cookie bug. Existing
tests already cover DOM Cookie access and third-party request behavior. The
new explicit subtrial adds first-party HTTP requests, server `Set-Cookie`,
HttpOnly visibility, Profile/Guest isolation and persistent encrypted storage.
No engine, driver, WebKit/WPE, browser setting or memory policy is changed.

## Test Implementation And Async Oracle Repair

`second_sku_platform_trial.py --profile-first-party-cookie-actions` requires
the existing isolated Profile trial, verified Y07 geometry and keyboard
reference. Its exact loopback fixture URL additionally requires
`networkCookies=1`; absent/mixed activation fails before device access. The
ordinary fixture does not issue these new requests.

The bounded loopback server recognizes only four synthetic marker values.
`/privacy-first-party-cookie` reports its actual request Cookie markers; an
explicit allowlisted `set` query also emits a persistent HttpOnly server Cookie.
Unknown/duplicate parameters, conflicting markers and setter HEAD/POST requests
are rejected. Arbitrary Cookie/Authorization data is never reflected. Responses
are no-store; no CORS, TLS/insecure-origin bypass or authentication data is used.

After a trusted write, the page awaits storage, server acknowledgement and a
separate read-only HTTP observation. Native checks require matching DOM/request
markers, script-invisible HttpOnly state and the expected acknowledged attempt.
The real browser, not CDP Cookie injection, applies or rejects `Set-Cookie`.

Source review also finds a test false-positive: waiting only for `db == marker`
can accept the old value while a repeated same-marker write is still pending.
The fixture now counts successful completed callbacks; the native predicate
requires exactly one trusted click and one numeric completed write. Missing,
boolean/string, pending or duplicate counters fail. The extracted actual JS
callback is tested with delayed/error continuations and two out-of-order
completions; one callback cannot count another unfinished write. This repairs
the test oracle, not Chromium's production asynchronous storage implementation.

## Host Regression And Artifact

The real HTTP server executes under ASan/UBSan with positive/negative request,
header and shutdown cases. Node tests run the actual extracted page helper and
write callback with mocked fetch/storage boundaries; those are not browser
policy evidence. Native observation-checker and collector-preflight tests
reject missing evidence, script-visible HttpOnly state, mismatched URL/flags and
wrong device geometry before mutation.

Final frozen `npm test` run-c exits0 with `check_repo: all checks passed`;
`logs/cookie-network-host-tests-20261022-c.log` SHA256:
`4cc79a50f36a368879ccf9c917bdd5c48ec159c0ed43a49e02a133b48b90d077`.
Ten changed source/test inputs remain unchanged during the final run, bound by
`diagnostics/first-party-cookie-host-inputs-20261022-c.json`, SHA256
`f661393425a11a23b98d8ec824e9f590f08d07f9a1733c101b01d51645834b9b`.
Earlier full runs-a/b pass their intermediate scopes; they do not substitute
for the final completion-counter regression. `npm run check` exits0 with the
existing optional tool advisories.

The fresh8450 AMR SHA256 is
`a64667e3716632cb64fcd3701d8afbe26886921182445baff30bc3c6bf71a7ed`.
It reuses the source/build/notice-bound engine
`4814908354f36eed32e4695d8718da52a73dec39ae35a380d592b272b7bfcaef`,
JSAPI `9bf57371925399da223233a18fa4a16bd4702aa50ee4ab7f8937f79424fbb942`
and canonical direct-visibility GPU runtime. No Ninja/engine rebuild occurs.
All694 manifest-listed runtime files are independently rehashed from the ZIP;
there is no KO, WPE runtime or run.sh entry. The explicit capture/CDP/600s lease
is diagnostic, not ordinary or publicly approved delivery.

## Actual Y07 Results

Only the measured ARM64 Y07 native layout is operated. Actual Mali/WebGL and
scoped mappings pass in both rounds. The native Profile controls create a
Chinese test name using real textarea input and owned Done, switch persistent
Profiles and Guest, change Cookie policy, clear current site data and delete
the owned Profile. This does not certify the firmware's natural terminal,
selection range or composition metadata; its acceptance flags stay false.

The24 first-party observations verify:

- ALL sends both the JS-set and server-set synthetic Cookie values.
- NO THIRD PARTY retains first-party values while the existing cross-site
  DOM/request control is blocked.
- NEVER omits existing Cookie values from real requests and rejects an
  acknowledged server attempt to replace them with `blocked`.
- Returning to ALL exposes the original `base` values, not the rejected value.
- Persistent Profiles retain independent `base`/`named` values; Guest writes
  disappear on reentry. The HttpOnly Cookie is never script-visible.
- Clearing current site data removes both Cookie types and the existing site
  storage without clearing the other Profile, history or bookmark.

Two orderly Home exits take0.949/1.215s. Reentry from Guest selects the last
persistent Profile and restores its markers. Post-stop read-only SQLite checks
find HttpOnly=1, plaintext length0 and67 encrypted bytes for the server Cookie
in both rounds; database/key/Cookie permissions are0600. Guest has no persistent
site files or browser rows, and the deleted test Profile directory is gone.
These observations are not a production sandbox or root-threat-model approval.

## Independent Evidence And Cleanup

Private evidence root:
`/srv/wpe-build/chromium-pen/diagnostics/first-party-cookie-y07-20261022-a`.
Receipt SHA256:
`c5dddd3d78cb8838dc704b025920bbd79003dd163e41452e015a61e83c806944`.

The independent audit replays all24 raw HTTP observations and five third-party
observations, plus20 paired raw DOM/storage/network observations. Four special
policy DOM states were checked by the frozen live actor but were not retained
as separate raw DOM fields; the audit does not fabricate those values from the
expected marker. Collector, fixture, reference, AMR and frozen-source bindings
are checked rather than relying only on acceptance booleans.

`diagnostics/first-party-cookie-final-audit-20261022-a.json` SHA256:
`44b04d8a5f13dc681186503c8ef7d99f455d19c62d5206f489de79ebb2902d98`.
Independent live reads find the old boot, MiniApp273/birth89, taint0 and absent
crash counter. Owned executable paths,8450 installation, fixture and forwarding
are absent; plane75 is disabled, MiniApp is the sole DRM master, GPU is
suspended/utilisation0, MIC OFF and PCM streams closed. No system kernel/module,
firmware, WPE8449 or existing user-data changes occur.

The sealed AMR and both package/source receipts are hash-verified and fsynced
under `/home/ls-jl/dictpen/chromium-artifact-archives/first-party-cookie-20261022-a`.
The sealed-package verifier then prunes602,017,196 logical bytes of duplicate
runtime/native staging. Canonical runtime, source, SDK, rollback and raw evidence
are retained; root remains above20GiB free.

Orange is offline. Four-direction/ordinary-package Cookie parity, broader
SameSite/domain/path/partitioned Cookie behavior, current performance/physical
scanout, remaining IME/media and public-release gates remain open. This batch
does not repair the outstanding GPU pacing issue or complete the full goal.
