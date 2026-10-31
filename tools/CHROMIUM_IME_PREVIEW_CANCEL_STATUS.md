# Incremental IME Cancellation Contract Probe

## Observed Behavior, Not A Product Decision

`ime-preview-baseline-20261016-a` observes the current native behavior on the
first ARM64 SKU with CPU/global system keyboard:

1. A physical tap opens one real request over fixed text `abc`, with a genuine
   observed interior DOM selection `[1,2]`.
2. An explicitly identified protocol peer sends the complete state `abcq`.
   TextInputClient applies one trusted native input and verifies it; the caret
   moves to `[4,4]`.
3. The actual system keyboard's Cancel naturally returns foreground/input
   authority and terminates the request as cancelled. Text remains `abcq`,
   input count remains one and selection remains `[4,4]`.

The initial restore-contract assertion fails and is retained as failed. This
establishes that cancellation currently preserves already-applied increments;
it does not by itself decide whether mobile-keyboard dismissal should preserve
edits or restore the request's starting text/selection. That product question
has been asked explicitly. No speculative native Undo, DOM setter, composition
API or rollback implementation is added pending that decision.

If restoration is selected, cancellation must own its native edit transaction,
preserve rich markup and the original selection, respect target/session changes
and handle a changed maxlength. Counting unscoped Undo commands or assigning
plain DOM text is not an established safe rollback implementation.

## Explicit Diagnostic Interface

`--ime-preview-cancel-actions` now requires
`--ime-preview-cancel-expect=restore|keep`, along with the existing isolated
`--ime-controls-actions --touch-actions --rounds 1` guards and a matching
`ime-controls.html?preview=1` package. A missing contract or incompatible
focus/limit/stale mode fails before device access. It never selects production
keyboard semantics. Restore requires original value/selection and a trusted
rollback event; keep requires exact preservation of the verified preview,
selection and input count. Both wait for actual natural Cancel and foreground
authority, never a forced permission file or remote-close fallback.

The event/selection fixture is covered by the real Node fixture controller;
the CLI preflight tests validate incompatible modes and existing-data refusal.
This is a protocol-peer test of native preview handling, not real textarea
firmware, composition transfer or natural global incremental-input acceptance.
Existing global natural-confirm behavior is unchanged.

Probe AMR SHA256:
`7bac533df37771485f6997d720d28464b7948c86588c55c36d8dec22d37cc75f`.
It uses the rebuilt history-fixed CPU engine `d14ca5f52376...`; no engine rebuild
or native production keyboard change is introduced by this diagnostic batch.
The failed receipt reports restored MiniApp, taint zero and no owned modules.
Its duplicate staging is included in `webgl-preview-stage-prune-20261016.json`;
the AMR/raw evidence and WPE/user data remain intact. Neither cancellation policy
is newly accepted for all backends by this probe, and the full goal stays active.
