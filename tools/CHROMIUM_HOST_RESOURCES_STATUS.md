# MiniApp Host Resources Across Ten Browser Sessions

## Why This Measurement

The firmware logs a missing jsapi_check_unload symbol and retains historical
browser bridge libraries in MiniApp. Missing code-unload permission does not
prove that each normal Home/re-entry leaks another copy. Conversely, terminating
Chromium children alone does not prove that the host's resources are bounded.

The supplied SDK has no documented callback/template quiescence guarantee. An
existing Camera module records a real SDK-worker jump into unmapped plugin code;
an old diagnostic observer uses NODELETE specifically to keep late callbacks
safe. Neither is evidence that returning 1 from the browser bridge would safely
free its code. No blind unload callback, NODELETE workaround or log suppression
was added to the production JSAPI.

## Measurement Method

The actual independent 8450 native AMR is installed once. Ten physical
write/Home/re-entry cycles run with MiniApp alive and unpaused. Native supervisor
and storage-callback receipts must report orderly shutdown after every Home.
The final round is read-only, checking the ninth persisted write. No WPE import
or existing test data is used.

Read-only host snapshots are taken before installation, after each Home, and
after passive waits of 10s then 20s. They record:

- PID and birth before/after sampling, rejecting pause, exit and PID reuse.
- Kernel smaps PSS/RSS/private/swap fields and a total host FD count.
- Named browser bridge file mappings under app8450 only. Objects are identified
  by device/inode, not just path: different deleted versions with the same name
  must not collapse into one object. Multiple segments of one object are grouped.
- Only opaque identity hashes and aggregates enter receipts; raw smaps paths and
  address ranges are not published. Missing fields/data fail rather than becoming
  zero. Sampling wall time includes ADB/proc work and is not CPU usage.

These samples happen after browser exit, not during frame/latency measurement.
The collector checks exact backing-set stability after the first Home. If a
different firmware legitimately unloads old objects, that conservative check
would need an active-session reference and explicit retirement accounting; a
set change alone must not be described as a leak without inspection.

## First-SKU Result, 2026-10-15

Receipt: `/srv/wpe-build/chromium-pen/logs/native-host-resources-20261015-a/receipt.json`.
CPU/native 960x266, stock MiniApp PID1831/birth1310, one installation, no live
sites or cloud games. The initial six historical bridge objects account for
2464KiB named PSS, not six times their disk/debug-file sizes.

| Stage | Bridge Objects | Named Bridge PSS KiB | Host PSS KiB | Host FDs |
| --- | ---: | ---: | ---: | ---: |
| Before install | 6 | 2464 | 332796 | 79 |
| First Home | 7 | 3000 | 315068 | 79 |
| Tenth Home | 7 | 3000 | 315068 | 79 |
| Passive +10s | 7 | 3000 | 315056 | 79 |
| Passive +30s | 7 | 3000 | 315056 | 79 |

All intermediate post-Home snapshots retain the exact same seven objects and
3000KiB named PSS. Whole-host PSS ranges 315056–315069KiB; FDs remain 79 in all
13 snapshots. Mean sampling wall time is 277.8ms. The initial-to-first-Home PSS
drop is not credited to a Chromium optimization: stock apps and framework caches
also live in this host, and this is not a controlled allocation attribution run.

Ten orderly Home exits take 0.536–0.772s. Ready observations are 0.860–0.942s;
these are functional samples, not cold-start/performance promotion. Nine trusted
Cookie/LocalStorage/IndexedDB writes survive all nine subsequent entries. Every
owned capture endpoint and browser child group is released before sampling.
Final cleanup removes the test app, server, forward and transfer directory; no
GPU module is loaded, taint remains zero and WPE package/user data are untouched.

This supports **no per-entry named-mapping/FD growth in this same-install CPU
case**. It does not resolve historical-version retention across package updates,
attribute anonymous SDK/bridge allocations, prove every callback drained, justify
safe dlclose, or certify long-term/GPU/second-SKU behavior. Native host residency
is not added to previous browser-group PSS from another workload/time.

## Artifact And Tests

Runtime and native binaries are unchanged from the library/Tab batch:
`pen-m150-37e112d52738-c9916d58`. The package builder verifies the 85 AArch64 ELF
closure/ABI and archived file hashes. Private AMR
`miniapp-znptks8f/8001779591038450.1_0_0.amr`, SHA256:
`c216e3177470157631ab0ee7a9da4972af14c4a3f2e1f13f0a8f7f4d8300ebfb`.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/miniapp_session_trial.py \
  --serial <verified-first-SKU> --archive <matching-data-seat-AMR> --output <fresh-directory> \
  --touch-actions --storage-actions --host-resource-actions --rounds 10 \
  --require-orderly-stop --media-fixture-directory "$PWD/chromium/tests/fixtures"
```

Host tests cover inode-versus-path identity, foreign/deleted mappings, truncated
smaps, new backing objects and PID reuse. Actual CLI preflight rejects existing
test data before the extra sampler or any installation/deletion. Full npm test
including production native ASan/UBSan passes. No new native engine/JSAPI build
or RAM-saving change is claimed for this diagnostics-only batch. Public release
and the full adaptation remain unaccepted.
