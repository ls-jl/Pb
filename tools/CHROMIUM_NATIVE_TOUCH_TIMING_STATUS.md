# Native Chromium Touch Timing

## Frozen Current Candidate, Three Rounds Per Mode

`current7a-latency-{cpu,gpu}-20261016/receipt.json` uses the frozen 7a24 engine
and Home-fenced c133 JSAPI identified in `CHROMIUM_ADAPTATION_GATES.md`. Both
pass three real Home/reentry cycles on the first SKU. GPU timing previously
allowed only one round; the real collector now explicitly accepts one or three,
not arbitrary repeat counts. Fake-ADB preflight tests execute that collector,
reject an invalid count before device access and protect existing data for both
supported counts. No production input/gesture/rendering parameter changes.

Every round has eighteen DOWN, eighteen UP, zero CANCEL and no held contact.
Endpoint geometry remains 960x222; GPU/Weston-only Mali mappings and actual
compositing are checked. Toolbar auto-hide is disabled through native settings,
not by modifying the admission file or live database.

| Mode | Round | DOWN Dispatch P95 ms | MOVE Dispatch P95 ms | Listener-To-RAF P95 ms |
| --- | ---: | ---: | ---: | ---: |
| CPU | 1 | 4.6 | 14.9 | 5.6 |
| CPU | 2 | 4.6 | 13.0 | 8.5 |
| CPU | 3 | 4.7 | 12.8 | 6.2 |
| Mali | 1 | 4.7 | 14.0 | 6.1 |
| Mali | 2 | 4.6 | 15.9 | 7.5 |
| Mali | 3 | 4.7 | 13.9 | 5.4 |

MOVE counts are 167/163/172 CPU and 166/167/165 Mali. Coalescing differences
are not missing DOWN/UP or proof of identical raw-event delivery. Event timestamp
to listener and listener to RAF are distinct; their quantiles cannot be added
or treated as hardware-to-KMS/physical input latency. This non-scrolling fixture
does not close portrait, heavy-page, game or second-SKU timing acceptance.

Retained AMR SHA256 (CPU, Mali):

```text
b88d193aee6ac8824cf04240a5979e6a9453fed9936b83fbdeb380a6849c34fb
d33b84f41b71b647fef84b7a8d4246814e53b2e68906d90d47fe81670b8b643c
```

`current7a-latency-cleanup-20261016.json` independently proves owned children,
modules, plane75 framebuffer, forwarding, session IPC and test app are absent
before normal post-GPU recovery. Stock MiniApp and kernel taint zero are then
verified. `current7a-performance-stage-prune-20261016.json` removes twenty-four
archive/hash-identical generated trees, 3282083196 logical bytes, zero mismatches;
archives, runtimes, SDK, source, failed/passing evidence and WPE data remain.
Current dense regression has a separate failed memory gate; see
`CHROMIUM_FROZEN_PERFORMANCE_STATUS.md`. Timing success does not override it.

## Scope And Measurement

This is a separate input-path observation, not final input-to-presentation
acceptance. The actual independent app8450 runs via JSAPI posix_spawn,
browser-spawn, native browser-supervisor, cooperative Weston and Pen Browser.
MiniApp stays running. No run.sh, CDP synthetic input, live websites, cloud
games, kernel changes or WPE data changes are involved.

The local touch-latency.html fixture accepts only trusted touch PointerEvents.
It records bounded event timestamps, listener entry, coordinates, per-event
viewport size and the next RAF callback. The configured evdev injector performs
12 taps and six 600ms/30-step drags. Raw-to-panel conversion uses the existing
first-SKU mapping; no other input device is guessed or opened.

- Event.timeStamp to listener entry is DOM dispatch latency. It is not a
  measured hardware interrupt-to-pixel latency or ADB command duration.
- Listener entry to RAF is reported separately. RAF is not GPU submit, KMS
  completion or physical panel presentation. The two P95 values cannot simply
  be added to obtain an end-to-end P95.
- Missing/duplicate DOWN/UP, cancellations, unfinished contacts, invalid clocks,
  unfinished RAF, record overflow, incorrect endpoint coordinates and viewport
  changes fail the collector. MOVE counts can differ through normal coalescing;
  balanced endpoints do not prove delivery of every raw sample.
- This is a non-scrolling touch-action:none surface. It does not certify heavy
  pages, native scrolling, games, thermal stability, portrait or a second SKU.
- No periodic PSS scan runs during the gestures. CDP reads the result afterward;
  this does not prove that all diagnostic overhead is negligible.

