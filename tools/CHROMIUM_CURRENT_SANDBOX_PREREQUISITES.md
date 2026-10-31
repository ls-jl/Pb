# Current Device Sandbox Prerequisites

## Scope, 2026-10-24

The production-release gate is revisited on the two currently connected ARM64
pens, not inferred from an older first-SKU result or an existing sysctl.
Production browser/runtime/driver/data code is unchanged. No browser, Weston,
camera, microphone or game is started. No kernel/boot/DT, system policy,
accounts, device permissions or module is changed; no setuid executable is
installed. The user forbids changing the system kernel.

The existing `chromium/platform/sandbox_probe.c` runs each test in a finite
child. It drops to UID/GID65534 before user-namespace and seccomp tests. A
separate root-child test checks the PID/network primitives needed by the
alternative privileged-helper path. ID-map writes are child-local and occur
only after successful user-namespace creation. The main MiniApp/ADB namespace
and credentials are never changed.

## Actual Results

| Primitive | Y07 | Orange |
| --- | --- | --- |
| Nonroot `unshare(CLONE_NEWUSER)` | rejected, `EINVAL(22)`, stage `user_unshare` | same |
| Privileged PID/network `clone()` | rejected, `EINVAL(22)`, stage `pid_network_clone` | same |
| Nonroot seccomp filter installation | rejected, `EINVAL(22)`, stage `seccomp_install` | same |
| Parent `PR_GET_SECCOMP` | -1, `EINVAL(22)` | same |
| Aggregate `kernel_feasible` | false | false |
| Production Chromium sandbox verified | false | false |

Both probes reach the tested syscalls, rather than failing at identity drop or
allocation. `PR_SET_NO_NEW_PRIVS` alone succeeds but is not a syscall filter.
The exposed `max_user_namespaces` values3368/3453 and user-namespace links are
not proof that new namespaces are allowed. `/proc/config.gz` is unavailable;
these observations do **not** identify exact CONFIG values or distinguish every
vendor restriction from missing implementation. They prove rejection in these
examined runtime contexts, not universal behavior on every5.10.160 kernel.

Installing a setuid helper alone cannot supply the rejected primitives. Do not
change immutable acceptance flags, substitute root/no-sandbox for isolation,
retry an unsafe KO or attempt kernel hot patches. Keep the authorized development
exception explicit. Conditional Mali redistribution/source compliance and
browser sandbox acceptance are separate gates; this is not a blanket GPU ban.

## Evidence And Failure Retention

Private evidence directory:
`/srv/wpe-build/chromium-pen/diagnostics/sandbox-current-20261024-bi`.

| Artifact | SHA256 |
| --- | --- |
| Unmodified probe source | `0e6c9feb1f1086b68f12699d38d21e854d39e14cf3049498705eadb62b0a97c0` |
| Newly compiled AArch64 helper | `f2080f0944a8495c776dc73bb1f9237315f5bde98ea433440426718f3b6bb0a9` |
| Initial Y07 controller receipt | `595dc94ec9dbec274a5270d2829970beef7895b66e5e14e17808918c2aaa823b` |
| Separately recovered Y07 native observation | `c297643421bfb80956adebefdb967aa67dea277f892450ba79d91b560cb8541f` |
| Completed Orange receipt | `cc95e538fd663cd2455b9bfe362adeca0ebe6eced87ff09ef6ffd115b8f04bc0` |
| Final explicit-SKU controller | `d906661b631b5807c15325d9fe9c86071156456dbd62d03c6e8568c4c6c1795f` |

The first inline controller stripped the shell-completion framing before
parsing, so failed before creating a device directory. The first saved controller
then rejected an extra blank line between the native JSON and exit marker on
Y07. That receipt remains a **failed controller**, with remote cleanup and
unchanged host state. Its source-bound native JSON and exit3 are recovered
separately from the immutable error log; Y07 is not rerun to erase that failure.
The original controller text is retained. The corrected controller parses the
last explicit status delimiter and runs Orange only, completing with exit3 as
expected for unsupported prerequisites. No observation timeout causes a restart.

The helper is built with Clang18/LLD18 and the isolated Debian ARM64 sysroot;
ABI verification passes `GLIBC<=2.36 / GLIBCXX<=3.4.29`. Six existing host gate
tests, including the actual seccomp self-test under ASan/UBSan, pass. Their log
SHA256 is `7f1f039f0c5815722ef56840b39ad38de2a16b2590871c771d5159de730a2b5f`.
Host capability success does not certify either target. No engine rebuild,
new AMR, public promotion or whole-engine sanitizer claim is made.

## Cleanup And Next Boundary

Both exact temporary directories/helpers are removed after hash checks. All
probe children are reaped; no browser/compositor/supervisor/probe remains.
Before/after boot, MiniApp PID/birth, module list, namespace link, taint and
framework crash counter match. Y07 retains MiniApp273/birth89 and boot
`a352f245-567b-49d6-a2a1-75a1a86c3b7d`; Orange retains MiniApp2000/birth1295
and boot `8dd91409-c40a-4cb9-93af-befdf8c4ea16`. Taint stays0, Orange crash1
and unrelated PenChat3897/birth3296354 are preserved, Y07 GPU stays suspended.
WPE8449, user data, original drivers and the reference kernel source are untouched.

Current firmware cannot be promoted through either examined upstream sandbox
prerequisite path. A real sandbox-enabled runtime still needs its own nonroot,
namespace/filter, broker/device-ownership and end-to-end browser validation;
these negative probes provide none of it. The full adaptation goal remains
active: continue permitted functional/performance work, but do not relabel
the current development artifacts as production-safe public releases.
