# Alpha Resource Draining, 2026-10-22

## Decision

Follow-up to `333d590`; explicit experiment, **not promoted**. The completed-only
recheck batch could not recover when no reply was available at30ms. This batch
separates authority freshness from resource completion. It prevents permanent
disablement in the measured cases but still cancels legitimate swipes and fails
performance gates. Default direct visibility and the full adaptation goal remain.

## State And Ownership

- Authority freshness remains200ms first/30ms steady. Expired data never returns
  READY or authorizes input; valid late completion still returns EXPIRED.
- A missing alpha completion after freshness enters resource-only draining.
  Source pins, parent mapping/READ lease and the same worker remain held.
  Fixed resource limits are200ms first/100ms steady, measured from original send,
  not extended by polls. The exposed readiness timer changes to that limit.
- Valid late reply ends only the resource lease, then requires a new complete
  object/scene/permission check. Missing reply at the resource limit, EOF,
  malformed metadata or bad clock still retires; unconfirmed exit retains pins.
- Input's100ms absolute chain cap now covers initial waits as well as retries.
  It revokes queued input at the cap while unknown resources continue safe
  retirement. Maximum two fresh rechecks and the original permission inode,
  scene checks, cancellation and paced gesture rules remain.
- The old RGA client keeps its original deadline behavior. No engine, GPU driver,
  refresh, keyboard protocol, media protocol or ordinary-default change.

Actual client tests first fail old code at the missing-completion PENDING
assertion, then exercise controlled real peers: unavailable reply at freshness,
unchanged hard resource timer/pins, a gated late valid reply that never becomes
READY, same-worker fresh completion, and hard-limit/unconfirmed-exit retirement.
Host fault peers also use PDEATHSIG so test abort cannot orphan a waiting peer.
Existing malicious-peer, copy, production visibility and18 real Wayland seat
fault cases pass. Full frozen `npm test` exits0; log SHA256:
`547e15245dfe4a3d73ae9d7eacdde848954f3481f7d63313f2841fcc98e6c8b1`.
`npm run check` exits0 with existing cnpm/Node advisories. The full run/check
complete before repeat sessions b/c; a is exploratory on the same frozen inputs.

## Bound Artifacts

Under `/srv/wpe-build/chromium-pen`:

- Nine input snapshot: `diagnostics/alpha-drain-source-inputs-20261022-a.json`,
  SHA256 `96b61664c6a88efef25be5e7c26cc9dcb13caf8dd1a2d417fadccac802fdd678`.
- Backend `platform-alpha-drain-20261022-a/pen-backend.so`, SHA256
  `77f6f25b9f13ec4f7e6174a9336c60838f638b41e58e4bf29a373fb5eeab2d67`.
- Peer-bound component `build/alpha-reader-9aed9e6862f08d89`; production reader
  bytes remain `b9437a043910b9b3ef34770b23e070e948ec769a14219f93a8ad30d58442292d`.
- Runtime `runtimes/pen-m150-03f1c8d8fd6f-c5a2d3d407684aea`, unchanged engine
  and JSAPI; source/ABI/dependency/manifest gates pass. No Ninja/engine rebuild.
- Sealed copies and both receipts:
  `/home/ls-jl/dictpen/chromium-artifact-archives/alpha-drain-20261022-a`.
  Functional AMR SHA256
  `a0608eef3d4c1b159eef5f3a0b48c8308e758d16631b2ec6d1ae8dd4c976dd5e`;
  physical AMR SHA256
  `d2a2a7ab9c2ea4a8a6488f3dd9dad3794864ca5c1e190394dcba4a6887d31a03`.

## Real Y07 Results

Only Y07 `7G12000010905426`, stock5.10.160, boot a352f245, MiniApp273/birth89,
taint0, built-in Mali is operated. Orange remains absent; no module/kernel/boot,
WPE8449, user-data, swap or refresh change. Local fixture only; no paid game or
live-site use. Scoped Mali and CPU-only reader maps are verified by the actors.

`alpha-drain-hostscene-y07-20261022-a` passes retained hole pixels, WebGL,
trusted multi-touch/triple-pair and control-center isolation/recovery. Receipt
SHA256 `ad9078233d35abc20e140ea8ead2e8e12cbbe90f509de5c9e82e06c39c481852`.

Three fresh sessions use the **same AMR**, unchanged12-swipe/600ms cadence,
180ms swipe and original oracle. All complete four basic directions, retained
pixel inspection and cleanup. Native timed-window results are:

| Case | Starts / ends / cancels | Scroll range | Page FPS | Page interval P95 | KMS interval P95 | DOM MOVE delay P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| a |12 /8 /4|3970px|25.96|67.70ms|51.51ms|107.10ms|
| b |12 /8 /4|1982px|25.36|67.70ms|50.67ms|113.00ms|
| c |12 /10 /2|20834px|20.17|101.10ms|50.70ms|134.40ms|

All36 starts have a terminal, but ten cancellations correlate exactly with
native gate failures within the recorded windows. They must not be labeled
ordinary Chromium scroll takeover. Successful counters do not prove smooth
input:27fps/50ms pacing and100ms latency goals fail. Realized work differs greatly;
higher FPS when less of the page scrolls is not a rendering speedup. No matched
current direct control or physical input-to-photon measurement is claimed.

Receipts under `diagnostics/alpha-drain-physical-y07-20261022-{a,b,c}`:

| Case | Receipt SHA256 |
| --- | --- |
| a | `d8cbc179c9f0b1f97e3d81312c4e2d83c75f0a052a0af5b6f38cc24e759252bb` |
| b | `6553c4fc1822aafe1187fa1572860dcf3b15b2f20c2d70813b49af9a4ba836b8` |
| c | `3b3f574ddd5d6c281bcf09a7c41b47434cf6d5d1e15dd833cdaf6fa95278b36c` |

`alpha-drain-final-audit-20261022-a.json` independently rehashes nine inputs,
696 archived runtime files, all three receipts, fixed trains, same-PID reader,
trace validity and matching4/4/2 native cancellation records. SHA256:
`c57bcba19e90f846b3b0f51209ae2b0c6e109e628d8f18b1f0bce904fa4da6c3`.
There is no separate runtime counter for entering the drain state; successful
trials alone are not asserted as exact branch coverage. Real protocol branch
coverage is the controlled-client test, not a fabricated device count.

After every actor,8450 is removed and MiniApp restored. Independent final reads
show no owned process/forward, sole MiniApp DRM master, unchanged boot/taint and
GPU suspended/utilisation0. After archive verification,1,204,269,732 logical
bytes of duplicate expanded staging are pruned. Source, SDK, canonical runtime,
AMRs and evidence remain; no unrelated cache or user data is removed.

## Remaining Work

Do not extend freshness, remove caps/cancellation or promote this reader to make
the counters look better. Separate full worker map/sync/read/unmap cost from
handoff/main-context delay, then reduce real source-read/completion cost and
retest the full gesture, pacing and work-equivalence gates. Preserve prior
failed RGA/CPU-reader comparisons; an unchanged old experiment is not a repair.
Matched current controls, portrait physical workloads, second-SKU and sustained
game/media regressions remain open. GPU license/public-source/security gates
remain separate; this experimental restriction is not a blanket Mali ban.
