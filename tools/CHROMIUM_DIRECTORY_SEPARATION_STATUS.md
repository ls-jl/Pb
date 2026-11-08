# Chromium Work-Root Separation

## Current State: Migrated; Full Build Qualification In Progress

The independent work root is `/srv/chromium-build`. The MiniApp repository
remains `/home/ls-jl/dictpen/miniapp-projects/chromium_ydp`.

The owned Chromium trees have moved on the same filesystem. Git HEAD, refs,
existing modifications and retained AMR hashes matched before and after the
move. SDK, download inputs and stock-kernel evidence were independently copied
and content-verified, without sharing mutable file inodes with the old root.

The Python environment and SDK cross configuration have been regenerated.
JSAPI, cooperative backend, Mali helpers and direct MPP decoder rebuilt with
both legacy roots masked by a private mount namespace. Preflight passed there;
the native file-access trace contained no legacy input access. Historical
receipts remain unchanged and are not new-build evidence.

The clean Chromium output has 45,771 build actions. Engine compilation,
remaining native/source delivery, full tests and new AMR qualification are
not complete. An early full-test attempt correctly stopped because the fresh
output did not yet contain its required host libbase archive; it was not
silently skipped or replaced with a retired build. No device installation,
publication, commit or push is part of this migration.

Fresh test setup also needs Chromium's host crypto archive. The explicit
`npm run build:test-host` entry builds both real archives with the same output
lock and disk reserve, without introducing test libraries into `pen_browser`.
Tests fail early when these prerequisites are absent instead of using old
objects. Do not run this alongside the engine Ninja.

The real update-controller suite subsequently passed all 77 cases against the
fresh host archives. The complete suite is still pending, not replaced by that
focused result.

The standalone sanitizer entry passed all groups, including production store,
spawn, supervisor, input and GPU reset tests. A preliminary complete regression
run overlapping the six-job engine compile later timed out while compiling two
store fixtures (the existing 40-second compiler deadline), not while executing
store logic. Its failure log is retained. Deadlines were not increased; the
managed chain runs the full suite after Ninja has exited. Do not count this
partial run as a passing `npm test`.

## Managed Build

The one-shot user unit `chromium-directory-separation-20261104.service` owns
the remaining full build and qualification. It runs under a namespace masking
both retired roots, with six compile jobs and one linker. No repeating task,
device command, upload or publication is configured.

```sh
systemctl --user status chromium-directory-separation-20261104.service
cat /srv/chromium-build/migration-20261104/full-build-status.json
tail /srv/chromium-build/chromium-pen/logs/ninja.log
```

Stages fail closed: engine, host test prerequisites, full regressions,
sanitizers, source-bound notices, GPU/CPU runtime assembly, ABI/dependency
validation, isolated AMR packaging and current-source launch admission. New
packages belong in `chromium-pen/migration-acceptance/20261104`, not `releases`.
The status file is evidence of completed stages only; `running` is not success.

## GPU Source Qualification

The fresh native/helper/link builds and source export are in
`chromium-pen/build/directory-separation-gpu-20261104`. All three module SHA256
values exactly reproduce the existing normal-cohort pins; target enablement,
vermagic, license checks and hardware/public-acceptance flags did not change.
The current profile now pins this independently rebuilt source archive,
manifest and project identity, rather than mapping a new build onto an old
receipt. Unknown roots and the retired cohort are rejected. All 19 candidate
tests, including actual fresh closure/admission checks, passed.

- Source manifest: `4bbc3233a40d8aa6ed23976e1231d2c12fd59d8cd758f6c21f1cfd00de17930c`.
- Source archive: `16eb8163e68bdf285e4140992843a59f57f9374acd0a71b24d99288bd9a0cac2`.

Neither source correspondence nor byte reproduction certifies new hardware or
public release. Old source kits and sealed packages retain their original bytes.

## Prepared Configuration

- Shell, Python and CMake defaults select the independent root. Production
  engine/platform/package entrypoints derive source, SDK, host tools and output
  locations from the existing `CHROMIUM_*` configuration.
- Shell/Python selection rejects the old WPE build root, the old browser source
  repository and resolved aliases to them instead of silently falling back.
- The standalone source/open-trace gate also rejects the old host build root.
  Exact reviewed rejection statements are allowed, not whole-file exemptions.
- Current guides use the new root. Timestamped history, recorded manifests,
  notices, patch bytes and the project-history fixture have not been rewritten.

## Directory Mapping

| Existing location under `/srv/wpe-build` | New location under `/srv/chromium-build` | Treatment |
| --- | --- | --- |
| `chromium-pen` | `chromium-pen` | Move owned outputs/evidence; freeze existing sealed artifacts |
| `chromium-build` | `chromium-build` | Move tools; recreate Python venv at the new prefix |
| `research/chromium` | `research/chromium` | Same-filesystem move; preserve Git/local changes |
| `research/mali-g17`, `research/mpp-*` | Same relative directories | Move owned materials; repair Git worktree registration |
| `sdk` | `sdk` | Independent verified copy, no shared mutable hard links |
| Required `downloads` inputs | `downloads` | Independent verified copies; original inputs stay available |

Shared kernel inputs need controlled snapshots where their real paths would
otherwise return to the old root. Old WPE source, SDK, Git/LFS and user backups
stay unchanged. The Sumo pack backups are unrelated and remain in place.

## Remaining Acceptance

On November 5, the user requested browser compatibility and portrait-menu fixes
while the independent-root baseline Ninja was still active. Those changes are
kept in the authoritative project sources, not hot-copied into the compiling
upstream tree. The managed baseline fingerprint check must reject a mixed-source
package. After that build finishes, stage the fixes and perform a new, correctly
fingerprinted incremental build before runtime assembly or device installation.
The baseline completion alone does not qualify these new changes.

Record hashes, source status, refs, worktree relationships and links before
moving; initial source patches/status are already saved with private evidence.
Regenerate SDK metadata/cross files and GN/Ninja/CMake output in the new root.
Do not edit sealed manifests or reuse mismatched build receipts.

Run pinned Node/npm dependency installation, the full source suite, preflight,
patch/overlay checks and full six-job/one-link rebuild. Rebuild affected native
components, assemble and validate ABI/dependencies/licenses and a new AMR in a
separate acceptance directory. Prove production tools do not open the old root
using an isolated environment and file-access evidence. Never restore a legacy
symlink or fallback to make a failed check pass.

Private preparation evidence is currently in
`/srv/chromium-build/chromium-pen/diagnostics/directory-separation-20261104`.
Move/copy snapshots, sealed-package hashes, input-link retirement and new build
logs are in `/srv/chromium-build/migration-20261104`. These are private host
records, not source payloads. Full acceptance must use fresh build receipts.
