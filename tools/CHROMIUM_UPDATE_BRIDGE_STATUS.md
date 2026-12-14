<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Native Falcon Update Bridge

Current source, 2026-12-02. Chromium's in-process package-manager backend is
independent of the legacy CLI/memfd helper and its empty qualification cohorts.
Native capability resolves the loaded Falcon package-manager symbols and checks
its instance, current application context and the bundled verifier. No firmware
hash or model name admits or denies installation. The two-pair acceptance below
records the earlier implementation only. PenChat evidence establishes
the original SDK invocation and Page reopen mechanism; Chromium's cleanup,
installed module and recovery evidence is independent.

## Settings and late capability fix (source-only)

Updates now has its own Settings entry instead of being embedded in About.
Progress and diagnostics text updates preserve the current internal document,
scroll position and action tokens; they do not reload it every second. Labels
are changed through a top-frame, route/nonce-bound native DOM interface, without
enabling scripts or adding network access to internal pages. Updates arriving
while the document loads are coalesced and applied after loading.

Native capability status republishes its settled result for the current browser
session and retries failed probes at most once per ten seconds. The browser can
refresh that capability without restarting or downloading again; a pending
initial result has a bounded fifteen-second background retry window. A retained
verified package has an explicit Install action, which re-runs archive and
session binding checks before the existing save/exit/native-install handoff.
The resource-release checks remain unchanged; firmware-pair admission has since
been replaced by the actual-interface capability check described above.

Focused checks: 98 real UpdateController cases; update UI, internal presentation
and native bridge tests (ASan/UBSan with explicit platform boundaries); native
Page coordinator; ARM64 object code generation for affected embedder units;
host C++11 native bridge syntax. These are not new AMR/device OTA acceptance.
The new source profile is `engine-metadata-d309-internal-update.json`; the old
keyboard profile and packaged artifacts remain unchanged. No version bump,
package, device installation or publication was performed for these fixes.

## Ownership and persistence

The actual native UpdateController verifies the AMR and always retains a
`verified.v1.json` receipt for ordinary runtime downloads, including download-only
UI. User confirmation creates an operation UUID. The exception-free browser
passes its private preparation request to the source-built `pen-update-verify`
tool. That tool reuses the production archive verifier, binds target/current,
SHA-256/size, launch contract, engine/application/JSAPI-build hashes, session,
generation and supervisor PID/birth, then atomically moves the candidate into
`updates/operations/<uuid>/package.amr` and publishes the active operation.

`bridge.lock` serializes writers. Directories are owned 0700, records/packages
0600; the operation's copied verifier is 0700. Identity fields are immutable.
State transitions are durable and checked: prepared -> stopping -> accepted ->
submitted -> unknown/installed -> complete, with pre-submission cancellation or
failure. A Home decision can only clear reopen; accepted/submitted/unknown jobs
cannot be replayed. A failed SDK callback becomes a retryable failure only after
the original installed build is independently confirmed intact. Unknown outcomes
remain pending. No package or browser data is removed to make a failure succeed.
An uncommitted private `.new` record left by a killed writer is discarded under
the journal lock; its contents never promote the committed state. Unsafe temporary
files still fail closed. Home also writes a session cancellation tombstone before
the supervisor leaves, including when long archive verification has not yet
published an operation. Publication checks that tombstone under the same lock.

The browser uses the existing session-save and storage barrier before exit 71.
Only a matching operation plus normal exit and complete browser/Weston/GPU,
planes/modules/capture/IPC release allows the supervisor's bound release receipt.
The compositor writes a private, one-shot plane-release acknowledgement only
after successful blocking teardown, with the same session/generation and its own
PID. Missing or stale plane acknowledgement refuses installation even after all
processes have exited.
The Falcon parent confirms that the supervisor is absent and checks the receipt
before a submission; it reaps a waitable child itself. The measured Y02 host
ignores SIGCHLD, so kernel auto-reaping is expected and is not release evidence.
An exit code or `stopBrowser() == true` is never release evidence. Home suppresses
handoff; unrelated exits 72..76 preserve their meanings.

