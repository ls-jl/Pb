# Copyright 2026 The Chromium Authors
# SPDX-License-Identifier: Apache-2.0
"""Exercise current production keyboard actions, not a parallel controller.

Only platform boundaries are mocked: TextInputClient/InputMethod, Views refresh,
focus/read/finish/official-handoff dispatch, base strings/clock/weak pointer/callbacks/timer and the async
PinyinEngine transport. Query arguments and replies are controlled by the test;
dictionary correctness, handoff lifecycle, Chromium ABI/lifetime and device behavior are not tested.
The real LocalKeyboardModes header and production method bodies run unchanged.
"""

import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from test_local_keyboard_press import block_end


METHODS = (
    "RememberLocalChinese", "SwitchLocalLayout", "RefreshLocalPrivacy",
    "RefreshLocal", "ProbeLocalClipboard", "ReadLocalClipboard", "WriteLocalClipboard", "PasteLocalText",
    "ScheduleLocalRefresh", "FlushLocalRefresh", "PollLocal", "ReportLocalPerformance", "RefreshLocalState",
    "UpdateLocalComposition", "QueryLocal", "RunLocalQuery", "LocalQueryReady",
    "InsertLocal", "CommitLocalCandidate", "LocalKey", "LocalSelect", "AcceptLocalDefault",
    "ConsumeLocalDefault", "DoneLocal", "DeleteLocalEmoji", "LocalAction",
)


def extract_methods(source):
    # Function boundaries, rather than brace counting, also tolerate braces in
    # comments/strings. A missing/renamed method must fail, never use a fallback.
    starts = list(re.finditer(r"^(?:void|bool) NativeKeyboard::(\w+)\(",
                              source, re.MULTILINE))
    blocks = {}
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else source.rindex(
            "}  // namespace pen")
        blocks[match.group(1)] = source[match.start():end]
    sensitive = source.index("bool Sensitive(")
    helper = source[sensitive:source.index("}  // namespace", sensitive)]
    return helper + "\n" + "\n".join(blocks[name] for name in METHODS)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium-icu',type=Path,metavar='CHECKOUT',
        help='Run with the pinned Chromium host ICU and its actual character-break data')
    args=parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    source = (project / "chromium/embedder/pen_native_keyboard_local.cc").read_text()
    native = (project / "chromium/embedder/pen_native_keyboard.cc").read_text()
    notifications = native[native.index("void NativeKeyboard::OnCaretBoundsChanged("):
                           native.index("void NativeKeyboard::SetWebInputBlocked(")]
    capacity = native[native.index("bool NativeKeyboard::CanInsertLocalWhole("):
                      native.index("void NativeKeyboard::OnOpened(")]
    with tempfile.TemporaryDirectory(prefix="pen-local-keyboard-actions-") as directory:
        root = Path(directory)
        (root / "local-keyboard-actions.inc").write_text(notifications + capacity + extract_methods(source))
        renderer=(project/"chromium/embedder/pen_main_delegate.cc").read_text()
        start=renderer.index("void DeleteEmoji(int32_t node, int64_t focus_time) override")
        (root/"renderer-delete-emoji.inc").write_text(renderer[start:block_end(renderer,renderer.index("{",start))])
        binary = root / "actions-test"
        compiler = shlex.split(os.environ.get("CXX", "c++"))
        flags,libs=[],[]
        if args.chromium_icu:
            checkout=args.chromium_icu.resolve(strict=True)
            host=checkout/'out/dictpen-arm64/clang_x64'
            sdk=checkout/'third_party/llvm-build/Release+Asserts/bin'
            exports=root/'icu.exports'
            exports.write_text('{global: PenTest*; local: *;};\n')
            subprocess.run([str(sdk/'clang++'),'-std=c++20','-shared','-fPIC','-fuse-ld=lld',
                  '-nostdlib++','-DU_STATIC_IMPLEMENTATION','-I'+str(checkout/'third_party/icu/source/common'),
                  str(project/'chromium/tests/keyboard_icu_boundary.cc'),
                  '-Wl,-Bsymbolic,-z,defs,--version-script='+str(exports),
                  '-Wl,--gc-sections,--start-group',str(host/'obj/third_party/icu/libicuuc.a'),
                  str(host/'obj/buildtools/third_party/libc++/libc++.a'),
                  str(host/'obj/buildtools/third_party/libc++abi/libc++abi.a'),
                  '-Wl,--end-group','-ldl','-pthread','-o',str(root/'libkeyboard_icu_test.so')],
                  check=True, timeout=60)
            flags=['-DPEN_TEST_REAL_ICU']
            libs=['-L'+str(root),'-Wl,-rpath,$ORIGIN','-lkeyboard_icu_test']
        subprocess.run([
            *compiler, *flags, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-UNDEBUG", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(root), "-I" + str(project / "chromium/embedder"),
            "-I" + str(project / "chromium/input-method"),
            str(project / "chromium/tests/local_keyboard_actions_test.cc"),
            str(project / "chromium/embedder/pen_keyboard_edit.cc"),
            str(project / "chromium/embedder/pen_local_keyboard_modes.cc"),
            str(project / "chromium/embedder/pen_keyboard_clipboard.cc"),
            *libs, "-o", str(binary),
        ], check=True, timeout=90)
        environment = dict(os.environ, ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
        if args.chromium_icu:
            environment['PEN_TEST_ICU_DATA']=str((host/'icudtl.dat').resolve(strict=True))
        cases = subprocess.run([str(binary), "--list"], check=True, timeout=10,
                               env=environment, capture_output=True, text=True).stdout.splitlines()
        assert cases, "No controller action cases registered"
        failures = []
        for case in cases:
            # Isolate assertion failures so every other scenario still runs.
            result = subprocess.run([str(binary), case], timeout=15, env=environment)
            if result.returncode:
                failures.append(case)
        if failures:
            raise SystemExit("Production action regressions: " + ", ".join(failures))
    print("Production methods: " + ", ".join(METHODS))
    print("Mock boundary: native editing/focus/Views, official-handoff dispatch, "
          "base utilities and async transport; no handoff lifecycle, engine build, "
          "dictionary or device certification")


if __name__ == "__main__":
    main()
