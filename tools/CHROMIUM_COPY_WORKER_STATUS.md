# Isolated Visibility Copy Worker

## Scope And Ownership

Base `b8daf47`, 2026-10-20. This batch establishes the private RGA worker and
its failure contract. It does **not** enable copying in the browser visibility
reader, change GPU policy, install an AMR or grant input permission.

`pen-copy-client.c` starts `pen-vis-copy` with `posix_spawn`, a private
`SOCK_SEQPACKET` pair and a neutral environment. Spawn closes inherited FDs
before library constructors; neither Mali preload nor driver-search environment
is forwarded. The worker accepts only its original parent/UID, requests with
strictly increasing sequence, ARGB8888 geometry and exactly two distinct,
sufficiently sized backing objects. Destinations are private, never scanout.

Only synchronous RGA success followed by successful import releases produces
an ACK. A failed or unknown copy exits the worker without prematurely releasing
uncertain imports. The parent retains source/destination duplicate FDs until
confirmed exit. A timeout is not completion, and no result is read while the
worker is retiring. The client uses pidfd for signals and for exit confirmation
after Weston's independent SIGCHLD source has reaped the child; ECHILD alone
cannot authorize cleanup. Unconfirmed destruction retains state and requires
the caller to fail-stop rather than reuse the target.

Bounds: one request in flight, one persistent worker, no restart after failure,
4MiB destination limit, 200ms first-response budget and 30ms subsequent budget.
Those are failure deadlines, not normal latency promises. The eventual caller
must still supply CPU access synchronization, startup pixel validation, current
primary/scene/permission checks through completion and a safe direct fallback.

## Reproduction

```sh
bash chromium/tests/test_copy_worker.sh
python3 chromium/tests/test_copy_worker_trial.py
python3 scripts/build_chromium_copy_worker.py
python3 chromium/tests/copy_worker_trial.py \
  --serial 7G12000010905426 \
  --candidate /srv/wpe-build/chromium-pen/build/copy-worker-3e4291ab8ff35c8d \
  --output /srv/wpe-build/chromium-pen/diagnostics/y07-copy-worker-new-run
```

The ARM64 builder pins official headers at `97bff5e9...`, the existing RGA
library at `8935a536...`, and 220 actual source/header/compiler inputs. It
refuses host ABI mocks and validates the three ELF files against the existing
GLIBC/GLIBCXX ceilings. Header revision is not claimed as the binary's source
revision. This isolated experiment does not approve a new publicly distributed
RGA dependency or narrow the separately licensed Mali redistribution rights.

## Results

ASan/UBSan fixtures exercise the real client/worker IPC with a host-only RGA
mock: persistent reuse, payload/FD truncation, excess FDs, malformed requests,
stale sequence, import/copy/release failure, timeout, neutral environment,
pre-loader FD closure, external reap and retained pins during unconfirmed exit.
The mock is not kernel-driver completion evidence. `npm test` passes;
`npm run check` exits0 with the existing cnpm advisory. After a comment/parser
follow-up, the dedicated sanitizer and three parser tests are rerun successfully.

Y07 final trial B runs three finite processes. Each uses one persistent worker
for18 copies across568x1210,1210x568 and960x266, alternating opaque/random and
transparent patterns. All54 results match every visible pixel word, preserve
the source and observe no Mali mapping in the worker. Both timing paths use
the same row reduction as production.

| Trial | Direct scan + sync | Worker IPC + copy + cached scan/sync | First copy including spawn |
| --- | ---: | ---: | ---: |
| 1 |8.009ms|3.606ms|8.663ms|
| 2 |8.046ms|3.666ms|8.703ms|
| 3 |8.060ms|3.683ms|8.736ms|

Steady values are means of five native-geometry samples, excluding first spawn.
These are private-buffer components, not total input gate latency or browser
FPS. The first prototype's aliased reduction was not production-equivalent;
its roughly62ms direct timing is explicitly excluded. It was never enabled.

RGA requests/imported buffers return to0; all owned probe/worker processes and
temporary transfers are gone. MiniApp273/birth89 remains sole DRM master,
primary54/fb125 stays live,75/89/103 remain disabled, taint0 and no new retained
kernel error-pattern matches. No module, browser data, WPE package or phone is
modified. Rebuilding the shared-row production backend yields the identical
`1fc5725c...` ELF; the worker is not linked into it.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `y07-copy-worker-20261020-b/receipt.json` | `ceca7c7731f50be2576c93e45ee3d3088bd957a2a8dedff10ea1d85a34a92adf` |
| `copy-worker-batch-20261020-b.json` | `c4980175cd6d7813232009e8fa308bc2b56f93708fa691d1587ccf5a70868d80` |

The candidate manifest SHA256 is
`defd936226698b8ebd1593c7b9679a78485b773622465ea02f9bd0a298aec81e`.
It binds worker `4ee90012...` and device runner `c83855d5...`.

## Next Gate

Integrate behind an explicit sealed runtime option, with a bounded cache,
small owned-buffer self-test, explicit linear/offset/stride validation and
the exact production ROI/opacity exception. Preserve completion-time authority
revalidation. Do not scan a failed target or fall back before worker retirement.
Include the worker in process-memory/scope accounting and supervisor cleanup.
Then compare matched direct/worker browser workloads and real input, keyboard,
control-center and Home behavior. Dynamic source synchronization, driver-error
injection, physical scanout and second-SKU acceptance remain open. The earlier
67ms presentation tail is not repaired or waived by this component result.

The subsequent [reader integration](CHROMIUM_VISIBILITY_COPY_INTEGRATION_STATUS.md)
now exercises this worker through actual input, four-direction UI, media and
control-center checks. Input cost improves, but landscape tail gates fail;
the path stays opt-in and default remains direct. Component success is not
retroactively promoted to full adaptation/performance acceptance.
