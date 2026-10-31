# Optional Mali Runtime

This directory is populated locally by `scripts/stage_gpu_runtime.sh`.
Proprietary Mali libraries and kernel modules are intentionally ignored by Git.
When the files are absent, `WPE_GPU_MODE=auto` uses the bundled Skia CPU path.
Run `scripts/validate_gpu_runtime.sh required` before packaging a GPU-enabled
AMR. The normal repository checks permit a completely CPU-only package, but
reject a partially staged GPU runtime.

Supported local input is pinned by SHA-256 in the staging script. The runtime
loader accepts only ARM64 kernel `5.10.160`, verifies module vermagic, and probes
EGL, GLES, linear DMA-BUF export, CPU mapping, and DRM framebuffer creation
before launching WebKit with GPU acceleration.

Only runtime SONAME files such as `libmali.so.1` are staged. Falcon materializes
symlinks while packaging, so shipping unversioned/canonical aliases would create
multiple 42 MB copies without changing dynamic-loader behavior.

The pinned replacement Mali userspace has a conditional redistribution grant;
GPU inclusion alone no longer makes an AMR private. Include its unmodified EULA,
notices and verified provenance. Any bundled kernel/module needs its own
matching GPL source delivery and release review; the userspace grant does not
clear legacy KO inputs. Existing WPE rollback packages are not republished by
this change. See `tools/CHROMIUM_GPU_PRIMARY_GOAL.md` for the current Chromium
GPU-primary direction and remaining artifact-specific gates.
