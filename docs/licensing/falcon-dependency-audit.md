# Falcon SDK dependency audit

## Status and Scope

Archived measured report: `/srv/Pb-build/Pb/observations/licensing-20261214/falcon-sdk-dependency-20261214.json`, SHA256 `2afefd8c04ff01a8deff425e219252f277c244a69d19ca6dccd56ad32acf0bf2`.
Depfile manifest SHA256 `88dff86d7825185819a6662e183b3838887854e0373cef5e7616b6aede3860c3`. These are private local evidence, not a public source offer.

2026-12-14: dependency evidence collected, **SDK slimming not completed**.
No SDK source, header, notice, source lock, production CMake input or build
script was changed. No source-deletion approval or rights confirmation is made.
The SDK remains the complete locked 78-file snapshot.

The audit uses the current `jsapi/CMakeLists.txt`, AArch64 Buildroot GCC 7.3.0,
Release flags and GNU readelf 2.29.1. It builds only `jsapi_browser` in a fresh
temporary directory, with six compile jobs and one target link. It does not
use or lock a shared build directory, invoke Ninja, stage a library, package,
install, access a device or run the full suite. Temporary objects are removed.
The existing production build script has no explicit exclusion mechanism and
glob-recurses all SDK `.cpp` files. It also allows unresolved shared-library
symbols, so successful linking is not host ABI validation.

## Reproduce and Export

From this checkout, run the isolated audit and then its report checks:

```sh
python3 -B scripts/audit_falcon_sdk.py > /tmp/falcon-sdk-dependency-20261214.json
FALCON_SDK_AUDIT_REPORT=/tmp/falcon-sdk-dependency-20261214.json python3 -B scripts/test_falcon_sdk.py -v
```

The default toolchain is
`/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1`.
`--toolchain /absolute/toolchain` overrides it. The report records normalized
compile/link arguments, source hashes, compiler versions, tool hashes, per-TU
depfile inputs, undefined/defined symbols, possible providers, dynamic exports
and initialization-section evidence. Its build-input snapshot is checked again
after compilation; a concurrent change to those inputs rejects the report.
It is not a hermetic lock of compiler internals, system headers or linked system
libraries. Re-run for another source revision, architecture or configuration.

Export the **observed SDK file union** from an existing report without rebuilding:

```sh
node -e 'const fs=require("fs"); const r=JSON.parse(fs.readFileSync(process.argv[1],"utf8")); process.stdout.write(JSON.stringify(r.depfile_build_inputs,null,2)+"\n")' /tmp/falcon-sdk-dependency-20261214.json > /tmp/falcon-sdk-depfile-inputs-20261214.json
```

Alternatively, `python3 -B scripts/audit_falcon_sdk.py --depfile-inputs` performs
one isolated audit and emits only that manifest. Each SDK path retains its
source-lock hash and review group. This is a minimal **observed file set for
this build**, not a proven minimum implementation or interface set. It contains
58 SDK files: 15 source files and 43 headers. The other 20 headers may be omitted
from this measured configuration's file-set manifest; no SDK source can be
omitted on this evidence. Nothing automatically applies this manifest to CMake
or creates a trimmed SDK tree. A future restricted include/build stage must be
rebuilt and validated separately; the locked upstream tree and notices stay intact.

## Measured Results

| Evidence | Count | Meaning |
| --- | ---: | --- |
| SDK lock files verified byte-for-byte | 78 | 63 headers and 15 sources |
| Target translation units compiled and matched to actual linker inputs | 28 | 15 SDK and 13 browser/platform units |
| SDK sources compiled and linked | 15 | All current SDK `.cpp` inputs |
| SDK sources not compiled | 0 | Exact list: `[]` |
| SDK headers in browser-TU depfiles | 43 | Includes umbrella-header expansion |
| SDK headers in all target depfiles | 43 | Not declaration/function liveness |
| SDK headers not observed | 20 | Listed below; not proven globally unreferenced |
| SDK objects in conservative browser-rooted symbol closure | 12 | Whole-object, all-provider approximation |
| SDK objects outside that closure | 3 | Still exported; not approved exclusions |
| Final dynamic undefined symbols | 330 | Includes system/toolchain/firmware requests |
| Proven safe source/build-object exclusions | 0 | Production inputs unchanged |

