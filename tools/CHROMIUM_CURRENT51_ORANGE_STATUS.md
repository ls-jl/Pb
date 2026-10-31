# Current51 Orange CPU Compatibility

2026-10-23; source baseline `12102fd`. This device-only batch exercises the
existing51-patch engine, including the [MPP context recovery](CHROMIUM_MPP_CONTEXT_RECOVERY_STATUS.md)
fix. It changes no production renderer, input, driver or memory policy. The
complete Chromium adaptation goal remains active.

## Device And Scope

Only AArch64 Orange `MEB0400008900794` receives an installation and scripted
touch. Stock5.10.160/#5, boot `8dd91409-c40a-4cb9-93af-befdf8c4ea16`,
MiniApp2000/birth1295, crash counter1 and taint0 remain unchanged. Its native
screen is960x266, framework/touch270, configured hyn_ts and touch x-offset113.
Y07 remains online and idle with its original boot and MiniApp273/birth89.

Orange's GPU DT node is still disabled; `/dev/mali0` and Mali modules are
absent. This is an explicit **GPU-off CPU compatibility test**, not a GPU
enablement, performance or module-cycle result. The known unsafe legacy pair
is not reloaded, old-boot ownership is not reused, and no kernel, boot, DT,
stock module or system setting is changed.

## Bound Package And Checks

- Raw engine SHA256: `15240b345f0676319a735babdd17bcb10703d4e9f2c1f9323b9de2c18f14c8dc`.
- Runtime: `pen-m150-15240b345f06-b58da8b00c6dfe92`.
- JSAPI SHA256: `fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
- AMR SHA256: `af7090a29c0e43f0232483ade5b71135f4bbbc24887096de95555077aedee1d1`.

The sealed archive is retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/current51-orange-chrome-20261023-ac/`.
It has fresh app8450 data, configured touch, capture/CDP and a600s diagnostic
deadline, with no WPE import. It uses the licensed GPU-capable runtime with GPU
explicitly off; it is not a CPU-clean distribution artifact. The historical
`gpu-private` variant name is not a blanket Mali redistribution restriction.
There is no WPE engine, KO, disputed decoder or `run.sh` in the archive.

Full `npm test`, including native-component ASan/UBSan, passes before device
testing. `npm run check` exits0 with the existing optional cnpm advisory.
Runtime/source/ABI/dependency/manifest and all archive payload hashes pass.
The first packaging attempt uses system Python without pyelftools and fails
before staging; the existing build venv succeeds. Both logs are retained.
This is not a fully sanitized Chromium/vendor build or public-release approval.

## Physical Results

The unchanged rotation collector selects each direction through the real native
menu/restart path, then returns to native. No live geometry file is patched.

| Relative mode | Panel | Output/touch | Toolbar | Ready observation |
| --- | --- | ---: | ---: | ---: |
| native |960x266|270|44px|1.154s|
| rotate90 |266x960|0|80px|1.247s|
| rotate180 |960x266|90|44px|1.230s|
| rotate270 |266x960|180|80px|1.255s|

Each case has a distinct presented session, matching retained DRM marker
pixels, an unstretched circle, exact content height below the toolbar, four
trusted corner clicks and two-contact/cancel events. Crop113..378/0..960 is
preserved. Sequential ready observations are not a matched startup benchmark.

Native checks cover eight Tabs and their first/middle/last positioning, close
and new actions, ninth-tab refusal, Tabs/menu replacement, outside-dismiss
consumption, landscape3x2/portrait2x3 overflow, interrupted horizontal paging,
internal panel seams, privacy-clear cancellation, themes and en-US/zh-CN UI
and webpage language. Short-landscape Settings entries are reached by touch.
They do not certify every data operation, IME, fullscreen gesture or codec.

An independent read-only observer verifies `gpu_compositing=disabled_software`,
`--disable-gpu`, `cpu-off` and no Mali mappings in actual owned processes.
One non-atomic sample is201886KiB PSS, zero SwapPss, MemAvailable433060KiB;
this is neither peak memory nor CPU/GPU performance comparison.

The frozen Oct16 UI fixture is intentionally reused. The first replay observer
mistakenly compares it with the newer optional IME/counter fixture in source.
Its failed source is preserved; corrected replay binds the actual served and
device-verified fixture hashes without rerunning hardware or weakening pixels.

## Evidence And Cleanup

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Record | SHA256 |
| --- | --- |
|`current51-orange-chrome-20261023-ac1/receipt.json`|`306133a7cc13c30fa208ef32502286cc8a4a3b73453b00661a0cee79a9189cf0`|
|`orange-current51-feature-20261023-ac.json`|`82c459c00fa1a78da05829c0f790a4e83e7ee6eee246ea3bb972d1a70e20376b`|
|`orange-current51-replay-20261023-ac.json`|`312579208a950693b927526be767d7919e2dc2cbafc54fe097ed8b1cdeff7d57`|
|`orange-current51-after-20261023-ac.json`|`5f826ef4239807adc934d0cc704d140f7398bade68edcbc3629d3ea89c55a7fb`|
|`orange-current51-final-20261023-ac.json`|`ffa7d65d44454fde1da5cb7f164c94b5e7e71f74f1fe42e08ba98096a1180a40`|

Full host-test log SHA256 is
`288b4691c6a88cd4d58071071fc0d553036f74796135631af3c36e1dfd2d5f22`.
Replay checks baseline actor hashes, both package/source bindings, every
orientation's marker pixels, panel seams, menu geometry and physical results.

Home returns to the system launcher. Owned8450, fixture/transfer directory,
browser/Weston/supervisor processes and forwarding are absent. Prefix-based
process scanning independently finds no owned executable/interpreter. Plane75,
89 and103 are detached; MiniApp remains the sole DRM master. Both devices'
boot, MiniApp identity, cfg, modules, taint and crash counter are unchanged.
WPE8449 and user data are preserved; no public site or paid game is opened.

**Host limitation remains:** MiniApp retains six distinct deleted JSAPI DSO
paths in total after these and prior trials. No before-maps inventory attributes
all six to this batch. A2s idle sample is about0.48% of one core; that is not
proof of dlclose quiescence or thermal recovery. No forced unmap, framework
restart or counter reset hides this retained host state.

Sealed-content checks remove602566610 logical bytes of expanded staging and
129940026 bytes of duplicate temporary AMR. Canonical runtime, source, SDK,
archive, rollback and evidence remain; root reserve stays above20GiB.
Orange GPU, current51 natural IME/media, sustained/optical performance and
framework DSO cleanup remain separate open gates; this batch does not promote
GPU enablement or permanently switch the default browser.
