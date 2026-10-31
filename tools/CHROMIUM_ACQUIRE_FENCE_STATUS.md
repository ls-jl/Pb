# Upstream Acquire-Fence Presentation Gate

## Defect and Changes

The previous `0911900` gate checks Weston's final output fence. It does not
verify each source acquire fence. The pinned Weston10 renderer's
`ensure_surface_buffer_is_ready()` checks EGL import/wait/destroy results, not
the eventual sync-file status. A successfully queued wait and a completed
output must not silently turn an errored input into an accepted image.

The cooperative backend now snapshots acquire-fence FDs for potentially sampled
primary surfaces before GL repaint. Collection covers the whole output, not
just incoming damage: EGL buffer-age repair may repaint outside that damage.
Clipped/off-output/other-plane nodes are excluded. Core `buffer_ref` is **not**
required: `output_accumulate_damage()` can already have dropped it while GL
still owns its texture/reference. FD copies survive subsequent surface commits
and destruction; existing GL buffer/release ownership is unchanged.
Here primary means Weston's composition plane, not the system's hardware
primary plane; KMS selection and MiniApp ownership are unchanged.

After final output completion, only successful source statuses permit KMS
presentation. Pending sources are watched asynchronously, one at a time, with
the original two-second deadline unchanged. Failed/unknown statuses, FD or watch
allocation failure and timeout enter the existing controlled presentation-error
path, retain pending output storage, and never submit that frame. The snapshot
is bounded at64 FD references per output; there is no extra image cache, worker,
per-frame file IO or synchronous fence wait.
Failed Pixman region construction also aborts collection: an allocation failure
must not be interpreted as an invisible source whose fence can be omitted.

## Actual-Source Tests

`chromium/tests/test_backend_acquire_fences.py` compiles the exact production
collection, completion, cancellation and failure callbacks. Pixman clipping and
FD duplication/close are real; EGL completion status, Wayland event registration
and KMS presentation are explicit host boundaries, not hardware acceptance.

Coverage includes output-ready/source-failed, active/interrupted source,
unchanged timeout, event-registration failure, retained output storage,
descriptor limits/CLOEXEC, original-source FD closure, and the no-acquire path.
The old callbacks fail the source-error control. A provisional collector that
incorrectly required core `buffer_ref` fails the flushed-core-reference case;
that provisional build was never packaged or installed. The existing GL-damage
harness needed its new collection boundary declared; its initial compile
failure is retained separately from production defects. Final focused tests
run under ASan/UBSan.
The final complete `npm test` run passes (`npm-test-sealed.log`), as does
`npm run check` with the existing optional cnpm/Node advisories. Ordinary and
optional-RGA ARM64 builds pass; packaged ELF ABI/dependency checks also pass.
The exact pre-region-error-guard source is reconstructed and checked against
its original intermediate build's SHA256; it fails injected region errors.
That intermediate candidate remains archived, never installed or accepted.

```sh
python3 chromium/tests/test_backend_acquire_fences.py
python3 chromium/tests/test_gl_damage_handoff.py
```

## Artifacts and Cleanup

Evidence:
`/home/ls-jl/dictpen/chromium-artifact-archives/upstream-acquire-fence-20261025-cs/`.
Final platform:
`/srv/wpe-build/chromium-pen/build/platform-acquire-fences-final2-20261025-cs/`.
An optional RGA build cross-compiles separately; it is not enabled in the package.
GPU runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-c62cd6a0b6f2-eb3c0cd90842b7c1`.
Only `modules/pen-backend.so` changes from the preceding GPU runtime; Chromium,
Mali, MPP, bridge, memory and refresh policy remain unchanged.
Final ordinary GPU app8450 AMR SHA256:
`13125119982893facc52f31b22abea957f6b43150d1469758aa1f1d90da45aaa`.
All697 runtime payloads are checked against the package manifest; no WPE engine,
KO or disputed libv4l-rkmpp plugin is added. The uninstalled intermediate AMR
remains distinct from this final artifact.

Publication initially stopped at the20GiB build-disk reserve. Two older,
unpromoted6a26 repaint experiment runtime caches were verified file-by-file
against their sealed AMRs, checked for open references, then retired. Their
AMRs, original manifests/reports and payload hash inventory remain preserved
(`rejected-runtime-cache-prune.json`,583815675 logical bytes). Current runtimes,
rollback AMRs, source, SDK and user data are untouched. Publication resumes
through the existing content-cache API after rechecking engine, helper,
platform and source inputs; no reserve override or hand-edited manifest.
The uninstalled pre-region-guard runtime is moved to `superseded-runtime/`
inside the evidence directory with every byte preserved. Its AMR is retained;
only the final2 platform/runtime/package qualify as this batch's final candidate.
Both AMR-identical expanded package copies are pruned (1205440310 logical
bytes); their sealed archives and receipts remain. Public archive policy still
blocks development no-sandbox and the unaccepted wider delivery gates.

## Still Unaccepted

Y07 is offline. No fresh GPU pixel, timing, source-error injection, sustained or
physical tearing acceptance exists. Default legacy sync-file negotiation stays
**off**; this guard verifies source metadata when present, not absent implicit
fences, and does not establish the cause of ordinary heavy-page white blocks.
Recover the earlier Y07 post-fault session before testing. Guest state across
hard restart, native IME SDK limitations, public sandbox/source/license and
whole-browser gates remain open. No Guest data is made persistent to bypass
that separate lifetime problem.
