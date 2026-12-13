# Copyright 2026 ls-jl and PenChat contributors
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
# grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
"""Compile and run the production LocalKeyboardModes helper with ASan/UBSan.

Reference inspected read-only: PenChat 0.2.16, clean HEAD
ad338923c5a46faf28c10a18913d2b03e0602036, native/lvgl-app/src/:
  editor.hpp SHA-256:
    438bfd5aeecc3eccfd57eecda0d653ec8e19f61cf71d32091a9b949e54559027
  app_keyboard.cpp SHA-256:
    e16f543c51555d535f002bf5f9f7c83414bf9f80721c8a06cef715a278bb80e7

The tests need no external PenChat checkout, Chromium SDK, engine or device.
This runner does not certify engine integration or hardware behavior.
"""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile


def main():
    project = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="pen-local-keyboard-modes-") as directory:
        binary = Path(directory) / "modes-test"
        compiler = shlex.split(os.environ.get("CXX", "c++"))
        subprocess.run([
            *compiler, "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-UNDEBUG", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(project / "chromium/embedder"),
            str(project / "chromium/tests/local_keyboard_modes_test.cc"),
            str(project / "chromium/embedder/pen_local_keyboard_modes.cc"),
            "-o", str(binary),
        ], check=True, timeout=60)
        environment = dict(os.environ, ASAN_OPTIONS="abort_on_error=1:detect_leaks=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
        subprocess.run([str(binary)], check=True, env=environment, timeout=30)


if __name__ == "__main__":
    main()
