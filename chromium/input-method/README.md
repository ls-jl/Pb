# Independent Pen Pinyin Engine

This directory is the authoritative, source-only extraction of PenChat's local
pinyin decoder, not a bridge to PenChat. No LVGL, Falcon UI, touch, system IME,
global decoder, binary, network service, or external checkout is used at build
or runtime. Chromium renders keyboard/candidates through the sibling
`embedder/pen_local_keyboard_view.*` and native `TextInputClient` controller.
This directory owns only decoding, private learning, resources and provenance.

## Interface and ownership

Include `pen_browser/input_method/pen_pinyin_engine.h`, namespace `pen`:

```cpp
PinyinEngine(const std::string& resources_path,
             const std::string& private_profile_directory) noexcept;
Result Query(const std::string& raw, bool nine_key, bool correction = true,
             const std::string& fixed = "") noexcept;
bool Learn(const std::vector<Candidate>& records,
           const std::string& confirmed_text) noexcept;
```

`PinyinEngine::Result` and `PinyinEngine::Candidate` are class aliases for the
namespace types `pen::Result` and `pen::Candidate`, respectively.
`Result` contains `bool ok`, `std::string error`,
`std::vector<Candidate> candidates`, and `std::vector<std::string> exact`.
`Candidate` contains `std::string text`, `std::string spelling`,
`size_t consumed`, and `bool corrected`. All returned strings are owned copies
and survive another query or engine destruction. Errors are fixed identifiers,
never input text or paths. A valid query with no matches is successful and empty.
Empty input without a filter succeeds without opening resources or profile
storage, unless construction failed. A nonempty query with missing/invalid
resources returns `ok=false`, `error="resources-unavailable"`.

Input is at most 128 bytes: lowercase ASCII letters/apostrophes for 26-key,
digits 2-9 only for nine-key. Invalid input is rejected, not normalized/truncated.
At most 48 candidates and 64 exact spellings are exposed. `consumed` is the
literal original raw byte count, including typed apostrophes in 26-key mode,
not the corrected spelling length. Nine-key correction is always disabled.
The fourth argument `fixed` implements PenChat's exact nine-key filter recipe:
map its letters to digits (skip apostrophes), require a nonempty prefix matching
raw, then query `fixed + "'" + remaining_digits` (omit separator/suffix if fully
fixed). The filter must be at most 128 lowercase letters/apostrophes, and the
combined decoder input must also fit 128 bytes. Invalid/mismatching filters
return `invalid-filter`; excessive combined input returns `filter-too-long`.
The filter is ignored in 26-key mode. `exact` contains available spellings at the
remaining digit prefix; it is empty when fully fixed. Consumed positions remain
original raw digit positions even when all remaining input is fixed letters.
There is no hidden filter/selection state: pass the current fixed spelling on
each query and include that snapshot in the caller's stale-result guard.

Construction, calls, and destruction belong to one background sequenced MayBlock
runner (suitable for `base::SequenceBound<PinyinEngine>`);
there are no internal threads, UI calls, events, or callbacks. Do not use on a
UI thread or concurrently. Keep one live owner per private profile directory
(an exclusive nonblocking directory flock also prevents overlapping owners).
Different profiles/engines have independent decoder and learning state.
The constructor catches Impl allocation/string initialization failures without
allocating an error message; later queries return `ok=false`, `init-failed`,
and Learn returns false. Query/Learn also contain all exceptions, including
failure while preparing an error result (in that case error may be empty but
ok is still false). Resource/profile loading is lazy and exceptions never cross
the worker boundary. Consume or deliberately ignore Learn's bool completion in
the parent `AsyncCall(...).Then(...)`; the wrapper does not post a callback.

Caller contract: associate each query result with a composition generation,
profile/session identity and correction snapshot; discard stale results before
showing/selecting them. Selection alone never learns. Collect selected records,
then call Learn only after explicit final confirmation and only for records still
present in confirmed text. On cancel, stale selection, raw Enter, OCR, paste,
password or guest input, do not call Learn. Empty profile path is an additional
learning-disable option: it never opens, reads or writes user profile state.
This synchronous engine cannot cancel an in-flight
query; the caller discards its result. Do not replay Learn on an uncertain save.

## Private learning format

The directory argument is an absolute, caller-owned profile-specific private
directory, not a shared storage root. Only its final component may be created,
and only by Learn; querying does not create files or directories. Empty path
disables persistence. Ancestor/final symlinks and dot components are rejected.
An existing directory must be owned by the effective uid with mode 0700.
The engine opens and retains the directory descriptor and lock for its lifetime.

The sole learning file is `user.tsv`, UTF-8, with the exact header
`pen-pinyin\t1\n`, followed by zero or more newline-terminated records:

```text
spelling<TAB>Chinese-word<TAB>count<TAB>last-milliseconds<LF>
```

There is no escaping. Spelling is 1-128 lowercase ASCII bytes with single internal
apostrophes, syllables of 1-6 letters. Word is 1-32 Chinese scalars, at most 128
bytes, strict canonical UTF-8 in U+3400-U+9FFF or U+20000-U+323AF. Syllable and
scalar counts must agree. Count is decimal 1-1000000; last is decimal 0-INT64_MAX.
Duplicate spelling/word pairs, extra fields, invalid UTF-8, missing final newline,
oversized lines/files and unsupported versions are rejected. Unknown decoder
syllables also prevent application. No JSON library is required.

