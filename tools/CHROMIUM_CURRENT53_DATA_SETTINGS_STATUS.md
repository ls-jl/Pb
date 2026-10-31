# Current53 Profile, Privacy And Settings Regression

## Scope, 2026-10-24

These are new integrated data/behavior checks, not another menu-entry smoke
test. Production code is unchanged. Both sealed packages use the53-patch
engine `d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`
and verified runtime `pen-m150-d0872365bfb8-fba76b0262865ab9`, including the
[explicit scoped driver-search repair](CHROMIUM_DRIVER_SEARCH_STATUS.md).
JSAPI remains `fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.

Only Y07 is operated. Orange stays online but is not a new data/settings pass.
Fresh app8450 test data is isolated and restored/removed after each case;
WPE8449 and user data are neither imported nor modified. No kernel/module
operation, media capture, Douyin or paid cloud-game use occurs.

Packages explicitly enable capture/CDP, trusted physical input, local loopback
fixtures and600s deadlines. CDP observes/navigates; it does not write successful
Profile names, storage markers or settings. These are development tests, not
ordinary-package, optical, performance or public-security acceptance. The
legacy `gpu-private` variant name does not prohibit lawful Mali redistribution.

## Current Profile And Privacy Behavior

Case: `current53-profile-y07-20261024-bh1`,
outcome `rotated_gpu_profile_privacy_passed`, restored=true.

- Real Y07 keyboard pinyin/candidate input creates Profile2 named `中`.
  English/Chinese keyboard pixels are guarded and original language restored.
  The owned Done button completes the session. This is not natural firmware
  Confirm, range or composition-metadata acceptance.
- Nine native Profile transitions preserve distinct persistent/Guest Cookie,
  LocalStorage, IndexedDB, CacheStorage and Service Worker markers. Twenty
  recorded site-storage observations match the active Profile, including
  explicit empty states and Guest reentry.
- Five third-party controls check both DOM visibility and actual request Cookie
  behavior. Blocking third parties prevents the attempted write; accepting all
  restores access to the prior Cookie.
- First-party HTTP controls include server `Set-Cookie` and HttpOnly visibility:
  NEVER suppresses existing request Cookies and rejects new server Cookies;
  ALL restores the original values.24 retained request/server observations
  agree with their expected synthetic markers.
- Clear-site-data removes current Profile storage, including SW/CacheStorage,
  without deleting the other Profile, history or bookmark. Deleting the active
  test Profile switches back to DEFAULT and removes its directory. Guest leaves
  no persistent site files, tabs, visits or bookmarks.
- Two orderly Home exits/reentries use different sessions. Persisted stopped
  display setup changes native 568x1210/180 to rotate90 1210x568/270 while keeping
  DEFAULT data. It is **not** another native-menu rotation test. Exit/audit
  observations are1.000/1.006s, not hardware input-to-photon timings.
- Both rounds require actual Mali feature status and scoped live mappings.
  Read-only post-stop audits find database/key/Cookie modes0600, zero plaintext
  Cookie bytes and67 encrypted bytes; the server Cookie is HttpOnly. This is
  format/persistence evidence, not an independent cryptographic/security audit.

## Actual Web Settings And Reentry

Case: `current53-settings-y07-20261024-bh1`,
outcome `native_settings_gpu_then_cpu_reentry_passed`, restored=true.

- The first session verifies actual GPU composition and scoped Mali mappings.
  Native English selection updates both navigator languages and HTTP request
  headers; theme,90% page zoom and20px default font reach real page behavior.
- Desktop mode changes UA and the CSS viewport; mobile restores both and the
  saved zoom. This is not every site's desktop-layout or UA-CH acceptance.
- JavaScript OFF stops page scripts; ON restores them. Gesture-required autoplay
  returns `NotAllowedError`; allowed autoplay resolves. The fixture is silent
  unmuted PCM, not acoustic or system-volume validation.
- Automatic popup blocking keeps one tab. Disabling it permits a second;
  trusted clicks with blocking enabled permit a third. A trusted fullscreen
  popup creates a fourth, exits fullscreen and restores toolbar space. Only
  one WebContents stays live; Browser PID/birth does not change.
- Actual content heights are1209.600px in fullscreen and1129.500px after exit,
  within2px of the1210/1130 physical targets. These are DPR-based observations,
  not optical measurements.
- After orderly Home, only this stopped test database is seeded with legacy
  zoom `0.90000000000000002`, GPU preference OFF and a conflicting `auto` mirror.
  Reentry honors the database, renders CPU-off and retains settings. The native
  screenshot explicitly says `SKIA CPU · GPU OFF` with a disabled switch.
  This is not a physical73 GPU toggle or a CPU-clean distribution test.
- Both Home exits are orderly; exit/audit observations are0.874/0.852s.

Search/custom-template/Home editing, smooth-scroll behavior, Profile rename and
limits, and current-build WPE migration remain separately scoped. The Orange
startup follow-up below supplies its own narrower search/Home evidence. These
cases must not be relabeled as verification of every setting or Profile operation.

## Bound Artifacts And Replay

Archives are retained under `/home/ls-jl/dictpen/chromium-artifact-archives/`;
case receipts/logs are under `/srv/wpe-build/chromium-pen/diagnostics/`.

| Artifact | SHA256 |
| --- | --- |
| `current53-profile-20261024-bh` AMR | `16d7a085f27b46dd46473872eaad9e79a824069a57959660b9d591d90073787a` |
| Profile case receipt | `88197f02cc46191f7b0884684db119068f708138a1481e2f0d217d8f220f25cc` |
| `current53-settings-20261024-bh` AMR | `b447fa2d50c58c3f6698cbbb2895647f3aa8843f47d42ce016f79254be267a69` |
| Settings case receipt | `d022adaf36cdff41eb59eab527cd783578e48e540808dd9cd68b6a6aaf26de11` |
| Retained-data replay | `43a6ec030342600db8684800c730e4bcb675e72d12902f983ec802a14b3980d4` |
| Final Y07 resource snapshot | `302a9e6c2b9d184cd807504fc46892bc763856e634f4b841c4bf5d15df57a1a1` |

The replay verifies all source/fixture fingerprints, portable/source manifest
bindings, all 696 payloads per package, scoped mappings and Home records. Original
validators replay retained site-storage, third-party and web-settings data.
For first-party HTTP, only the retained server/request facts are replayed:
missing per-point DOM observations are **not reconstructed**. The live validator
performed the three-way comparison; its source/fixture hashes are bound.

Sixteen focused unchanged host fixtures pass, log SHA256
`6b36a724664e404b013d04a9756a47b990884eef1bc6a57d59723cd17ec18003`.
The prior full host suite/runtime/source checks retain their exact scope; no
engine or production input changes require a new engine build in this batch.
The settings terminal handle was unavailable on final collection; its completed
successful receipt, trace-free log and absent exact host runner were checked.
No test was restarted merely because that handle was gone.

## Cleanup And Remaining Gates

Final Y07 boot `a352f245-567b-49d6-a2a1-75a1a86c3b7d`, MiniApp273/birth89,
taint0 and absent framework crash counter remain unchanged. No owned browser,
Weston, supervisor, fixture, forwarding or module remains; owned plane75 is
disabled, inspected PCMs are closed and stock GPU is suspended. Orange's
boot/MiniApp2000/birth1295/taint0/crash1 and unrelated PenChat3897/birth3296354
are preserved by a separate read-only check.

Verified staging pruning removes two pairs of runtime/native copies, about
1.205GB logical bytes, mostly tmpfs. Duplicate tmpfs AMRs are removed only after
comparison with retained canonical archives. Sources, SDK, rollback, package
bindings and evidence remain; root available space stays above20GiB.

The full adaptation goal stays active. Natural Y07 terminal/range/composition,
Orange GPU, wider/current ordinary data behavior, full capture/media/performance
and public security/legal acceptance are not supplied by these two cases.

## Profile Management Follow-up

The separate `current53-profile-management-y07-20261024-bm4` case now verifies
the missing native management operations, on the same53-patch GPU runtime and
JSAPI. Production/browser/data/driver source is unchanged. A new isolated600s
package uses only the owned loopback fixture; WPE8449/user data are untouched.
No camera, audio, media or game is started. This is not an ordinary/performance
or public-security acceptance run.

- Seven physically typed English names create Profiles2--8; no name is written
  through a mailbox, JavaScript setter, SQLite setup or CDP mutation.
- The active DEFAULT is renamed to20 ASCII characters. Native intermediate
  updates are checked after every committed literal character, and the live
  read-only database query must match the exact normalized name.
- Duplicate,21-character and empty renames are rejected without changing the
  stored name. The native editor stays open with invalid status; Back returns
  to Manage rather than abandoning or overwriting another Profile.
- At8 persistent users, physical taps on disabled New create no request or row.
  The check repeats after orderly Home/reentry. Both post-Home audits preserve
  all8 exact names, active DEFAULT identity and0600 database permissions.
- Eleven real textarea editor requests each have one verified native terminal.
  Two distinct browser sessions close orderly, in1.104/0.788s of controller
  observation; these are not physical input-to-photon timings. Both rounds
  independently verify actual Mali composition and scoped process mappings.

The expanded host regression compiles the actual BrowserStore with ASan/UBSan
and SQLite/GLib. It covers20-Unicode-character normalization, duplicate/invalid/
empty/control/malformed UTF-8 renames, missing/Guest IDs, default deletion
protection, eight-user capacity, unchanged output IDs after failure, rename at
capacity, Guest not consuming a persistent slot, reopen and delete/replacement.
Host Unicode/Guest/default-delete coverage is not misreported as every native
keyboard/menu operation on-device.

### Preserved Input Failures

Three earlier failed/restored cases remain separate, not relabeled passes:

1. `...-bm1`: letter taps followed immediately by owned Done produce an empty
   getter/native value while a word remains uncommitted in the IME. The public
   SDK supplies no composition-commit API; this limitation is still unresolved.
2. `...-bm2`: Space commits the word, but this firmware consumes that key rather
   than inserting a trailing space. A controller expecting3 units receives2.
3. `...-bm3`: seven creations and duplicate rejection pass, but a long sequence
   of uncommitted letter taps submits only2 units. No claim is made that the
   exact cause is a specific autocorrection rule or browser length limit.

The final controller explicitly commits short words. For20/21-character input,
it checks the measured literal-q candidate and commits/observes each individual
character. This is real physical input, not a fabricated terminal or text write.
The owned Done control still does not certify firmware's natural Confirm,
uncommitted preedit, selection ranges or composition metadata. No production
keyboard workaround, getter guess or private IME protocol is introduced.

All failed controller versions are mechanically recovered only when their
contents match the original receipt's exact SHA256, then retained with all
other bound source inputs. The original receipts remain unchanged and failed.
The final controller sources/fixtures are likewise rehashed and retained.
The replay checks recorded summaries, source bindings, native terminal lengths,
scoped mappings and orderly exits; it does **not** reconstruct original SQL rows
from expected values after the owned test database is removed. Exact-name SQL
comparison is source-bound live evidence, with native screenshots retained.

### Artifacts And Limits

| Artifact | SHA256 |
| --- | --- |
| `current53-profile-management-20261024-bm` AMR | `5d345c3dcecdfe1fd11cafdbf223dd735502e4cb29210426967fa27f2e9ff35c` |
| Completed `...-bm4/receipt.json` | `26c0a30e010aec979df690eb7c05638476d5b11f0723c416308f86c0b49006b9` |
| Final retained analysis | `9fa86c8858468207f4c157bc56d4d39c0ab867ad9bbbc0cde613770a1c13fb24` |
| Failed-source recovery | `7aa6e219d94a682151f469517205e4ec3a33bab30626dd2a005456dc3d96fb65` |
| Frozen final full regression log | `6e7d386488435516010926e1aa39c396905b6e003a242a0ed0fb2d65adac1d4f` |
| Environment check log | `ea989e35df5f03f532bea197d7e92f219ba5cab5ff48fa8ca81d089da37e95e4` |
| Independent final dual-SKU resource check | `b7808eae500faf8f1e9bba0600dfb31b5d836e28f52b05fa13ef970882f88e3c` |

Archives remain under `/home/ls-jl/dictpen/chromium-artifact-archives/`;
private cases/logs remain under `/srv/wpe-build/chromium-pen/diagnostics/` and
`logs/`. Byte-verified stage pruning removes602571818 logical bytes and the
duplicate126572143B tmpfs AMR; canonical artifacts/source bindings remain.
The20GiB root reserve is retained. The user-requested full adaptation stays
active: this adds current Y07/native-direction management evidence, not Orange
management, rotated/ordinary/performance, every imported setting or complete IME.
The final frozen `npm test` passes; earlier full runs during controller iteration
are preliminary, not substitutes for that final-source result. `npm run check`
exits0 with the existing optional cnpm advisory. Final read-only checks preserve
Y07 MiniApp273/birth89 and Orange MiniApp2000/birth1295, both original boots and
taint0. Test slot8450, owned children, forwards and plane75 are absent/disabled;
Y07 GPU is suspended/PDM closed, and foreign Orange PenChat is preserved. No
kernel, module, system setting, driver or production binary is changed.

## Orange Startup And Search Follow-up

The separate `current53-startup-orange-20261024-bo1` case passes two native
MiniApp/Home sessions on the unchanged53-patch engine/runtime/JSAPI above,
including the previously repaired frontend owned-Done return handling. No
production code changes in this batch. Only Orange is operated; Y07 receives
read-only resource checks. WPE8449 and its data are not imported or modified.

- A fresh, isolated production BrowserStore seed contains two logical tabs;
  actual startup restores the second. This seed is setup, not UI persistence.
- Native menus reject HTTP, missing-placeholder and two-placeholder search
  templates without changing the saved engine/template. The first valid custom
  HTTPS template activates the custom engine and returns to its native chooser.
- Five address edits verify custom/Baidu/Bing/Google/custom routing with the
  exact UTF-8 encoding of a synthetic Chinese/space/ampersand query. Fetch pauses
  and fails each HTTPS main-document navigation **before network**. This tests
  URL construction, not live search services or TLS connectivity; no response
  bodies are collected.
- Native Home editing changes the new-tab destination. Disabling restore then
  orderly Home/reentry starts one Home tab rather than the preceding three.
- Ten requests each live-check one real global UUID, no textarea entry, a
  confirmed native completion, cleared request and restored input ownership.
  Text is supplied by an explicit terminal mailbox peer; physical dismissal
  returns the framework. This is **not natural global typing/confirmation**,
  textarea, composition, range, or cross-frame IME acceptance.
- Both sessions independently report `gpu_compositing=disabled_software` and
  `gpu-profile=cpu-off`. This is the compatible Orange CPU case, not GPU,
  CPU-clean distribution or decoder acceptance. No KO is loaded.

The fixture is served only on device loopback, with an explicit one-file
allowlist and600s lifetime. Nine collector/store sources, the fixture,15 package
source inputs, portable/source manifest bindings and all696 payloads rehash.
Three added host tests execute the actual dispatcher/editor checks with mocked
IO, including duplicate/stale/wrong-backend rejection. Full `npm test` passes;
`npm run check` exits0 with its existing cnpm advisory. Native sanitizer scope
comes from the suite, not a sanitized complete Chromium build.

The retained replay has an explicit limit: the final native log contains only
the second session. First-session terminal uniqueness was live-asserted, but
its raw terminal lines are unavailable for independent replay. They are not
reconstructed. Two post-observer assumptions were also rejected: Orange's
preserved PenChat reclaims plane75 and alternates its own FB128/129, so neither
an always-disabled plane75 nor a fixed foreign FB is a valid cleanup assertion.
The final check binds the original foreign executable/PID/birth and actual
allocator instead; no foreign resource is disabled. These are observer limits,
not a failed browser trial or permission to weaken ownership checks.

| Artifact | SHA256 |
| --- | --- |
| `current53-startup-orange-20261024-bo` AMR | `31a64ffe51ac1363dd3d4a917f3b61ae15bcaf644c52e3a1564d7b44b7021e27` |
| Completed case receipt | `cdf3ff9ffba4d018287bd5bbed4d3c9d0bb7c6c198f4e1936da6a05136a33615` |
| Scope-limited retained analysis | `44c1d5d721dd59e198d5ce5d87f4ebb02eade9d881b20402e35afed343a1ba70` |
| Final dual-SKU resource check | `c4c6abda9f9547d1f1d6233d954856c16cd431df0e4544569075c10a4d9f3404` |
| Full regression log | `0825127dc7061899855b271f6ddac776b56496eba57d472ce93032d474f223e1` |
| Environment check log | `3a5d2b7872d8d10351e1c11148dd3c75634117d08ed45018d6b05f74d37f49df` |

Archives/receipts remain in the existing private artifact locations. Verified
pruning removes602571818B of duplicate expanded stages and the126572004B tmpfs
AMR while preserving canonical archives and source evidence; root free stays
above20GiB. Both original boots, MiniApp identities and taint0 remain. No owned
browser/Weston/fixture/forward/test installation remains. Y07 GPU is suspended
and PDM closed; Orange's unrelated PenChat remains alive and owns its plane.
The full goal remains active: this does not supply rotated/ordinary settings,
Orange GPU, natural IME, optical/performance, media or public acceptance.
