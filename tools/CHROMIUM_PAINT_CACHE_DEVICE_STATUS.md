# Paint Cache Repair: Build And GPU Device Trials

## Y07 Follow-Up With Packaged Engine Notices, 2026-10-21

Y07 `7G12000010905426` is reconnected and independently confirmed AArch64,
568x1210, framework/touch180, configured hyn_ts. The new `96ab6a87` runtime
adds [bound engine notices](CHROMIUM_ENGINE_NOTICE_STATUS.md); all existing
payloads, including the43-patch62fa engine and86 ELFs, match the retained
`0f8cc4ef` runtime byte-for-byte. This closes the **bounded Y07 geometry/GPU
renewal**, not media, natural IME or performance acceptance.

Diagnostic AMR `packages/miniapp-cslorc7x/8001779591038450.1_0_0.amr`, SHA256
`b4e2d84bb0234cfc290b47a71b4f1eb3fb1a2ba092c160016eabc813336261bb`,
uses the same269ee328 JSAPI, explicit600s diagnostic deadline, touch/capture/CDP
and an owned loopback-only synthetic fixture. The separate ordinary `a962a9f5`
delivery AMR is not installed. No WPE/user data is imported or modified.

| Relative mode | Panel | Toolbar | Absolute output | Observer ready |
| --- | --- | ---: | ---: | ---: |
| native |568x1210|80px|180|1.946s|
| rotate90 |1210x568|44px|270|2.976s|
| rotate180 |568x1210|80px|0|2.465s|
| rotate270 |1210x568|44px|90|2.657s|

Every mode passes four trusted corner taps, failed-pair replay, correct content
viewport, exact marker colors and98x98 circle in retained568x1210 scanout.
Eight before/after-capture WebGL observations advance60-62 frames with actual
`ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`; these counts are not a frame-rate
benchmark. Actual maps confine Mali to GPU and Weston, not Browser, Renderer,
Zygote or utility. Raw rotate90 capture is inspected in scanout coordinates;
it is rotated, not a stretched logical viewport. Moving physical scanlines,
heavy-page latency and new-engine CPU/IME/media remain unaccepted.

The test returns orderly Home and removes8450/data, the fixture process/files,
forward and owned Weston/browser/supervisor/copy processes. MiniApp273/birth89
is unchanged; taint0 and absent framework crash counter are unchanged. No module
is loaded/unloaded (Y07 has the existing built-in GPU). Independent checks find
GPU suspended/utilisation0, browser plane75 disabled/fb0, and MiniApp primary54
still active. DRM mode60Hz was already active; no refresh setting changes.
Orange/PenChat are not operated during this trial. Verified expanded package
staging is pruned; the diagnostic AMR, runtime, screenshots and receipts remain.

Evidence: `/srv/wpe-build/chromium-pen/diagnostics/engine-notices-y07-rotation-20261021-a`.

| Receipt | SHA256 |
| --- | --- |
| `receipt.json` | `a702df167c57434bd58bda0e41f7d6579d9cb8840b7b5b770d67a0d9101a061e` |
| `post-trial.json` | `e8f0a01dbbc84964512b25c1d756c1b9ce407696135085d72033ca4ced183ef4` |
| `staging-prune.json` | `7702adc8eb2b706274c9cd072b412700163bc03003b7e849ccfa9695976cea94` |

## Initial Orange Build/Trial (Historical)

2026-10-21, engine patch0410 plus test-only retained-module admission7596533.
This completes the previously pending build and a bounded four-direction GPU
regression. It does **not** establish a speedup or complete Chromium adaptation.

## Fresh Engine And Matched Artifacts

The single owned `dictpen-chromium-cache-scan-20261020.service` terminates
successfully. Ninja records39752/39752, exit0,15812.7s, with a fresh final link.
`engine-build.json` binds actual output and configuration, not an old executable
whose timestamp was relabeled. Six jobs/one linker and20GiB disk reserve remain.

