# Bounded MiniApp Binary Install Audit

Audit date: 2026-11-02. Scope: existing, previously pulled Y02/Y07 ELF files,
exported symbols, relocations and bounded AArch64 disassembly. No device commands,
installation, launch, Home action, network, build, package change or production
source edit was performed for this audit. The parent's installed 1.0.1 is not a
newly measured runtime receipt here. Only this document was added.

## Decision

Matching closed-source SDK source is **not intrinsically the only possible
implementation evidence**. The binaries expose enough structure to continue a
narrow, hash-bound implementation audit and design falsifiable experiments.
However, the present evidence is **not a completed implementation closure or a
qualification**. Neither compiled cohort should be opened from this report.
Changing the existing source-qualified policy to accept a reviewed binary-bound
proof would itself require an explicit policy review, not relabeling hashes as
source evidence or setting a capability boolean.

In particular, alternating directories and SONAME modification are real code,
but do not prove that all retained mappings remain untouched, that every library
gets a unique safe identity, or that CLI completion retires all old consumers.
The no-package-references capability remains distinct: it cannot exempt MiniApp
or self, and a momentary empty census does not establish launch exclusion.

## Artifact Identity

Existing local inventory: `/tmp/pen-update-readonly-5a5gvcrm/binary-inventory.json`.
The following whole-file SHA-256 values were recalculated during this audit.
No ELF payload or raw device log is added to the repository.

| Device | Firmware path | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| Y02 | `/usr/bin/miniapp` | 6032 | `2bb8b85ada7f84c1279be0f4d7edfdbc936d9130528bc3658f2c6430765ad6bb` |
| Y02 | `/usr/bin/miniapp_cli` | 18320 | `6a61082d6f5d83087321204c2bd7bccd288483ae38cb95c8c15bda924f8caf86` |
| Y02 | `/usr/lib/libfalcon.so` | 10559696 | `91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58` |
| Y02 | `/usr/lib/libjsapi_proxy.so` | 657304 | `cb63ece0b7859c2a1c340de09fb3ed8c563ae8819c36e8a3e02f1545dcc05a43` |
| Y07 | `/usr/bin/miniapp` | 6032 | `676e7fdf580d919f0f49a7eae813cc9c51f884b80cf458a04632d2116da954ed` |
| Y07 | `/usr/bin/miniapp_cli` | 18320 | `11b12fb059be5d0e901bb35cc4a7aee778f1cb54ae2717689fdd8f7de1a3071c` |
| Y07 | `/usr/lib/libfalcon.so` | 10571984 | `5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26` |
| Y07 | `/usr/lib/libjsapi_proxy.so` | 657304 | `c3ec0326af2e63d81caddc771e797700209879457bf5aef80e1145d29508a500` |

## Symbol Map

All intervals are ELF virtual addresses, **half-open**, bound to the whole-file
hash above, not runtime ASLR addresses. `S` below abbreviates
`std::__cxx11::basic_string<char, std::char_traits<char>, std::allocator<char>>`.
`PM` abbreviates `JQuick::IotPackageManager`. Deep call tracing below is Y07;
Y02 entries are independently read exported ranges, not inferred address deltas.

| Exact demangled symbol, with abbreviations | Y02 interval | Y07 interval |
| --- | --- | --- |
| `PM::installPackageSync(S const&, JQuick::PackageInfo*, int)` | `61f410..61f5f4` | `620a10..620bf4` |
| `PM::executeInstallPackage(S const&, std::function<void(int, JQuick::PackageInfo const&)>, int)` | `6263b0..6271a4` | `6279b0..6287a4` |
| `PM::installPackageDirect(S const&, JQuick::PackageInfo*, int)` | `6271b0..627278` | `6287b0..628878` |
| `PM::verifyAmrContent(S const&, JQuick::Json const&)` | `620b00..62106c` | `622100..62266c` |
| `PM::persist()` | `625470..625f5c` | `626a70..62755c` |
| `PM::sync()` | `625f60..625f64` | `627560..627564` |
| `JQuick::createPackageInstallPath(S const&, bool)` | `61ff70..6200b8` | `621570..6216b8` |
| `JQuick::createPackageDataDir(S const&, bool)` | `620220..6202f4` | `621820..6218f4` |
| `JQuick::processArchLibs(S const&)` | `620300..6207a8` | `621900..621da8` |
| `chrpathSoFiles(char const*, char const*)` | `623ca0..624834` | `6252a0..625e34` |
| `JQuick::dynamic_load_jsapi(char const*)` | `610e10..612204` | `612410..613804` |
| `PkgUploadViews::install(HttpCtx&)` | `7e14e0..7e2414` | `7e3dc0..7e4cf4` |
| `miniUnzip` | `65a7e0..65a8f0` | `65bde0..65bef0` |
| `do_extract` | `65a600..65a748` | `65bc00..65bd48` |
| `do_extract_currentfile` | `65a230..65a5fc` | `65b830..65bbfc` |
| `patchelf_rpath_deps` | `636de0..637138` | `6383e0..638738` |
| `ElfFile<Elf64_...>::modifySoname(sonameMode, S const&)` | `63f500..63fa30` | `640b00..641030` |
| `ElfFile<Elf64_...>::replaceNeeded(std::map<S,S,...> const&)` | `6405e0..640d28` | `641be0..642328` |

