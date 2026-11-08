# Current53 Orange WPE Metadata Migration

Historical evidence only: WPE data import is retired from standalone Chromium
as of 2026-10-31. The original source/artifact hashes and results below are
unchanged; they do not certify the cleaned standalone tree or describe a current
user workflow. See [source boundaries](REPOSITORY_SNAPSHOT.md).

## Scope, 2026-10-24

This is a fresh integrated migration check on the currently connected Orange
ARM64 pen, not reuse of the older18-patch import result. Production source is
unchanged: engine53 `d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`,
runtime `pen-m150-d0872365bfb8-fba76b0262865ab9`, JSAPI
`fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
Only the independent test app8450 imports WPE metadata into its own database.
WPE8449, Cookie/site data and the original database/WAL remain untouched.

The GPU-capable development bundle explicitly requests GPU OFF, including a
diagnostic startup override so imported preferences cannot load a driver.
This is CPU-path integration, not a blob-free CPU distribution, Orange GPU or
ordinary/public-security acceptance. No KO or kernel/boot/DT change is attempted;
the known-unsafe Orange GPU module is not retried. No camera, microphone, video,
Douyin or paid cloud game is used.

## Storage Precondition And Failed Attempt

Orange initially has only928576KiB free. Two known old standalone Content Shell
ELFs are retired from `chromium-memory-a69cf83fbfcc` and
`chromium-memory-ba3117840e93` only after matching SHA256 to their complete
retained host runtimes and checking no process executable/maps reference them.
Exactly368973360 logical bytes are removed. Other runtime files, manifests,
all Profiles/user data and host originals remain. Device free space rises to
1288904KiB before installation. This is not a broad cache/data deletion.

The first retirement controller fails at a host API argument check before any
device command; the corrected controller uses checked explicit-serial RPC.
The first migration case `current53-orange-migration-20261024-bk1` then finds
the shared diagnostic CDP port already owned by the concurrent Y07 case. It
fails before starting a browser, cleans its owned test installation, restores
host identity and preserves source DB/WAL hashes. That failure remains failed.
Only after Y07 completes safely and removes its forwarding is a new independent
`...-bk2` case launched. Future trials using this fixed observer port must be
serialized; do not remove another device's forwarding or relabel the failure.

## Actual Import And Reentry

`current53-orange-migration-20261024-bk2` completes with
`verified-native-cpu-lifecycle`, restored=true.

- Both physical Tabs-menu checks show8 tabs, active logical ID36 and DEFAULT
  Profile1. Tabs order/IDs, inactive URLs/titles/navigation and active prior
  back stack are audited against the source, not inferred from button counts.
- Both post-Home audits retain737 original history rows and14 Profile settings.
  Source has one Profile and zero bookmarks; this case does not exercise
  nonempty bookmark or multi-Profile migration.
- Only round0 passes the WPE import argument. Round1 restores the independent
  Chromium database, without reimport. The test uses an explicit loopback page
  instead of visiting a user's saved URL.
- Each round has one Browser/active Renderer plus normal Zygote/GPU-service/
  utility roles. A process named GPU is not evidence of GPU acceleration.
- SQLite source main DB and WAL SHA256 match before and after both attempts:
  `61300c3a1c40bed23c1dbef18fd500afab71e8c17cad509bb8ed45e0fa21f49c`
  and `4cb477a8b1e6bb1f7d55165ef33f2e730202513e9dd0bb3032ab501c2f2b0c3c`.

Original settings are audited as stored values; actual behavior of every imported
setting, Cookie conversion, arbitrary upgrade/failure recovery, other Profiles,
GPU and four-direction import are not supplied by this two-round case.

## Bound Artifacts And Cleanup

The canonical AMR and source-binding files are retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/current53-orange-migration-20261024-bk/`.
Receipts/logs are under `/srv/wpe-build/chromium-pen/diagnostics/` and `logs/`.

| Artifact | SHA256 |
| --- | --- |
| Sealed AMR | `562a01236c3daf2cfc26ac1d373d3640d2682848041885cb64d4f88c09ec3e3d` |
| Two duplicate ELF retirement receipt | `d787fad618cb4820e6c880d9cfd419d9bb94b0022b583da682820e77df96d456` |
| Failed `...-bk1/receipt.json` | `169a22fd6992fe8ffcf1c5e545e188427c689a2941bf3b26287ec8276280d851` |
| Completed `...-bk2/receipt.json` | `88e326f9de52dfaaa6a67946c965572bfedabd867720a0d5588a5296fe13edcd` |
| Final dual-SKU resource check | `509cb12ae69842f492d60d7d73b5fd100ce5ec292d9950a41236455dadfbbb16` |

Packaging verifies source/runtime manifest, ARM64 ABI and required dependencies;
its only configuration differences are the isolated import/CPU/local-fixture
options. Existing complete host regression also passes. No engine or native
binary is rebuilt. Byte-verified staging pruning removes602571818 logical
bytes; the duplicate tmpfs AMR is removed after comparison with its canonical
archive. Runtime, rollback packages, SDK and source remain; root free space
stays above20GiB.

Final checks show original Orange boot
`8dd91409-c40a-4cb9-93af-befdf8c4ea16`, MiniApp2000/birth1295, taint0 and
unrelated PenChat3897/birth3296354 preserved. Test slot8450 is absent; owned
browser/supervisor/Weston/fixture/forwarding/module resources are gone and
plane75 is disabled. MiniApp primary remains active. Y07's separate completed
media case also restores its original host and stock GPU suspended state.
The full adaptation goal remains active; WPE remains available and unchanged.
