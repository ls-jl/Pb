# Generic OTA And Internal UI Progress

## Scope (2026-12-02)

- Current branch: `dev`, fast-forwarded from `feat/keyboard-optimization` for this
  batch. Main and remotes are unchanged.
- Source version stays 1.1.2. A source-bound temporary 1.1.3 target will be built
  in an isolated source snapshot, tested via public `/chromium-test/`, then removed.
- Four explicit devices: Orange MEB0400008900794, Y02 MEA2300009007113,
  Y02-1 MFB0500010603813, Y07 7G12000010905426.
- ADB is for the repaired bootstrap and restoring original installations only.
  The OTA target must be discovered/downloaded by the browser and installed by Falcon.

## Completed Source Batches

- `455a448`: retain earlier page/progress and late-capability fixes.
- `8b28a06`: real Falcon API/instance/context/verifier capability; no firmware hash admission.
- `c1257ee`: native structured DOM updates, per-action tokens, native internal history;
  About second-row Update entry; scripts remain disabled.
- `1a63a94`: fresh-at-top pull state; no passive top expansion or initial landscape gap.

## Checks So Far

- 98 real UpdateController cases; native bridge, submission/result-pipe and Page coordinator checks.
- ASan/UBSan: internal page model/receiver boundaries, update UI, safe-area logic,
  capsule and 44 production toolbar lifecycle cases.
- ARM64 object checks: affected embedder units, verifier and new Blink DOM producer.
- 22 license-profile tests. Mechanical UI scan has no findings.
- Source tests alone do not certify binaries or devices. The completed package
  and device checks below are separate evidence.

## Completed Packages And OTA

- Additional device-found fixes: `adefb94` names the About row Update;
  `5090a6d` restores the release-notes label; `1e09d09` restores the ordinary
  page address after leaving the internal navigation stack, without overwriting
  an active address edit. The last fix has an actual-method ASan/UBSan regression.
- Engine, native bridge and runtime were rebuilt and admitted against the
  authoritative sources. The new Blink DOM producer was compiled for ARM64.
  Both complete ordinary packages passed source binding, dependency, licensing
  and the actual glibc 2.31 provider checks. This is not a real 2.31 firmware test.
- Both packages have native touch enabled, diagnostics/capture disabled, no test
  URL or remote-debugging endpoint, and no automatic exit deadline. The existing
  development no-sandbox marker remains unchanged.

| Artifact | SHA256 |
| --- | --- |
| Bootstrap 1.1.2 | `d6026004f251701eb738272eb9b2cc00cab2825977287b446d1c8988c0c83e8f` |
| Temporary target 1.1.3 | `6dd5223cfc716aba8a68e4dfce9d9b8465df1a3bf2d39c2ebda74d45718b3850` |

Source version remains 1.1.2. The 1.1.3 version was generated only in an isolated
source snapshot; neither archive was manually modified.

| Device | Full Public OTA | Data Retention | New First Frame | Restored Original |
| --- | --- | --- | --- | --- |
| Y02 | Passed | Passed | GPU | 1.1.1 |
| Y02-1 | Passed | Passed | GPU | 1.1.2 |
| Orange/Y01 | Passed | Passed | GPU | 1.1.2 |
| Y07 | Passed | Passed | GPU | 1.1.2 |

All four used the current application identity. ADB installed only the admitted
bootstrap and the byte-verified original recovery AMR. Each target was discovered
and downloaded from real public HTTPS `/chromium-test/`, verified by the browser,
handed off after exit 71, installed by the Falcon native bridge, read back from
registration and installed files, and reopened to a new presented session.
No target archive was pushed to a device, no local install-trial flag was used,
and no update catalog or download was supplied by the LAN fixture.

The four downloaded `package.amr` files were pulled with the isolated test data
and independently SHA256-checked against the retained target. Duplicate copies
were then retired with an index; the original recovery AMRs and data backups
remain. Earlier temporary targets were withdrawn before these acceptance runs
and are explicitly recorded as retired, not reproducible rollback artifacts.