Before measurement, physical native menu clicks disable toolbar auto-hide in
the fresh test Profile. Later CPU rounds reuse that saved setting. The tool
does not edit the live SQLite database or force the foreground admission gate.
The earlier `*-touch-latency-20261015-a` receipts are exploratory: the first drag
hid the toolbar and changed content coordinates by 44px. They are deliberately
not the fixed-geometry comparison below.

## First-SKU Fixed-Geometry CPU, 2026-10-15

Receipt: `/srv/wpe-build/chromium-pen/logs/native-cpu-touch-latency-20261015-b/receipt.json`.
Viewport remains 960x222 for every event. SystemInfo confirms software
compositing. Each round has 18 DOWN, 18 UP, zero CANCEL and no held contact.

| Round | MOVE Count | DOWN P95 ms | MOVE P95 ms | MOVE Max ms | Dispatch-To-RAF P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 165 | 4.4 | 13.6 | 24.7 | 5.7 |
| 2 | 169 | 4.9 | 13.2 | 24.2 | 9.2 |
| 3 | 170 | 4.8 | 12.9 | 22.0 | 9.5 |

Home cleanup is orderly in 0.717/0.735/0.560s. Stock MiniApp PID1809/birth1310
remains running during this installation; test children, app, server and forward
are removed. Kernel taint stays zero and no GPU modules are loaded.

The production gesture core already speculatively passes ordinary single-touch
input. These results do not show the 160ms pair-detection wait on this page;
therefore this batch does not remove gesture recognition or weaken admission
checks as an unproven latency optimization.

## Mali Observation

Receipt: `/srv/wpe-build/chromium-pen/logs/native-gpu-touch-latency-20261015-b/receipt.json`.
One fixed-geometry round has 18 DOWN, 167 MOVE, 18 UP, zero CANCEL. DOWN P95 is
4.8ms; MOVE P95/max is 15.5/20.6ms; listener-to-RAF P95/max is 6.6/26.3ms.
ANGLE reports ARM Mali-G52 and gpu_compositing=enabled. Mali mappings exist
only in GPU and Weston; Browser, Renderer, Zygote and utility have none.
This single GPU run does not establish a statistically significant CPU/GPU
latency difference or satisfy the three-repeat/full-workload performance gate.

Ready takes 1.614s and Home is orderly in 0.958s. The runner releases children,
app and forwarding; the recovery check additionally proves plane75 disabled and
both browser-owned modules absent before reboot. Unsigned module taint4096
persists after unload: normal reboot clears it, not a claimed runtime cleanup
failure. Recovery receipts retain boot IDs and MiniApp birth times rather than
claiming the same process survived reboot.

## Artifacts And Reproduction

Runtime remains `pen-m150-940d82e4a52c-c9916d58`, with unchanged engine,
backend and JSAPI. The package builder verifies 85 ARM64 ELFs, dependency closure,
ABI ceilings and each archived runtime hash. This remains a private
no-sandbox/media-development package, not public release.

CPU archive: `miniapp-2r409fql/8001779591038450.1_0_0.amr` in the private package
root, SHA256 `86ffba9c0b90e1d978ed7aeba8573332393b8efe841c65ceccb3d6415638972e`.
Fixture SHA256 `213f1cc53c93a474c1b8d42c392d60196234f68f1f08565b9d5c6cbbab894610`.
Collector SHA256 `b513a85590c71b0f01173b9f70398815f9c29bb32afe0f6546a64ebd10770c7b`.
GPU archive: `miniapp-voda490a/8001779591038450.1_0_0.amr`, SHA256
`2ccc238adc735257a46a464369f5f34316484818d9739d21f78ba24e75bfed1f`.
Raw records and receipts remain private, not committed as device logs.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/miniapp_session_trial.py \
  --serial MEB0400008900794 --archive <CPU-AMR> --output <new-private-directory> \
  --touch-actions --latency-actions --require-orderly-stop --rounds 3 \
  --media-fixture-directory "$PWD/chromium/tests/fixtures"
```

Mali uses the matching GPU-auto package, `--gpu-actions --rounds 1`. The runner
requires actual Mali compositing and checks scoped mappings, rather than
treating the GPU preference or a GPU-process name as acceleration proof.

Host tests execute the real fixture script with trusted/untrusted event cases,
RAF timing and overflow. Collector tests cover malformed clocks, missing RAF,
coordinate/geometry mismatch and broken contact streams. The actual runner's
preflight is tested to reject existing data before install/start/delete.
`npm test` passes including production native ASan/UBSan. `npm run check` exits
zero but still recommends installing optional cnpm; no package-manager change
was made for that environment recommendation.

Physical input-to-KMS correlation, scrolling under load, four-direction timing,
repeated Mali measurements and second-SKU performance remain open gates. Full
browser adaptation is not declared complete.