## Host API and installed result

The Promise API `browserPlayer.updateInstall({action, operation})` accepts no app
ID, filesystem path or release flags. Actions are status, prepare, submit,
cancel, unknown, reconcile, reopen, explicit foreground open, and ack. Native
identity and paths come from the Falcon application context. Blocking work runs
on background workers; only the SDK package-manager call and application reopen
execute on the host JS thread. Worker/callback ownership does not borrow Page
objects. A library pin keeps callbacks executable through Page destruction.
SDK actions use a weak-owner JS Handler task. `JQAsyncInfo.postJSThread()` is not
used for deferred installation: that SDK helper automatically resolves the
Promise when its dispatch callback returns, before the package-manager callback.
The install Promise instead stays pending until its actual callback or the
Page's 120-second reconciliation timeout. Callback persistence unlocks the
journal before notifying JavaScript, including a synchronous SDK callback.
The SDK manifest reader accepts bounded metadata up to 4 MiB: actual installed
manifests include icon data and exceed 64 KiB. Files must be regular, symlinks
are rejected, and malformed/oversize JSON fails closed.

Verifier completion uses a fresh anonymous pipe, a native random nonce, child
PID, result code and exact EOF frame. Successful process exit alone is not a
verification result, and ECHILD alone is not a verification failure: MiniApp's
ignored-SIGCHLD policy can remove the exit status. The parent also confirms the
child has gone and guards any cleanup by its captured birth identity. The host
signal disposition is never changed. Diagnostic packages may retain the bounded
software fingerprint in the private `.browser-update-capability` file; this is
not an installation or resource-release ticket.

Before submission, the private copied verifier checks the same immutable
operation package again. Accepted is fsynced before invoking the loaded Falcon
package manager. Callback/timeout does not assert success: the Page reads
`pm.getPackageInfo`, and the native verifier independently checks the fixed
registry, exact app/version, application/contract/JSAPI-build metadata and actual
installed engine hash. Reopen requires that result plus foreground authority.
The actual installed JSAPI must match the candidate's code/data/symbol identity
under the measured Falcon SONAME/RUNPATH ELF transformation. Application metadata
alone does not establish a new native module. Each Page retains its construction
initial native status version in memory because the SDK may remove the old
workspace before callback. Manifest/file work runs on the background worker.
Home suppresses automatic reopen; a new explicit foreground open can request it.
Before Page polling knows a UUID, Home can cancel only its native-checked current
session. The journal also checks the native stop token during preparation and
before submission, closing the exit/poll/Home race. A stale session cannot cancel
a newer one. A bad supervisor exit or observed PID reuse durably ends the old
operation, rather than becoming eligible after that PID disappears.
The new Page restores the saved browser session and acknowledges only after
presented browser readiness. Unsupported firmware retains download-only UI.

## Download behavior

Two DNS-provided nodes at most; eight HTTP tasks per node, twelve total. A full
pool dispatches nothing until a task releases its slot. Normal startup retains
the one-task ramp, validated strong entity identity and two low-bandwidth windows
before adding the second node. Diagnostic full-ramp trials obey the same hard
caps; `--update-connections 8|12` selects the TOTAL limit. UI says concurrent
download tasks, not threads/connections. Cancel/Home drains writers and retains
durable chunks; changed entity identity invalidates them. Test-channel root-relative
links use the actual origin rather than a fixed directory-name length.

## Focused checks and device receipt scope

`npm run test:updates`, `node scripts/test_update_install.mjs`,
`python3 chromium/tests/test_update_bridge.py`, and the relevant lifecycle,
supervisor, engine-build and real ARM64 syntax/codegen checks cover the source
boundaries. Host adapters do not certify actual Falcon ABI/loader behavior.

