# System-Discovered Capture In Ordinary Pen Browser

2026-10-19. Follow-up to `CHROMIUM_X7_CURRENT_CAPTURE_STATUS.md`, based on
`6624889`. This is bounded X7 CPU acceptance, not completion of the full
Chromium/driver adaptation or public-release approval.

## Production Policy

`assemble_runtime.py` defaults cooperative Pen Browser to
`--capture-policy system-ask`. Its sealed `capture-policy` marker contains
`system-ask-v1\n`; the manifest binds the policy, feature and discovery inputs.
Content Shell defaults to deny. Explicit `--capture-policy deny` and old
marker-absent runtimes preserve ordinary denial and timed legacy experiments.
The native supervisor/control channel replaces shell startup; no run.sh is used.

Every supervisor generation queries actual DT, ALSA and V4L2 metadata:

- DT must contain the exact NUL-delimited `rockchip,rk3562` compatible.
- Audio must identify one unambiguous admitted RK817 PDM capture link.
- Camera nodes are enumerated, not chosen by a preferred video number. Exactly
  one `rkisp_v8` / `rkisp_selfpath` / `platform:rkisp-vir1` source must expose
  bounded progressive one-plane NV12 through QUERYCAP/G_FMT.
- Unknown, ambiguous, truncated or unsupported metadata cannot enable that
  source. Discovery never streams, reads pixels, changes controls, negotiates
  formats or modifies the media graph. This is a limited ISP/PDM family, not a
  universal camera/USB/hotplug/resolution-selection implementation.

The system policy ignores diagnostic device-path sidecars. Source availability
does not grant permission: actual browser control FD, session/workdir, physical
activation, fresh foreground state and native per-document consent remain
required. Screen capture remains denied. No autonomous getUserMedia is added.

## Failure Preserved And Fixed

The initial supervisor mistakenly placed system capture arguments inside the
diagnostics branch. The actual supervisor/syscall-boundary host fixture failed
with diagnostics disabled; moving only the source arguments outside that branch
made both diagnostic and ordinary cases pass. Debug flags remain diagnostic-only.
`system-capture-supervisor-failure-20261019.log` retains the failed evidence.

Intermediate runtime `28bd7bffbc6c-2d607be3` passed diagnostic system-source codec
and ownership trials, but is not ordinary-package acceptance. Their receipts
remain `system-capture-meb-20261019-a` and `system-capture-av-meb-20261019-b`.
The corrected ordinary runtime is `28bd7bffbc6c-3b54c955` below.

Assembly also correctly rejected a stale default platform stage. The explicit
`CHROMIUM_PLATFORM_OUTPUT=/srv/wpe-build/chromium-pen/platform-capture-owner-20261019`
selects matching, validated inputs; no manifest was hand-edited to bypass checks.

## Real Ordinary X7 Trial

Device `MEB0400008900794`, AArch64 Linux5.10.160/#5, native960x266/270 degrees.
MI6 was inventory-only. A fresh isolated app8450 was installed and later removed;
WPE8449, existing user stores, kernel and GPU modules were not changed.

The tested AMR has no diagnostics flag, CDP port/client, DRM capture lease,
lifetime deadline, test-URL override or capture device sidecars. A separate
owned loopback-only page is seeded as its normal homepage in the fresh database.
Physical clicks operate ordinary Views consent. Observation reads bounded,
nonce/sequence-bound synthetic metadata through normal active-tab title
persistence; no script is injected into the browser. Real AudioService PCM
ownership and CameraService device FD/birth/group are independently checked.
The fixture neither saves nor transmits camera pixels or microphone audio;
its audio output is zero and its timeout is an error, never a successful Stop.

| Operation | Actual result |
| --- | --- |
| Deny and immediate ungestured retry | NotAllowedError, zero samples, one native prompt |
| Allow with default `video:true` | 960x720 source; >=5120 audio frames and five advancing video timestamps |
| Native badge Stop | Both tracks ended; PCM closed and microphone route off |
| Control-center opening | Both tracks revoked; no background continuation |
| Home with devices live | Orderly host_stop143 in0.391s; source resources released |

