# GPU Default Packaging And Missing-Node Fallback

2026-10-20, following archive policy at `3fc3518`. This batch fixes packaging's
remaining implicit GPU-off default. No engine, supervisor, driver, media protocol,
database schema or WPE source/artifact changes. It is not GPU hardware acceptance.

## Actual Default Fix

`chromium/build_miniapp.py` previously chose `off` even when its runtime bundled
Mali. Executing the real parser/preflight reproduced that result. New packages
with no `--gpu-mode` choose `auto` for `gpu-private`, `off` for `cpu-clean`.
An explicit `off|auto` remains exact. Missing/unknown distribution variants fail
before staging instead of guessing capabilities; normal runtime integrity/ABI
validation still runs before asset copy and packaging.

This is a **launch default**, not a forced user setting. The existing native
SQLite preference takes precedence; the diagnostic first-epoch startup override
is unchanged and cannot become a persistent preference. Receipt field
`gpu_mode_source` distinguishes `runtime-default` and `explicit`.

Five tests execute actual argparse/top-level preflight until its first external
validator; their native-file stubs are never executed or packaged. The original
four-case witness fails two auto-default checks. Its output, exact fixture text,
builder hash and original commit are retained in
`diagnostics/gpu-package-default-negative-20261020-a.json`, SHA256
`cdeb36cdacc79db7b829242fd659f81eeb10a40d164ce6fd4a57dd08d5c2eb4c`.
Existing native ASan/UBSan preference/override/capability tests also pass as part
of the full suite; this change does not reimplement that native policy in Python.

## Sealed Package

All paths below are under `/srv/wpe-build/chromium-pen/`.

| Artifact | SHA256 |
| --- | --- |
| `packages/miniapp-ho92f2wh/8001779591038450.1_0_0.amr` | `39c249932513bda65f3451f2c84eaf7493f820c92896e58b9b3813d52d9d40ff` |
| Its `package-receipt.json` | `52113a70c986ed7f003837de7f891c7b631067ca37472782f39eef6f70de4ee9` |
| Reused runtime manifest | `5453b192b6c3b49b1c98f4d4bcc117259560d8841635aa6975e01d2581fc14fc` |

Build command deliberately omits `--gpu-mode`, using verified runtime
`pen-m150-be677e78310f-ce7fd6ac`, JSAPI `d143554fbc8e...` and `--touch`.
It records `auto/runtime-default`, without CDP, capture, fixture URL, lifetime
deadline or WPE import. Real runtime84-AArch64-ELF closure/ABI and native JSAPI
provenance checks pass; no Ninja or engine rebuild is started.

Against the preceding explicit-auto package,419 of420 non-directory members
match byte-for-byte. The first strict comparison correctly reports different
`manifest.json` bytes. A separate checked comparison rejects duplicate JSON
keys and compares canonical JSON with all fields/types and array ordering
preserved: only object serialization differs, with no dropped fields. This is
not a blanket claim of identical archive/container bytes. Comparison receipt
`diagnostics/gpu-package-default-comparison-20261020-a.json`, SHA256
`4f743ba459037c3ac67f5b5ea040acfadc87e9efc3618d3ace053210839da275`.

## Actual X7 Fallback Trial

The new `ordinary_lifecycle_trial.py --gpu-unavailable` mode is mutually
exclusive with `--gpu`. It requires an absent Mali node and no-autoload kernel
policy before mutation. Real GPU mode still requires actual `gpu`; CPU mode
still requires `cpu-off`. Present-node refusal and mode exclusivity execute
through the real collector preflight in host regressions.

On X7 `MEB0400008900794`, stock AArch64 kernel5.10.160/#5, the default-auto
8450 package completes ten same-install CLI frame/Home cycles with fresh offline
data. Every presented session reports `cpu-unavailable`, actual CPU maps and no
debug listener/capture lease. Eight logical tabs, active tab4,32 navigation-stack
entries, two Profiles, settings, history and bookmark seed remain intact each
round. No WPE user data is imported or modified; no cloud-game or Douyin is used.

Readiness is0.870-1.329s for these local blank pages, not network-page startup
or physical input-to-photon latency. The largest sampled owned PSS+SwapPss is
170871KiB, not a continuously measured peak. MiniApp PSS is309860-314216KiB;
post-warm-up PSS+SwapPss growth is0 and FD count stays125. Named mappings/caches
have the existing bounded accounting scope, not proof of safe dlclose or zero
SDK caching. The trial is CLI lifecycle/data/fallback evidence, not UI/IME,
physical Home-key, sustained performance or GPU rendering acceptance.

Trial `gpu-default-missing-node-meb-20261020-a/receipt.json` SHA256:
`69f9fb8297d4c635d0c7cf57fdfc4b5f627d994ee5deee29245c20a3c068859c`.

## Cleanup And Remaining Work

The trial returns to system Home and uninstalls its test app. Independent audit
checks registry and all three package/data roots, MiniApp3477/birth3645, no owned
browser processes/temporary trial directory, no Mali modules and unchanged
taint4096. MiniApp primary54 retains its framebuffer; all other planes including
owned75 have FB0. Its first ad-hoc parser stopped at a nested `size[0]` field
without writing a receipt; a header-aware reader verifies the full plane blocks,
not a relaxed cleanup criterion. Final audit receipt
`diagnostics/gpu-package-default-final-cleanup-20261020-a.json`, SHA256
`b582f90cd3add39e50fbacd0fa97477fa3c8443b72847d4371361e070748dbfa`.

Host staging cleanup removes only the two AMR-identical runtime copies:
574102876 logical bytes. Keep the sealed package, canonical runtime, comparison,
trial and failure evidence. No broad source/SDK/user-data cleanup is performed.
`diagnostics/gpu-package-default-staging-prune-20261020-a.json` SHA256:
`3029d625e15908dd029afaf4dc7e47fc1eba6f196f1b986c6190fd93b3871fd5`.

Full `npm test` exits0 with `check_repo: all checks passed`;
`logs/gpu-package-default-npm-20261020-a.log` SHA256
`94948e4074491843d94d279858adac94395f0aa2b217e5437eb4df7a3e3475ab`.
`npm run check` exits0 with its existing optional cnpm recommendation and Node
HTTP-parser deprecation; `logs/gpu-package-default-check-20261020-a.log` SHA256
`b7c7e7381edcbb86df8489d9c2a56cdeea7202c16398cee7f40c569e78a74c5e`.
Package build retains the existing native-module and Node parser warnings.
Current Y07 is offline. Actual current-engine Mali/four-direction/media/input
and matched-kernel/source/public-release gates remain open; do not turn successful
fallback into evidence of functioning GPU acceleration or publish this dev package.
