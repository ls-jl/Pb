# Renderer Popup Departure, 2026-10-25

## Actual Baseline Failure

Raw engine `02f1a6115850...` handled native New/Select/Close through
`TabDeparture`, but renderer-created foreground tabs went directly through
`OpenURLFromTab()` to `CreateContents()`. That destroyed the opener without
before-unload confirmation and could replace it inside a Content delegate call.

The new owned fixture arms before-unload using a trusted touch, then physically
clicks a `_blank` button. Fresh Orange diagnostic8450 fails at
`Renderer popup replaced its opener without before-unload`: after eight native
dialogs and the prior UI checks, no popup dialog appears, persisted tab count
becomes2 and the retained failure screenshot visibly shows `arrived=1`. The
failed receipt stays failed/restored=true; it is not overwritten by a later pass.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/popup-departure-20261025-cn/`.
Its `baseline/` retains the old source/collector and build proof; `orange-baseline/`
retains raw native logs, screenshot and receipt. Cleanup used an owned supervisor
TERM, so that failed case is not a Home-only shutdown acceptance.

## Unified Request Ownership

- Foreground OpenURL requests now live in the tab-lifecycle module and enter
  a queued phase before the normal before-unload/unload flow. No destination
  tab or replacement WebContents is created until departure is accepted.
- The state owns one typed request, including original navigation parameters
  and its one-shot callback. Existing navigation/crash/Home cancellation drops
  it. Posted work checks source identity, document epoch and operation serial;
  stale work cannot consume or apply a newer request.
- Clearing state retires the payload after the optional is empty, permitting
  destructor re-entry independently of standard-library teardown ordering.
- Current-tab navigation keeps its original frame target. Foreground creation
  uses the new main frame, while preserving supplied POST/referrer/initiator
  parameters and the UA override. A callback that destroys/replaces the window
  cannot cause a dangling WebContents return.
- Background logical tabs still do not destroy the active document. Capacity
  remains8; restart/busy/foreign-source and unsupported dispositions are rejected.
  The production target gains no test dependency or hidden WebContents.

The existing logical-popup/no-live-opener contract is unchanged. Tests do not
promise a new JavaScript WindowProxy/opener implementation or renderer form-POST
support where Content did not supply a body to this delegate.

## Source And Local Validation

Final raw engine SHA256:
`f62aa92ff6c621a0af551165ffa4d8c9d9788fec7f4e3c37b8c5950779a9d22d`.
GPU runtime: `pen-m150-f62aa92ff6c6-4a8ef2efcc85d1dc`.
Existing patch/dependency replay, jobs6/link1 and the11061-target production
dependency gate remain. Actual Window methods and the actual state machine run
under host ASan/UBSan with explicit Content/UI/task/callback mocks: cancel,
accept, deferred replacement, metadata preservation, stale work, shutdown,
capacity, background behavior, callback destruction and payload ownership.
Those mocks are not full Chromium or hardware sanitizer acceptance.

Chromium's compile checks required out-of-line state construction/destruction;
the new `.cc` is explicitly registered in GN and the source overlay. Initial
compile/mapping failures remain archived. No compiler check is disabled.

Adding that local source changed the pinned GN hash. The old license profile
correctly refuses it; the new `engine-metadata-d309-tab-navigation.json` changes
only that reviewed source fingerprint. Tests preserve all counterpart, route,
original notice and resource-scope requirements. A fresh audit binds274
components/282 original notice files.84 AArch64 runtime ELFs and their dependency
closure pass GLIBC2.36/GLIBCXX3.4.29 checks. Full `npm test` and `npm run check`
pass with existing optional-tool/Node/native-module warnings.

Compared with02f, payload differences are the engine, its notice manifest and
the added reviewed metadata profile. Mali binary/EULA, official MPP libraries,
platform, GPU scope, memory policy and media configuration are byte-identical.

## Device Results And Boundaries

The same requested-off diagnostic AMR passes on Orange `MEB0400008900794` and
Y02 `MEA2300009007113`, using each device's own geometry/touch configuration:

- Native/90/180/270 each pass12 tab/departure checks, including popup cancel and
  accept, plus inactive-opener cleanup without replacing the active document.
- Only one page target survives. The last mode triggers Home with a renderer
  popup confirmation pending: saved logical IDs/active selection stay unchanged,
  the request is cancelled,
  native exit is `host_stop/143/orderly`, and no agent stop signal is recorded.
- The collector binds its own readers/fixtures and checks them again at success.
  Each mode removes only its own extra logical tab before the next rotation.

That is48 checks per device/96 total. Native,90,180,270 all retain actual
`renderer=cpu` Weston evidence; these are not GPU performance results. Both
receipts are restored=true, with original MiniApp2000/birth1295 and216/birth89,
unchanged known boots, taint0, no browser/MPP/PCM/owned DRM resources or forwards,
and foreign `penchat-lvgl` preserved. Y02 was normally woken by the verified60ms
rk805 helper; it is removed and no sysfs/persistent display setting is changed.
Three packages' archive-verified expanded runtime/native copies are pruned,
1808123414 logical bytes; source, SDK, canonical runtimes, AMRs and evidence remain.

Y07 remains offline; no new GPU hardware acceptance is
claimed. The ordinary GPU candidate has no CDP, capture endpoint, forced lifetime,
test URL or WPE import, but is not installed/promoted by these CPU diagnostics.
Optical tearing, performance, media/IME and wider popup/OOPIF behavior retain
their separate gates. The full adaptation goal remains active; WPE8449 and user
data are unchanged. Development delivery is not public legal/security approval,
nor a categorical restriction on the pinned conditionally redistributable Mali.

| Evidence | SHA256 |
| --- | --- |
| Baseline failed/restored receipt | `922c1e394692f906e3877bb11691f19be180abb071cd51a952e74a012fb435fd` |
| Orange four-direction receipt | `809868190cc9621ffafc263950cd77a0ff7009cb2914f06cb742ba84c3d2ce2a` |
| Y02 four-direction receipt | `8e3d4ba04f49576efe0397c8004447f8520e7ea04b13a5ce121fec8a4e57f623` |
| Full npm test | `b77cb23c38cabb2bcaf8f8d2e8ae0355616e71cea0eff99db5d7914d8b82474c` |
| Diagnostic AMR | `e6c269f817ae7c618bae04abc0acebb6899db7718e6ab25b16384c1ea595cf96` |
| Ordinary GPU AMR, hardware unverified | `32d52e3bd1b8839a21251c3da5091064b74aa1526a746c3d61bf3173effe6cfa` |
