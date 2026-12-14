# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run actual View update/layout/action methods under ASan/UBSan.

Views ownership, sizing, callbacks, labels and font metrics are explicit
host mocks. Production geometry, candidate refresh/measurement, AddAction, Update,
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
    candidates = declaration(source, "class LocalKeyboardCandidates final")
    parts = []
    for signature in ("void ResetForPassword(", "bool Update(", "void RebuildCells(", "std::string CandidateFont("):
        start = candidates.index(signature)
        parts.append(candidates[start:block_end(candidates, candidates.index("{", start))])
    parts.append(candidates[candidates.index("base::RepeatingCallback<void(uint64_t, size_t)> choose_;"):
                            candidates.rindex("};")])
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
        "void LocalKeyboardView::UpdateKeys(",
        "void LocalKeyboardView::UpdateEnabledActions(",
        "void LocalKeyboardView::Update(",
        "void LocalKeyboardView::UpdateVisibleContent(",
        "LocalKeyboardView::LayoutInputs LocalKeyboardView::GetLayoutInputs(",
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
        (directory / "keyboard-candidates.inc").write_text("\n".join(parts))
        (directory / "keyboard-view-methods.inc").write_text("\n".join(methods))
        binary = directory / "view-test"
        subprocess.run([
            *shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O1", "-g",
            "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(directory), "-I" + str(ROOT / "chromium/embedder"),
            str(ROOT / "chromium/tests/local_keyboard_view_test.cc"),
            str(ROOT / "chromium/embedder/pen_keyboard_edit.cc"), "-o", str(binary),
        ], check=True, timeout=90)
        subprocess.run([str(binary)], check=True, timeout=30, env=dict(
            os.environ, ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
            UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"))
    print("Actual View methods ASan/UBSan passed; Views/event/paint boundaries mocked, "
          "no engine/device or wall-clock performance claim")


if __name__ == "__main__":
    main()
