# Chromium glibc 2.31 compatibility build

## Candidate and evidence

- Private ARM64 1.0.9 GPU/direct-MPP AMR: `/srv/chromium-build/glibc231/packages-gpu/miniapp-b29y7pbd/8001237796221269.1_0_9.amr`.
- SHA256: `173423ae0e9760d8457d547f5c9b412c07d1b2982f99a8ac93e4af069b773132`. The existing 1.0.9 GPU beta remains `c502b4141bd3c6576d203a4f9bb137d3ef101240bea1813e5acc5ec365ce00a7`; neither an upgrade version nor an automatic-update release was created.
- The CPU and GPU runtimes passed respectively 72 and 86 ELF checks, including the 2.31 ceiling and actual Bullseye provider version nodes and symbols. The bound JSAPI passed the same versioned-import check; the archive does not ship glibc, the loader or libstdc++.
- QEMU ran Debian ARM64 glibc `2.31-13+deb11u11`. Both runtimes executed the spawn/supervisor entry checks and temporary state writes, then presented native Chromium UI on headless Weston/pixman. The GPU package additionally executed the pinned Mali-dependent probe through eager relocation up to its intentional missing DRM-node check. QEMU single-process is test-only, isolated from the network, and absent from the package.
- This is ABI and headless user-space acceptance, not a Falcon, real Mali/DRM, sound, VPU or H.264 test on glibc 2.31 hardware. Firmware-provided ALSA and Falcon/JSAPI interfaces still need their own on-device checks on that target. The 64 KiB GPU limitation is unchanged.

## Hardware smoke on glibc 2.36

The same GPU AMR passed a data-preserving install and native-orientation smoke on Orange (Y01), Y02 and Y07. All three devices reported AArch64, glibc 2.36 and 4 KiB pages. The test verified hardware presentation, Mali mappings confined to Weston and the GPU process, touch opening the address editor and cancelling the native keyboard, the permissions panel opening without changing permissions, and orderly Home exit with the overlay and owned modules released.

| Device | First presentation | Result |
| --- | ---: | --- |
| Orange (Y01) | 2.207 s | Passed on installed-package recheck |
| Y02 | 2.136 s | Passed |
| Y07 | 2.101 s | Passed |

Orange's first attempt stopped at the kernel-taint invariant after the first out-of-tree module load changed the value from 0 to 4096. Kernel logs confirmed the module-load marker and GPU platform teardown; the recheck used the same installed package without changing the invariant. This smoke does not cover four-direction input, audio, H.264/MPP playback, long-running GPU workloads, or real glibc 2.31 and 64 KiB firmware.

## Reproduction

1. Run `bash scripts/prepare_glibc231_sdk.sh` with the normal Chromium build environment. It authenticates the Debian Bullseye ARM64 archive into private APT state and extracts packages without host installation; the authenticated package filenames/hashes are retained in `/srv/chromium-build/glibc231/debian-packages.sha256`. This is an ABI reference, not a recommendation to run the reference distro or treat its old packages as a public security baseline.
2. With the existing verified Chromium engine and license bundle, run `python3 chromium/glibc231_weston.py /srv/chromium-build/glibc231` using the project Python environment. It rebuilds the pinned Weston 10.0.1 source and seals a coherent Bullseye library closure. The newer Wayland XML/scanner are build-only inputs. No Bookworm target SO is carried over by the helper.
3. For `scripts/build_chromium_platform.sh`, use the compatibility root's `sysroot` as `DEB_SYSROOT`, and its `weston/{runtime,headers,source}` as `CHROMIUM_WESTON_RUNTIME`, `CHROMIUM_WESTON_HEADERS`, and `WESTON_SOURCE` respectively. Select a fresh `CHROMIUM_PLATFORM_OUTPUT`. Use the same SDK to rebuild V4L, the MPP adapter/encoder and Mali helpers in separate output paths. Do not reuse Debian 12 builds of native runtime components.
4. Assemble with the sealed compatibility Weston/runtime, matching native platform and media stage plus existing provenanced GPU and engine-license inputs. Assembly runs the provider check before publication; AMR packaging rechecks the JSAPI against the same profile. For an even lower firmware C++ ABI, pass the intended provider sysroot to `chromium/check_firmware_abi.py` before claiming support.
5. Run `chromium/tests/test_glibc231_launch.py` with the assembled runtime, the Bullseye sysroot, an isolated host `qemu-aarch64`, and the compatibility build's `weston/runtime/modules/headless-backend.so`. Use a private output path for logs. The final hardware gate is a data-preserving install and startup on a known ARM64 glibc 2.31 pen.
