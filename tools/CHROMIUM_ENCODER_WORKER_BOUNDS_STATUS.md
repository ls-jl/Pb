# MPP Encoder Worker Bounds, 2026-10-25

## Reproduced Boundary Defects

At `d28f10c`, `Worker::Initialize()` resizes its output vector using the native
capacity before the UI completion checks the256KiB..4MiB range. The native
capacity is also queried twice. `Worker::Encode()` constructs an iterator range
from the native output length before `Encoded()` checks that length on the UI
sequence. A late check cannot protect the earlier allocation or read.

The actual production Worker class is injected into a host fixture with only
native-library, Chromium frame and libyuv boundaries mocked. The old method
fails the capacity assertion and reports ASan `heap-buffer-overflow` in
`__interceptor_memmove` for a library reporting one byte beyond its valid
buffer. The fake library writes only the passed buffer; the invalid read is in
the actual caller. The valid-output control passes on that same old source.
This is not a hardware failure or proof of the cause of earlier GPU resets,
white blocks, OOM or post-fault USB loss. The sealed native adapter already
checks its packet sizes; the repair independently enforces the dynamic ABI
boundary in its caller, not arbitrary writes by a broken library.

## Repair And Tests

Only `chromium/embedder/pen_mpp_video_encoder.cc` changes in production:

- Read native capacity once and reject it before vector allocation. Destroy the
  rejected native context on its owning worker sequence.
- Before copying, reject output bytes beyond the allocated vector, wrong output
  structure size and invalid keyframe flags. Return an error with no payload;
  preserve existing empty-output/native-error handling.
- Preserve valid bytes, caller timestamps, cancellation, config/rate/profile
  admission, queue limits, native API and media protocols.

Three sanitizer tests execute four capacity faults, seven output faults and
twelve valid I420/NV12/capacity/length combinations, plus cancelled work and
loader/context failures. They check native context destruction, no invalid
allocation/copy, unchanged client backing and frame release before native IO.
These frame/libyuv boundaries remain mocks, not real pixel conversion, hardware
encode or a whole-engine sanitizer build. Existing rate/async tests still pass.

## Source, Build And Payload

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/encoder-worker-bounds-20261025-cm/`.
Old raw `bef1fb786de1...`, its exact source/build record and source method are
retained. New raw engine SHA256:
`02f1a61158508b18e3c3a0a54ad9b571219349df7cae871e146686ce3b5af60a`.

The normal6-job/one-link ARM64 build replays55 Chromium patches and the pinned
WebRTC dependency patch; the production GN gate checks11061 targets. Full
`npm test`, component ASan/UBSan and `npm run check` pass (existing optional cnpm,
native-module and Node warnings remain). Runtime verifies84 AArch64 ELFs and
dependency closure within GLIBC2.36/GLIBCXX3.4.29. Notice discovery binds274
components and282 original notice files.

GPU runtime `pen-m150-02f1a6115850-0fe4555da93f12b7` differs from its preceding
GPU runtime only in `pen_browser` and the engine notice manifest. Pinned Mali
binary/EULA/provenance, official MPP libraries, platform, scoped loading, memory,
CPU fallback and media inputs compare equal. The first assembly refuses a stale
default platform stage missing its protocol proof; the successful attempt uses
the exact qualified `platform-input-cancel-final2-20261025-cc`, not a bypass or
new platform build.

The ordinary8450 GPU candidate AMR is retained under
`gpu-packages/miniapp-e54au5a9/`, with auto GPU, touch and native consent; no CDP,
capture endpoint, forced lifetime, test URL or WPE import is enabled. Expanded
runtime/native package copies are pruned only after every file matches the sealed
archive. Source, SDK, canonical runtimes, rollback, AMR and evidence are retained.

## Acceptance Limits

Y07 is still offline. No new package is installed or GPU/codec fault injected;
positive hardware encoding, performance and recovery for this candidate remain
**unverified**. The438 engine remains the last independently qualified GPU
artifact, with its interrupted soak cleanup still unresolved. Existing CPU
results do not promote this new GPU candidate. WPE/user data are unchanged.

The package remains a development delivery tier, not public acceptance; its
`gpu-private` tooling label is not a blanket prohibition on the pinned
conditionally redistributable Mali. Source delivery, all dependency licenses,
codec/security and full hardware gates still apply. This repair does not enable
HEVC encoding, lower refresh/JIT/quality, or complete the adaptation goal.

| Evidence | SHA256 |
| --- | --- |
| Old-method failing sanitizer log | `144f97cd1c30aa7bd7be220959305dba47aa43818507dde73fd0fba31957516d` |
| Passing Worker tests | `21c0dfe23e20f850ce7b61cf990f7cbde5ba3fd8d39dee7583acc72a48ca0440` |
| Full npm test | `36cc00558a0040b2d7f30c551961ff64df3786f4113947d97e64d418f6a8f3cc` |
| GPU candidate AMR, hardware unverified | `6f8e12039275c9b2d451c57c1058df17e0a9f9701869ceb8f6ed8cd9c4c3c694` |
