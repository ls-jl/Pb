# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the production final-save path against a real, isolated SQLite store."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method as production_method

PROJECT = Path(__file__).resolve().parents[2]


def run(source=None, output=None):
    source_bytes = source.read_bytes() if source else b'\n'.join(
        (PROJECT / f'chromium/embedder/pen_window_{unit}.cc').read_bytes()
        for unit in ('toolbar', 'session'))
    text = source_bytes.decode()
    method = text[text.index('void Window::Exit(int code) {'):text.index('void Window::FinishShutdown(')]
    method = production_method(text, 'void Window::CancelToolbarVisibility(')+'\n'+method
    libraries = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'sqlite3', 'glib-2.0'], text=True).split()
    with tempfile.TemporaryDirectory(prefix='pen-session-exit-') as temporary:
        root = Path(temporary)
        (root / 'session_exit.inc').write_text(method)
        binary = root / 'test'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-pthread',
                        '-I'+str(root), '-I'+str(PROJECT/'chromium/embedder'),
                        str(PROJECT/'chromium/tests/session_exit_guard_test.cc'),
                        str(PROJECT/'chromium/embedder/pen_browser_store.cc'), *libraries, '-o', str(binary)],
                       check=True, timeout=60)
        result = subprocess.run([str(binary), str(root/'stores')], text=True, capture_output=True, timeout=15,
                                env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    report = dict(kind='actual_session_exit_guard', method_sha256=hashlib.sha256(method.encode()).hexdigest(),
                  source_sha256=hashlib.sha256(source_bytes).hexdigest(), exit=result.returncode,
                  stdout=result.stdout, stderr=result.stderr,
                  limits='Real Exit method and BrowserStore/SQLite; synchronous mocked Content/Views/timers/task runner and CaptureTab boundary, not a sanitized whole engine.')
    if output:
        with output.open('x') as handle:
            json.dump(report, handle, indent=2)
            handle.write('\n')
    print(json.dumps(report, indent=2))
    return result.returncode


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.source, args.output))
