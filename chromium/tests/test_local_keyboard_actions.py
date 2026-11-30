# Copyright 2026 The Chromium Authors
# SPDX-License-Identifier: Apache-2.0
"""Exercise current production keyboard actions, not a parallel controller.

Only platform boundaries are mocked: TextInputClient/InputMethod, Views refresh,
focus/read/finish/official-handoff dispatch, base strings/clock/weak pointer/callbacks/timer and the async
PinyinEngine transport. Query arguments and replies are controlled by the test;
dictionary correctness, handoff lifecycle, Chromium ABI/lifetime and device behavior are not tested.
The real LocalKeyboardModes header and production method bodies run unchanged.
"""

import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


METHODS = (
    "RememberLocalChinese", "SwitchLocalLayout", "RefreshLocalPrivacy",
    "RefreshLocal", "ReadLocalClipboard", "WriteLocalClipboard", "ScheduleLocalRefresh", "PollLocal", "RefreshLocalState",
    "UpdateLocalComposition", "QueryLocal", "RunLocalQuery", "LocalQueryReady",
    "InsertLocal", "CommitLocalCandidate", "LocalKey", "LocalSelect", "AcceptLocalDefault",
    "ConsumeLocalDefault", "DoneLocal", "LocalAction",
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
    project = Path(__file__).resolve().parents[2]
    source = (project / "chromium/embedder/pen_native_keyboard_local.cc").read_text()
    native = (project / "chromium/embedder/pen_native_keyboard.cc").read_text()
    capacity = native[native.index("bool NativeKeyboard::CanInsertLocalWhole("):
                      native.index("void NativeKeyboard::OnOpened(")]
    with tempfile.TemporaryDirectory(prefix="pen-local-keyboard-actions-") as directory:
        root = Path(directory)
        (root / "local-keyboard-actions.inc").write_text(capacity + extract_methods(source))
        binary = root / "actions-test"
        compiler = shlex.split(os.environ.get("CXX", "c++"))
        subprocess.run([
            *compiler, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-UNDEBUG", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(root), "-I" + str(project / "chromium/embedder"),
            "-I" + str(project / "chromium/input-method"),
            str(project / "chromium/tests/local_keyboard_actions_test.cc"),
            str(project / "chromium/embedder/pen_local_keyboard_modes.cc"),
            str(project / "chromium/embedder/pen_keyboard_clipboard.cc"),
            "-o", str(binary),
        ], check=True, timeout=90)
        environment = dict(os.environ, ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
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
