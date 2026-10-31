# Mali Compositor Queue Comparison

## Isolated Change

The native supervisor adds upstream `--double-buffer-compositing` only to the
accelerated profile. CPU and startup CPU fallback do not receive it. No engine,
driver, shader, raster-thread, memory, refresh, JIT or media-protocol changes are
included. Startup remains the native spawn/supervisor chain, never run.sh.

Frozen engine: `7a24f793936dd3a42e58268e404a432abd1e82a773523c09fb90305b8212337d`.
JSAPI: `c1332f8954eb898c0a0b39bfd730b0cd21e61d88e2626a1a2000f2441ab3bae2`.
Control/runtime suffixes: `8d84ef46` / `7aa53218`.
Supervisor SHA256 changes from
`ed8c557c8691ae95116e46ba03fd7503778e7cfbe28c6e13fca93890d4ed110e` to
`53e7e83831b04bd095f23f737a2cdbf3dd62fb55f8dde73e5b204097817bec75`.
Every other runtime payload is byte-identical; only derived manifest/report
metadata also changes. The sealed comparison packages have identical MiniApp,
JSAPI, workload and packaging inputs apart from the bound runtime.

## Fixed Trusted Input

First ARM64 X7 only, independent app8450, cooperative hole, stock MiniApp never
paused. Each case executes the fixed twelve-swipe sequence documented in
`CHROMIUM_PHYSICAL_SCROLL_STATUS.md`. Three control cases (`-a/-b/-c`) and three
candidate cases (`-b/-c/-d`) retain traces, validated contacts and stopped-image
oracles. All twelve contacts finish in every case, with no invalid/late input,
cancel or stopped-image pixel error.

The actual GPU child receives the switch. Every repeated trace verifies
`Swap throttled` pending-swap cap **2 in control, 1 in candidate**; this is not
inferred merely from the command line. Explicit display IDs and validated
backend/native serial correlation link the events to KMS.

| Median Of Three Case P95 Values | Control ms | Candidate ms |
| --- | ---: | ---: |
| First scroll update | 110.46 | 85.08 |
| Subsequent scroll update | 118.85 | 112.56 |
| Inertial scroll update | 87.27 | 69.87 |

These are Chromium event-generation-to-KMS times, **not hardware input-to-pixel**.
Events without display IDs remain explicitly unmatched. Diagnostic tracing is
not the untraced performance measurement, and subsequent-update P95 still misses
the 100ms target. The change does not prove every physical scanline tear-free.

## Untraced Relative Screen

`dense-scroll-{baseline,double-buffer}-20261016-a` each runs three twenty-second
windows per native/portrait layout: twelve windows total. Source, sealed AMR,
fixture and raw-sample bindings are checked by the private comparison report.
No active tracing, forced GC, cache drop, swap change or site-data import occurs.
Later windows within one installation are warm, not independent cold starts.

| Median Metric | Native Control / Candidate | Portrait Control / Candidate |
| --- | ---: | ---: |
| Page updates/s | 29.73 / 29.63 | 29.79 / 29.63 |
| KMS commits/s | 29.85 / 29.81 | 29.74 / 29.63 |
| KMS interval P95 ms | 68.00 / 68.03 | 51.14 / 51.11 |
| Same-time PSS+SwapPss MiB | 308.92 / 308.18 | 315.10 / 319.44 |

Maximum active-window memory is 327.39/326.41MiB native and
347.90/350.12MiB portrait. Both layouts pass the relative 5% memory/FPS/P95
gates. This is a modest latency improvement, not a 10% low-memory win or a fix
for the remaining absolute presentation tail. Startup, real games, sustained
resources and the second SKU remain separate gates.

## Regression And Cleanup

Full `npm test` and existing native ASan/UBSan tests pass; dedicated supervisor
tests verify the flag occurs exactly once in GPU startup and never in CPU or
CPU fallback. This is not a Chromium-wide sanitizer build. ABI, dependency
closure, single-engine, overlay and manifest checks seal the private packages.

One initial candidate attempt times out during MiniApp installation, before
rendering starts. It stays failed. The framework launches it late, after the
original point-in-time cleanup receipt; a separate identity-checked stop and
uninstall proves resource release. The actor now owns cleanup before issuing
install, allows 180 seconds for the reply, checks package absence and refuses
to certify restoration without a confirmed installation response.

`double-buffer-media-20261016-b` passes all four menu-driven rotations and eight
bounded local H.264/receive-only H.264-Opus-DataChannel workloads. Every case
verifies actual direct MPP DMA-BUF decoding, progressing frames, scoped Mali,
retained colors and letterboxing. The source clip remains SHA256
`a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
The initial media attempt refuses a missing host clip before installation; its
failed receipt stays retained. The passing rerun uses the hash-verified clip
with current HTML in a sealed fixture directory. Neither live video sites nor
paid cloud games are opened. This does not certify zero-drop playback, acoustic
volume, extended media or the unavailable second SKU.

The queue change passes this first-SKU relative/functional screen; it does not
close the broader adaptation or absolute-latency gates. The old runtime remains
a rollback artifact. `double-buffer-final-cleanup-20261016.json` independently
checks owned children/modules, plane75 framebuffer, forwarding, IPC and test
installation before normal recovery; it then verifies stock MiniApp and taint
zero. No between-case reboot masks resource failures.

Host cleanup removes 1928077312 allocated bytes of rebuildable CIPD/wheel cache,
not installed Python environments or SDKs. Twelve generated asset/library trees
(1774215282 logical bytes) are verified against sealed AMRs before removal.
All AMRs, raw failed/passing evidence, sources and rollback packages remain.
The 470 old LFS objects fail remote verification and are **not deleted**; current
checkout LFS fsck passes. `/home` remains low on space, not fully resolved.
WPE/default/user data are unchanged.
