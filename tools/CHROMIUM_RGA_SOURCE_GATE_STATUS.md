# Always-On RGA Source Validation

2026-10-25, based on `3cce5c3`. This batch changes host source/build/admission
checks, not Chromium, Mali, kernel modules, media protocols or user data.

## Reproduced Defects

- Under Python `-O`/`-OO`, an empty source archive passed against all52 locked
  inputs; changed license text also passed. The checks were `assert` statements.
- The same optimization admitted RGA output with GPU off, no diagnostics and
  no deadline, bypassing its explicit experimental launch restriction.
- Even normal Python accepted nonzero data after tar EOF. Its member-list
  check never examined that trailing payload.

Immutable old-code controls and failed fixtures are retained under:
`/home/ls-jl/dictpen/chromium-artifact-archives/rga-source-gate-20261025-ct/`.
`before-empty-archive.log`, `before-fixtures.log`, `before-launch-policy.log`
and `old-tail-control.log` distinguish these failures from new rejection cases.

## Repair And Tests

RGA source, candidate, build and output/launch validators now use explicit
`ValueError` checks, which remain active under optimization. The source catalog,
notices, SDK inputs, compiler identity, actual Meson profile, six-job/one-link
limit, payload bindings and diagnostic deadline must still match.

Archive validation streams instead of collecting arbitrary member lists. It
requires exactly the expected regular files, canonical metadata, matching SHA256
and no nonzero trailer. Limits are16MiB/file,64MiB source data,72MiB expanded
tar including PAX/GNU parsing, and68MiB compressed input. JSON manifests are
bounded at8MiB, reject duplicate keys, and bind displayed source metadata to
the authoritative catalog. Paths, linked ancestors, FIFO/special files,
privileged/writable output modes and malformed digests fail closed.

All11 focused tests pass in normal, `-O` and `-OO` interpreters. They include
empty/changed source, duplicate headers, hidden trailers, links, special files,
metadata mismatches and bounded decompression using a reduced test budget.
Synthetic candidate fixtures deliberately contain non-ELF data: those tests
prove inventory validation, **not** binary origin, ABI or hardware capability.
An initial positive fixture inherited group-write permissions; the fixture was
normalized to the real builder's modes, without weakening the validator.
Full `npm test` and `npm run check` pass, including the unchanged native
sanitizer regressions. The vendor RGA library itself is not sanitizer-instrumented.

## Real Build And Compatibility

Current policy-bound candidate:
`/srv/wpe-build/chromium-pen/build/rga-source-6050912ed0f1bec3/candidate`.
Normal six-job/one-link ARM64 compilation and ELF ABI checks pass. Its delivered
source kit is verified, extracted outside the SDK, and rebuilt with `python -O`.
The complete fingerprint and ELF bytes match; the builder removes only its new
duplicate workspace after preserving the rebuild log. `JOBS=72` is rejected
before acquiring the build lock or creating a workspace, including under `-O`.

| Payload | Unchanged SHA256 |
| --- | --- |
| `lib/librga.so.2` | `46b9128f91a936925716caa62890459a7d5aaa7ec9aafa9119cee3db5a3e778a` |
| Linux source kit | `3953f47c64fc014e3e0f500422c559a54824efaf7cf5da0c214be0190c1e45c7` |

The52 source files and original notice bytes remain unchanged. The old
`rga-source-1d6a37afe2a31a0b` hardware baseline is preserved; current tooling
rejects its stale host-recipe hashes. Rebuild instead of editing that manifest.
The ordinary GPU runtime still passes read-only compatibility checks and does
not include experimental RGA output. No engine, AMR or device is replaced.

Verified cleanup removes13 unused object files (307488 bytes) and the extracted
source-kit duplicate (683446 bytes). Source/SDK, source archive, final library,
commands/logs, all candidate manifests and historical baseline remain available;
the final candidate verifies again after cleanup.

## Remaining Boundaries

This is not a global audit of every validator under optimized Python, independent
legal clearance, public/sandbox acceptance, a new GPU/MPP feature, or new RGA
hardware/performance acceptance. The earlier source/ABI/driver limits still
apply. RGA output stays explicitly diagnostic-only; conditional Mali permission
is not changed into a blanket private-GPU restriction. Y07 remains offline;
GPU quality/pacing, Guest restart continuity and the full adaptation remain open.