The final cleanup independently verifies unchanged stock actor births and
camera format, closed PCM, MIC OFF, empty encoder sessions, detached owned plane,
no browser/supervisor/Weston, no8450 registration, no helper or forward. Existing
kernel taint4096 is unchanged, not represented as zero/clean.

## Artifact And Evidence Identity

All paths below are under `/srv/wpe-build/chromium-pen/` unless stated otherwise.

| Item | SHA256 |
| --- | --- |
| Engine, unstripped | `28bd7bffbc6cdbf1a991dfdf200e4a42749d50154d5f63f869a4e1ff18f4983e` |
| `runtimes/pen-cpu-m150-28bd7bffbc6c-3b54c955/runtime-manifest.json` | `33114a7729c0327ebb0ec1d1fd3f1a4e8ed1fedefeb8d6a9ae98c5e5b3143bd0` |
| `packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr` | `bd415e7ec178e90e5452e103f1a62a99f678d9f86ab4336ef2bcb9e0ccc984e7` |
| JSAPI, `/srv/wpe-build/stage/jsapi-scene-diagnostics-meb-20261019/libjsapi_browser.so` | `087983f91f0bdcf2cc67ee1cafe50fad1487cf13d7da1f6a009a757e2afa6701` |
| `diagnostics/ordinary-system-capture-meb-20261019-a/receipt.json` | `0cea968501f5a5a4acd16e061ede749d6b199f475c82a99dd40917ba21fea3e3` |
| `diagnostics/system-capture-final-cleanup-20261019.json` | `ac5d8630e0e62cbe1850038776f45d9b57e7391010fc58c3ca0281346f4d38d0` |
| `logs/system-capture-delivery-npm-20261019.log` | `9fcd17f8f415ede040f7be8bb1f46b3fb424a1f7b4b883126cbe1cd72b078d94` |

Receipt collector hashes match current source. Full `npm test` passes, including
the real metadata/syscall-boundary ASan/UBSan fixtures, ordinary-page execution,
title observer, runtime policy and actual supervisor launch tests. `npm run check`
exits0 but asks for optional cnpm installation and prints the existing Node
http_parser deprecation warning; it is not a warning-free result.
Engine replay, no Shell/test-support dependency, AArch64 ABI, runtime integrity
and AMR validation passed. The ordinary test does not re-test codec negotiation.

## Reproduction And Rollback

```sh
python3 chromium/tests/ordinary_package_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --capture-actions --fixture-directory chromium/tests/fixtures
```

Requires a fresh, unoccupied8450, the measured first-SKU configuration, no other
browser/test server, and no concurrent manual touch. It checks real ordinary
package constraints and performs owned teardown. Do not remove an existing app
or user database to make admission pass. Diagnostic codec/AV collectors use
`miniapp_session_trial.py --capture-source system`; legacy device sidecars instead
require an explicitly deny-policy diagnostic runtime. They are different tests.

For policy rollback, assemble a new runtime with `--capture-policy deny` or use
the retained pre-change AMR; do not edit an installed marker or manifest.
The earlier f816 engine rollback is retained. Expanded intermediate runtime
copies were removed only after complete retained-AMR byte comparison;
`system-capture-intermediate-prune-20261019.json` records730040928 logical bytes.
Canonical final runtime, SDK, AMRs and evidence remain available.

## Open Gates

Ordinary rotated/GPU/OOPIF capture, Y07 ordinary capture, camera constraints and
mode selection, hotplug, sustained resource/performance comparisons and
independent-peer sending still need acceptance. Previous diagnostic codec/AV
receipts cannot close those gates. Native IME composition/selection SDK gaps,
matched GPU/kernel lifetime and KO variants, full H265 capability matrix,
source/license/patent review and production sandbox remain open. Development
no-sandbox permission is not public-release approval. The full goal stays active.