PenChat's confirmation substring check and word/frequency policy are retained:
each accepted occurrence increments count, capped at one million; engine weight
is `1000000 + count * 1000`. Corrected candidates learn their canonical spelling,
never the typo. Recency uses wall-clock milliseconds with a logical increasing
tie-break, rather than relying on clock ordering. Keep the newest 10000 records,
then remove oldest records until the serialized file fits 2 MiB. Each Learn batch
is limited to 10000 candidates and 2 MiB of confirmed text. Invalid/unconfirmed
records are skipped. All accepted records must be applicable to a newly loaded
decoder before publication; a bad unknown syllable rejects the batch.

Reads/writes require an owned regular 0600 file with one link. Open uses
O_NOFOLLOW/O_NONBLOCK; directories are opened component-by-component without
following symlinks. Publication uses same-directory O_EXCL/O_NOFOLLOW temporary
files, fchmod(0600), complete writes, fsync(file), renameat and fsync(directory).
Existing temporary names are never truncated/followed. Learning is applied to
memory only after successful publication; eviction also rebuilds the decoder.
Malformed/insecure profiles remain untouched; base input still works and Learn
fails. A publication failure disables further writes until reopening. If directory
fsync fails after rename, the on-disk outcome is uncertain, so never auto-retry.
No destructor save, logs, telemetry, secrets, or confirmed full text are stored.
This is protection within a trusted OS profile, not against another process
running malicious code with the same uid. The caller must protect the profile
root, not export this file, and release the engine before profile deletion.

## Provenance and licensing

All imports are byte-for-byte pinned in `provenance/import-lock.json`; it records
original PenChat-relative paths for audit only. The source checkout was at
`ad338923c5a46faf28c10a18913d2b03e0602036`, with the relevant tracked imports clean;
generated .deps source and resources were independently checked against their
locks. Tests need only this repository.

- Source: RobinNotBad/libpinyinime, revision
  `cda375cfa4aafa1791f42a628d4888eba0a3db36`, originally obtained from
  https://github.com/RobinNotBad/libpinyinime. The adapted src/include files were
  verified against PenChat `native/pinyin/source-lock.json` before copying.
  Original/adapted hashes and the exact checksum-pinned `penchat.patch` are
  retained under `provenance/`. Vendored code is not modified here.
- PenChat's indexed Trie/Viterbi and correction implementation is Apache-2.0;
  the original libpinyinime LICENSE is preserved in `licenses/`, as are PenChat's
  complete Apache LICENSE/NOTICE. The new wrapper's learning policy is adapted
  from PenChat `native/lvgl-app/src/pinyin.cpp`; its pinned original is retained
  as provenance, not compiled. The wrapper replaces JSON/events/UI lifecycle
  dependencies with the documented synchronous API and private TSV storage.
- Dictionary: Rime rime-pinyin-simp revision
  `0c6861ef7420ee780270ca6d993d18d4101049d0`, Apache-2.0, declared AOSP PinyinIME
  origin. `dictionary-lock.json` pins original URL/hash and generated outputs.
  The two plain-text runtime resources total exactly 1253849 bytes (65175
  weighted entries), retaining weights and lue/lve, nue/nve aliases unchanged.
  The exact PenChat converter is retained as provenance only; its original
  checkout-specific paths are not build/runtime dependencies or runnable setup.
- The old upstream bundled dictionary/table are NOT copied or used. Their
  hashes remain only in the original source lock. The upstream README and
  PenChat third-party notice are preserved for accurate origin context: upstream
  credits syhien/pinyin-IME and zispace/hanzi-words-cycb, for which PenChat recorded
  unresolved separate grants. This extraction does not claim those grants have
  been resolved. The complete PenChat NOTICE also mentions unrelated components;
  none of those binaries, SDKs, fonts or UI components are imported here.

## Integration and tests

Local `BUILD.gn` defines `source_set("pen_pinyin")`. Its exception config is
private to this target because the pinned decoder uses try/catch. No exceptions
or decoder include paths propagate to consumers. It adds no dependency on a
system decoder. `overlay.json` keys are relative to this directory, values map
to `pen_browser/input_method/...`; the parent must explicitly consume this map,
depend on `//pen_browser/input_method:pen_pinyin`, stage the resources at the
chosen trusted read-only path, and distribute the license/notice files. Resources
are data, not compiled C++ sources. The parent staging/build and `pinyin_inputs.py`
runtime policy consume this map and seal the engine/resource bindings. That
integration is not device acceptance; see `tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md`.

Run from any directory:

```sh
python3 /path/to/chromium_ydp/chromium/tests/test_pen_pinyin_engine.py
python3 /path/to/chromium_ydp/chromium/tests/test_pen_pinyin_engine.py --sanitizers
```

The runner verifies all imported hashes and builds/runs the real vendored engine
with host C++17; artifacts/profiles live under /tmp and are cleaned automatically.
The sanitizer option additionally runs ASan+UBSan with leak detection. Tests cover
Chinese26, abbreviation, composed sentences, T9/exact filters (including fully
fixed input and invalid prefixes), constructor/Query/Learn allocation failures,
correction/raw positions,
limits, returned-value lifetime, caller cancellation/stale contract, confirmed
learning/ranking/restart, profile isolation, record/byte eviction, malformed and
insecure storage, failed publication and missing resources. No SDK/Chromium build
or ADB is invoked. GN integration and Chromium rendering remain parent validation.
