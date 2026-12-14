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
"""Reproduce silent startup failures using pinned production ALSA method bodies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILE = 'media/audio/alsa/alsa_output.cc'
SHA = '198d0e36b97598289bea6d0767a947adf41545928818b2c7a3beb2551941a03a'
PATCH = ROOT / 'chromium/patches/0540-report-alsa-output-start-failures.patch'


def extract(source):
    parts = [source[:source.index('#include')]]
    for name in ('Start', 'Stop', 'WritePacket', 'RunErrorCallback'):
        pos = source.index('AlsaPcmOutputStream::' + name + '(')
        parts.append(source[source.rfind('\n', 0, pos)+1:source.index('\n}\n', pos)+3])
    return '\n'.join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args()
    source = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
    if not source.is_dir():
        if args.control_only:
            raise ValueError('Explicit reproduction requires the pinned Chromium checkout')
        print('SKIP ALSA output source test: provide CHROMIUM_SOURCE; no download')
        return
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    revision = json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    original = subprocess.check_output(['git', '-C', str(source), 'show', revision+':'+FILE],
                                      env=dict(os.environ, GIT_NO_LAZY_FETCH='1'))
    assert hashlib.sha256(original).hexdigest() == SHA
    with tempfile.TemporaryDirectory(prefix='alsa-output-') as directory:
        root = Path(directory)
        target = root / FILE
        target.parent.mkdir(parents=True)
        target.write_bytes(original)
        candidates = {'original': original.decode()}
        if not args.control_only:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
            candidates['patched'] = target.read_text()
        env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
        for name, code in candidates.items():
            (root/'alsa_output_start.inc').write_text(extract(code))
            binary = root / name
            subprocess.run([shutil.which('c++'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-parameter', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            '-I'+str(root), str(Path(__file__).with_name('alsa_output_start_test.cc')),
                            '-o', str(binary)], check=True)
            mode = 'control' if name == 'original' else 'fixed'
            done = subprocess.run([str(binary), mode], env=env, capture_output=True, text=True, timeout=10, check=True)
            assert not done.stderr, done.stderr
            print(done.stdout.strip())
            if name == 'original':
                failed = subprocess.run([str(binary), 'fixed'], env=env, capture_output=True, text=True, timeout=10)
                assert failed.returncode == -signal.SIGABRT and 'callback.errors' in failed.stderr, failed.stderr
                print('Reproduced: unpatched startup failure never reports OnError')


if __name__ == '__main__':
    main()
