# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Test production keyboard palette functions with host ASan/UBSan only.

No external PenChat, SDK, engine build, device, install or push is required.
Both themes use the PenChat palette; Views painting is checked separately.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
THEME = PROJECT / "chromium/embedder/pen_local_keyboard_theme.h"
TEST = PROJECT / "chromium/tests/local_keyboard_theme_test.cc"


def source_hashes(paths):
    return {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def compiler():
    return shlex.split(os.environ.get("CXX", "c++"))


def run_probe(directory):
    sources = [THEME, TEST, Path(__file__).resolve()]
    before = source_hashes(sources)
    binary = directory / "theme-test"
    command = [*compiler(), "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-UNDEBUG", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
               "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
               "-I" + str(THEME.parent), str(TEST), "-o", str(binary)]
    subprocess.run(command, check=True, timeout=60)
    environment = dict(os.environ, ASAN_OPTIONS="abort_on_error=1:detect_leaks=1",
                       UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
    result = subprocess.run([str(binary), "--dump"], env=environment, capture_output=True,
                            text=True, timeout=30)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"sanitized probe failed ({result.returncode}): {result.stderr}")
    report = json.loads(result.stdout)
    failures = [c for c in report["checks"] if not c["passed"]]
    if result.stderr or bool(result.returncode) != bool(failures):
        raise RuntimeError(f"unexpected probe result: {result.stderr}")
    if source_hashes(sources) != before:
        raise RuntimeError("theme/test sources changed during compilation; rerun for coherent evidence")
    report.update(source_sha256=before, compile_command=command,
                  compiler_version=subprocess.check_output([*compiler(), "--version"], text=True),
                  sanitizer_environment={key: environment[key] for key in ("ASAN_OPTIONS", "UBSAN_OPTIONS")},
                  exit_code=result.returncode,
                  scope="Host production palette functions only; not Views/device acceptance. "
                        "PenChat palette for both themes; disabled captions are exempt from text contrast.")
    return report


def print_result(report):
    failures = [c for c in report["checks"] if not c["passed"]]
    ratios = [c for c in report["checks"] if "ratio" in c]
    print(f"ASan/UBSan: {len(report['checks'])} checks, {len(failures)} failures")
    for minimum in (4.5, 3):
        weakest = min((c for c in ratios if c["minimum"] == minimum), key=lambda c: c["ratio"])
        print(f"Minimum for >= {minimum}: {weakest['name']} = {weakest['ratio']:.6f}")
    for check in failures:
        print("FAIL " + json.dumps(check))
    print(report["scope"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Optional JSON result (must not already exist)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="keyboard-theme-test-") as temporary:
        report = run_probe(Path(temporary))
    if args.report:
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print_result(report)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