| Input/artifact | Identity |
| --- | --- |
| Upstream | `d3091a1912a6669eb7bf4afac17352c9c314b04d` |
| Patches |43; only0410 added to the42-patch control |
| New unstripped engine | `62fae33e14e086b67165dee2b8168cae9c0128f6472c67c13e6fa6cbbf5bc35f` |
| New packaged engine | `5e404b3703f7e71f3c2709c2dc7357bba99f3c6b9ab507aebfe2b4dc887bffab` |
| Runtime | `runtimes/pen-m150-62fae33e14e0-0f8cc4ef` |
| Runtime manifest | `6364b92737f49e3345c8cae6b13f04f8aa6a785617d2445fd44b22b0a7fe8ba2` |
| Unchanged JSAPI | `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d` |
| Rotation AMR, `packages/miniapp-ab5yp2ij` | `d5806a715a0d4794d49890951b655ef5a5ea6441f6b29dc92899a7796b545709` |
| Candidate performance AMR, `miniapp-sjksk5kh` | `42783f39a12ffe518ac11ee0d12e0fbb5850d566e2b1df7c85e638d99a5567b1` |
| Control performance AMR, `miniapp-uq9_b8a4` | `d67ac961e97ff56132aa67d669dcc223224886e1fed78cd32f8c1934e6ca0159` |

Paths are relative to `/srv/wpe-build/chromium-pen`. Source replay and overlay
checks pass. Production dependency rejection and86-AArch64-ELF ABI/closure
validation pass. Engine/patch provenance is retained in the new runtime.

Against retained runtime8577/bbd3, only the executable payload changes. Embedder,
backend, supervisor, drivers/notices, official MPP decoder/encoder, CPU output,
capture, memory policy and scoped loader inputs match exactly. Visibility is the
same explicit **worker-v1 experiment**, not promotion of the default direct path.
The memory auto policy still resolves baseline; no clock/refresh/JIT/isolation
change is used to disguise performance.

The two performance AMRs differ only in executable, runtime manifest, generated
ELF-report runtime pathname and their exact size/MD5 certificates. Archive order,
all other members, MiniApp properties, JSAPI and frontend input hashes match.
The initial overstrict comparison rejects those derived entries; the final
comparison validates every changed certificate against its actual bytes and
requires all other JSON fields equal. It is not a blanket metadata exemption.

## Retained Driver Admission, Not Autoload

Orange's original KO pair was explicitly enabled at the user's request;
[ownership and known teardown defect](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md)
remain unchanged. The new `--retained-gpu-ownership` test option requires:

- Explicit GPU trial and measured Orange serial/profile, exact current boot,
  board, kbase version/srcversion, module hashes and original ownership schema.
- A package with `existing-device-only` and no KO; actual Mali node ownership,
  idle PM/utilisation and zero module users before the trial.
- Identical module population/refcounts/boot/taint after browser cleanup,
  suspended/zero utilisation and no new recognized kernel fault.

No load/unload operation or production policy is added. Ordinary tests without
the option still reject unexpected modules. The result explicitly records
`module_cycle_accepted=false`. Seven actual helper tests cover normal/no-module
admission, wrong identity/boot/receipt/policy, busy/missing/foreign GPU, symlink,
new faults and cleanup changes through instrumented read boundaries. They do
not certify real driver behavior or a universally compatible KO.

## Four-Direction Hardware Result

Only AArch64 Orange `MEB0400008900794` is operated; Xiaomi Mi6 is untouched and
Y07 is offline. Trial c uses a fresh8450/data directory and local fixture.
MiniApp3045/birth remains running; no run.sh, pause or modeset is introduced.

| Relative mode | Panel | Toolbar | Absolute output | Qualified ready |
| --- | --- | ---: | ---: | ---: |
| native |960x266|44px|270|2.359s|
| rotate90 |266x960|80px|0|2.080s|
| rotate180 |960x266|44px|90|2.137s|
| rotate270 |266x960|80px|180|3.133s|

Each direction passes four trusted marker taps, failed-pair multitouch replay,
correct viewport, marker colors and98x98 circle in retained scanout. Real scoped
Mali WebGL readback/progress advances60-61 frames between the before/after
observations. Those counts are not a60fps benchmark. Captures do not prove all
physical moving scanlines are tear-free. IME/media/CPU regression and Y07 on this
new engine remain to be renewed; old-engine results are not promoted.

