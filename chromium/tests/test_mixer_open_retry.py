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
"""Run actual pinned mixer lifecycle methods with deterministic timer/PCM faults."""
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = 'services/audio/'
FILES = ('output_device_mixer_impl.cc', 'output_device_mixer_impl.h',
         'output_device_mixer_impl_unittest.cc')
PATCH = ROOT / 'chromium/patches/0590-pen-single-output-open-retry.patch'
METHODS = ('~OutputDeviceMixerImpl', 'ProcessDeviceChange', 'StartListening',
           'StopListening', 'OpenStream', 'StartStream', 'StopStream', 'CloseStream',
           'CreateAndOpenDeviceStream', 'HasListeners', 'EnsureMixingGraphOutputStreamOpen',
           'StartMixingGraphPlayback', 'StopMixingGraphPlayback', 'OnMixingGraphError',
           'RetrySingleOutputOpen', 'CancelSingleOutputOpenRetry',
           'ReportSingleOutputJoin',
           'SwitchToUnmixedPlaybackTimerHelper', 'ErrorToString')


def methods(source):
    result = []
    for method in METHODS:
        marker = 'OutputDeviceMixerImpl::'+method+'('
        if marker not in source:
            assert method in ('RetrySingleOutputOpen', 'CancelSingleOutputOpenRetry',
                              'ReportSingleOutputJoin')
            continue
        start = source.index(marker)
        result.append(source[source.rfind('\n', 0, start)+1:source.index('\n}\n', start)+3])
    return '\n'.join(result)


def enum(source, name):
    start = source.index('enum class '+name)
    return source[start:source.index('};', start)+2]


def track_methods(source):
    result = []
    for name in ('SetSource', 'ReportError'):
        start = source.index('  void '+name+'(')
        result.append(source[start:source.index('\n  }\n', start)+5])
    for marker in ('  base::WeakPtr<MixTrack> GetWeakPtr()',
                   '  uint64_t source_generation()'):
        if marker in source:
            start = source.index(marker)
            result.append(source[start:source.index('\n', start)])
    return '\n'.join(result)


def main():
    source = Path(os.environ.get('CHROMIUM_SOURCE',
        '/srv/Pb-build/research/chromium/chromium-150'))
    if not source.is_dir():
        print('SKIP actual mixer methods: provide CHROMIUM_SOURCE; no download')
        return
    compiler = shutil.which(os.environ.get('HOST_CXX', 'c++'))
    if not compiler:
        raise RuntimeError('A host C++ compiler is required')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    environment = dict(os.environ, GIT_NO_LAZY_FETCH='1',
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
    revision = json.loads((ROOT / 'chromium/sources.json').read_text())['chromium']['revision']
    with tempfile.TemporaryDirectory(prefix='pen-mixer-open-retry-') as directory:
        root = Path(directory)
        for name in FILES:
            target = root / DIRECTORY / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(
                ['git', '-C', str(source), 'show', revision+':'+DIRECTORY+name], env=environment))
        # Reconstruct the production baseline without touching the shared checkout.
        subprocess.run(['git', 'apply', '--whitespace=error-all',
            '--include=services/audio/output_device_mixer_impl*',
            str(ROOT / 'chromium/patches/0240-pen-alsa-single-output.patch')], cwd=root, check=True)
        originals = {name: (root / DIRECTORY / name).read_text() for name in FILES}
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)],
                       cwd=root, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
        for fixed in (False, True):
            code = (root / DIRECTORY / FILES[0]).read_text() if fixed else originals[FILES[0]]
            header = (root / DIRECTORY / FILES[1]).read_text() if fixed else originals[FILES[1]]
            constants = enum(code, 'TrackError')+'\n'+enum(header, 'MixingError')+'\n'
            members = ''
            if fixed:
                start = code.index('constexpr std::array kSingleOutputOpenRetryDelays')
                constants += code[start:code.index(';', start)+1]+'\n'
                start = header.index('  // A single cancellable task owns recovery;')
                members = header[start:header.index('#if DCHECK_IS_ON()', start)]
            (root / 'mixer_retry_constants.inc').write_text(constants)
            (root / 'mixer_retry_members.inc').write_text(members)
            (root / 'mixer_retry_methods.inc').write_text(methods(code))
            (root / 'mixer_retry_track_methods.inc').write_text(track_methods(code))
            for reentrancy_checks in ((True, False) if fixed else (True,)):
                binary = root / (('patched' if fixed else 'control') +
                                 ('-checked' if reentrancy_checks else '-release-callbacks'))
                subprocess.run([compiler, '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                    '-Werror', '-Wno-unused-parameter', '-fsanitize=address,undefined',
                    '-fno-pie', '-no-pie', '-DMIXER_RETRY_FIXED='+str(int(fixed)),
                    '-DAUDIT_REENTRANCY_CHECKS='+str(int(reentrancy_checks)),
                    '-I'+str(root), str(Path(__file__).with_name('mixer_open_retry_test.cc')),
                    '-o', str(binary)], check=True, timeout=60)
                mode = 'fixed' if fixed else 'control'
                result = subprocess.run([str(binary), mode], capture_output=True,
                    text=True, env=environment, timeout=10)
                if result.returncode:
                    raise AssertionError(
                        f'{binary.name} {mode} exited {result.returncode}\n'
                        f'stdout:\n{result.stdout}\nstderr:\n{result.stderr}')
                assert not result.stderr, result.stderr
                print(binary.name + ': ' + result.stdout.strip())
                if not fixed:
                    failed = subprocess.run([str(binary), 'fixed'], capture_output=True,
                        text=True, env=environment, timeout=10)
                    assert failed.returncode == -signal.SIGABRT, failed.stderr
                    assert 'source.errors ==' in failed.stderr, failed.stderr
                    print('Reproduced: original mixer fails the pending-without-error assertion')
                elif reentrancy_checks:
                    for callback in ('reentrant-stop', 'reentrant-close'):
                        failed = subprocess.run([str(binary), callback], capture_output=True,
                            text=True, env=environment, timeout=10)
                        assert failed.returncode == -signal.SIGABRT, failed.stderr
                        assert '!held' in failed.stderr, failed.stderr
                    print('Existing synchronous Stop/Close reentrancy assertion retained (2 death cases)')
        test = (root / DIRECTORY / FILES[2]).read_text()
        assert 'FailedPhysicalOpenReportsErrorAfterBoundedRetry' in test
        assert 'task_environment_.FastForwardBy(base::Seconds(2));' in test
        assert test.count('TEST_F(') == originals[FILES[2]].count('TEST_F(')
        print('Existing mixer test declarations retained; fail-fast expectation advances mock time')


if __name__ == '__main__':
    main()
