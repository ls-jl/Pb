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
"""Run unchanged production preview methods against named Chromium boundary fakes.

ASan/UBSan cover the full production namespace against explicit layout facts,
recorded canvas transforms and invalidating weak callbacks. RenderText creation
counts do not measure glyph-cache shaping work. This does not certify Chromium
syntax/ABI, actual auto-follow/clamping/layout, Views routing/compositing, pixels,
rebuilt binaries, or devices. No network, Ninja or device access is performed.
"""

import argparse
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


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
    raise ValueError("Unterminated production block")


def extract_namespace(source):
    # Include every helper, sibling View and actual method, including destructor
    # bodies. A method allowlist would silently omit new production behavior.
    matches = list(re.finditer(r"^namespace pen \{", source, re.MULTILINE))
    if len(matches) != 1:
        raise ValueError("Expected one complete production pen namespace")
    start = matches[0].start()
    return source[start:block_end(source, source.index("{", start))] + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default="*", help="case name or shell glob")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    source_path = project / "chromium/embedder/pen_local_keyboard_preview.cc"
    header_path = source_path.with_suffix(".h")
    source, header = source_path.read_text(), header_path.read_text()
    parent_path = project / 'chromium/embedder/pen_local_keyboard_view.cc'
    parent = parent_path.read_text()
    digest = hashlib.sha256((header + source).encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="keyboard-preview-") as temporary:
        root = Path(temporary)
        (root / "keyboard-preview-production.inc").write_text(extract_namespace(source))
        (root / "keyboard-preview-class.inc").write_text(extract_namespace(header))
        parents = []
        for signature in ('bool LocalKeyboardView::OnMousePressed(', 'void LocalKeyboardView::OnGestureEvent('):
            start = parent.index(signature)
            end = block_end(parent,parent.index('{',start))
            parents.append(parent[start:end])
        (root/'keyboard-preview-parent.inc').write_text('namespace pen {\n'+'\n'.join(parents)+'\n}\n')
        binary = root / "preview-test"
        subprocess.run([
            *shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O1", "-g",
            "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
            "-I" + str(root), str(project / "chromium/tests/local_keyboard_preview_test.cc"),
            str(project / "chromium/embedder/pen_keyboard_edit.cc"),
            "-o", str(binary),
        ], check=True, timeout=90)
        environment = dict(os.environ, ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
        cases = subprocess.check_output([str(binary), "--list"], text=True,
                                        timeout=10, env=environment).splitlines()
        if not cases or len(cases) != len(set(cases)):
            raise ValueError("Preview cases must be nonempty and uniquely named")
        cases = [name for name in cases if fnmatch.fnmatchcase(name, args.case)]
        if not cases:
            parser.error("No matching preview cases")
        failures = []
        for name in cases:
            try:
                result = subprocess.run([str(binary), name], timeout=20, env=environment)
                if result.returncode:
                    failures.append(name)
            except subprocess.TimeoutExpired:
                failures.append(name + " (timeout)")
        print(f"Preview ASan/UBSan: {len(cases) - len(failures)}/{len(cases)} passed", flush=True)
    if (source_path.read_text() != source or header_path.read_text() != header or
            parent_path.read_text() != parent):
        raise RuntimeError("Production preview changed during test; rerun required")
    methods = re.findall(r"^.*?LocalKeyboardPreview::(~?\w+)\(", source, re.MULTILINE)
    print("Full production namespace, helpers and methods: " + ", ".join(methods))
    print("Preview header+source SHA256: " + digest)
    print("Fake boundaries: explicit RenderText hit/word/grapheme/line facts and "
          "selection-offset results; canvas transform/draw sink; Views/layer geometry, "
          "accessibility, events, invalidating weak callbacks, clock/timers. "
          "No real shaping/auto-follow/clamping, compositor pixels, Chromium build or device certification")
    if failures:
        raise SystemExit("Preview regressions: " + ", ".join(failures))


if __name__ == "__main__":
    main()