The last two template names are intentionally abbreviated; `nm -D -S -C`
uniquely selects their `Elf64_Ehdr` instantiations. Y07 has `.dynsym` but no
`.symtab`/debug sections. Objdump labels stripped internal code using the nearest
export, sometimes an unrelated destructor plus a large offset. Such labels are
not function identities; internal targets below are identified by address only.

## Verified Calls And Limits

### Install dispatch and completion

- Y07 `PackageManager::instance`, `0x626a60`, tail-branches to
  `IotPackageManager::instance@plt`. HTTP install calls it at `0x7e3f1c`, then
  dispatches vtable offset `0x18` at `0x7e3f34`, with flags `0x4000`.
  Vtable relocation `0xa04f00` resolves to `installPackageSync`, `0x620a10`.
- Sync binds `executeInstallPackage`; GOT relocation `0xa20048` resolves to
  `0x6279b0`. It calls `Handler::postAndWait(Task*)` at `0x620b68`, reloads a
  shared status at `0x620b74`, and returns at `0x620b8c` on the normal path.
  `postAndWait` is **undefined/imported in Falcon** (JUMP_SLOT `0xa15648`). Its
  implementation, task completion semantics, reentrancy and serialization have
  not been closed by this audit.
- Execution calls `miniUnzip` at `0x627d54`, `verifyAmrContent` at `0x627fac`,
  and `processArchLibs` at `0x627fc4`. Success sets status zero at `0x6283b0`
  and branches to the callback path; callback indirect call is `0x627c44`.
  Main-loop notifications are separately posted using `Handler::run` at
  `0x628310`/`0x62840c`. Waiting for the install task is not evidence that these
  notifications or old-slot retirement have finished.

### Extraction and reader lifetime

- `miniUnzip`: `unzOpen` at `0x65be54`, `do_extract` at `0x65be88`, and
  `unzClose` at `0x65be94`. This is positive evidence of a synchronous normal
  extraction chain, not proof that every archive consumer has finished.
- `do_extract_currentfile` opens output at `0x65ba0c`, reads archive chunks at
  `0x65ba38`, writes at `0x65bb00`; normal EOF executes `fflush` at `0x65ba50`,
  `fileno` at `0x65ba58`, **`fsync` at `0x65ba5c`**, and `fclose` at `0x65ba64`.
  Error-write cleanup also has fsync at `0x65bb9c`. It would be false to say
  extraction never fsyncs.
- Counterevidence: those flush/fsync/close return values are not checked before
  continuing. Output `fopen64` failure at `0x65ba14` branches to `0x65bbc8`,
  logs, then joins `0x65ba88`; `unzCloseCurrentFile` at `0x65ba8c` supplies the
  returned status. Thus an output-open error is not independently preserved by
  this path. A successful install response cannot certify full extracted bytes.
- The wrapper does not show an `.amr` suffix check, but the complete path before
  it and minizip I/O callbacks were not closed. `/proc/<helper>/fd/<sealed-fd>`
  readability and lifetime remain **untested**, not accepted by implication.

### Alternating paths, replacement and data

- Previous package flag is loaded at `0x6280d8`, XORed with 1 at `0x6280dc`,
  then passed to `createPackageInstallPath` at `0x6280fc`. The path helper tests
  the boolean at `0x621578`; true constructs `b/` (`0x2f62` at `0x6215ac`),
  false references `a/` at `.rodata` VA `0x889280`. These are actual alternating
  directory selectors, not proof of block-device A/B semantics.
