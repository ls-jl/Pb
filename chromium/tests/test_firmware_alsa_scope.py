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
"""Execute the patched utility launcher methods and actual ALSA factory."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile

from test_audio_backend_factory import HASHES, STUB_HEADERS, FACTORY
from test_audio_output_physical import method

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))
DELEGATE = 'content/browser/service_host/utility_sandbox_delegate.cc'


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if not SOURCE.is_dir():
        print('SKIP real firmware ALSA methods: provide CHROMIUM_SOURCE')
        return
    revision = json.loads((ROOT / 'chromium/sources.json').read_text())['chromium']['revision']
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
               UBSAN_OPTIONS='halt_on_error=1')
    with tempfile.TemporaryDirectory(prefix='pen-firmware-alsa-') as temporary:
        directory = Path(temporary)
        for name in (*HASHES, DELEGATE):
            data = subprocess.check_output(['git', '-C', str(SOURCE), 'show', revision + ':' + name], env=env)
            if name in HASHES:
                assert hashlib.sha256(data).hexdigest() == HASHES[name]
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for patch in ('0570-pen-explicit-alsa-backend.patch',
                      '0660-scope-firmware-alsa-to-audio-service.patch'):
            subprocess.run(['git', 'apply', '--whitespace=error-all',
                str(ROOT / 'chromium/patches' / patch)], cwd=directory, check=True)
        text = (directory / DELEGATE).read_text()
        implementation = '\n'.join((method(text, 'bool UsesPenFirmwareAlsa('),
            method(text, 'base::EnvironmentMap UtilitySandboxedProcessLauncherDelegate::GetEnvironment()'),
            method(text, 'ZygoteCommunication* UtilitySandboxedProcessLauncherDelegate::GetZygote()')))
        (directory / 'firmware_alsa_scope.inc').write_text(implementation)
        binary = directory / 'scope'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(directory),
            str(Path(__file__).with_name('firmware_alsa_scope_test.cc')), '-o', str(binary)],
            check=True, timeout=90)
        subprocess.run([str(binary)], check=True, env=env, timeout=15)
        include = directory / 'include'
        for name in (*STUB_HEADERS, 'alsa/asoundlib.h', 'dlfcn.h'):
            target = include / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('// Instrumented external boundary.\n')
        (include / 'pen_browser').mkdir()
        (include / 'pen_browser/pen_audio_backend_policy.h').symlink_to(
            ROOT / 'chromium/platform/audio/pen_audio_backend_policy.h')
        (include / 'audio_manager_linux_under_test.cc').write_text((directory / FACTORY).read_text())
        binary = directory / 'binding'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
            '-DPEN_AUDIO_BACKEND_POLICY=1', '-DUSE_ALSA=1', '-DUSE_CRAS=0',
            '-DPEN_FIRMWARE_ALSA_TEST=1', '-I' + str(include),
            str(Path(__file__).with_name('audio_backend_factory_test.cc')), '-o', str(binary)],
            check=True, timeout=90)
        for provider in ('firmware', 'bundled', 'missing', 'null'):
            result = subprocess.run([str(binary), 'firmware', provider], env=env,
                                    capture_output=True, text=True, timeout=15)
            if provider == 'firmware':
                assert result.returncode == 0, result.stderr
            else:
                assert result.returncode == -signal.SIGABRT and 'firmware-binding-fatal' in result.stderr, result.stderr
        print('Actual ALSA binding: matching provider succeeds; bundled/missing/null fail closed')


if __name__ == '__main__':
    main()