Test profiles/tabs/bookmarks were constructed only in isolated test databases;
cookies and LocalStorage were created and reread by the actual browser using a
controlled LAN page. Reseeding was disabled before downloading each target.
The LAN page was not an update transport or installer. After each successful
update, a new renderer read the retained cookie and LocalStorage, and database
readback confirmed the Profile, two logical tabs and bookmark.

Installation traces include `prepared`, `stopping`, `submitted`, the short
callback/readback `unknown` state, `installed`, and `complete`. A short `unknown`
is not treated as success or retried submission; only actual registration,
file/ELF binding, a new first frame and the completed journal are accepted.

## Interface And Gesture Evidence

- Y02: real About second-row Update navigation; same-page check/download state
  changes remained in the internal document; native back/forward restored the
  Settings reading position; left-edge back returned through the internal stack
  without taking an extra ordinary-page history step. Device evidence found and
  then confirmed the fix for stale internal address text on returning to the page.
- Y02: new ordinary documents start without clearance even when the large
  capsule remains visible. A gesture returning from the middle to scrollY 0 did
  not reveal clearance; a separately released/new pull starting at known zero
  revealed it. These are actual static scanout captures, not drawn mockups.
- Orange: a non-scrollable page compacted the capsule after an upward gesture
  without hiding it. A cross-origin iframe (same host, different port) consumed
  scrolling `0 -> 108 -> 41` while the parent stayed at zero; no clearance opened.
  This is cross-origin coverage, not a claim of cross-site OOPIF acceptance.
- Y02-1: ordinary menu/About/Update operations and the full native installation
  path passed without a model or firmware-fingerprint installer whitelist.
- Y07: full-height internal page and actual plaintext notes rendered; ordinary
  portrait scrolling retained the expanded navigation and a stable 568x1107
  webpage viewport while scrollY changed from zero to 593.
- The 44 toolbar lifecycle cases cover cancellation, multiple contacts and late
  acknowledgements. This batch does not claim physical high-speed animation,
  input-to-display P95, all-orientation or full release performance acceptance.

## Restoration And Server Withdrawal

All original AMRs and full application data were preserved before mutation.
After restoration and settling, every original data-file hash matched, and
installed original engine/application/native-library bindings were checked.
Host PID/birth and boot ID stayed unchanged. No application-owned executable
remained; the owned overlay was disabled, module state and backlight state
matched the originals. The four private device test directories were removed.
The two LAN fixture listeners were stopped; no OTA forwarding was created.

The server-maintenance session confirmed the target directory, AMR and notes
all return GET/HEAD 404 on both sources, and neither index lists 1.1.3. Original
test 1.1.2, stable `/chromium/`, file metadata and Nginx configuration match the
original protection baseline. Final withdrawal receipt:

`/home/ls-jl/Documents/ChatGPT/土豆器配置喵/release-records/chromium-test/1.1.3-temporary-navigation-20261201T235245Z/withdrawal.json`

Private build/evidence root:
`/srv/chromium-build/chromium-pen/acceptance/native-ota-ui-20261202.DUnNWjWi`.
Authoritative device summary is `final-device-results.json`; each device's
private `state.json` includes its actual journal, release receipt, first-frame
identity and restoration evidence. These files and payloads are not committed.

## Remaining Boundaries

- This is scoped four-device OTA/UI acceptance, not a sandbox/public-release or
  actual glibc 2.31-device acceptance. No main merge, push or release was performed.
- The real catalog had one new 577-byte notes file. Host tests cover long text,
  but a maximum-size 64-version catalog is not accepted here: 64 near-8-KiB notes
  plus labels can exceed the native DOM update's 512-KiB payload ceiling. That
  aggregate-limit edge needs a separate regression and hardening; this batch
  must not be described as acceptance of every permitted catalog size.
