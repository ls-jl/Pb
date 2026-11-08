"""Sanitize production keyboard press methods against explicit boundary mocks.

Views event delivery/click dispatch, OneShotTimer, WeakPtr and callbacks are
mocked. The production constructor, press methods and member declarations are
extracted unchanged; painting/color/font methods alone are omitted. This checks
local press decisions and reentrant lifetime, not Chromium's gesture recognizer,
synthetic-event routing, actual ABI, pixels, engine binaries or devices.
"""

import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


METHODS = (
    "BeginRepeat", "CancelRepeat", "RepeatKey", "CancelPendingPress", "OnGestureEvent",
    "HandleTouch", "TouchLongPress",
    "OnMousePressed", "OnMouseDragged", "OnMouseReleased",
    "OnMouseCaptureLost", "VisibilityChanged", "OnEnabledChanged",
)
OMITTED = ("ConfigureColors", "UpdateColors", "OnBoundsChanged", "FitText")


def block_end(source, opening):
    """Match a C++ body without treating comments or string braces as syntax."""
    tokens = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'
                        r"'(?:\\.|[^'\\])*'|[{}]")
    depth = 0
    for match in tokens.finditer(source, opening):
        token = match.group()
        if token == "{":
            depth += 1
        elif token == "}":
            depth -= 1
            if depth == 0:
                return match.end()
    raise ValueError("Unterminated production C++ body")


def extract_button(source):
    declaration = "class LocalKeyboardButton final : public views::MdTextButton"
    start = source.index(declaration)
    opening = source.index("{", start)
    end = block_end(source, opening)
    button = source[start:end] + ";\n"
    for name in METHODS:
        matches = list(re.finditer(r"^  (?:void|bool) " + name + r"\(", button,
                                   re.MULTILINE))
        if len(matches) != 1:
            raise ValueError(f"Expected one production {name}, got {len(matches)}")
    for name in OMITTED:
        match = re.search(r"^  (?:void|bool) " + name + r"\(", button, re.MULTILINE)
        if not match:
            raise ValueError(f"Missing production style method {name}")
        opening = button.index("{", match.start())
        end = block_end(button, opening)
        button = button[:match.start()] + button[end:]
    return button


def main():
    project = Path(__file__).resolve().parents[2]
    source = (project / "chromium/embedder/pen_local_keyboard_view.cc").read_text()
    with tempfile.TemporaryDirectory(prefix="keyboard-press-") as temporary:
        root = Path(temporary)
        (root / "keyboard-press-production.inc").write_text(extract_button(source))
        binary = root / "press-test"
        subprocess.run([
            *shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O1", "-g",
            "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(root), str(project / "chromium/tests/local_keyboard_press_test.cc"),
            "-o", str(binary),
        ], check=True, timeout=90)
        environment = dict(os.environ,
                           ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
        cases = subprocess.run([str(binary), "--list"], check=True, timeout=10,
                               capture_output=True, text=True, env=environment).stdout.splitlines()
        if not cases or len(cases) != len(set(cases)):
            raise ValueError("Press cases must be nonempty and uniquely named")
        failures = []
        for case in cases:
            # One sanitizer process per case keeps a lifetime/assertion failure
            # from concealing the remaining cancellation and recovery scenarios.
            try:
                result = subprocess.run([str(binary), case], timeout=15, env=environment)
                if result.returncode:
                    failures.append(case)
            except subprocess.TimeoutExpired:
                failures.append(case + " (timeout)")
        print("Production press methods: " + ", ".join(METHODS), flush=True)
        print("Boundary mocks: Views click/event delivery, timer/virtual clock, "
              "invalidating weak pointers and callbacks; parent touch blocking and "
              "native blur/contact routing not simulated; no engine/device certification",
              flush=True)
        if failures:
            raise SystemExit("Keyboard press regressions: " + ", ".join(failures))
        print(f"Keyboard press ASan/UBSan: {len(cases)} cases passed")


if __name__ == "__main__":
    main()
