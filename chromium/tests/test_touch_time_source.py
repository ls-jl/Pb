# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile actual patched Wayland touch/clock code; only platform APIs are stubs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
BASE = 'd3091a1912a6669eb7bf4afac17352c9c314b04d'
PREFIX = 'ui/ozone/platform/wayland/host/'
PATCH = PROJECT / 'chromium/patches/0460-preserve-pen-touch-clock.patch'
ORIGINAL = {'wayland_touch.cc': '1838071f2cae8e3d50edda30cbb195cc44d4b5d58c455a7d1f7ca53e102179b7',
            'wayland_touch.h': '8b777de18190c38e3759ad462e3dec34c33d2c562b4f31bd4e23a50bda4c5c5e',
            'wayland_event_source.cc': '90a06b6ac2b19cdc866c906ce5e83645e1c1474ed05be65e90df8c0f585e0b48'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_includes_removed(text):
    return re.sub(r'^#include "[^"\n]+"\n', '', text, flags=re.M)


def run():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    assert subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip() == BASE
    originals = {}
    for name, sha in ORIGINAL.items():
        value = subprocess.check_output(['git', '-C', str(SOURCE), 'show', BASE + ':' + PREFIX + name],
                                       env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}, text=True)
        assert hashlib.sha256(value.encode()).hexdigest() == sha
        originals[name] = value
    fixture = Path(__file__).with_name('touch_time_source_fixture.cc')
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix='pen-touch-clock-test-') as directory:
        root = Path(directory)
        for name, value in originals.items():
            path = root / PREFIX / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        command = ['git', 'apply', '--include=' + PREFIX + '*', '--whitespace=error-all', str(PATCH)]
        subprocess.run(command[:2] + ['--check'] + command[2:], cwd=root, check=True)
        subprocess.run(command, cwd=root, check=True)
        candidate = {name: (root / PREFIX / name).read_text() for name in ORIGINAL}
        clock = (root / PREFIX / 'pen_touch_clock.h').read_text()
        actual = {name: (SOURCE / PREFIX / name).read_text() for name in ORIGINAL}
        assert all(actual[name] == candidate[name] for name in ('wayland_touch.cc', 'wayland_touch.h'))
        cancel_pattern = r'void WaylandEventSource::OnTouchCancelEvent\(\) \{.*?\n\}'
        assert re.findall(cancel_pattern, actual['wayland_event_source.cc'], re.S) == \
            re.findall(cancel_pattern, candidate['wayland_event_source.cc'], re.S)
        assert (SOURCE / PREFIX / 'pen_touch_clock.h').read_text() == clock
        for mode, texts in (('original', originals), ('candidate', candidate)):
            code = fixture.read_text().replace('/* ACTUAL_CLOCK_HEADER */', clock)
            code = code.replace('/* ACTUAL_TOUCH_HEADER */', local_includes_removed(texts['wayland_touch.h']))
            code = code.replace('/* ACTUAL_TOUCH_SOURCE */', local_includes_removed(texts['wayland_touch.cc']))
            path, binary = root / (mode + '.cc'), root / mode
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path), '-o', str(binary)], check=True)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=20,
                                    env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1',
                                         'UBSAN_OPTIONS': 'halt_on_error=1'})
            if mode == 'original':
                assert result.returncode == -signal.SIGABRT and 'f.d.times[0] == 1000000' in result.stderr, result.stderr
            else:
                result.check_returncode()
                assert not result.stderr
            outcomes[mode] = dict(exit_code=result.returncode, stdout=result.stdout,
                                  expected_failure=mode == 'original')
        cancel_fixture = Path(__file__).with_name('touch_cancel_source_fixture.cc')
        for mode, texts in (('original', originals), ('candidate', candidate)):
            bodies = re.findall(cancel_pattern,
                                texts['wayland_event_source.cc'], flags=re.S)
            assert len(bodies) == 1
            code = cancel_fixture.read_text().replace('/* ACTUAL_CANCEL_METHOD */', bodies[0])
            path, binary = root / ('cancel-' + mode + '.cc'), root / ('cancel-' + mode)
            path.write_text(code)
            subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path), '-o', str(binary)], check=True)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=20,
                                    env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1',
                                         'UBSAN_OPTIONS': 'halt_on_error=1'})
            if mode == 'original':
                assert result.returncode == -signal.SIGABRT and 'source.touch_frames_.empty()' in result.stderr, result.stderr
            else:
                result.check_returncode()
                assert not result.stderr
            outcomes['cancel-' + mode] = dict(exit_code=result.returncode, stdout=result.stdout,
                                              expected_failure=mode == 'original')
    return dict(kind='actual_wayland_touch_clock_source', revision=BASE, baseline=ORIGINAL,
                patch_sha256=digest(PATCH), fixture_sha256=digest(fixture),
                cancel_fixture_sha256=digest(cancel_fixture), runner_sha256=digest(Path(__file__)),
                candidate={name: hashlib.sha256(text.encode()).hexdigest() for name, text in candidate.items()},
                actual_source={name: hashlib.sha256(text.encode()).hexdigest() for name, text in actual.items()},
                clock_sha256=hashlib.sha256(clock.encode()).hexdigest(), outcomes=outcomes,
                whole_engine_sanitized=False, hardware_accepted=False,
                limits=['Actual whole touch listener/header and clock execute with mocked Wayland, clock, Views and command-line APIs.',
                        'This does not prove staged source, GN dependencies, binary identity, physical timing or device performance.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:
            raise ValueError('Pinned Chromium source required')
        print('SKIP actual touch-clock source test: set CHROMIUM_SOURCE; no download')
    else:
        report = run()
        if args.output:
            with args.output.open('x') as stream:
                json.dump(report, stream, indent=2)
                stream.write('\n')
        print(json.dumps(report, indent=2))
