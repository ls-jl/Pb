"""Exercise production contact, retirement and TryOpen with boundary fakes.

Native IME/Views effects and the received input-state snapshot are fakes. This
does not simulate renderer hit testing, OOPIF routing, Chromium ABI, engine
binaries, actual key repeats, or device delivery. The patch also contains a
Blink SimTest for the real native producer; neither test certifies devices.
"""

import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


METHODS = ("OnTouchEvent", "OnMouseEvent", "OnBlur", "Activate", "CompleteTap", "CancelTap",
           "RetireTapFrame", "TryOpen", "DidStartNavigation", "RenderFrameDeleted",
           "PrimaryMainFrameRenderProcessGone", "SchedulePhoneFocusCheck", "CheckPhoneFocus",
           "CurrentTarget")


def block_end(source, opening):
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
    raise ValueError("Unterminated production method")


def extract_methods(source):
    methods = []
    for name in ("Editable", "Numeric"):
        start = source.index("bool " + name + "(")
        opening = source.index("{", start)
        methods.append(source[start:block_end(source, opening)])
    for name in METHODS:
        matches = list(re.finditer(r"^(?:bool|void) NativeKeyboard::" + name + r"\(",
                                   source, re.MULTILINE))
        if len(matches) != 1:
            raise ValueError(f"Expected one production {name}, got {len(matches)}")
        start = matches[0].start()
        opening = source.index("{", start)
        body = source[start:block_end(source, opening)]
        if name == "TryOpen":
            # Keep the old contact tests' attempt counter around the actual body.
            body = body.replace("void NativeKeyboard::TryOpen()", "void NativeKeyboard::TryOpenActual()", 1)
        methods.append(body)
    return "\n\n".join(methods) + "\n"


def main():
    project = Path(__file__).resolve().parents[2]
    source = (project / "chromium/embedder/pen_native_keyboard.cc").read_text()
    with tempfile.TemporaryDirectory(prefix="keyboard-contacts-") as temporary:
        root = Path(temporary)
        (root / "keyboard-contacts-production.inc").write_text(extract_methods(source))
        binary = root / "contacts-test"
        subprocess.run([
            *shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O1", "-g",
            "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(root), "-I" + str(project / "chromium/embedder"),
            str(project / "chromium/tests/local_keyboard_contacts_test.cc"),
            str(project / "chromium/embedder/pen_keyboard_edge_contacts.cc"),
            "-o", str(binary),
        ], check=True, timeout=60)
        subprocess.run([str(binary)], check=True, timeout=15,
                       env=dict(os.environ,
                                ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
                                UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"))
    print("Full production methods: " + ", ".join(METHODS))
    print("Fake boundaries: IME/Views/backend effects, received input-state snapshot, "
          "events, geometry, clock and timers; no engine/device certification")


if __name__ == "__main__":
    main()
