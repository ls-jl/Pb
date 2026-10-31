# Mali Observer-Only Resource Initialization

2026-10-26. Follows [actual owned PM/DVFS](CHROMIUM_MALI_OWNED_PM_STATUS.md).
This replaces legacy core resource initialization in the actual Mali aggregate.
It is **compile-only**, not a loadable approved KO or new device GPU result.
Thermal/monitor ownership, runtime job-error handling and final stock ABI remain
open. No device writes, driver loads, engine/runtime or AMR changes in this batch.

## Ownership Change

The old `power_control_init/term` separately acquired optional regulators,
prepared clocks and registered an OPP helper/table. Running that alongside the
calibrated root would duplicate ownership and potentially remove metadata or
unprepare clocks another owner still needs.

Patch0016 routes those actual core entry points to the single editable
`chromium/driver-overlays/pen_mali_resources.c/.h`. The new explicit compiler
target `g17-resources` inherits the guarded PM target and stages these overlays.
Historical compile targets remain controls; ordinary runtime builders do not
select the candidate and Mali KO linking/loading remains refused.

- Require the selected root's prepared domain, four active clocks and calibrated
  OPP snapshot before publishing anything to `kbdev`.
- Acquire four **observer references** in semantic name order (`clk_mali`,
  `clk_gpu`, `clk_gpu_brg`, `aclk_gpu`), independently of DT index order. Never
  prepare, enable, disable, set rate, acquire a regulator or mutate the OPP table.
- Check the primary observed rate against the prepared domain twice. Publish
  handles and caches only after all acquisitions and checks succeed. Requested
  OPP voltage is a cache, not a measurement of the shared physical rail.
- Propagate provider errors including `EPROBE_DEFER`; unwind only references
  acquired by this attempt. Reject preexisting counts, handles or OPP table
  without altering them. The independent root handles all physical resources.
- Term returns observer references only, in reverse order. The real JM device
  init table initializes clock tracing later than PM resources, so its reverse
  teardown unregisters/drains trace callbacks before these handles are returned.
  This ordering is a caller contract, not a claim of full runtime-drain testing.

The pinned clock core's `__clk_notify()` uses each registration's own `cn->clk`
as its event handle even when the rate setter uses another handle for the same
core. Observer handles therefore preserve Mali's notifier identity check.
`clk_notifier_unregister()` uses SRCU unregister under the clock prepare lock;
these are source-contract observations, not new device concurrency evidence.

## Tests

The original actual core initializer reproduces duplicate resource operations
in a negative control. That control disables PM_OPP/reference-tracking branches;
it proves the unconditional regulator/clock duplication, not complete legacy
OPP-core behavior. The new production initializer passes39 ASan/UBSan scenarios:
normal/repeated lifecycle, reordered providers, each clock/name failure and
deferral, root/snapshot errors, invalid domain/metadata, clock drift between
reads, missing devices and every preexisting handle/count case. Failures leave
the original `kbdev` fields and foreign references unchanged.

The default fixture, now in `npm test`, compiles the real resource C source.
The explicit source-backed mode additionally replays the patches and compiles
the real core wrappers. Helpers, clock providers and Mali field layouts are
instrumented boundaries; no hardware or full notifier concurrency is claimed.

```sh
python3 chromium/tests/test_g17_owned_resources.py

/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_g17_owned_resources.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Compiler guards pass31 tests, including missing actual entry points and rejected
legacy ownership imports. Source-backed receipts hash the test actors, original
core/init table, overlays, interfaces, compiler and selected patch series, and
check those inputs remain unchanged.

Full `npm test` passes, including the new resource fixture and existing
runtime/AMR checks. The final39-case direct and source-backed suites also pass
separately. `npm run check` exits0 with the existing optional cnpm advisory.
The sanitizer scope is these native fixture implementations, not all Chromium
or the actual kernel running under ASan.

## ARM64 Result

Final GCC10.3 aggregate:
`/srv/wpe-build/research/mali-g17/compile-only-6ikx00oq`.
All original-source, controller/patch/overlay and toolchain postchecks pass;
both resource functions and all nine PM entry points are defined in the object.
The old optional-regulator, `clk_prepare/unprepare`, legacy OPP registration and
table-removal imports are absent. The remaining tracked legacy import is
`rockchip_system_monitor_register`; that is unfinished work, not permission to
skip thermal protection or admit this aggregate.

| Evidence | SHA256 |
| --- | --- |
| Aggregate object | `c4d07dd2ad9ca0c2408ea32711f3d057763491d7ed4bdc20b9d445538a1e6dfc` |
| Compile receipt | `3d9c11ec4ff85078bca408bf08d980d89090db25d288c9eeaf1e95144b9466da` |
| Patch0016 | `0ad5d01a3c51d0f673378229cc0b6065bf8d0b6db7e91e92cd2e7ab8f87b7177` |
| Resource implementation | `98a7e177205ff39735f159d17f0acde9e46f3c6c409ff45d19f39179f53fc4e3` |
| Source-backed test receipt | `0b0974e649e07b709b6c223ef085594dc3f608d107307721781414b7baf77eb5` |
| Direct fixture receipt | `ddd3562f0729cbd138c0a6d7a1a1f922fa930bba9d452089f8dd4fd1a79f02a2` |

Test receipts/logs are in `/srv/wpe-build/chromium-pen/logs/`, prefixed
`mali-owned-resources-` and dated20261026. No new full engine build, public GPU
artifact, physical refresh/performance or media acceptance is implied.

## Next Required Integration

Replace the legacy builtin monitor registration and its stale `opp_info`
assumptions with module-owned temperature/QoS state. Read the thermal zone name
from the actual system-monitor DT configuration; do not guess a sensor from the
marketing model. Initial temperature and failures must propagate before GPU
work, and OPP notifications must not reenter devfreq while target/platform
mutexes are held. Preserve cooling and frequency/voltage protections.

Then complete runtime fatal-power/job semantics, real IRQ/work/PM draining and
stock export/layout/ABI proof before linking/admitting the driver. Continue with
node, EGL/GLES/GBM, actual Chromium GPU composition, suspend/resume and normal
removal on each eligible online pen. Orange is currently offline; Y07's existing
stock Mali must not be replaced by an unbound-device experiment. The full
adaptation goal stays active.

Future corresponding GPL source delivery must include these exact overlays,
patch0016, prior applicable patches, helpers, config and build scripts. The old
managed source bundle does not automatically cover this intermediate binary.