- Path creation calls `FileUtil::DeleteFile` on its selected output at
  `0x621620`. `DeleteFile` is `[0x64dda0,0x64de1c)`; it calls `remove` at
  `0x64ddc0` or tail-calls `DeleteDir` at `0x64ddf4`. The latter's recursion and
  alias handling were not fully traced here. There is destructive replacement
  code, so an assertion that the installer never deletes a slot would be false.
- Replacement calls `rename` at `0x6281c4`. Nonzero return branches to a fallback
  containing **`FileUtil::CopyDir` at `0x628510`**. Therefore the implementation
  is not universally a single atomic rename transaction. CopyDir itself is
  `[0x64e420,0x64e5d4)`; fallback/error guarantees remain unqualified.
- `createPackageDataDir(..., true)` at `0x628208` constructs `/data/` and calls
  `MakeDirs` at `0x62189c`; no deletion appears in that helper's own body. This
  supports a separate data path, but does not prove complete data preservation
  through other flags, migrations, callbacks, GC or failure paths.
- The observed mutex region `0x628230..0x628258` updates the registry map.
  It does not itself span extraction or rewriting. Outer task serialization and
  exclusion of launches/other installers must be established separately.

### ELF identity rewriting and loader

- After rename, `chrpathSoFiles` is called at `0x6281ec`. It seeds `srand` at
  `0x625350`, calls `rand` at `0x625368`, and calls `patchelf_rpath_deps` at
  `0x625658`; library filename rename occurs at `0x62588c`.
- `patchelf_rpath_deps` reaches internal helper `0x6368f0` via calls at
  `0x6384e8`/`0x63852c`/`0x63869c`. In the inspected helper region, direct calls
  reach Elf64 `replaceNeeded` at `0x636d54` and Elf64 `modifySoname` at
  `0x6371f8`/`0x63722c` (Elf32 equivalents at `0x636ad4`, `0x637024`,
  `0x63704c`). This establishes a real install-to-patchelf call chain, not just
  exported methods coexisting in one ELF. Exact option predicates are pending.
- A nonzero patchelf result at `0x625658` takes a logging/continue path near
  `0x625670..0x62567c`; the caller does not establish every rewrite succeeded.
  Random suffix generation alone is not a collision-proof identity contract.
- `dynamic_load_jsapi` calls `dlopen` at `0x612624`, `0x612f54`, `0x613238`,
  `dlsym` at `0x612788`, `0x612a54`, `0x613078`, and **`dlclose` at `0x6130a0`**.
  It would also be false to claim there is no dlclose anywhere. Successful
  handle retention, global loader cache, dependencies and all call lifetimes
  still need tracing and mapped-inode observations.

### Registry persistence is not crash-atomicity

Y07 `PM::sync()` is one branch to `persist@plt`, not the POSIX sync syscall.
Execute calls it at `0x628260`, then calls `persist` at `0x628268`.
`FileUtil::WriteStringToFile` is `[0x64e5e0,0x64e880)`; its inspected body uses
`basic_filebuf::open` (`0x64e6bc`), ostream insertion (`0x64e6ec`) and close
(`0x64e6f4`), not a visible temp-file/rename/fsync transaction. The complete
persist-to-file call chain has not been resolved. This is a missing durability
proof, not a claim that every registry write necessarily uses this utility.

### CLI response boundary: Y02

Y02 stripped CLI install handler is `[0x1680,0x1750)`, not an exported symbol.
It formats `{"path":"%s"}` at `0x16c0`, calls POST wrapper `0x1510` at
`0x16e4`, prints `install:` at `0x16f8`, then response body at `0x1700`.
The receive helper is `[0x1140,0x1450)`: recv at `0x128c` loops until zero/EOF
at `0x1294`, then parses HTTP status/body and closes at `0x13c4`.

**Transport correction:** despite `127.0.0.1` and port 5556 arguments at the
call site, the actual helper calls `socket(AF_LOCAL, SOCK_STREAM, 0)` at
`0x1198` and connects a `sockaddr_un` at `0x11d0`. Its embedded path is
`/var/run/miniapp-dbg.socket` (`.rodata` offset `0x30`, VA `0x23c8`). This is
HTTP framing over a Unix socket, not evidence of a TCP request to port 5556.

The install command prints a non-null response without testing its HTTP status
there. Main's zero-return path at `0xe64` also does not encode install success.
A parser expecting stdout to be *only* JSON will reject the real `install:`
prefix. Neither process exit zero nor socket EOF proves retirement, durability
or successful bytes. Y07 CLI has separately hashed identity; identical handler
offsets/behavior were not presumed from its equal file size.

