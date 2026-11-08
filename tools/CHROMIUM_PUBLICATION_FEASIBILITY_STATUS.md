# Publication Feasibility Audit

## Scope

2026-11-04. Follow-up to the camera1.0.7 candidate. Its GPU AMR, release notes
and original receipts remain immutable; nothing is published or installed.
No production code, acceptance flag, public verifier, kernel/boot/DT, account,
device permission, sysctl or host security setting is changed. Device activity
is limited to finite, child-isolated prerequisite probes on idle Y02/Y07.

Private evidence root:
`/srv/wpe-build/chromium-pen/deliveries/publication-feasibility-20261104/`.

## Matching Kernel Materials

All three packaged modules match the actual preferred-source kit, ELF metadata,
configuration,37 ordered patches and original build receipts. The exact source
manifest is `ed7490d1ec047da89258fbefe42e0bcfdc84774e2b91056a967fd077cf129b7c`;
archive SHA256 is `1b089e57ffa96d6b5064dbdc0aecdeb6e847540ec448f356c85fb5bc4d8df2ae`
(253390828 bytes). The earlier managed-G17 companion is not substituted.

The fixed non-Android base is commit `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
Its complete single-commit Git snapshot, preferred sources, notices, original/
Mali/helper configurations, reference/selected symbol lists and controllers are
present. Reference symvers are explicitly not genuine stock Module.symvers.
`stock-source-audit.json` binds each KO to its exact source and receipt paths.

### Fresh Offline Rebuild

Using the unchanged current controllers, verified GCC10.3, the matching source
kit's config and a clean pinned base tree, new output directories independently
compile the Mali aggregate and both helpers, then perform final Kbuild linking.
All three resulting KO byte hashes equal the1.0.7 payload:

| Module | SHA256 |
| --- | --- |
| `bifrost_kbase.ko` | `f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670` |
| `pen_gpu_power.ko` | `fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31` |
| `pen_gpu_platform.ko` | `f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a` |

The fresh aggregate also equals original hash
`c736f8971ff8cd45bd06182d815dac2eb1ee9c02240a90f43302a93a79840d0b`.
Original source/toolchain postchecks pass. Evidence: `offline-rebuild.json` and
the three `rebuild-*.log` files. New outputs are under
`/srv/wpe-build/chromium-pen/build/release-stock-rebuild-20261104/`.
No rebuilt KO is loaded, packaged or promoted. This is fresh module compilation
and linking using the same verified base/toolchain installations, not a new
system kernel, an extracted-kit recipient rebuild, whole-stock-ABI proof or a
legal/public-release ruling. Original false declarations are not rewritten.

### External Validation Inputs

Stock Image, live kallsyms, derived export proof and resident scaffold all exist
locally and match the original receipts. They are used by the final-link
controller to validate stock ABI/export/scaffold correspondence; they are not
missing Mali implementation source. The kit intentionally excludes them.
Its provided selected symvers do not replace that controller's stock checks.

Their exact bytes are additionally archived in the owner-only
`stock-abi-validation-inputs.PRIVATE-DO-NOT-PUBLISH.tar.gz` (4458683 bytes), SHA256
`75afcd73dc8d84d7f0463235a6591522d1870067d08f88cba9c77e61e5c52841`.
`private-abi-attachment.json` and the internal input manifest bind all four
files. This is a private technical attachment, not permission to redistribute
firmware/export/scaffold material or a replacement for preferred source.
Public corresponding-source sufficiency and distribution rights remain for
separate review; no further device extraction or credentials are needed for
the demonstrated local rebuild.

## Distribution Plan

The configuration session's plan is
`/srv/wpe-build/chromium-pen/deliveries/stock-source-transport-ed7490d1-20261104/publication-plan.json`.
Browser-side local audit verifies exact AMR/KO-to-source-manifest correspondence,
every planned file's size/hash, ordered part bytes and reconstruction of the
original archive. Both parts are under200000000 bytes. The plan projects about
461MB total, within the existing1.5GB mirror limit. No quota/auth change or
duplicate publication is required for transport.

`transport-binding-audit.json` is local evidence only. Planned immutable URLs
are not completed dual-node delivery evidence. HTTPS/HEAD/ETag/Range, complete
independent download/reconstruction from both nodes and source-sufficiency
review are still separate gates. The public verifier currently unconditionally
rejects KO payloads before source transport handling; there is no existing
source-delivery receipt entry to promote stock ownership. It is not altered
merely to make the candidate green while other prerequisites fail.

## CPU Counterfactual

The existing `cpu-clean` assembler builds a separate alternative without GPU
staging, Mali, any KO or native GPU owner, while retaining the same camera-fix
engine, native keyboard/resources, update code, capture consent, direct MPP,
SHM decoder output and encoder. No files are manually deleted from the GPU pack.

Alternative:
`/srv/wpe-build/chromium-pen/alternatives/publication-feasibility-1.0.7-cpu-clean/8001779591038450.1_0_7.amr`.
Size111677402; SHA256
`95a95207bbce11824b0fae000e27f298cae8e6fede3f793c9042f775cfebf120`.
Assembly, current-source archive admission and ARM64 ABI/dependency closure pass;
39 distribution tests and3 CPU/VPU contract tests pass. No actual browser/UI,
camera, update-install or performance acceptance is inferred. It is not installed
or a GPU feature/performance equivalent. Do not silently replace the GPU release.
An existing-device-only GPU variant likewise cannot supply Orange/Y02 GPU startup
when its required node/driver is absent; it is not a generic substitute.

The CPU archive clears the KO/Mali inventory blocker but the unchanged public
verifier still reports four blockers: development no-sandbox startup,
cooperative platform/input acceptance, source/full-release acceptance and sandbox
acceptance. Removing GPU modules does not solve the release as a whole.

## Sandbox: Actual Platform Blocker

The compiled engine has `BUILDFLAG_INTERNAL_USE_SECCOMP_BPF()=1`. On Y02 and Y07,
the unmodified source-bound ARM64 probe reaches these actual syscalls:

| Probe | Y02 | Y07 |
| --- | --- | --- |
| Nonroot user-namespace creation | EINVAL22 | EINVAL22 |
| Privileged PID+network namespace clone | EINVAL22 | EINVAL22 |
| Nonroot seccomp filter installation | EINVAL22 | EINVAL22 |
| Parent seccomp query | EINVAL22 | EINVAL22 |

The nonroot children successfully drop to UID/GID65534; the seccomp case reaches
filter installation after no-new-privileges. Host enforcement self-test and all
six gate tests pass under sanitizers. Parent credentials/namespaces are unchanged;
children are reaped, temporary programs removed, and both devices' boot,
framework/capture process identities, modules and taint match before/after.
No browser, camera, microphone or plane is started. Receipt:
`/srv/wpe-build/chromium-pen/diagnostics/release-sandbox-20261104-v2/receipt.json`.
The first controller failed before mutation because Y02's user-namespace link
was unavailable; the corrected collector records that absence without skipping
the required syscall probes. Its failed log remains preserved.

These are context-specific runtime failures, not proof of exact unavailable
CONFIG settings (`/proc/config.gz` is unavailable). The combined namespace test
does not individually certify every namespace configuration. It nevertheless
does not establish either examined upstream sandbox prerequisite path; seccomp
failure alone is not cured by a setuid helper or by removing a command-line flag.

There are also real startup/ownership changes still needed: JSAPI currently
requires explicit development acknowledgement; supervisor unconditionally uses
`--no-sandbox` (and disables the GPU sandbox); MiniApp/children run as root;
upstream zygote rejects root without that switch. Profile/IPC directories are
root-owned0700 and DRM/input/camera nodes root-owned0660. A legitimate production
path requires a tested nonroot identity and narrowly scoped broker/FD ownership,
not recursive chmod/chown of user data or green metadata flags. None is added.

## Decision Boundary

The source reconstruction and transport-size tasks have materially progressed.
Current stock firmware plus the no-kernel/no-new-privilege boundary still cannot
be certified for secure public browser delivery. CPU cleanup does not change
that result. No amount of local accepted-flag editing supplies those primitives.

The minimum next choice is continued clearly-labelled private development
testing through an already authorized personal retrieval path, or a separate
production effort on firmware/platform with demonstrable namespace/seccomp
support and an authorized nonroot/broker design plus full acceptance. The user
has forbidden changing the system kernel; this audit does not request or perform
such a change. Source-distribution sufficiency/rights review and real dual-node
delivery evidence remain distinct prerequisites, even after technical rebuild
success. Do not ask the absent user to arrange a camera target for this work.
