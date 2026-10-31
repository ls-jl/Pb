# Native Cookie Policy And Worker Storage Evidence

## Scope And Test Boundary

First ARM64 SKU only, native 960x266, CPU-clean Pen Browser. Native menu taps
change Cookie policy and confirm current-Profile site clearing. Browser
implementation is unchanged: this batch closes previously missing functional
evidence, not a claim of a newly fixed engine fault.

Service Worker and Secure/SameSite=None Cookie tests run on actual loopback
origins `http://127.0.0.1:49153` and `http://localhost:49153`. They are distinct
sites, both trustworthy under Chromium's normal loopback rules. No certificate,
secure-origin, SameSite or site-isolation override is used. CDP reads state and
navigates the fixed local fixture; writes/menu actions come from actual evdev
taps or the explicitly instrumented cross-site child.

The device diagnostic server binds only 127.0.0.1, expires after 600 seconds,
serves three exact static routes and reports only two fixed synthetic Cookie
booleans. It never logs Cookie headers or serves directory listings. Source,
ELF and transported files are hashed. PID/executable/birth guards own cleanup.
No server, fixture or diagnostic binary enters the AMR.

## Successful Integrated Trial

Private receipt `native-privacy-extended-20261015-d`:

1. DEFAULT and a system-keyboard-created Chinese-named Profile each receive
   distinct Cookie, LocalStorage, IndexedDB and CacheStorage markers plus a
   registered Service Worker. Switching returns the correct active marker and
   registration, never the other Profile's state.
2. Accept-all exposes the child's Secure/SameSite=None Cookie and sends it in
   a real same-origin child request. No-third-party hides it from the iframe
   and omits it from the request while first-party data stays available.
3. While blocked, a physical fixture action attempts a different child Cookie
   value. After restoring accept-all, the child performs **no write**: the old
   marker returns, not the blocked replacement. DOM and server observations
   agree. The collector rejects fixtures that silently rewrite during this
   read-only restoration control.
4. Existing accept-never/read/write and restore-all checks also pass. Current
   Profile clearing removes first/third-party Cookie, LocalStorage, IndexedDB,
   Service Worker registration and CacheStorage. The reloaded child is read-only
   and empty; it does not recreate the Cookie being tested.
5. The other Profile's marker, Service Worker and cache survive. Browser history
   and bookmark remain. Guest accepts temporary worker/cache data, then starts
   empty on re-entry. Home from Guest restores persistent DEFAULT with its
   worker/cache and all three existing storage markers intact.

Two Home rounds are orderly: ready 0.957/0.934s, cleanup 0.979/1.158s. These are
functional timings, not performance acceptance. Post-Home read-only audits show
one DEFAULT, deleted owned Profile absent, no Guest browser rows/files, 0600
database/key/Cookie files and encrypted synthetic Cookie value. Stock MiniApp
PID/birth 1839/1309 remains running; owned browser children, plane, test app,
forwards, HTTP server and transfer directory are released. Taint stays zero;
no GPU module is loaded. WPE data and outputs are untouched.

## Retained Failures And Tool Checks

- `-a` passes the earlier read/network/worker/cache matrix but does not prove
  blocked writes with distinct values; it is not promoted to that stronger gate.
- `-b` fails a collector expectation: restored child frames were changed to
  read-only, but the initial assertion still expected a write. It is retained
  as failed; no browser fault is inferred from it.
- `-c` fails before the server READY line. No errno was retained, so its precise
  cause is not claimed. Listener error diagnostics and normal port reuse were
  added; the final integrated run is `-d`, not a relabeled failure.
- A subsequent request-buffer initialization guard is covered by ASan/UBSan,
  including shutdown with an empty client connection. Final-source ARM64 helper
  startup/empty-connection shutdown is separately recorded as
  `native-privacy-http-final-20261015-a`; it does not rerun the browser matrix.
- Server tests reject traversal, unknown routes, symlinks and POST; worker MIME
  and shutdown are checked. Fixture tests prove read-only checks never write.
  Ownership tests refuse reused PID termination. Existing-data preflight rejects
  before installation, helper deployment or data changes. Full `npm test` passes.

## Artifact And Remaining Gates

AMR `miniapp-hdhcgso8/8001779591038450.1_0_0.amr`, SHA256
`ed8516679e505df81c9a902c7fdf0d0a8e89fbacaef1891a3ea88bd8dccf358d`.
Runtime remains `pen-cpu-m150-54b5833e22ff-ba0caed1`; 75 AArch64 ELF ABI/closure
and archive hashes pass. Native ELF supervisor/spawn startup is unchanged;
there is no run.sh. Private receipts contain the fixture/server fingerprints.

This does not accept partitioned Cookies, Storage Access API, every site/worker
lifecycle, GPU/portrait privacy, a second SKU, permission capture denial, sandbox
or public release. Guest lifetime across rotation/GPU restart remains separate.
Full browser adaptation is still active.