## Smallest Remaining Qualification Work

1. Bind the **actual resolved implementation closure** on each device: MiniApp,
   Falcon, CLI, proxy, task/looper provider, minizip/zlib I/O, C++ runtime, libc
   and loader, plus dynamically loaded relevant helpers. Falcon imports
   `Handler::postAndWait` and `jquick_mutex_lock`; its NEEDED list includes
   `libJQuickBase.so`, `libquickjs.so`, `libz.so.1`. The pulled four-file set
   lacks these providers. Their names alone do not resolve symbol ownership.
   No matching files were found in the bounded local stock-directory search;
   this is not proof that no local copy exists elsewhere. Firmware build-path
   RPATHs also make a NEEDED-only inventory insufficient. Record runtime paths,
   hashes, process birth, build identity and relevant symbol bindings.
2. Close the handler, callback, file-I/O, CopyDir, deletion, persistence, GC,
   loader identity and launch-exclusion paths, including failure branches.
   Binary disassembly plus dependency binding is a possible review input;
   original source could reduce uncertainty but is not logically unique.
3. Only under separately authorized current-source launch/archive preflight,
   run a bounded real actor install with a fully verified ordinary AMR, sealed
   memfd reader path, exact CLI response capture and monotonic event times.
   Observe the actual reader process opening the descriptor path and its final
   read/close before the owner releases it; a host-side mock cannot supply this.
4. For retained-framework A/B qualification, hold/read old-slot inodes, hash
   their bytes before/through/after install, bind mapped device/inode identities,
   compare ELF SONAME/NEEDED/RPATH transformations, and verify the new complete
   tree with only precisely audited transformations. Include failed rename,
   repeated updates/collision controls and unchanged user-data manifests.
   Merely seeing different `a`/`b` paths is insufficient. The existing ordinary
   harness already waits for slot settling: `installed_launcher_smoke.py:259`
   explicitly notes acknowledgement can precede old-slot retirement.
5. For no-reference qualification instead, prove every package map/FD/cwd/root
   reference absent without MiniApp/self exceptions, plus an enforceable
   install-through-launch exclusion interval. A Home action is not itself that
   proof. No mutation or new experimental receipt was produced here.

These are scoped proof obligations, not a request to import a whole SDK or to
expand support to unrelated frameworks. Failed or missing evidence keeps the
native install capability unavailable with an explicit UI reason.

## Next Minimal Read-Only Observation

First bind the missing task provider to the actual current process. This command
does not invoke CLI, Home or an application, and does not install or create files:

```sh
adb -s MEA2300009007113 shell 'pids=$(pidof miniapp) || exit 1; for p in $pids; do echo "PID=$p"; cat /proc/$p/stat || exit 1; cat /proc/$p/maps || exit 1; cat /proc/$p/stat || exit 1; done'
```

Check matching process birth in both stat records and locate the mapped provider
paths; deleted/unreadable/ambiguous entries are unresolved, not exemptions.
For Y07, repeat with explicit serial `7G12000010905426`. This command is proposed,
**not executed in this audit**. It binds paths only, not complete implementation
identity; the next read-only step is hashing the resolved providers and checking
their exported `postAndWait` implementation. A later pull/audit can then target
one small provider rather than waiting indefinitely for unavailable SDK source.

## Host Reproduction

Use the pinned tool and existing files; no source download or build is required:

```sh
OBJ=/srv/wpe-build/research/chromium/chromium-150/third_party/llvm-build/Release+Asserts/bin/llvm-objdump
ELF=/tmp/pen-update-readonly-5a5gvcrm/Y07-libfalcon.so
sha256sum "$ELF"
nm -D -S --defined-only -C "$ELF" | rg 'installPackage|miniUnzip|modifySoname|replaceNeeded|chrpathSoFiles'
readelf -Wr "$ELF" | rg 'a04f00|a20048|postAndWait'
"$OBJ" -d --no-show-raw-insn --start-address=0x620a10 --stop-address=0x620bf4 "$ELF"
"$OBJ" -d --no-show-raw-insn --start-address=0x6280cc --stop-address=0x628278 "$ELF"
"$OBJ" -d --no-show-raw-insn --start-address=0x65b830 --stop-address=0x65bbfc "$ELF"
```

Verification for this delivery is the actual host ELF inspection and recalculated
hashes above, not a rebuilt binary, device experiment or passing runtime test.
