# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual patched queue diagnostics and readiness, not a timing model."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
BASE = 'd3091a1912a6669eb7bf4afac17352c9c314b04d'
PREFIX = 'third_party/blink/renderer/platform/widget/input/'
ORIGINAL = {'input_handler_proxy.cc': '3decc5235017cf21940146b9d0bd431e24c7d3fc09d0a1d7fac7cbdbf648839c',
            'input_handler_proxy.h': 'b5f48fab58b4cdd76e47065beb50e9a5e6bff8fcde6f689fb6020d4d0b8fe73d'}
PATCH = PROJECT / 'chromium/patches/0470-observe-input-queue-deferral.patch'


def digest(value):
    return hashlib.sha256(value).hexdigest()


def method(source, name):
    found = re.findall(r'(?:void|bool) InputHandlerProxy::' + name + r'\(.*?\n\}', source, re.S)
    assert len(found) == 1
    return found[0]


def run():
    assert subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip() == BASE
    original = {}
    for name, sha in ORIGINAL.items():
        value = subprocess.check_output(['git', '-C', str(SOURCE), 'show', BASE + ':' + PREFIX + name],
                                       env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}, text=True)
        assert digest(value.encode()) == sha
        original[name] = value
    fixture = Path(__file__).with_name('input_queue_trace_fixture.cc')
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix='pen-input-queue-trace-') as directory:
        root = Path(directory)
        for name, value in original.items():
            path = root / PREFIX / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
        candidate = {name: (root / PREFIX / name).read_text() for name in original}
        assert all(candidate[name] == (SOURCE / PREFIX / name).read_text() for name in original)
        trace = method(candidate['input_handler_proxy.cc'], 'TraceQueuedInputDecision')
        stripped = candidate['input_handler_proxy.cc'].replace(trace + '\n\n', '')
        reasons = re.findall(r'^\s*TraceQueuedInputDecision\("([a-z_]+)", (?:true|false|frame_aligned)\);\n', stripped, re.M)
        assert sorted(reasons) == sorted(['arrival_after_deadline', 'hit_test_reply_after_deadline',
            'waiting_main_hit_test', 'waiting_frame_alignment', 'waiting_sample_time', 'dispatch',
            'begin_frame', 'missed_after_deadline', 'resample_dispatch'])
        stripped = re.sub(r'^\s*TraceQueuedInputDecision\("[a-z_]+", (?:true|false|frame_aligned)\);\n', '', stripped, flags=re.M)
        assert stripped == original['input_handler_proxy.cc'], 'Non-diagnostic behavior change'
        declaration = '  void TraceQueuedInputDecision(const char* reason, bool frame_aligned) const;\n'
        assert candidate['input_handler_proxy.h'].replace(declaration, '') == original['input_handler_proxy.h']
        for variant, source in [('original', original), ('candidate', candidate)]:
            code = fixture.read_text().replace('/* ACTUAL_TRACE_METHOD */', trace if variant == 'candidate' else '')
            code = code.replace('/* ACTUAL_READINESS_METHOD */', method(source['input_handler_proxy.cc'], 'HasQueuedEventsReadyForDispatch'))
            path, binary = root / (variant + '.cc'), root / variant
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                *(['-DPEN_CANDIDATE'] if variant == 'candidate' else []), str(path), '-o', str(binary)], check=True)
            result = subprocess.run([str(binary)], text=True, capture_output=True, check=True, timeout=20,
                env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1', 'UBSAN_OPTIONS': 'halt_on_error=1'})
            assert not result.stderr
            outcomes[variant] = result.stdout.strip()
        assert outcomes['original'] == outcomes['candidate']
    return dict(kind='actual_input_queue_diagnostic_source_v1', revision=BASE,
        original=ORIGINAL, candidate={name: digest(value.encode()) for name, value in candidate.items()},
        patch_sha256=digest(PATCH.read_bytes()), fixture_sha256=digest(fixture.read_bytes()),
        runner_sha256=digest(Path(__file__).read_bytes()), readiness_fingerprints=outcomes,
        scheduling_changed=False, whole_engine_sanitized=False, hardware_accepted=False)


if __name__ == '__main__':
    if SOURCE.is_dir():
        print(json.dumps(run(), indent=2))
    else:
        print('SKIP actual input queue diagnostic source test: pinned Chromium source unavailable; no download')