`--diagnostics --update-install-trial <target>` is an explicit current-source
test-package input. It uses only the app-owned `updates/trial/candidate.amr`,
executes the real verifier/handoff and never fabricates a catalog or receipt.
Target packages must have ordinary startup settings. Temporary version changes
belong only in an isolated source/packaging snapshot, with its own launch binding.
`chromium/tests/update_bridge_device_trial.py` admits both snapshots before device
mutation, backs up the original app data, uses a private LAN storage fixture and
physical launcher/consent actions, then checks the native journal, newly presented
engine, installed JSAPI mapping and restored cookies/localStorage. It restores the
original AMR/data, power and owned resources in `finally`; failed restoration is
always a failed result. Firmware without `adb reverse` needs no transport changes.

## Device acceptance and limits

The isolated diagnostic old package and ordinary target are temporary
`1.1.1 -> 1.1.2` builds for AppId `8001237796221269`. Each has its own complete
source snapshot, AMR SHA-256 and source-bound launch receipt. Repository version
stays `1.1.1`; no update directory upload, release, commit or push is performed.
The engine/native sources are common to both temporary versions; fresh target
processes, slot paths, actual engine hashes and newly mapped installed JSAPI
establish new loading, not a claim that the engine's code changed between them.

Private evidence root:
`/srv/chromium-build/chromium-pen/acceptance/update-bridge-20261130`.
Completed evidence may be preserved on the separate home filesystem through
stable links; `moved-evidence.json` records rehashed moves. No device logs,
AMRs, ELF payloads, credentials or user-data backups belong in Git.

| Device | Actual acceptance | Evidence directory |
| --- | --- | --- |
| Y02 `MEA2300009007113` | Final admission build: ordinary target publishes native install capability, full automatic chain and original engine/JSAPI/entry/data restoration | `y02-final-admission/result.json` |
| Y07 `7G12000010905426` | Same final admission and restoration checks | `y07-final-admission/result.json` |
| Y02 `MEA2300009007113` | Automatic install, exact target/build readback, native reopen, fresh GPU browser, JSAPI mapping, restored cookies/localStorage and final completion | `y02-trial-12/result.json` |
| Y07 `7G12000010905426` | Same complete automatic chain | `y07-trial-3/result.json` |
| Y02 | Identity-bound browser frozen during real preparation: no PM handoff, then Home cancellation and owned cleanup | `y02-stop-failure-1/result.json` |
| Y07 | Same stop-failure guard | `y07-stop-failure-1/result.json` |
| Y02 | Home after native acceptance: no background reopen; explicit foreground reconciliation and restored session | `y02-home-submitted-1/result.json` |
| Y07 | Same hidden-result recovery | `y07-home-submitted-1/result.json` |

The fault runs derive a CRC-bad manifest payload from the source-admitted target
and execute the real production validator. Rejection removes the bad candidate,
publishes no operation and calls no installer. Stop-failure runs pause only the
measured owned browser PID/birth; they create no release ticket. Submitted-Home
runs keep the real SDK transaction and its result for foreground reconciliation.
Duplicate submission, concurrent writers, old identity, write/crash recovery and
late callback rejection are additionally exercised by the actual native
transaction/journal host fixtures with explicit SDK boundaries.

Every completed run restores the original AMR and exact original data, checks
the MiniApp PID/start time and boot ID, confirms owned processes/verifiers,
overlay plane and modules are released, and restores display power. Failed
intermediate trials remain failed evidence. `y07-trial-2` required a recorded
manual launcher action while diagnosing asynchronous Page close; it is not
counted as an automatic-chain pass. The ordinary-admission switch was rebuilt
and independently passed on both final-admission runs after these backend gates.
The final runs additionally compare restored engine/entry/metadata hashes and
the actual restored JSAPI's measured ELF transformation. This is native-update
acceptance for the two pinned firmware pairs, not a public-release, sandbox,
cross-model GPU, media, gameplay or firmware-upgrade qualification.
