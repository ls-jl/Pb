# Capture Native Allocation Sampling, 2026-10-22

## Scope

The allocator counters in `CHROMIUM_CAPTURE_ALLOCATOR_STATUS.md` establish live
native growth, not its retaining owner. The explicit
`--capture-rtc-native-sampling` diagnostic now records bounded live allocation
stacks at warm, end and released phases. It requires isolated heap checks and
cannot run together with MemoryInfra tracing. It uses a64KiB random sampling
interval, no forced GC, no response-body capture, and at most16MiB per private
0600 profile. Weighted estimates are not exact RSS or an allocation census.
Synthetic V8 heap is reported separately; each allocation is counted once.

The sampler refuses pre-existing native recording, stops before a release
reload and on errors, and rejects empty warm native samples. Tests exercise the
real capture hooks, bounded parser, no-overwrite publication and stop retries.
Default/ordinary runs do not start sampling. Raw module names can include a
process command line: keep these files private rather than publishing them.

## Production Initializer Repair

The first explicit run, `current46-y07-native-sample900-20261022-h`, accepted
CDP calls but produced three empty profiles. It was interrupted and restored;
it is not a completed900s sample or evidence of zero native allocation.
Its receipt SHA256 is
`017248bd2deedc38083561f405208757d33359b8cdb568e2eb0ed1935ed54743`.

Source inspection found the independent embedder omitted Chromium's production
allocator-dispatcher initialization. `MainDelegate::PostEarlyInitialization`
now initializes `components/memory_system` with its Poisson observer, without
starting a profiling client or allocation trace recorder. The member outlives
the other delegate services. No Shell/test dependency is added; the actual GN
production-dependency gate passes11061 targets. Logs confirm dispatcher setup
in browser, renderer, GPU and utility processes. Before explicit sampling,
the real renderer has zero native samples and one synthetic V8 heap entry.

New unstripped engine SHA256:
`4dbbd50ac0bd655ed9ceddaa5ad6e2164504e66c5ef42c25ef0191913595973f`,
BuildID `1360216051c9bd32`. The same46 engine patches, Mali, MPP, cooperative
backend and fixed JSAPI are retained. Diagnostic AMR SHA256:
`f7bea1a3b0e62b16efeb6d175249f514c8dcec2a114c8fc7dfd1a41a2e6d8a6e`.
It is not an ordinary/public acceptance package or WPE replacement.

The new source-bound license profile is
`chromium/licenses/engine-metadata-d309-memory-system.json`. Only the reviewed
production BUILD.gn hash changes from the prior profile; no notice omission
is waived. The regenerated bundle checks274 components/282 original notice
files, manifest SHA256
`1797b0ada85af436725a8970bb1abb29005f0e173bed4b833cdd8e6ead1692f9`.
ABI, dependencies, source/overlay and Mali checks pass. This does not resolve
the separate patent, sandbox, kernel/source and public-release gates.

## Real Y07 Result: Still Failed

`diagnostics/current46-y07-native-sample900-20261022-j/receipt.json`, SHA256
`9b54ed301f7a62cddfc6a19e1a1f514b24faa929822ca84207241f4bdaa68030`,
remains failed at the unchanged32MiB sustained-growth gate around150s. The
actor reports restored=true. About10fps native H264 encode/decode, Opus and
DataChannel progress do not make this a successful15-minute soak.

| Phase | Native samples | Weighted live native bytes |
| --- | ---: | ---: |
| Warm | 169 | 11927552 |
| End | 599 | 40173568 |
| Released | 240 | 16252928 |

Sampling explicitly starts and stops. Profiles bind the same renderer PID and
birth identity. Matching ELF evidence checks the runtime BuildID and all35
allocated sections against the retained unstripped ELF. Symbolization uses
that ELF and module-relative return PCs, not a different engine's addresses.

Large end allocations originate in RTP H264 packet payload allocation,
incoming SRTP packet buffers, audio RTP allocation and send egress. Most
packet groups disappear on stop. Several remaining groups originate in
RTCStats-to-IDL String conversion. These are allocation sites, not GC roots;
do not label all retained memory a leak or sum callers on the same stack.
Source inspection next checks event-log packet ownership and stats lifetimes.
No periodic trim, raised memory cap or reduced polling is justified by these
stacks alone. Full adaptation and long-run acceptance remain open.

## Preserved Build Inputs And Disk Reserve

Before rebuilding, the old `d7ec285a10cc` unstripped engine and exact manifests
were byte-verified into the home artifact archive. Six already-sealed old
generated package directories,758793432 bytes total, were moved from the root
build filesystem to `chromium-artifact-archives/package-residency-20261022-h`
under home. Recursive contents and AMR hashes were compared before deleting
the duplicate copies; original package paths remain symlinks. This preserves
rollback artifacts rather than deleting758MB of unique evidence. Source,
SDK, canonical runtimes, authorization materials and user data are retained.
Builds still use6 jobs/link1 and the20GiB root reserve.
