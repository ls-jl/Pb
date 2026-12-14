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
"""Execute production Window renderer publication and real private file writers."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(source=None, output=None):
    source = source or ROOT / 'chromium/embedder/pen_window_renderer.cc'
    text = source.read_text()
    body = text[text.index('namespace pen {'):]
    fixture = ROOT / 'chromium/tests/renderer_publication_fixture.cc'
    inputs = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in (
        fixture, ROOT/'chromium/embedder/pen_window.h', ROOT/'chromium/embedder/pen_renderer_status.h',
        ROOT/'chromium/embedder/pen_renderer_evidence.cc', ROOT/'chromium/embedder/pen_renderer_evidence.h',
        ROOT/'chromium/embedder/pen_exit.cc', ROOT/'chromium/embedder/pen_exit.h',
        ROOT/'chromium/shared/pen-process-stamp.h', ROOT/'chromium/shared/pen-renderer-state.h',
        ROOT/'chromium/tests/test_renderer_publication.py')}
    with tempfile.TemporaryDirectory(prefix='renderer-publication-') as temporary:
        directory = Path(temporary)
        combined = directory/'test.cc'
        declarations=re.findall(r'void Window::RendererEvidenceWritten\(([^)]+)\)',body)
        assert len(declarations)<=1, 'Ambiguous production completion method'
        declaration='void RendererEvidenceWritten('+declarations[0]+');' if declarations else ''
        harness=re.sub(r'void RendererEvidenceWritten\([^;]+\);',declaration,fixture.read_text())
        combined.write_text(harness.replace('PRODUCTION_RENDERER_SOURCE', body))
        binary = directory/'test'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-pthread',
            '-I'+str(ROOT/'chromium/embedder'), '-I'+str(ROOT/'chromium/shared'),
            '-I'+str(ROOT/'chromium/runtime'), str(combined),
            str(ROOT/'chromium/embedder/pen_renderer_evidence.cc'), str(ROOT/'chromium/embedder/pen_exit.cc'),
            '-Wl,--wrap=fsync', '-o', str(binary)], check=True, timeout=45)
        result = subprocess.run([str(binary), str(directory/'work')], text=True,
            capture_output=True, timeout=10, start_new_session=True,
            env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    receipt = dict(kind='actual_window_renderer_publication', source_sha256=hashlib.sha256(text.encode()).hexdigest(),
        inputs=inputs, exit=result.returncode, stdout=result.stdout, stderr=result.stderr,
        limits='Real production Window methods and atomic file writers; scheduling/Views/GPU queries are explicit mocks, not whole-engine or hardware acceptance.')
    if output:
        with output.open('x') as stream:
            json.dump(receipt, stream, indent=2)
            stream.write('\n')
    print(json.dumps(receipt, indent=2), flush=True)
    assert result.returncode == 0, 'Renderer publication regression: '+result.stdout+result.stderr
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value for name,value in inputs.items()), 'Inputs changed during publication test'
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    run(args.source, args.output)
