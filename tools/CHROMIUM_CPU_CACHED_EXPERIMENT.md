# Rejected CPU Cached-Raster Experiment

## Decision

Do not enable an additional cached output raster for the current CPU path.
The experiment preserved pixels but added CPU/memory without improving the
presentation tail. Production source and platform-stage backend have been
restored exactly to the existing direct Pixman path. This is a negative result,
not a completed frame-pacing fix or a conclusion for every future SKU/workload.

## Candidate And Safety

The candidate allocated one physical-output-sized cached image with the exact
native ARGB/XRGB format. Pixman drew there, then PIXMAN_OP_SRC copied to the idle
dumb buffer before the existing blocking commit. No GPU path, refresh setting,
source-buffer lifetime, output geometry or public setting changed. Allocation
failure retained the prior direct path. Every measured round required the
`cached-argb` activation log, so a failed allocation could not masquerade as a
valid candidate run.

Real Pixman ASan/UBSan tests checked ARGB bytes, differing row strides, untouched
padding, a retained source clip, and rejection of format/size mismatch without
changing the destination. Native retained-frame screenshots preserve the fixed
blue header pixel `(22,121,232,255)` at scanout `(74,59)` in all candidate/baseline rounds. These are
selected pixel checks, not full-frame or physical-panel acceptance.

## Same-Boot Comparison, 2026-10-15

Fresh independent 8450 installations, same first ARM64 SKU/boot, 960x222 content,
visible toolbar, same engine and 30Hz local scroll fixture. Each installation
had three loads; later loads are warm site data, not system-cache-cold trials.
No external pages, input injection, cloud games or changes to user data.

| Path | KMS Commits/s | KMS P95 ms | Over 50ms | Median PSS MiB | CPU, One Core |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cached candidate | 29.76–30.05 | 51.06–51.08 | 9.60–11.50% | 219.27–219.76 | 78.68–79.91% |
| Direct control | 30.01–30.02 | 51.06–51.06 | 10.22–12.41% | 218.44–218.63 | 75.75–75.81% |

SwapPss remains zero. The candidate's extra CPU is mainly Weston:
17.70–17.91% versus 14.62–14.74% in control. Renderer (~37%), software GPU/Viz
role (~20%) and browser (~4.1%) are largely unchanged. Lower mean blocking
atomic duration in the candidate (5.14–5.34ms versus 5.97–6.04ms) must not be
misread as lower end-to-end latency; frame rate/tail did not improve.

Receipts under `/srv/wpe-build/chromium-pen/logs`:

- `native-cpu-cached-performance-20261015-a`: candidate, all three cached paths
  activated, orderly Home cleanup 0.743/0.568/0.598s.
- `native-cpu-direct-control-20261015-a`: original direct runtime installed
  immediately afterward, orderly cleanup 0.786/0.599/0.586s.

MiniApp PID 1809/birth 1309 remains running through both installations. Test
app/server/forwarding/owned children are removed, no browser modules were loaded,
and taint stays zero. WPE and user storage remain untouched.

## Reproduce Without Maintaining Two Production Sources

Baseline Git revision: `63cd0d7`.
The rejected patch is a private experimental artifact, not part of overlay or
patch series: `/srv/wpe-build/chromium-pen/logs/cpu-cached-candidate-20261015.patch`.
SHA256: `f1a0a4008f6d2172e10e47611f5e7ad02e5fe9242a08255ac72064c19974ae41`.

Candidate runtime `pen-m150-940d82e4a52c-8786737c`; private candidate package
`miniapp-kp0fzrgt/8001779591038450.1_0_0.amr`, SHA256
`be570c0c392cfc64e6f8030152b0dc4522e07daba4ecb9f59a8a97b47f9eb2b6`.
Direct control runtime `pen-m150-940d82e4a52c-c9916d58`; AMR SHA256
`f322c2809457c44286d093e551ca8fa63103de7af794432c3186e1b151114009`.

After rollback the rebuilt backend SHA256 is again
`0beab7817ff057b9981d4a4d82894250dd0802b72dd15e5a48870bd9a9d94956`.
Candidate-only code, special CLI flag and tests are removed rather than retained
as an unused branch. Current runtime ABI/closure still verifies (85 ARM64 ELF).

Do not repeat this proposal based solely on an assumption about dumb-buffer
cache attributes. New evidence from another workload/device would be needed.
Next work should examine actual input-to-presentation and scheduling/phase
behavior. The approximately 51ms tail is still unresolved; the full adaptation
goal remains active. Public license/security and second-SKU gates are unchanged.
