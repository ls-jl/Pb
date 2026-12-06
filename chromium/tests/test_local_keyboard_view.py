"""Run actual View update/layout/action methods under ASan/UBSan.

Views ownership, sizing, callbacks, labels and candidate widgets are explicit
host mocks. Production geometry, state/member declarations, AddAction, Update,
UpdateKeys, Dispatch/DispatchKey, transient touch gates, ShowPopup and Layout
and UpdateEnabledActions are extracted unchanged. Styling
is counted here; test_local_keyboard_theme_view.py tests its production body.
This does not certify native event recognition, pixels, latency or devices.
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

from test_local_keyboard_press import block_end


ROOT = Path(__file__).resolve().parents[2]


def declaration(source, signature):
    start = source.index(signature)
    return source[start:block_end(source, source.index("{", start))] + ";\n"


def main():
    source = (ROOT / "chromium/embedder/pen_local_keyboard_view.cc").read_text()
    header = (ROOT / "chromium/embedder/pen_local_keyboard_view.h").read_text()
    state = declaration(header, "struct LocalKeyboardState {")
    view = declaration(header, "class LocalKeyboardView final")
    view = re.sub(r"\boverride\b", "", view)
    # Only fixture access changes; production fields/defaults remain intact.
    view = view.replace(" private:", " public:").replace(" protected:", " public:")
    methods = []
    for signature in (
        "void FitText()",
        "views::MdTextButton* LocalKeyboardView::AddAction(",
        "void LocalKeyboardView::DispatchKey(",
        "void LocalKeyboardView::Dispatch(",
        "void LocalKeyboardView::CancelHeldKeys(",
        "void LocalKeyboardView::SetTouchBlocked(",
        "void LocalKeyboardView::ResetTransientUi(",
        "bool LocalKeyboardView::UpdateKeys(",
        "void LocalKeyboardView::UpdateEnabledActions(",
        "void LocalKeyboardView::Update(",
        "void LocalKeyboardView::SetEmojiPage(",
        "void LocalKeyboardView::SetDockTop(",
        "void LocalKeyboardView::SetProtectedEdgeReady(",
        "void LocalKeyboardView::ShowPopup(",
        "void LocalKeyboardView::ShowClipboard(",
        "void LocalKeyboardView::CloseClipboard(",
        "void LocalKeyboardView::Layout(",
    ):
        start = source.index(signature)
        method = source[start:block_end(source, source.index("{", start))]
        if signature == "void FitText()":
            method = method.replace(signature, "void LocalKeyboardButton::FitText()", 1)
        methods.append(method)
    with tempfile.TemporaryDirectory(prefix="keyboard-view-") as temporary:
        directory = Path(temporary)
        (directory / "keyboard-view-declarations.inc").write_text(state + view)
        (directory / "keyboard-view-methods.inc").write_text("\n".join(methods))
        binary = directory / "view-test"
        subprocess.run([
            *shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O1", "-g",
            "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(directory), "-I" + str(ROOT / "chromium/embedder"),
            str(ROOT / "chromium/tests/local_keyboard_view_test.cc"), "-o", str(binary),
        ], check=True, timeout=90)
        subprocess.run([str(binary)], check=True, timeout=30, env=dict(
            os.environ, ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
            UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"))
    print("Actual View methods ASan/UBSan passed; Views/event/paint boundaries mocked, "
          "no engine/device or wall-clock performance claim")


if __name__ == "__main__":
    main()
