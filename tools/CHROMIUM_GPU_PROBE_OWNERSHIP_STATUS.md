# Chromium GPU Probe Ownership

Standalone naming, 2026-10-31: the installed helper is now
`libexec/pen-gpu-probe`. The old helper name below describes only the original
sealed artifacts; their hashes and device observations are unchanged. Source
cleanup/renaming is not a new probe build or hardware pass. See
[source boundaries](REPOSITORY_SNAPSHOT.md).

## Scope

This historical batch starts from `fe81d43`. Chromium took ownership of
`chromium/runtime/pen-gpu-probe.c`; the installed helper name then remained
`libexec/wpe-gpu-probe` for supervisor compatibility. No engine, compositor,
driver, memory policy, module-loading policy or WPE user data changes.

The frozen WPE probe and build manifest remain byte-identical. An initial
shared-source edit correctly failed the existing manifest check; that candidate
was never installed. The verifier was not weakened and old manifests were not
rewritten. The independent Chromium source is explicitly bound into runtime
helper inputs and the recorded compiler command.

## Ownership Fix

PRIME import into the GBM device's DRM file can return an already-owned GEM
handle, without creating another ownership reference. Explicitly closing that
handle can invalidate the source BO before its GBM destructor runs.

The Chromium probe opens the same character device again, verifies its device
identity, and imports scanout-test handles into the independent DRM file. A
`dup()` would share the original file and is deliberately not used. Mapping
fallback likewise uses a separately opened file and mapping GBM device. Every
successful mapping is unmapped, including the invalid-stride failure path.
Framebuffer removal and GEM-close errors fail the probe; closing the dedicated
file contains residual ownership without closing source handles.

The supplied non-Android kernel reference is
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
`drivers/gpu/drm/drm_prime.c` contains the existing-handle return path;
Rockchip registers those default PRIME functions. This corroborates the API
semantics, not exact correspondence with either running stock kernel.

## Validation And Artifacts

The actual probe functions run under ASan/UBSan against mocked GBM/DRM
boundaries and real host descriptors. The old implementation fails the
same-file handle-ownership assertion; the new implementation passes 18 cases,
including allocation, mapping, stride, import, framebuffer and close failures.
This is host fault injection, not proof of a Mali mapping-destructor defect.

Current private evidence is under
`/srv/wpe-build/chromium-pen/diagnostics/gpu-probe-owner-*20261023-b*`.
The corrected source snapshot has SHA256
`4c7687e7e4275b910c062f1304703255ec4fc1d18cd09f302f935583a03e92a7`.
Runtime `pen-m150-b4f9490990c7-a13e34f93ab9edb3` differs from the previous
`0816e4ee43711da5` runtime only in the probe: 695 payloads are identical.

The ordinary8450 archive is retained at
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-probe-owner-20261023-b/ordinary/8001779591038450.1_0_0.amr`,
SHA256 `8789c600213b7435b8e6745a606e54da3fddb442868cebb72602718e282479ba`.
It has no diagnostic lifetime, CDP endpoint, browser capture lease, test URL or
WPE-data import. Expanded package staging is removed only after matching all
runtime and JSAPI bytes against the sealed archive.

Full frozen-source `npm test` and `npm run check` exit0; all84 runtime ELFs pass
the AArch64 ABI and dependency check. The existing CLI advisories remain, so
this is not a warning-free build. Full-test log SHA256:
`3e8fc961bf42b6959058b00ec663ec2a6f699d50d0435d4d2159607c75406e86`.
The corrected snapshot's553 production/test inputs are rechecked before install.

## Y07 Ordinary Startup

Two independent native-direction sessions on Y07 `7G12000010905426` pass actual
hardware renderer and scoped Mali map checks. Native first presentation takes
2.394s and1.962s. Each opens Tabs, overflow and internal menus, then the address
editor with its real textarea backend. Owned unchanged-text confirm/cancel
actions complete; these are not natural IME-terminal, Chinese, selection or
composition acceptance. Native power exits use code74/user_shutdown in0.766s
and0.978s; `shutdown=not_requested` means the application exited itself.

Receipt: `diagnostics/gpu-probe-owner-y07-ordinary-20261023-b/receipt.json`.
SHA256 `cfb926203567d6ce3ee8bb0657741ceadfcd56d138c4d444a21ecdb55c95b20b`.
The actor uninstalls only fresh8450 and removes its owned temporary files.
MiniApp273/birth89, taint0 and absent crash counter remain unchanged. Independent
reads find no browser, Weston, supervisor or probe process; GPU is suspended
with utilisation0. WPE8449 and existing user data are preserved.

## Four-Direction Regression And Cleanup

The same ordinary archive passes all four independent fresh-app GPU sessions:

| Relative mode | Panel | Page viewport | Absolute output | Home cleanup |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.770s|
| rotate90 |1210x568|1210x524|270|0.752s|
| rotate180 |568x1210|568x1130|0|0.781s|
| rotate270 |1210x568|1210x524|90|0.562s|

Each verifies actual GPU/scoped Mali, independent cross-origin camera/microphone
permission, live iframe removal/recreation, native Stop, physical control-center
revocation/reconsent and Home with live tracks. No raw camera/audio is retained
or transmitted. Primary snapshots inspect framework controls, not browser
pixels or physical scanout. Matrix receipt:
`diagnostics/gpu-probe-owner-y07-directions-20261023-b/receipt.json`, SHA256
`e8117165fb6e67899599e347d90d13c93116b90ad51a826439e123e07e7ece19`.
This is bounded regression coverage, not video quality or performance acceptance.

Independent final reads confirm the same MiniApp/boot, sole MiniApp DRM master,
unbound planes75/89/103, no owned browser/probe process or ADB forward, no8450
installation/temporary trial directory, and GPU suspended/utilisation0. The
WPE package remains in its canonical `/userdisk/secondary/miniapp/` tree. The
first final audit queried an incorrect WPE root; its raw observation is retained
and corrected in `gpu-probe-owner-final-audit-corrected-20261023-b.json`, rather
than overwriting the evidence. All553 frozen inputs remain unchanged afterward.
Archive-matched staging/native trees and sealed duplicate temporary AMRs are
removed; canonical runtimes, source, SDK, evidence and rollback archives remain.

Only Y07 is online at final inventory. Orange `MEB0400008900794` is authorized
but absent and remains untested in this batch. Orange admission must revalidate
its same-boot retained-module ownership. Never unload its original kbase/helper
pair, modify the system kernel or silently reload a module after reboot.

## Remaining Boundaries

The probe still tests allocation, CPU mapping, GLES readback and framebuffer
import, not physical scanout. Existing modifier acceptance is unchanged:
`DRM_FORMAT_MOD_INVALID` is not relabeled LINEAR. This batch does not establish
actual window-buffer layout, eliminate browser stutter, improve frame rate or
complete public-release/security acceptance. The frozen WPE rollback retains
its old probe; this is specifically a Chromium fix.
