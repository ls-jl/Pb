# ANGLE Dependency Candidate

Base: Chromium gitlink `third_party/angle` at
`bad2d7da013177e1ef19675ea123f26e0041db3a`, from
`https://chromium.googlesource.com/angle/angle.git`.
Patches are relative to that dependency, not Chromium. Preserve ANGLE's BSD
LICENSE and original copyright headers, including generated file headers.

`0001` adds the per-renderer `webglDrawMemoryBarrier` workaround. Its default
is enabled only for Linux native GLES >= 3.1 with an available memoryBarrier,
native vendor ARM, renderer Mali-G52, and a proprietary g13p0 release token.
Mesa, CPU renderers, other GPUs and other Mali releases default off. Native
strings are examined during feature initialization without a static driver
cache. Existing ANGLE feature overrides can disable `webglDrawMemoryBarrier`
for rollback; no new browser flag or environment variable is introduced.

Each successful native draw call in ContextGL invokes the central helper before
post-draw attribute restoration. The helper issues memoryBarrier with
GL_ALL_BARRIER_BITS only for WebGL contexts with the feature enabled. It adds
no getError query, CPU finish, fence wait or readback. Existing draw error
checks and submission bookkeeping are unchanged. MultiDraw delegates to those
draw methods and receives no additional wrapper barrier. In release ANGLE,
ANGLE_GL_TRY does not query GL errors: "successful" here means the native call
returned through ANGLE's existing error policy, not a new error query.

Candidate rationale from the native trials: baseline G52 g13
WebGL2 content faults; finish after every native draw avoids the fault, while
finish only at WebGL flush does not. Per-draw GL_ALL_BARRIER_BITS reportedly
passed 27,000 draws; a no-query/light variant passed 87,948 draws and an actual
3D game screenshot. The zero-mask control still faulted. The exact packaged
candidate subsequently rendered the real scene on Y02 and Y07 with 56,580 and
50,499 observed draws and no fault lines; retained DRM captures confirm scanout.
Three bounded local mixed WebGL/Canvas rounds remain about 30fps. The source
driver is unchanged. See tools/CHROMIUM_POKI_RENDER_STATUS.md for hashes,
performance limits, original failures and remaining acceptance gaps.

Preparation uses only small files exported from the pinned Git objects into
`/dev/shm/angle-legacy-mali-candidate.*`. Generated updates come from ANGLE's
unmodified `include/platform/gen_features.py`, with all six input JSON files
in that isolated tree. Its --verify-only mode verifies the checked-in outputs.
No canonical source, generated output, object or index is written; no Ninja
or device command is needed.

Run `python3 chromium/tests/test_legacy_mali_barrier.py`. The test reads pinned
Git objects from the canonical ANGLE checkout (or ANGLE_SOURCE_ROOT), exports
small inputs into a disposable /dev/shm tree, applies the project series,
verifies generation, then compiles the actual source bodies against stubs in
both release and ANGLE_ENABLE_ASSERTS configurations. This is not a complete
ANGLE/Chromium build or driver test. CXX selects a host C++17 compiler.

From the exact dependency revision, apply series entries in order using
git apply, then run
`python3 chromium/verify_source.py <chromium>` from this project. The existing
dependency verifier binds the gitlink, dependency HEAD, patch bytes and
replayed working files using private indexes. A full build, repository checks
and explicit-serial device validation are still required for future changes.
