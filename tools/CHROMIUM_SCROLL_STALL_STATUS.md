# Exact Scroll-Event Stall Attribution

2026-10-21. Follows the
[rejected13ms experiment](CHROMIUM_REPAINT_13MS_STATUS.md).
This is an offline source/test/analysis batch, **not** a browser performance fix.
No engine, runtime, driver, memory, queue, refresh, fence or release policy is
changed. No browser, media, module or test app is launched on either device.

## Reproducible Reader

`chromium/tests/analyze_scroll_stalls.py` replays the real physical-input reader
and its clock, native serial, display-ID, trace-hash and completion checks. It
then queries the actual EventLatency descendants by their exact slice IDs.
GPU ownership comes from those display IDs' post-submit events, not a guessed
thread or nearest timestamp. Long EndRaster flushes are explicitly at least50ms,
complete inside the measured window, and owned by that GPU process. Shader
compile/link/cache scopes must be actual descendants on the same track, with
the real disabled-by-default category and valid parent bounds.

`native_scroll_stalls.py` keeps nested phases separate, counts temporal
intersections and distinguishes input count from coalesced presented frames.
It refuses missing/duplicate/foreign/reversed phase evidence. Same-process
overlap is **not** a dependency edge, exclusive CPU cost or causal proof.
No outlier is removed from the original distributions or acceptance gates.

Example for an already retained receipt:

```sh
python3 chromium/tests/analyze_scroll_stalls.py \
  --receipt /path/to/receipt.json --output /path/to/new-scroll-stalls.json
```

Warm data requires `--warm-shader-restart` and the existing verified same-Profile
restart identity. Output creation is exclusive; old reports are not overwritten.
The pinned TraceProcessor and vendored-source environment are reused, without
downloads. No new capture is required.

## Actual Three-Capture Replay

All1,276 already recorded, exactly joined inputs replay through the actual
reader and SQL. These are distinct contexts, **not** a randomized three-way
performance comparison. Native/regular/inertial unassigned events remain in
their original coverage reports.

| Capture | Joined inputs / unique frames | Long flush | Overlapping inputs | Inputs over100ms, without direct long-flush overlap |
| --- | ---: | ---: | ---: | ---: |
|Fresh7ms|410 /298|72.070ms|6|199 of202|
|Fresh13ms|443 /378|97.819ms|5|57 of61|
|Previously recorded warm7ms|423 /322|none at50ms threshold|0|166 of166|

The fresh13ms flush has95.856ms program construction, a cache miss, two driver
compile scopes and81.944ms driver link/status, all proven by trace ancestry.
The fresh7ms counterpart has67.579ms program construction and48.267ms
driver link/status. Nested costs cannot be added. These are wall scopes, not
proof of how much CPU the proprietary driver or its other threads consume.

Two regular inputs coalesce into native frame56 and reach KMS at201.929ms and
173.242ms. Their shared Swap scope is103.378ms and overlaps the long flush.
The next frame57 has113.268ms receive-to-draw; another input on frame58 has
99.101ms renderer compositor queueing. These observations are consistent with
a propagated stall but do not independently establish every dependency.

Crucially, the regular-input P95 point itself,140.333ms on frame173, is outside
that flush's time range. The warm capture also retains166 slow inputs without
any complete50ms EndRaster flush. A shader-only direct-overlap explanation is
therefore insufficient. A preceding backlog, shorter stalls, scheduling and
other waits are not ruled out merely by a missing direct intersection.
No causal attribution of the entire7/13ms difference follows this replay.

In the warm capture, regular-input nested phases retain P95 of92.796ms for
submit-to-presentation,32.768ms receive-to-draw,34.630ms Swap and32.514ms
swap-end-to-presentation. These overlap and **must not be added**. They support
further exact-ID scheduling/backpressure work; they do not justify early ACKs,
unsafe buffer reuse, more queued frames or another blind window increase.

## Rejected CPU Clock Remains Rejected

The13ms full pipeline analyzer's optional worker CPU-clock failure remains
unchanged and failed. This reader does not consume thread CPU clocks, clamp
their values, omit invalid CPU rows from that analyzer or declare its missing
report valid. It uses the separately verified monotonic input/native path.
The original failed latency gate and publication/default restrictions remain.

## Checks And Evidence

Five production-function tests cover nested scopes, endpoint-only contact,
foreign GPU process, coalescing, absent/duplicate/malformed evidence and input
immutability. Full `npm test` passes, including existing native ASan/UBSan,
runtime, licensing and patch checks; this is not an engine-wide sanitizer build.
Actual replay recomputes all three reports, not only a separate model.
`npm run check` exits0 with the existing cnpm recommendation and Node advisory.

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Artifact | SHA256 |
| --- | --- |
|`scroll-stall-replay-20261021-a.json`|`c8fcf47674a9e2278268cbb3e65551877febc8688078cae43a84eac5dd4f0dbe`|
|`repaint7-y07-lead13-20261021-a/scroll-stalls.json`|`dafc6d0ac448c68985022a9cbb7f3ea3279f592a83c91db839f95fc5a7b2ee39`|
|`repaint13-y07-lead13-20261021-a/scroll-stalls.json`|`5103306338e15d543a56c31d6e9fdf90122dab3e0fc5992a367ee4eefdaf7872`|
|`shader-restart-y07-20261021-a/warm-scroll-stalls.json`|`29e1b3ba8ae42d7cd6b3dc5121a90d7f8e57738f054d22e2e2cf90716f0d1fdd`|

Host log `logs/scroll-stall-host-tests-20261021-a.log` SHA256:
`3eceea4f827efe14b36e45537bb19f367ab50518c86191c85e0c81f0d5bc6162`.
Reader source commit is96eaf45. Source, traces, SDK, sealed packages and rollback
remain. Only small JSON evidence is created, not new runtime/build caches;
root/home free space stays about26/67GiB.

Read-only device recheck still identifies Y07/aarch64, MiniApp273, GPU suspended
with utilisation0 and taint0, no browser/Weston/supervisor/copy process. Orange
is offline; its matched-KO/PM requirement stays separate. WPE/default/user data
are untouched. Steady pacing, physical tearing, broader hardware/function and
public-delivery acceptance remain open; the complete adaptation goal is not done.