### Failed And Interrupted Attempts Remain Failed

Rotation a loses its diagnostic HTTP connection during rotate180 after the first
two modes. Another PenChat actor is independently observed exercising this same
serial concurrently. This overlap invalidates isolation; it does not by itself
prove the unique cause of the connection loss or an engine crash.
Rotation b is deliberately interrupted when the overlap is identified. Both
receipts remain failed, with browser cleanup and retained-module checks passed.
Trial c starts after that actor ends and completes all four directions.

The control heavy-page run also fails later with a lost diagnostic WebSocket.
It contains three completed native20s windows, one completed portrait window,
and an incomplete second portrait window. No protective memory limit is
reported as the failure. Completed windows observe roughly29 KMS commits/s;
native interval P95 remains about68ms. This is diagnostic evidence within a
failed run, **not** a successful baseline or candidate improvement. No candidate
performance run is started. Repeat the matched three-window comparison under
an agreed exclusive device interval; do not reconnect and silently discard
missing frames or present these partial results as meeting the performance gate.

## Cleanup And Validation

All four actors restore browser state and remove their test app/data, remote
directories, owned CDP forwarding and host fixture listeners. Final independent
audit confirms no browser/Weston/supervisor/copy worker, unchanged MiniApp,
retained original modules idle and no new kernel fault. Taint4096 remains the
known out-of-tree-helper bit; it is not cleared or called taint0.

The first global-idle audit assertion aborts: plane75 now belongs to live
`penchat-lvgl` in app8001792332371649, not Weston. The final ownership-aware audit
verifies that foreign PID/executable and preserves its active plane; MiniApp is
still DRM master. It does not disable another application's output to claim
all planes are off. Device exclusivity needs coordination before more A/B tests.

Full `npm test` exits0, including actual-source sanitizer suites and the new
admission tests; this is not whole-Chromium/vendor-driver ASan. `npm run check`
exits0 with existing cnpm/Node advisories. Dry-run then apply pruning compares
all generated runtime/native files against the three sealed AMRs and removes
1,778,393,364 logical bytes. Canonical runtimes, AMRs, native build receipts,
source/SDK, rollback and failed/passing evidence remain unchanged.

## Evidence Index

Private diagnostics under `/srv/wpe-build/chromium-pen/diagnostics`:

| Receipt | SHA256 |
| --- | --- |
| `cache-scan-engine-delivery-20261021-a/receipt.json` | `425c7be4558febfafcd9fc922812d3506d82dda6a793c329d14c3635d01ec12c` |
| Same directory, `performance-archive-comparison.json` | `0c6ab9a0ab9eadb147715fce06671671e64141f49b02c6970f62e8b5d222bdec` |
| `cache-scan-orange-gpu-rotation-20261021-a/receipt.json` | `0f60959421e1b0f5619e5a2e92f6d6c3320a31dfa9a9f2649584bc3544f94b1a` |
| Rotation b, same naming pattern | `8b816d59f70e9b33ce864dd1c609a620818cc8436d55d56ddc2cdf2a5d2aca68` |
| Rotation c, same naming pattern | `a4140e6e011338a4683608daed19361bd5b028875172a602e09dfe0e24f3b01a` |
| `cache-scan-orange-baseline-perf-20261021-a/receipt.json` | `29cc93ef2e3e26cc2bbfd5e494e3cf59c549abb740850417205bf1c8ab42c9bc` |
| Delivery directory, `final-device-audit.json` | `42f7365a1468ef1d54f70d64ebfa58d76262f89c9d2db546f0ff53d27abcf2da` |
| Delivery directory, `staging-prune-applied.json` | `0ed74c67514b4aa0c8ee64eeff7f467acf13a2217bb5d41f93f51289e218f5de` |

Logs `logs/cache-scan-retained-full-tests-20261021-a.log` and
`logs/cache-scan-retained-check-20261021-a.log` have SHA256
`7e35d0c53d3a44d7a283775905200a679b291a281194b6473209da6a125757cb`
and `66d4cc7103f1b52a2e4ccda51de9c8057c7ddae8b76ff4bbf15d5adaca95a3b5`.
No public release, permanent engine switch or full-goal completion is declared.
