# Pb 1.1.3 Keyboard And Selection Menu

## Implementation

- Classify strip-shaped panels by geometry, not product names. An unset
  landscape-in-portrait preference follows the panel class; explicit `0` and
  `1` remain authoritative. Wide-panel keyboard behavior is unchanged.
- Resolve the class from the native window bounds before the contents view has
  completed its first layout. Switching the preference can change docked/full
  presentation instead of being ignored by an already docked keyboard.
- Remove narrow-portrait side gutters without consuming the configured system
  edge reservation. Preserve the bottom control safety margin.
- Patch 0860 expands the native selection menu in its existing Widget. It does
  not close the bubble and enter a second nested context-menu loop.
- Keyboard activation ignores a contact only when its press hits the visible
  native menu. Its terminal remains owned after the menu closes. A tap outside
  the menu can still select another native input target.

The engine remains JIT/Wasm/site-isolated and retains the current GPU, media,
memory and refresh policies. No system image, kernel or device tree is changed.

## Artifact And Device Evidence

Private evidence root:
`/srv/Pb-build/Pb/builds/release-1.1.3-20261203.HWI07b`.

Normal AMR SHA256:
`a76a5d3eb4039b33431922cf1e980fe26bca7c8224c406291da4daa799fa78fc`.

The normal and private diagnostic packages share the same engine. Only the
private test package has a bounded CDP/capture session and isolated test data.
Neither diagnostic payload nor private device evidence is a publication input.

| Check | Ordinary Y02 | Y07 |
| --- | --- | --- |
| Four orientations, native input and key-center targets | Passed | Passed |
| Explicit CPU and GPU startup | Passed | Passed |
| Strip portrait default / explicit portrait override | Passed | Wide behavior retained |
| 26-key and nine-key Chinese, English and shift | Passed | Passed |
| Emoji insert and whole-sequence delete | Passed | Passed |
| Repeated native selection/copy/paste | 10 rounds passed | 10 rounds passed |
| Menu commands do not add webpage DOWN events | Passed | Passed |
| Outside-menu input retarget | Passed | Passed |
| Local H.264 and receive-side MPP device/player evidence | Passed | Passed |
| Local WebRTC H.264 video, audio packets and DataChannel | Passed | Passed |
| Normal package: periodic table, launcher, real GPU first frame | Passed | Passed |
| Scoped Mali maps, own module/plane/process return | Passed | Passed |
| Existing logical data/history retained | Passed; one startup visit appended | Passed; one startup visit appended |

Both devices retain the normal 1.1.3 package. The original cold backups and
rollback AMR remain available. Test profiles, helpers, servers, forwarding and
application swap are removed; MiniApp identity and boot remain unchanged.
Installed JSAPI code/data/symbols are checked through the measured Falcon
SONAME/RUNPATH rewrite, rather than pretending installed bytes are identical.

## Source Regression

Engine build, 88-patch replay, production dependency graph, AArch64 and real
glibc 2.31 symbol providers pass. The configured repository command list is
complete as fail-fast segments bound to the unchanged production source inputs.
This is not reported as a successful single `npm test` invocation.

Earlier failures are preserved. They exposed outdated test boundaries for
document-start state, extension cancellation, the browser launcher page,
inherited output-root configuration, generated Weston feedback and explicitly
presented input fixtures. Assertions are retained or strengthened; production
admission and release gates are not relaxed. The final coverage record is
`split-regression-coverage.json` in the private evidence root.

Current state: device, targeted sanitizer and all configured source-check
commands passed. Optional checks skipped by their existing source prerequisites
remain recorded as skipped, not hardware acceptance.

Public development-test publication completed on both origins on 2026-12-03:
`https://cdn.ls-jl.cn/chromium-test/1.1.3/`.
The exact GPU source archive was published first. Both origins pass full-byte
SHA256, HTTPS, matching strong ETag and first/middle/end Range checks. Existing
1.1.2 and formal-channel hashes/metadata remain unchanged. No AMR rewriting,
main merge, Git push or Git release is performed.

The separate server receipt is
`/home/ls-jl/Documents/ChatGPT/土豆器配置喵/release-records/chromium-test/1.1.3-public-pb-20261203T084236Z/publication.json`.
Only AMR, notes, source index and their checksum files are in the test version
directory. Private device QA and diagnostic archives are not publication inputs.

## Delivery Limits

- Orange and Y02-1 are outside this batch's explicitly approved device scope.
- These devices do not certify real glibc 2.31 firmware or 64 KiB GPU support.
- Menu query roundtrips are not input-to-photon measurements, and bounded copy
  tests do not establish that every possible website stall is eliminated.
- Physical speaker audibility, microphone/camera quality and full game
  performance are not re-certified by these tests.
- Development root/no-sandbox and unpromoted formal-release markers remain
  intact. The formal public archive policy does not pass. The requested
  publication is the explicitly accepted development test channel only.
- GPU source kit SHA256 is
  `5de13b4a842d132fd2a1ab32ab6f2f52cb466213eaed6df2c4738a7489309281`.
  Its three module hashes match this AMR; allocator preferred sources and
  notices are already embedded in the AMR. `source-index.json` binds the actual
  artifacts without editing an old source manifest or claiming legal approval.
