# Native Capture Permission Notifications, 2026-10-25

## Defect And Repair

The previous `CapturePermissions` grants/revokes document leases and stops
capture, but inherits Content's no-op subscription hook. Existing
`navigator.permissions.query()` objects therefore receive no delegate-driven
status notification. A negative control executes the old actual `Complete()`
and current-document result methods: the grant succeeds while the subscribed
listener receives no `GRANTED`; its assertion failure is preserved.

The delegate now initializes each subscription from Content's real controller,
then coalesces grant/revocation changes into one UI task. Results include
Content's permissions-policy, document lifecycle and requested device checks,
not just the native grant bit. Missing frames or changed requester origins
cannot receive a different document's grant. No new permission is granted by
the notification path, and workers remain denied.

Notification delivery snapshots subscription IDs, not pointers/iterators. It
rechecks registration and current status before each callback; a listener may
unsubscribe itself/peers, revoke again or destroy the context. Weak ownership
drops queued work after destruction. Duplicate unchanged results are suppressed.

Capture host-authority restoration also schedules a refresh from the existing
`CaptureSessions::Admit()`/`Tick()` transitions. Returning from the system control
center must restore the permission query to `prompt`, not leave an obsolete
`denied` result or resurrect the old capture grant. No new polling loop, driver,
media protocol, GPU/memory setting or JSAPI is introduced.

## Build And Component Evidence

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/permission-subscriptions-20261025-co/`.

- The real delegate method bodies and production `CaptureGrant` run under
  host ASan/UBSan. Content frames/controllers, the task queue and observer IPC
  are explicit mocks. Cases cover masks, unrelated documents/workers, native
  grant/revoke, policy/device denial, coalescing, requester replacement,
  foreground restoration, unsubscribe/revoke re-entry and context destruction.
- The audio fixture observes one real Permissions API subscription, retains
  at most16 status events and never polls or manufactures permission changes.
  Its Node fixture test checks that it cannot start capture from synthetic input.
- Final ARM64 engine SHA256 is
  `c62cd6a0b6f2a00471906c8c219a404d2496477f80a4190da1c92a1619576d98`.
  Runtime is `pen-m150-c62cd6a0b6f2-6e653af2089f4965`; jobs6/link1 and the
  11061-target no-test-dependency gate remain. The reviewed GN metadata profile
  is unchanged; fresh notices bind274 components/282 original notice files.
- Runtime ABI/dependency checks pass for84 AArch64 ELFs at
  GLIBC2.36/GLIBCXX3.4.29. Compared with the precedingf62 runtime, only the engine
  and engine notice manifest differ. Mali binary/original license, MPP,
  platform, GPU scope, memory and capture-policy payloads remain identical.
- Full `npm test` and `npm run check` pass. The check keeps the existing optional
  cnpm recommendation/Node warning; the host sanitizer result is not a full
  instrumented Chromium or GPU hardware run.
- The first assembly attempt correctly refuses the shared output while the
  notice audit owns its lock. It remains recorded; assembly is retried only
  after that process exits. The earlierf9 intermediate is not deployed.

## Orange Hardware Result

`orange-audio/receipt.json` is `verified-native-cpu-lifecycle`, restored=true.
This is one native-direction Orange case, not GPU or a four-direction matrix.
Sources are discovered by the production `system-ask` path; the actor writes
no diagnostic source override or mixer setting.

Physical Deny leaves the microphone closed and permission `prompt`. Physical
Allow yields actual48kHz/two-channel PDM callbacks and a webpage `granted` event.
Native Stop ends the source, closes PCM, clears the native route journal,
restores `MIC OFF` and delivers `prompt`; retained events are exactly
`[granted,prompt]`. The real control-center round trip stops capture and the
page observes `prompt` after foreground restoration. An identity-checked owned
AudioService loss releases the source/route. A fresh final document captures
again before registered Home alone produces `host_stop/143/orderly` in0.653s.

No audio is recorded, monitored or transmitted. Callback/RMS statistics are not
microphone quality or independent audio-observer acceptance. Source/reader
fingerprints are checked unchanged at success. Original MiniApp2000/birth1295,
boot and taint0 remain; owned processes/PCM/MPP and forwarding are released.
Foreign applications, WPE8449, user stores and modules are untouched.

Y02 is checked read-only after the trial; Y07 is offline with its separately
documented older post-fault cleanup pending. Neither gets new capture/GPU
acceptance from Orange's result. GPU performance, long runs, broader OOPIF/
camera permission scenarios and public-release/security obligations remain open.

The later [cross-document follow-up](CHROMIUM_FRAME_PERMISSION_ISOLATION_STATUS.md)
adds a same-engine measured Orange CPU subset: independent microphone/camera
observer events in real OOPIFs across four directions, active rotation and a
separate active-two-source Home. It does not certify every combination above.

## Artifacts And Cleanup

| Artifact | SHA256 |
| --- | --- |
| Orange receipt | `d89e70118839c45579c3b1ae4edf870c60638b4a46e82ab50a95d9fcdbfeecdb` |
| Full npm test | `7a89f04ce142ba2875d90e149b22a538ef657566b7743e8b0dc34a3b6609a366` |
| Diagnostic AMR, tested requested-off | `7481de61faeda2895845c70c0b001b47a2c020cce11a7c5b168b7432fed888eb` |
| Ordinary GPU AMR, hardware unverified | `af0570c62331e72037ae3cced869495a8eb4e7b4665332821f58fb9cf5eedc3d` |

The ordinary GPU candidate has no CDP/capture endpoint, test URL, forced lifetime
or WPE import. It is not installed/promoted by this CPU capture trial. Its
development-package identifier is not a categorical restriction on the pinned
conditionally redistributable Mali driver. Public delivery remains subject to
the independent legal/source/security gates.

Two expanded package copies/native libraries are removed only after per-file
comparison against their sealed AMRs:1205429064 logical bytes. Source, SDK,
canonical runtimes, notices, failure evidence and rollback archives remain.
The full adaptation goal is not complete.
