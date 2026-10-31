# Chromium GPU Process Recovery

2026-10-23, baseline `fca6b22`. One bounded, owned GPU-service crash is now
verified on stock AArch64 Y07. This is a diagnostic/test batch, **not** a change
to production rendering, GPU fallback, refresh, driver, memory or media policy.
The full Chromium adaptation goal remains active.

## Scope And Artifacts

Only `7G12000010905426` receives a fresh app8450/local fixture and trusted input.
Orange `MEB0400008900794` receives read-only before/after audit queries. No KO,
kernel/DT/boot change, stock-module unload, public website or paid game is used.
WPE8449, user profiles/data and rollback packages are preserved.

The archive reuses engine `2aef19323dde`,50 patches, JSAPI `fa06c046b4c7`, the
qualified r3 platform and capture ELF `7a2c25fa756e`. It enables GPU auto,
configured touch, diagnostic capture/CDP and a600s deadline, without WPE import.
The owned fixture is served over device loopback, not packaged into the AMR.
Native supervisor/spawn remains; no `run.sh`, KO or disputed decoder is bundled.

Archive: `chromium-artifact-archives/gpu-process-loss-20261023-y/`.
AMR SHA256:
`98fe11f9a8c882d1280109730dd6a8d0588e1dd896feb7ad2c98e886e181edba`.

The legacy `gpu-private` variant name does not impose blanket private-only
licensing on the pinned, conditionally redistributable Mali binary. Neither it
nor this diagnostic/root/no-sandbox test constitutes public-release acceptance.

## Fault And Actual Recovery

After a presented GPU session, scoped maps, native/JSAPI renderer evidence and
trusted input, the collector invokes upstream **`Browser.crashGpuProcess` once**.
It never calls `Browser.crash`, kills Weston, reloads the page or writes synthetic
renderer/keyboard responses. Browser/GPU executable, birth, role, parent and
session are checked before dispatch; the GPU process already has core dumps
disabled. The browser logs exactly one intentional GPU exit, `exit_code=11`.

A finite native inotify observer reads only the actual atomic renderer file;
it does not map DRM buffers, alter the browser or add a production timer. Its
12s recording captures all three96-byte observations:

| Sequence | Epoch | Actual status | Flags |
| --- | ---: | --- | ---: |
|1|1|`gpu`|510|
|2|2|`busy`, context lost|1022|
|3|2|`gpu`, successful new presentation|510|

The latter two native observation timestamps differ by500046us. This includes
state-publication timing, not complete WebGL/input recovery latency or a frame
performance benchmark. Initial and recovered states also match real MiniApp
JSAPI events and PID/birth-bound process maps.

- Only the GPU child changes PID/birth. Browser, Weston, supervisor, session and
  generation1 remain unchanged; there is no hidden supervisor/CPU restart.
- The actual trusted WebGL context-loss/restored events each occur once. The
  fixture rebuilds its program/buffer resources, keeps one RAF chain and the
  same page token/URL. Frames progress208 to588, without a page reload.
- Retained DRM pixels show the before shader `[51,153,230]` and recovered shader
  `[230,153,51]` within4-channel tolerance. This is not just a cached driver name
  or a successful native EGL probe.
- A second trusted webpage click and the native Appearance panel work after
  recovery. Mali remains scoped to GPU/Weston; other processes do not load it.
- Home produces one orderly generation1 exit143, completed storage callbacks
  and released presentation resources. No automatic CPU retry is logged.

## Tests And Evidence

Full `npm test`, `npm run check` and final focused tests pass. The CLI retains
its optional cnpm advisory. Host GCC ASan/UBSan executes the actual finite C
observer across atomic replacements, malformed/private files, symlink/FIFO,
producer identity/sequence changes and output overwrite refusal. Node tests
exercise the actual recovery fixture's resource rebuild, trusted events, marker,
single RAF and page lifetime. A final regression covers completion bytes already
buffered after READY; it does not discard those bytes or restart a timed-out job.

Full host-test log SHA256:
`63079d6fea62cbaa56846ddfb8262a96c030e7bdec60967444567e40330cb9a9`.
Final six-case focused log SHA256:
`ad5a002a082a6102a2f639a8d08905fd30fd863425747742779795294e582e0f`.

Private evidence: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Record | SHA256 |
| --- | --- |
|`gpu-process-loss-y07-20261023-y1/receipt.json`|`542d0d4663fb45601a143dfaca8721f6619f00771e0731fe1d40f1d8ed4c7385`|
|`gpu-process-loss-replay-20261023-y.json`|`d9df5c55fb31c6fa5083e3a1f8a3f6cb719046b5f0de584a56832012c7031e59`|
|`gpu-process-loss-after-20261023-y.json`|`9eeccd27b477d6ce5c4433f6c5d021f54e0da410f207ad2d66397a13ebcb4b84`|

Independent replay binds source/helper/artifact hashes, actual wire records,
identity transitions, shader pixels and the intentional GPU/normal Home exits.
Final audits preserve both MiniApps/boots, modules, cfg, crash counters and taint0.
Y07 GPU is suspended/utilisation0; no owned process/helper,8450/data, temporary
device directory or forward remains, and planes75/89/103 are detached. Only
byte-verified generated package duplicates are pruned:732504973 logical bytes;
source, SDK, canonical runtime, archive and evidence remain, root reserve >20GiB.

## Remaining Gates

This is one local WebGL GPU-service crash, not GPU hangs/kernel faults, recovery
during MPP/video/WebRTC, repeated fault endurance, optical tearing or performance
acceptance. Orange GPU enablement/teardown, broader input/media tests and public
license/security delivery still require their own evidence. No unsafe KO or
system-kernel modification is authorized by this result.

The [MPP context-recovery follow-up](CHROMIUM_MPP_CONTEXT_RECOVERY_STATUS.md)
reproduces a genuine H264 pipeline disconnect, adds the narrow engine repair and
verifies seekable playback against an identical old-engine control. Its media
scope is separate from this original WebGL-only result.
