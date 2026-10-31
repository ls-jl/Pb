# Stock Mali Driver Handoff

2026-10-26, follows `b4af0be` and the
[native platform admission](CHROMIUM_GPU_PLATFORM_STATUS.md).
This is real Mali startup/exit source integration and ARM64 compilation, **not
a loaded Mali driver, powered GPU, shader or Chromium GPU acceptance**.

## Ownership And Actual Driver Entry

The platform helper version `guarded-platform-2` adds nonce-bound admission for
the fixed `mali` driver name. It preserves its original guard allocation and
holds an independent module/device reference while admitted. Restore requires
an unbound device and the expected override. Active or changed ownership keeps
the references instead of unregistering a device or freeing unknown storage.
The caller's borrowed device and symbol references are separate from this hold.
No API registers a driver, mutates DT, enables a clock or programs voltage.

`0012-g17-guard-stock-platform-handoff.patch` connects these operations to the
actual Mali module init/exit, behind `PEN_GPU_STOCK_PLATFORM_HANDOFF`:

- A valid explicit trial token and the measured RK3562 node are required.
- Enabled nodes use their existing platform device, not the factory. Disabled
  nodes require the matching guarded factory and all three symbol pins.
- The stock path limits matching to `ff320000.gpu`, removes broad OF matching,
  forces synchronous probing and disables deferred retry/manual bind/unbind.
  This matters because the platform bus attaches PM domains before driver probe.
  Mali probe itself also rejects an unexpected device before allocating kbdev.
- Successful `platform_driver_register()` must actually bind the selected
  device. A failed probe now causes unregister and init failure, rather than
  falsely reporting a successfully loaded driver.
- Exit unregisters/drains the real driver before restoring the guard, putting
  the device and releasing symbol pins. A failed restoration reports retention;
  the helper's independent storage/pins survive the client cleanup.

The ordinary historical candidate and managed candidate keep their own build
paths. The explicit `g17-handoff` target applies0001-0010 plus0012; it does not
apply0011 or require new built-in OPP APIs. The shared public interface is copied
from its one project source and hashed in the receipt. Driver linking/install
remain disallowed. This patch is not part of the previously published source
companion; any future distribution must include the exact updated sources.

## Tests And Exact Builds

The actual old init function returns success when the registration boundary
reports success but probe does not bind. The actual patched init/exit functions,
combined with the production platform helper, pass14 ASan/UBSan scenarios:
normal enabled/disabled paths, malformed/stale tokens, unavailable helper or
each symbol, registration/probe failure, foreign binding, and changed-guard
retention after client exit. The helper separately passes21 sanitizer cases.
Kernel registration, hardware probe and IO remain instrumented boundaries.

Explicit actual-source test:

```sh
python3 -B chromium/tests/test_g17_platform_handoff.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Final original-GCC10.3.1 ARM64 compile-only output:
`/srv/wpe-build/research/mali-g17/compile-only-96ygsz35`.
Earlier `compile-only-zbhz0gm_` lacks the final exact-match/probe restriction;
retain its receipt as intermediate evidence, not the accepted source candidate.

| Artifact | SHA256 |
| --- | --- |
| Final `bifrost_kbase.o` | `fa9c0c287861948ec77b19e91ee2739131ab10ef4cd54063c837944d8d027082` |
| Compile receipt | `53991edb43da2073857a39cbae69983b541917eb0442ec99db33973a12527fe0` |
| Patch0012 | `64aef23f79e9ca586a9573af2f4f22bcb9be5ca9a7d69f403abf3ed12fc6ef16` |
| Helper v2 `pen_gpu_platform.ko` | `cc7bbe47d570c232f931c24ca458eb74a236d7f15dc179d0f76f39417d710ffb` |
| Helper build receipt | `d8b957e7be2f813896ef5c494c6f578c0799299c6ca0f8fd7651ae5e271380b4` |
| Actual-source sanitizer receipt | `a9d05a805eaef45429a3e3384e767297e010e0113f80a2a89fae98ffac785ab2` |

Helper output is `helper-module-vpr3az29`. Power and readonly-probe ELF bytes
remain identical to the previous batch. V2 ELF scaffold/export checks pass for
both audited Orange/Y02 kernels; this is not full Mali/kernel ABI proof. All
build input post-checks pass. No new Mali KO, engine, runtime or AMR is generated
or installed, and no v2 helper hardware cycle is claimed from older v1 receipts.

Full `npm test` finishes with `check_repo: all checks passed`. `npm run check`
exits0 with the existing optional cnpm advisory. The actual-source14-case
sanitizer run is separate from npm's source-independent tests. The latest
compile guards23, actor9 and actual-ELF6 tests pass. Final read-only pen checks
retain Orange/Y02's boot IDs, MiniApp PIDs2103/221, shared rail users4 and taint4096;
no tested helper/Mali module or Mali node remains. No device load job ran in
this handoff-source batch.

## Next Hardware Gate: Physical Power And OPP

Do not load this compile-only Mali object or replay the legacy KO pair. Its old
physical regulator/OPP paths still need replacement with independent ownership.
Keep all four clocks, calibrated per-device voltages, thermal limits and work/PM
draining; avoid guessed counts or private built-in structure writes.

Prepare bootstrap supply/clock ownership **before** driver registration, because
the platform wrapper attaches the PM domain before Mali can allocate kbdev.
Transfer that owned context through probe, failure and remove rather than
letting registration success imply power readiness.

The proposed metadata-only OPP array must never be driven by core set-rate; it
needs exclusive fresh-table admission and verified matching teardown. Further
source inspection confirms the built-in Rockchip monitor ignores the return
of `parse_supplies()`, which can fail its set_opp_data allocation, leak a table
reference and reach an unchecked callback before register returns. Merely
checking the returned monitor pointer is insufficient. Resolve this path with
module-owned, tested monitoring/calibration lifetime while preserving thermal
behavior before actual power/DVFS and full Mali/browser hardware admission.

The complete Chromium adaptation goal remains active. Browser/UI/media/input,
GPU hardware/performance and public release gates are not promoted by this batch.
