# Final WPE GitHub Snapshot

2026-10-19: published the final pre-Chromium WPE source tree to
[`wpe-final-source`](https://github.com/ls-jl/WPE4YDPv2/tree/wpe-final-source),
commit`5c5992336b34d75e01d4ce42169f2b5890d77705`.

The source snapshot matches`e0efd6638eef0fa9a270161b36d61e8935096356`, with
only a publication note added and the two new binary artifacts omitted.
Its last packaged runtime is from`33e1537`. Remote`dev`/`main`, local history,
the active Chromium branch and uncommitted work were not rewritten.

## Why A Source-Only Branch

The unpushed intermediate WPE history contains old private GPU AMRs with Mali
and KO payloads. Pushing that ancestry would upload them even though the final
package excludes them. An independent snapshot parented at the existing remote
`dev` avoids publishing those intermediate packages without rewriting history.

GitHub then rejected the two final LFS uploads with:
`This repository exceeded its LFS budget.` The source-only branch intentionally
omits those new pointers rather than presenting unavailable downloads:

| Artifact | SHA256 |
| --- | --- |
| Public CPU AMR | `b3ce392beac43480dba0ada9ac01289a692a2dfb57c71905f9c588bd889b2cf1` |
| Canonical WebKit ELF | `c21f52147ec9ae082da3fa719e8f1cd5e5646eec855c01d04db1f4698de98811` |

Both remain in the local LFS store. The local unpublished`wpe-final` branch
at`b6573c025bc9bdb9fe2d8b1c77c3635d1691aca3` preserves the exact full tree.
Do not push the original private-package ancestry to work around the quota.

The final AMR hash, one-WebKit-ELF layout, private-blob scan and current LFS
objects were checked. The remote branch hash was verified after pushing.
No new hardware test or blanket legal-release acceptance is claimed. Existing
third-party notices, source patches and documented device limitations remain
applicable. Binary publication still requires resolving the GitHub LFS quota.
