# Production Security, Session Swap And Extensions

Implementation baseline: `dev@6861819`, 2026-12-03. Keep the application ID,
version, existing data and firmware unchanged. This is not release acceptance.

## Batches

- [x] Recheck four-device namespace/seccomp prerequisites.
- [ ] Introduce per-process security-mode evidence and compatible UID isolation.
- [ ] Separate privileged host ownership from nonroot browser ownership without
      weakening existing private-file and peer-credential checks.
- [x] Implement an application-private 1 GiB swap owner and wire normal supervisor
      exit and update-release checks; validate the native owner on all four pens.
- [ ] Qualify the assembled ordinary runtime's swap UI/status and restart matrix.
- [ ] Add managed local CRX3/ZIP/directory installation, permission confirmation,
      stable identity, transactional upgrades and complete uninstall.
- [ ] Validate extension runtime/UI/Profile/Guest behavior and ordinary CPU/GPU,
      media, keyboard, Home and update handoff on all four devices.

## Confirmed Boundaries

The reviewed original kernel configuration disables namespaces, seccomp and
zsmalloc. Earlier Orange/Y07 syscall tests rejected both namespace and seccomp
primitives; current read-only checks find no zram device on any of the four
pens. Retest actual primitives before reporting current sandbox support. Do not
describe a UID drop or a successful no_new_privs call as a Chromium sandbox.

Temporary swap belongs under the application's existing private work directory,
not /tmp or the firmware swap directory. Never alter system swap, fstab,
swappiness, accounts, kernel, boot or device tree. Only delete an inactive file
after matching its owned inode. Failed swapoff retains the file and records the
failure for the next startup. Normal browser exit must first stop consumers;
update installation must not proceed while temporary swap cleanup is pending.

Zram is optional: keep an existing system configuration, but do not add new
kernel modules for it in this batch. Native code and engine changes retain their
existing single-source/patch-series arrangement. Focused tests certify their
exercised paths, not unbuilt binaries or hardware behavior.

## Native Checks, 2026-12-03

Fresh source-built probes pass ARM64 and actual glibc 2.31 provider checks.
Orange, Y02, Y02-1 and Y07 all reject nonroot user namespaces, privileged
PID/network namespaces and seccomp filter installation with EINVAL(22).
Removing --no-sandbox cannot supply these missing kernel primitives.

On all four, the production SessionSwap owner creates and activates its 1 GiB
file inside an isolated application-data test directory, successfully swapoffs
and removes it, and preserves the original system swap inventory and MiniApp /
boot identity. No application is installed, no user data is edited, and helpers
and test directories are removed. This does not measure memory savings or prove
cleanup under system-wide swap exhaustion.

The owner uses a private inode-bound lease and flock, including a lease FD
inherited by privileged swap commands. A timed-out command prevents reuse;
failed swapoff retains the active file. It uses neither swapoff -a nor global
swappiness changes. Supervisor integration starts preparation off-thread,
reuses it across in-process restart generations, and refuses OTA release when
cleanup fails. Exit-72 host restarts currently clean and recreate the swap;
cross-supervisor lease reuse remains part of the pending lifecycle integration.

Production ownership/recovery tests and actual-supervisor startup and memory
containment tests pass ASan/UBSan. Device observations and source/binary receipts
remain outside Git under `/srv/Pb-build/Pb/builds/security-swap-20261203`.
The normal browser binary and installed AMRs are unchanged by these probe runs.
