# Mali G52 Userspace Driver

The AMR containing this driver targets only Mali-based devices manufactured
under licence from Arm. CPU rendering on such devices is supported; it does
not make this AMR a driver-free distribution. For non-Mali platforms use a
separate build without this binary. This is not a restriction on Pb source.

The dev default AArch64 binary is `libmali-bifrost-g52-g29p1-gles.so`
from Rockchip's libmali mirror maintained by Jeffy Chen. `source.json` pins
the revision, path and SHA-256; no firmware-extracted userspace binary is
used by the GPU staging script.

- Upstream: https://github.com/JeffyCN/mirrors/tree/bf621d15f009509557d6b28f81427651695cac20
- License: `END_USER_LICENCE_AGREEMENT.txt`, ARM LES-PRE-20769.
- Attribution and upstream file scope: `upstream-copyright`.
- Buildroot also uses this mirror and classifies the driver as proprietary:
  https://github.com/buildroot/buildroot/blob/master/package/rockchip-mali/rockchip-mali.mk

This is **not open-source software and not MIT**. EULA sections 1.1(ii)
and 1.2 expressly permit redistribution under their conditions: retain all
notices, include the EULA, and do not use ARM/licensor branding to market
applications. Use is restricted to applications for licensed Mali-based
products. Other restrictions, including export controls, remain applicable;
read the complete EULA before use or distribution.

The binary is copied unchanged as `gpu/mali/lib/libmali.so.1`. Small
project-authored ABI facades provide `libEGL.so.1`, `libGLESv2.so.2`
and `libgbm.so.1` through a DT_NEEDED dependency, without modifying the
vendor ELF or duplicating its payload. The project GBM compatibility
shim follows the root project dual-license notice. No firmware `libmali_hook`
or vendor wrapper is retained. Staging includes this directory and the complete
project license for the wrappers under
`share/licenses/mali/` in the runtime.

## Kernel Modules And Release Boundary

The EULA **does not license** `bifrost_kbase.ko`, `x7_gpu_dt_enable.ko`,
old firmware wrappers, or the rest of the bundled runtime. An ELF license marker
alone does not satisfy kernel source obligations. GPU-primary development and
conditionally redistributable GPU delivery are now the target; GPU is not
inherently private. For any distributed kernel/module, provide matching source,
patches, configuration and relevant build/install scripts under the applicable
GPLv2 distribution requirements. Source-bundle/offline-rebuild evidence and
stock-device ABI checks remain separate. Matching sources for the 1.1.3 modules
are now public; see the
[versioned source-delivery entry](../../chromium/source-delivery/README.md)
for actual module hashes, complete source downloads and the allocator materials
embedded in the AMR. Older managed-kernel source companions are not substitutes
for that release's stock-target sources.

The public Chromium archive hook now verifies actual Mali inputs instead of a
blanket GPU ban. This is not release approval: development assembly still needs
`--private`, and an AMR must pass the separate artifact-specific license,
source-delivery, dependency, hardware and security checks. See the
[archive policy evidence](../../tools/CHROMIUM_GPU_PUBLIC_ARCHIVE_STATUS.md).
See [the current goal](../../tools/CHROMIUM_GPU_PRIMARY_GOAL.md). Historical
unreviewed KO inputs are not cleared merely by the userspace grant.

## Reproduce

`dev` selects g29 through the canonical pin, not a timed diagnostic override.
`mali-driver-profile` binds staging, manifests and native launch to that pin.
There is no automatic g13 fallback; its old pin and attribution remain under
`retired/g13p0/` for explicit historical rollback only. The 1.1.3 sources have
also been integrated into `main`; this does not certify every firmware or
turn the development test package into a sandbox-qualified production release.

The Y02 build additionally supplies `--native-system-heap` and the existing
matched stock link/helper/source inputs when assembling the runtime. The heap
uses its reviewed kernel-feature, module and source checks, with owned-resource
teardown. Device discovery alone does not authorize module loading.
Ordinary development sessions need neither diagnostic
capture nor a test timeout. Other models' existing real system heaps are not
replaced. Missing hardware support can take the existing auto CPU startup
fallback; it cannot select g13 implicitly.

Use fresh helper/staging directories when updating the pin. Downloads are
content-addressed, so an old g13 cache is neither reused nor overwritten.

```sh
bash scripts/build_gpu_helpers.sh
bash scripts/stage_gpu_runtime.sh
```

Download and license checksums must match before staging. Driver suitability
is separately tested with `pen-gpu-probe`; a license is not a guarantee of
compatibility with a particular kbase kernel or display pipeline.

## Validation Scope (2026-10-06)

On the connected RK3562 ARM64 pen with kernel 5.10.160, the unchanged
g13p0 binary passed GLES shader/readback, linear DMA-BUF export/import,
CPU mapping and DRM framebuffer creation with the project ABI facades.
A separate, temporary WPE profile ran the local RAF fixture for 20 seconds
at approximately 30fps with GPU composition and RGA rotation (960x266,
270 degrees). Supervisor cleanup removed its children and owned modules.
No installed application, existing Profile, or system library was replaced
by that test. This does not establish compatibility with every firmware,
long-running games, WebRTC, or every screen orientation.