The existing source-lock JSON SHA256 is
`2c7e95c7a986d199e8794b3925742768e1be8f51f5234079960cbd7dff2a0567`.
Its historical `build_sample` is not treated as evidence for the current build;
the current compiler depfiles and link inputs are read independently. The current
43/20 header split agrees with that historical sample. Local lock identity and
archive metadata are not publisher authentication or permission evidence.

### Headers Not Observed

These 20 paths are relative to `jsapi/iot-miniapp-sdk/`:

```text
include/JQuickEnv.h
include/input/KeyCodes.h
include/input/KeyInput.h
include/jsapis/ExtensionProxyBase.h
include/jsmodules/JSModuleExtension.h
include/looper/HandlerThread.h
include/looper/TaskThread.h
include/port/jquick_time.h
include/utils/JenkinsHash.h
include/utils/LruCache.h
include/utils/UniquePtr.h
include/utils/atomic-arm.h
include/utils/atomic-arm64.h
include/utils/atomic-inline.h
include/utils/atomic-mips.h
include/utils/atomic-mips64.h
include/utils/atomic-mock.h
include/utils/atomic-std.h
include/utils/atomic-x86.h
include/utils/atomic-x86_64.h
```

### Objects Not Reached by Static Closure

Paths are relative to the SDK. Export counts are defined-symbol intersections
with the final dynamic export table; weak/COMDAT symbols may have multiple
possible providers, so counts are not additive or unique ownership claims.

| Object source | Matching dynamic exports | Initialization sections | Decision |
| --- | ---: | --- | --- |
| `src/jqutil_v2/JQIterObject.cpp` | 48 | `.init_array` | Retain; ABI and side effects unreviewed |
| `src/jqutil_v2/JQPublishObject.cpp` | 72 | `.init_array` | Retain; ABI and side effects unreviewed |
| `src/jqutil_v2/JQTypes.cpp` | 23 | None observed | Retain; exported ABI unreviewed |

## Required Interfaces and Limits

`browser_to_sdk_symbols` records concrete browser-object undefined symbols with
SDK providers, rather than text-search guesses. Three browser TUs request SDK
symbols: `BrowserUpdateBridge.cpp` (11), `JSBrowser.cpp` (14), and
`JSBrowserModule.cpp` (2); the union has 26 distinct symbols. Examples include
`JQModuleEnv::CreateModule`, `setModuleExport`, `setModuleExportDone`,
`JQFunctionTemplate::New`, `InstanceTemplate`, `PrototypeTemplate`,
`CallConstructor`, `JQObjectTemplate::Set`, `_SetPromise`, `JQBaseObject`
construction/destruction and conversion, `JQAsyncInfo::post`/`postError`,
`JQReturnValue::ThrowInternalError`, and Bson construction, parsing and access.
The report preserves mangled names, demangled names and exact provider paths.

`jqutil.h` includes a broad SDK surface. An observed header is not necessarily
a used interface. Conversely, header absence from this configuration's
depfiles does not establish safety on other builds. The symbol closure follows
every possible weak/COMDAT provider and whole-object dependency; it is not a
function-level minimum or proof that every function executes.

`linked_dynamic_undefined`, per-TU `undefined`, and `interface_symbol_names`
record external requests, including QuickJS, JQuick/looper and module-loader
interfaces. The audit does not resolve these against a firmware `libfalcon.so`,
validate runtime loading, dlsym/interposition, callback registration, ownership
or initialization side effects. The host may consume SDK dynamic exports that
the browser's static relocation graph cannot see. These ABI and runtime proofs
are still required before excluding the three candidate objects.

All `safe_to_exclude` values being false means **no exclusions were approved**,
not that SDK reduction succeeded. This work establishes repeatable dependency
evidence and an optional measured build-file manifest only. Source is retained;
host ABI proof and rights confirmation remain unfinished. Existing licensing
disclosures and restrictions are neither replaced nor relaxed.
