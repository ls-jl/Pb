# Development source reconciliation: 2026-11-08

## Scope

The user requested issue7 of the core source audit while three workers handle
issues1-3, followed by issues4-6. Work remains on `dev`; `main` stays at
`90a4f87a684742f53373161e44ef6c592cb6013e`. No push, release, version bump,
test execution, compiler/syntax-check invocation, build, package, installation
or device operation is authorized for this batch.

Before repair edits, the inherited working tree was captured as immutable local
Git blobs, including raw SHA256, path mode and deletion state. The capture
contains724 text-file changes and156 already-absent paths, totaling10,332,566
bytes of text. No binary or special-file candidate is included. The old index
was empty. No working source was rewritten by the reconciliation scripts.

The fixed snapshot, rather than later worker edits or `git add -A`, supplied
the following source-only commits:

| Commit | Responsibility | Captured paths |
| --- | --- | ---: |
| `8112d2d` | Standalone runtime/build inputs, shared-source moves, existing WPE retirement |228 |
| `396f03e` | Content UI, keyboard, extensions, services, MiniApp/JSAPI, patches and pinyin provenance |164 |
| `a8fc051` | Existing regression fixtures and diagnostic tool sources |423 |
| `f87b41c` | Existing source origins, license disclosures, build and scoped acceptance documentation |65 |

Git detects several exact moves in the runtime commit, so its displayed changed
file count is smaller than the captured source/destination path count. This is
rename presentation, not missing content. An object/mode/deletion inventory
comparison against `f87b41c` finds zero mismatches across all880 paths. That
comparison is Git metadata reconciliation only, not execution of project tests.

## Preserved boundaries

- Current application version1.0.7 is recorded from the inherited source; it is
  not a new release or retroactive certification of earlier packages.
- Chromium-owned shared DMA-BUF, gesture and GPU helper sources replace the
  already-removed WPE paths; canonical source-origin and license texts remain.
- The previously untracked input-method implementation, UTF-8 dictionaries,
  complete upstream notices, imports and provenance locks are now in Git.
- Previously untracked update, extension and native keyboard code and their
  overlay/build inputs are now tracked, along with their source fixtures.
- No AMR, ELF, KO, SDK, cache, device log, private profile, credential or binary
  rollback payload is introduced. Existing ignored artifacts remain local.
- No unrelated project, original WPE checkout, valid Git/LFS storage, user data
  or existing artifact manifest is modified or relabelled.
- Worker repairs are intentionally outside this pre-edit baseline and must be
  reviewed and committed separately. Test code may be authored for those repairs
  but must not run until the user authorizes testing.

The private capture index and grouping ledger are under
`/srv/chromium-build/chromium-pen/acceptance/source-reconcile-20261108/`.
They record local evidence, not a build manifest or device acceptance receipt.

## Status

Issue7's missing-source-in-Git discrepancy is reconciled for the captured
working-tree inventory. A clean source snapshot can now include the current
feature source instead of relying on undocumented untracked files. Whether
that snapshot compiles and passes tests is explicitly **pending**; no clean
export build, patch replay, ABI check, dependency/runtime qualification or
hardware acceptance was performed in this batch.

Once the user requests testing, use the repaired source plus its new fingerprints;
do not reuse an earlier package receipt to claim the later source was built.
