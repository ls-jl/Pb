# Cross-Document Capture Permission Evidence, 2026-10-25

## Scope And Implementation

This extends the `b888171` permission-notification repair with real browser
evidence. **Production engine, bridge, platform and drivers are unchanged.**
Raw engine remains `c62cd6a0b6f2a00471906c8c219a404d2496477f80a4190da1c92a1619576d98`.
The GPU-primary candidate remains available; the measured Orange cases below
are explicit CPU controls, not substitute GPU acceptance.

The external frame fixture registers one microphone and one camera Permissions
API listener in each document. It retains at most16 status events per document,
does not poll/query again to manufacture a change, and never requests capture
without a trusted physical control. Parent127.0.0.1 and childlocalhost are
different secure-context origins/sites. Exact origin, contentWindow and a fresh
token bind child metadata; DevTools target inspection independently requires a
real OOPIF before and after recreation.

The actor checks independent masks and exact event deltas: parent microphone
grant cannot grant child microphone or parent camera; child camera grant cannot
change either unrelated permission. Native Stop must end both sources and
deliver `prompt` independently to both existing listeners. Snapshots/readers and
fixture bytes are bound and rechecked unchanged at success. Unit tests reject
stale/shared grants, missing/failed observers, malformed or unbounded events and
mutated snapshots; actual-script tests cover bounded listeners without capture.

## Failed Controls Retained

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/frame-permission-isolation-20261025-cp/`.

- `orange-four.log` rejects the initial GPU carrier AMR before installation:
  this existing capture-rotation actor requires a `cpu-clean` distribution.
  The gate is not relaxed. A blob-free runtime is assembled from the same
  already-built engine; there is no new Ninja/engine build.
- `orange-active-home/receipt.json` stays failed/restored=true. Its cold parent
  legitimately receives two initial `prompt` notifications while no capture
  request/source exists. The first draft incorrectly treated every startup
  change as an autogrant. `cold-home-source/` retains that exact reader.
- The corrected actor accepts only ungranted `prompt/denied` startup events;
  any initial `granted` still fails. Later grant/revocation events must match
  the captured baseline plus the exact expected delta. New child documents
  cannot inherit an old grant or observer. The original stricter warm matrix is
  retained separately; final acceptance uses a fresh matrix with final readers.

## Actual Orange Results

`orange-four-final` is verified/restored in native/90/180/270. Each direction
has9 permission snapshots,7 native physical prompts and5 source-ownership steps:

1. Parent PDM microphone continues after a separate child's microphone refusal.
2. Removing a live camera OOPIF closes the browser camera FD, without stopping
   the parent audio callbacks or changing its microphone grant.
3. A recreated child has a new target/token, requires new camera consent and
   keeps the camera closed after refusal.
4. Native Stop ends both documents' tracks, closes camera/PCM, restores
   `MIC OFF` and emits exactly the microphone/camera `granted -> prompt` deltas.
5. Fresh consent leaves both sources active for controlled rotation72. Each
   next session proves the previous sources idle before starting new capture.

The matrix returns to native before its final Home, so **that Home is idle**.
The separate `orange-active-home-final` repeats the native case and leaves
71680 parent audio frames/seven child960x720 frames before Home. Registered
Home alone produces `host_stop/143/orderly` with0.883s observed cleanup, no
agent stop signal, closed sources and restored route/format.
The native log orders the final two source starts before orderly host shutdown,
then `revoked removed=2 stops=2`; the sources were not stopped by the fixture
before Home. Both receipts are restored=true. Across these final cases:
45 observer snapshots,35 physical
prompts and10 distinct initial/recreated OOPIF targets.

Frames/counters are not camera pixel quality, acoustic quality or FPS proof.
No raw audio/video is saved, monitored or transmitted. Browser capture is real
PDM/V4L2 through system discovery, not a native-only probe. Original MiniApp,
boot/taint, foreign apps and source format remain; fresh8450 is removed.
WPE8449/user data, modules, kernel and system settings are not changed.

## Build, Artifacts And Limits

CPU runtime `pen-cpu-m150-c62cd6a0b6f2-4234bb47894c6506` passes source/notice,
ARM64 ABI, dependency closure and single-engine checks. The two accepted AMRs
bind the same runtime/bridge/options; only fixture URL/archive bytes differ.
Full final `npm test` and `npm run check` pass with existing optional-tool/Node
warnings. Host tests are not a whole-browser hardware sanitizer run.

| Artifact | SHA256 |
| --- | --- |
| Final four-direction receipt | `eed65f36eec4c42ee063eca1ed0d833f87509cdbbb1f9ad111c0a0efb9de033b` |
| Final active-Home receipt | `45ce48b2b316ce3c3a9b48274a3873bec29780f234f6f9b1683b495654f442ab` |
| Cold-start failed/restored receipt | `0184cc296808410fe27ed5033aff0e28bb50f49b9a473b1c42219142b9566661` |
| Rotation CPU AMR | `f874ecbc16687d3eff8478d0d45ab82b147edf28312608f5e86d70d8d429c619` |
| Active-Home CPU AMR | `c79233d7b2828930479d47c9a76c7fb172995b70f25cab6c3d48516e649bf1c3` |
| Final full npm test | `3be188fdceb06a6c3ee797373237d75a3d471fdd493257d7dc7fb7bc15354856` |

Three archive-verified expanded package/native-library copies are pruned:
1633328756 logical bytes. Source, SDK, canonical CPU/GPU runtimes, notices,
sealed archives, failed controls and rollback artifacts remain.

Y02 receives read-only health checks; Y07 remains offline with its earlier
post-fault cleanup pending. No new GPU, encoding/decoding, WebRTC, long-run,
optical/performance or public-release acceptance is claimed. Wider document
navigation, ordinary no-debug permission telemetry and other device/driver
combinations remain separate gates. The full GPU-primary goal stays active.
