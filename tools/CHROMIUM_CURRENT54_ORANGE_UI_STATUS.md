# Current54 Orange CPU UI Regression

## Scope, 2026-10-24

The user makes Orange available for testing. A fresh independent app8450 runs
the54-patch engine `e2efb4d556acc20f7ec87c7079a65ed226cdde0d96de9787ae088803ede5eca8`
with JSAPI `fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
The sealed696-payload runtime remains unchanged; no engine rebuild is performed.

Orange is verified AArch64, stock5.10.160, configured960x266/direction270.
There is no `/dev/mali0`. This diagnostic explicitly sets both the launch default
and startup override to GPU OFF. Weston logs `renderer=cpu` in every direction.
It is CPU-path regression using a GPU-capable development bundle, not a blob-free
CPU release, Orange GPU acceptance or permission to retry unsafe KOs. No kernel,
boot, DT, module load/unload or system display configuration is changed.

## Actual Native Controls

The result is `verified-four-direction-native-cpu`, restored=true.

| Relative Mode | Panel | Toolbar Height | Absolute Output Rotation |
| --- | --- | ---: | ---: |
| native | 960x266 | 44 | 270 |
| rotate90 | 266x960 | 80 | 0 |
| rotate180 | 960x266 | 44 | 90 |
| rotate270 | 266x960 | 80 | 180 |

Four separate real menu-triggered sessions verify viewport, corner clicks,
two-contact failure replay, retained color markers and an isotropic circle.
Landscape settings scroll to the actual off-screen language child; portrait
uses the80px two-row toolbar and2x3 overflow grid. Both orientations physically
open History, Bookmarks, Profiles, Privacy and Settings, change dark/light theme
and English/Chinese, and verify saved preferences plus webpage language.

Portrait checks create8 logical Tabs, reject a ninth, select first/middle/last,
close active/inactive Tabs and verify Tabs/overflow mutual exclusion. Outside
menu dismissal consumes the first touch, while the next touch reaches the page.
Privacy clear is cancelled, not executed against user data. Three interrupted
menu-snap reversal bursts per direction preserve all six gesture beginnings;
the stopped menu images match exactly and webpage input remains unchanged.

These checks do not certify every Profile/setting operation, natural system IME,
media, repeated ordinary Home cycles, long runtime, heavy-page performance or
physical moving-scanline/optical quality. No camera, microphone, Douyin, paid
game, WPE import or saved user URL is used.

## Provenance And Cleanup

The first packaging attempt selects a stale JSAPI stage and is refused by the
source-provenance check before publication/device installation. The next attempt
uses the preserved matching JSAPI and passes package/runtime/ARM64 ABI checks.
Retained replay rehashes all696 payloads, the source/manifest/JSAPI binding,
collector and fixture sources, native menu logs and captured pixel validators.
Its initial exact circle-span equality is rejected; the final reader recomputes
pixels with the original live validator's unchanged two-pixel tolerance. No
hardware rerun or acceptance-threshold relaxation occurs.

Evidence is retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/current54-orange-20261024-bs/`.
Logs and the replay controller remain under `/srv/wpe-build/chromium-pen/`.

| Artifact | SHA256 |
| --- | --- |
| Independent AMR | `6c6cf6151de07155db25a1738cdbf33b80fd79e7776c9bc355be27d833a3346b` |
| Completed device receipt | `5d419d3e9d346c93cb235e1dd0f3af454ab59f3941a54bed270083332a321440` |
| Retained replay | `560e4ba81cb3db21d46a173e21498ee09e6e4e6ef3ad023f2668cfe0ce1aca2f` |
| Independent final two-device check | `1f6d229f027a326fe49fbcdc7a17b241a2cc36aa75afeafbbee1ec3de6054807` |
| Byte-verified staging cleanup | `232ff667c18a9c69ba42e734a215d2adbd10e368b2eff1eb3e8e5b3fdfeb6f2d` |

The normal MiniApp switch hides unrelated PenChat; its original PID3057/birth
8939900 remains after testing, without a kill or foreign-plane operation.
Orange MiniApp2000/birth1295, boot identity, taint0 and crash counter1 are
unchanged. Y07 MiniApp273/birth89 and its original boot/taint/absent crash counter
also remain. Owned browser/Weston/fixture/probes/forwards and app8450 are gone;
only MiniApp owns the remaining active plane. Both capture paths are idle/MIC
OFF, Y07 GPU is suspended, and both module sets are unchanged. WPE8449 and all
user data are preserved.

Verified cleanup removes602572098B of duplicate expanded package/native staging,
retaining the sealed AMR, runtime, source, SDK and rollback. The20GiB root reserve
holds. The previously frozen full host regression/check pass; this batch adds
only diagnostic evidence/documentation. Full adaptation and Orange GPU remain
open under their existing hardware, safety, performance and public-release gates.
