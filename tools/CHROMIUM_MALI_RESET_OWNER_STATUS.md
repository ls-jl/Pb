# Reset Cohort Native Ownership And Browser Follow-up

2026-10-28, parent `e59d8d2`. This continues the complete GPU-primary Chromium
goal; it does not promote a component probe to complete browser or public release
acceptance. The matching preferred-source cohort is documented in
[the source/rebuild report](CHROMIUM_MALI_RESET_COHORT_STATUS.md).

## Admission And Source Binding

- The native stock profile now pins the independently rebuilt reset-retired
  `bifrost_kbase`, composite devfreq power helper and unchanged platform factory.
  Existing board/active-boot SHA256, ownership, taint and platform-shape checks
  remain. Equal `uname` strings still do not authorize other firmware.
- Host assembly requires explicit `--stock-gpu-link`, `--stock-gpu-helper` and
  `--stock-gpu-source SOURCE_KIT`. It checks receipt pairing, unchanged inputs,
  actual ELF metadata/note/content, complete source inventory/upstream snapshot,
  and the pinned source archive. No receipt is edited to declare approval.
- The packaged `share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json` is pinned in
  the native worker as well. Before module admission it opens directories and
  the regular file without following links, rejects writable foreign payloads,
  hashes the held FD with a size bound and checks stable file identity.
- The source archive remains a separately retained delivery artifact, not an
  extra253MB embedded in every AMR. Its hash is bound in runtime metadata and
  the profile. This reference is not itself a public source download service.
- Y07's already-present Mali node bypasses owned-module admission; no stock
  module is replaced, staged or removed on that device.

## Component Evidence

Evidence directories under `/srv/wpe-build/chromium-pen/logs/`:

| Explicit device | Receipt directory | Observed result |
| --- | --- | --- |
| Orange `MEB0400008900794` | `native-reset-owner-orange-20261028-a` | Marker-absent refusal, then three-module load, actual Mali-G52 EGL/GLES/linear DMA-BUF probe and reverse-order removal pass. |
| Y02 `MEA2300009007113` | `native-reset-owner-y02-20261028-a` | Same owned-module path passes, borrowing/returning the existing unbound platform device. |
| Y07 `7G12000010905426` | `native-reset-owner-y07-20261028-a` | Existing system driver is borrowed for the actual probe and left untouched. |

All three receipts report `component-passed`, `restored=true`, matched native
terminal resource-return ACKs and unchanged MiniApp/boot identity. Module list,
Mali node, platform identity/override and measured shared-rail user count return
to baseline. Orange gains the expected out-of-tree taint4096; no new kernel/GPU
fault is recorded. These short normal-return cases do not exercise fatal reset,
bound-driver physical suspend or endurance.

## Build And Browser Artifact

The isolated owner build is
`/srv/wpe-build/chromium-pen/native-gpu-owner/owner-i9465qng`; ARM64 ABI checking
passes. The two related host suites pass46 tests including actual native
ASan/UBSan methods. New tests first fail against the missing source guard, then
cover missing/changed manifests, symlinks, writable files, FIFO and size bounds.

New runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-ba427e50255eaf96`.
Its88 ELF dependency checks, patch/overlay replay and native source binding pass.
The unchanged browser engine and supervisor are reused only after input checks;
there is no new Ninja build and no production `run.sh`.

AMR: `packages/miniapp-wyizohh3/8001779591038450.1_0_0.amr` under that build root.
SHA256: `51187191523ded1d8b0e9f1e31bbe6bcf568d4cdfc6bb68c990efc61fc181a82`.
Default JSAPI staging is correctly rejected as stale; the explicit existing
`stage/jsapi-stock-mali-browser-20261028` build passes current provenance/ABI
checks. No old manifest is rewritten to bless the stale default.

The first Orange browser harness invocation supplies the parent fixture
directory instead of `tests/fixtures`. It fails before app installation and
reports restored resources; this failed receipt remains `native-reset-browser-
orange-20261028-a`. The corrected invocation uses a new evidence directory.
Final browser results are recorded below only after terminal cleanup.

## Actual Browser Results

Both explicit-serial receipts below finish with
`outcome=verified-four-direction-native-gpu`, `restored=true`,
`module_guard_verified=true`, no remaining owned modules, the loopback server
stopped and the fresh8450 test application removed:

| Device | Evidence directory under the log root | First presented/ready observation per native/90/180/270 |
| --- | --- | --- |
| Orange | `native-reset-browser-orange-20261028-b` | 3.138 / 2.856 / 3.127 / 2.438 seconds |
| Y02 | `native-reset-browser-y02-20261028-a` | 2.588 / 3.296 / 3.218 / 2.941 seconds |

These instrumented readiness observations are not three-run performance or
cold-start acceptance. In each direction the actual browser reports advancing
WebGL frames with `ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`. The GPU compositor and
raster path remain enabled. Two consistent map censuses verify Mali is limited
to GPU/Weston, absent from Browser/Renderer/Zygote/utility and the native owner.

Retained DRM captures verify all four colored corner markers and equal circle
axes. Trusted corner clicks and failed two-finger candidate replay reach the
page. Real overflow selection performs the72 rotation restart; four owned ready
journals bind the current module/note hashes. A final native restart followed by
cleanup yields a matching complete/released ACK. No new kernel fault appears;
DT status, platform identity/override and shared-rail count equal their baseline.
MiniApp remains alive without suspension or identity change.

`npm test` completes the repository suite, including native ASan/UBSan checks;
optional archive/board cases retain their explicit skips. `npm run check` exits0
with the existing optional cnpm recommendation. Neither result proves untested
hardware fault paths. Build storage still has approximately23GiB free; no
rollback/source archive or cache is deleted in this batch.

## Remaining Scope

The results above cover only this cohort's normal browser lifecycle on the two
measured stock targets. Full fatal recovery, bound-driver sleep, long
performance/media and second-backend coverage remain required. Existing Y07
test-app/data occupancy must not be overwritten. WPE rollback, user profiles and site data remain
untouched. Development no-sandbox and public-license gates remain unaccepted.
