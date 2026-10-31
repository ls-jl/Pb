# Mali Privileged Context Ownership

## Scope

2026-10-28, based on `adbb5c1`. GPU-primary Chromium remains the goal; this batch
continues stock driver retirement without replacing the kernel, WPE, installed
runtime or user data. The clean non-Android reference remains
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

The old actual scheduler methods reproduce duplicate release, a failed request
waiting forever for scheduling, and late failure being returned as success.
Old PM methods also invoke hardware idle after a proven fatal stop, including
when a temporary lease was acquired healthy and returned after failure.

## Implementation

The explicit `g17-privileged` target inherits fence/counter/context/physical-stop
gates, adds patch0031 and `pen_mali_privileged.c/.h`, and remains aggregate-only.

- Record the privileged owner at both real retain sites: new address-space
  activation and already-scheduled reference acquisition. A flag requesting
  privilege is not evidence that a reference was actually acquired.
- Change the private JM scheduling API to return an error. Check before
  admission, under scheduler locks, in the wait predicate and at final return.
  Both in-tree callers check it: counter-backend creation and dummy-job load.
- Reject failed, revoked or dying late activation before MMU assignment. A
  permanently failed device must not regain submit permission on ref return.
- Ordinary release consumes the real owner under queue/context locks; concurrent
  terminal retirement and later creator cleanup cannot decrement it twice.
  A temporary PM teardown lease spans the runpool return. No scheduler/context
  lock is held across the healthy-resume or fatal-physical-stop wait.
- Terminal retirement requires FAILED, physical quiescence, ring retirement,
  no pending/owned reset counter disable and GPU off. It marks privilege revoked
  before ordinary release. It does not clear global reset/module ownership.
- Wake ready, non-closing scheduler waiters on permanent failure, but do not
  touch unpublished/closing waitqueues. Notification itself releases no DMA.
- Notify PM teardown waiters immediately after physical and IRQ/MMU stop, before
  joining the counter worker. Late backend initialization runs outside the
  hwcnt accumulator mutex; its cleanup need not wait for a post-join signal.
- At the last normal PM idle, bypass hardware power policy only for the proven
  permanently quiesced state. Preserve logical counting, clock notification and
  zero-count wakeup. Unknown/powered states do not acquire this exemption.

Normal counter teardown still calls dump-disable before freeing dump mappings.
The existing acknowledgement patch retains an unacknowledged disable in
QUIESCE_PENDING and waits for the hardware/physical-stop transition; the new
ownership flag is not a replacement for that DMA proof. Unpublished constructor
buffers have not enabled dumping. Actual DMA and full backend/watchdog lifetime
remain part of the subsequent hardware/cohort acceptance, not host-spy claims.

## Evidence

`test_g17_privileged.py` compiles actual request/release, backend retain,
counter-backend create/destroy and PM bodies. Twenty candidate scheduler/owner
and creator cases plus six PM cases pass ASan/UBSan. Tests include duplicate
requests, pending/failed retain, late error, late activation, physical/counter
gates, wake scope, normal/partial creator allocation failure, and failure before
dump allocation. The release race holds two callers after both observed an
owner, rather than merely testing a second caller's early no-op.

Three old scheduler and two old PM controls reproduce their faults. Eight
mutations fail their intended assertions: unowned put, missing terminal gate,
missing final error check, missing actual retain marker, late activation after
revocation, omitted PM lease, unpublished wake and ignored creator error.
Context allocation/destruction, PM/MMU/runpool/workqueue/wait services are
explicit host boundaries; this is not browser or physical-DMA acceptance.

The completed pinned-GCC10.3/6-worker modular build is:

```text
/srv/wpe-build/research/mali-g17/compile-only-ykzd4799
aggregate SHA256 c530290d2e33077295db3e23d2505bd52b273273e6e4f98900d7ae2d794f0d55
receipt SHA256   c7ad4aa60d7535b89b0e7309931ef246721dba693b4a4d0a3136e523abeda6b6
```

Source/controller/toolchain postchecks are true; there are no new undefined
kernel/helper imports compared with the preceding context-drain object.

`test_g17_privileged_object.py` verifies actual ARM64 calls and their order:
failed notification, cancellation/privileged return/workqueue drain, PM get
before runpool put before PM idle, and early physical wake before counter join.
Both clients' saved error value and conditional cleanup branches are checked;
counter creation is inspected in its real inlined init wrapper. All25 negative
controls are refused, including deleted/inverted client error branches and
swapped PM/wakeup ordering. Inherited fence/clock/context checks still apply.

Private evidence is under `/srv/wpe-build/chromium-pen/logs/privileged-*`.
The full stable-input `PEN_G17_SOURCE=<reference> npm test` run exits0, including
the new actual-source cases; `npm run check` exits0 with the existing optional
cnpm recommendation. Current patches/overlays, source-test inputs, inspector
and aggregate match the immutable receipt. Final binding report
`privileged-final-binding-20261028.json` SHA256 is
`bc203bd18463b227530fcfe7e7cee6e33ca237ad4be67dc4a9d6c526959610b0`.
A successful source compile is not a device test.

## Remaining Gates

The subsequent [client/provider classification batch](CHROMIUM_MALI_CLIENT_FAILURE_STATUS.md)
adds a separately built helper and aggregate. Its Y02 helper-only loader check
is not a replacement for the global reset and hardware-fault gates below.

In the privileged batch itself, no new KO is linked, loaded or installed.
Y02/Y07 are online at inventory;
Orange is offline. Y07's stock Mali and existing application remain untouched.
The old runtime, worker admission hashes and matching-source kit stay paired
with their original modules. These source-only changes do not silently replace
an admitted module or re-label its old source archive.

Next, finish the actual hwcnt adaptor/watchdog and independent power-domain
owner audit, then return only the reset-owned PM/module reference after complete
software/physical retirement. Retained foreign/normal PM counter disables must
not be stolen. Global retirement waiters need a terminal permission distinct
from successful reset. Keep the reset-workqueue join and fence RCU barrier so a
last module put cannot unmap a still-returning callback.

After that, extend explicit linking/admission/native owner handling for the
matched candidate and perform real fault, normal load/unload, browser, sleep and
multi-SKU tests. New source/binary kits and public-license acceptance must match
the actual delivered bytes. Full Chromium UI/input/media/MPP and multi-device
goals remain active; this batch is not final GPU or public-release acceptance.
