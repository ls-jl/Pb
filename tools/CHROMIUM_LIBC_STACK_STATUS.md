# Exact Stock Libc Stack Attribution

## Scope, 2026-10-21

This follows `2cfc906`, using the unchanged46-patch diagnostic engine
`c05c91dc626737ca6a9e41597a17a143de8fb386aab9e715a90bbeeb26543e54`
and sealed AMR `cbeb732f336f34296364e4262fa5696e28192d823dccafa90f47b2aae4180a53`.
No Chromium, compositor, driver, rendering policy or memory setting changes.
The user's no-system-kernel boundary remains authoritative: no boot/DTB/kernel
replacement, module operation or force-load occurs. Orange's foreign PenChat
application is not operated; WPE8449 and user data remain untouched.

The existing bounded sampler gains optional version2 output, enabled only by
`--performance-stack-libc PATH` together with the existing isolated Y07 GPU
physical-scroll/engine diagnostic. Version1 retains its schema and behavior.
Sampling remains160 interrupts at nominal50ms spacing, one Browser-identified
Renderer main thread,48-frame bound and the same detach/deadline checks.
Only the register PC inside the additional verified libc range is retained;
libc ancestors, other libraries and JIT addresses remain unknown.

The explicit local stock file is compared with both `/usr/lib/libc.so.6` and
the Renderer's actual `/proc/PID/map_files/START-END` target before/after.
ELF layout/load bias must remain consistent. The SDK libc is different and is
not used. Y07's1392848-byte file has SHA256
`e48e3acd4455291f8efccfd51995da6a714b2f1cf71400641168ca9cee4dc18e`.
It stays private diagnostic material, not a repository/runtime dependency.

Host symbolization uses pyelftools only in the explicit libc mode. It accepts
size-bounded executable `STT_FUNC` intervals, preserving aliases/overlaps.
Hidden, zero-size, IFUNC implementation and uncovered addresses remain
unresolved; the nearest exported symbol is never guessed as their function.

## Actual Y07 Evidence

Private root: `/srv/wpe-build/chromium-pen/diagnostics/`.

- `paint-libc-y07-current46-20261021-a` fails readiness while the screen is off;
  it cleans up without sampling. One verified short power-key pair wakes the
  display, without backlight/settings writes or bypassing input authority.
- Retry `...-b` completes the input workload but the native sampler exits1.
  Its old redacted exception does not preserve the helper reason: it remains
  unknown, not retrospectively called a timeout. Failed receipts/traces remain.
- The adapter now retains bounded helper failures as private0600
  `*.failed.json`, never as valid samples. Its actual async-error fixture checks
  propagation, failure contents, permissions, absent success output and closure.
- Fresh `...-c` succeeds with160 observations over7.955s, four native-menu
  directions, scoped Mali/WebGL, settled pixels and complete Home cleanup.

| Current register PC | Observations |
| --- | ---: |
| Engine text |86|
| Exact libc text |70|
| Other unknown |4|

Of70 libc observations,66 have no bounded exported function:59 pre-stateS,
7R. Three others resolve to `__write / write`, one to
`__pthread_getspecific / pthread_getspecific`; all four have pre-stateR.
Nearest recovered engine ancestors for62 observations are
`ConditionVariable::TimedWait`, another is `ConditionVariable::Wait`.
These are not demonstrated direct callers or CPU percentages.

Actual stock-file disassembly at0x6e7f8/0x6e7fc loads syscall98 and executes
`svc`;0x6e800 follows it. The target UAPI identifies98 as futex. These sites
cover63 observations,58 pre-stateS. The disassembler's nearest exported label
is **not** accepted as a hidden function's identity. This supports a waiting
classification, not proof that libc copying dominates Paint or that the GPU
driver caused those waits. One R observation has a span-copy ancestor; it
does not establish a memory-copy bottleneck.

Busy samples still include BeginMainFrame78, RunPaintLifecyclePhase50 and
PaintTree36 R-state inclusive observations. Distributed layer/layout work
remains the next investigation; no dominant single function is established.
Do not shrink culls, skip painting, disable GPU or repeat rejected repaint/
NONBLOCK/external-clock experiments from these interrupted observations.

Total post-wait observed hold is43.685ms; request-to-resume upper bounds sum
543.213ms, maximum13.513ms. This is material observer overhead, not negligible
or a time-per-function measurement. KMS intervals remain P95=67.543ms,
P99=101.278ms: performance acceptance is still open. Settled pixels and software
completion do not prove absence of all physical tearing.

## Validation And Retention

Fourteen focused tests pass with the diagnostic venv, including real AArch64
ELF/dynsym parsing, actual sampler ASan/UBSan, bounds, mapped-file replacement,
version1/2 admission, aliases, unknowns and async cleanup. The system-Python
full suite explicitly skips the ELF-package-specific case; it is not hidden.
`npm test` passes on1058 unchanged inputs under `LC_ALL=C.UTF-8`.
An earlier direct run ends143 without a complete result; the first systemd
attempt fails the existing locale-sensitive Mali/readelf check under zh_CN.
Both logs remain. Neither is represented as passing. `npm run check` exits0
with existing optional cnpm and Node deprecation advisories.

| Evidence | SHA256 |
| --- | --- |
| `...-c/receipt.json` | `cca231f4eba216a15cf85b33d52ee465308c082ec04ff5ad652c96f4b14f87ae` |
| `...-c/performance-native/native-stacks-0.json` | `b5de5b72e19bb3ad65d14f8800ddd678e0b03ace4d5b481d481e7ffc86e27ae2` |
| `...-c/native-stack-analysis.json` | `ef5bd4a6936d445b4707571905ea9fb2b1040756a330f563b6a14d81e4c691aa` |
| `...-c/libc-ancestor-census.json` | `d54c442d953efec54899dd12dd821d7f9944e32d421a713e86e0920590f396b1` |
| `...-c/final-audit.json` | `cf67079ebaa67f764577aa3a3ab1713314fed5f9e40b417ea8763083bf9b24eb` |
| `libc-stacks-host-inputs-20261021-b.json` | `8497a56c69802b4472553e8de00a219ea8a56dab70e3335df53f13d193831076` |
| `../logs/libc-stacks-host-tests-20261021-c.log` | `c3d1f44a4684f464bb89a86517294dcdd10a43dbf705abf793b555a883133e79` |

Independent final audit confirms unchanged Y07 boot, MiniApp273/birth89,
taint0, absent crash counter, released plane75, no owned process/app8450/trial/
wake helper/forwarding, and built-in Mali suspended/load0. No kernel/module is
changed. This is diagnostic progress, not a new runtime, public release,
second-SKU performance, natural IME range/composition or full-goal acceptance.
