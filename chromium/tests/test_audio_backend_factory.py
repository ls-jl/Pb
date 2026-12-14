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
"""Test the complete pinned Linux audio factory with injectable Pulse results."""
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
FACTORY = 'media/audio/linux/audio_manager_linux.cc'
BUILD = 'media/audio/BUILD.gn'
HASHES = {
    FACTORY: '1c4647bfbb62bf7e2746bc2670524e4bf52d190776d9e013fddd1d4f28505ef2',
    BUILD: '363d64a50f84c699265d52f4e1b406bbd2f2a8385414ac5cbedc55c8d9e91e94',
}
PATCH = ROOT / 'chromium/patches/0570-pen-explicit-alsa-backend.patch'
HEADER = ROOT / 'chromium/platform/audio/pen_audio_backend_policy.h'
STUB_HEADERS = (
    'base/command_line.h', 'base/logging.h', 'build/build_config.h',
    'media/audio/fake_audio_manager.h', 'media/base/media_switches.h',
    'media/media_buildflags.h', 'media/audio/alsa/audio_manager_alsa.h',
    'media/audio/cras/audio_manager_cras.h',
    'media/audio/pulse/audio_manager_pulse.h', 'media/audio/pulse/pulse_util.h',
)


def main():
    compiler = shutil.which(os.environ.get('HOST_CXX', 'c++'))
    if not compiler:
        raise RuntimeError('A host C++ compiler is required')
    source = Path(os.environ.get('CHROMIUM_SOURCE',
        '/srv/Pb-build/research/chromium/chromium-150'))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    environment = dict(os.environ, GIT_NO_LAZY_FETCH='1',
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
        UBSAN_OPTIONS='halt_on_error=1')
    with tempfile.TemporaryDirectory(prefix='pen-audio-backend-') as directory:
        root = Path(directory)
        include = root / 'include'
        (include / 'pen_browser').mkdir(parents=True)
        (include / 'pen_browser/pen_audio_backend_policy.h').symlink_to(HEADER)
        header_test = '#include "pen_browser/pen_audio_backend_policy.h"\n'
        for flags in range(8):
            values = ', '.join('true' if flags & bit else 'false' for bit in (1, 2, 4))
            header_test += ('static_assert(pen::UsePenAlsaProfile(' + values +
                            ') == ' + ('true' if flags == 7 else 'false') + ');\n')
        subprocess.run([compiler, '-std=c++17', '-Wall', '-Wextra', '-Werror',
            '-fsyntax-only', '-x', 'c++', '-I'+str(include), '-'],
            input=header_test, text=True, check=True, timeout=30)
        print('Production backend header syntax/truth table: 8 cases passed')
        # First ensure non-production/no-ALSA source compiles without the overlay.
        (include / 'pen_browser/pen_audio_backend_policy.h').unlink()
        for name in STUB_HEADERS:
            target = include / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('// External boundary declarations are in the fixture.\n')
        if not source.is_dir():
            print('SKIP actual factory tests: provide CHROMIUM_SOURCE; no download')
            return
        revision = json.loads((ROOT / 'chromium/sources.json').read_text())['chromium']['revision']
        originals = {}
        for name, digest in HASHES.items():
            content = subprocess.check_output(
                ['git', '-C', str(source), 'show', revision+':'+name], env=environment)
            assert hashlib.sha256(content).hexdigest() == digest, name
            originals[name] = content
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)],
                       cwd=root, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)],
                       cwd=root, check=True)
        # The GN change is deliberately confined to the production Linux/ALSA gate.
        patched_build = (root / BUILD).read_text()
        assert 'if (pen_production_embedder && is_linux && use_alsa) {' in patched_build
        assert patched_build.count('PEN_AUDIO_BACKEND_POLICY=1') == 1
        assert patched_build.count('PEN_AUDIO_BACKEND_POLICY=0') == 1
        configurations = (
            ('nonpen-both', 0, True, True, 0),
            ('pen-pulse-only', 1, False, True, 0),
            ('pen-neither', 1, False, False, 0),
            ('pen-both', 1, True, True, 0),
            ('pen-alsa-only', 1, True, False, 0),
            ('pen-cras', 1, True, True, 1),
        )
        fixture = Path(__file__).with_name('audio_backend_factory_test.cc')
        for label, enabled, alsa, pulse, cras in configurations:
            overlay = include / 'pen_browser/pen_audio_backend_policy.h'
            if enabled and alsa and not overlay.exists():
                overlay.symlink_to(HEADER)
            for candidate, content in (
                    ('original', originals[FACTORY]),
                    ('patched', (root / FACTORY).read_bytes())):
                (include / 'audio_manager_linux_under_test.cc').write_bytes(content)
                binary = root / (label+'-'+candidate)
                options = ['-DPEN_AUDIO_BACKEND_POLICY='+str(enabled),
                           '-DUSE_CRAS='+str(cras)]
                if alsa:
                    options.append('-DUSE_ALSA=1')
                if pulse:
                    options.append('-DUSE_PULSEAUDIO=1')
                subprocess.run([compiler, '-std=c++20', '-O1', '-g', '-Wall',
                    '-Wextra', '-Werror', '-Wundef', '-fsanitize=address,undefined',
                    '-fno-pie', '-no-pie', '-I'+str(include), *options,
                    str(fixture), '-o', str(binary)], check=True, timeout=30)
                mode = 'control' if candidate == 'original' else 'fixed'
                result = subprocess.run([str(binary), mode], env=environment,
                    capture_output=True, text=True, check=True, timeout=10)
                assert not result.stderr, result.stderr
                print(label + ' ' + result.stdout.strip())
                if label == 'pen-both' and candidate == 'original':
                    failed = subprocess.run([str(binary), 'fixed'], env=environment,
                        capture_output=True, text=True, timeout=10)
                    assert failed.returncode == -signal.SIGABRT, failed.stderr
                    assert any(assertion in failed.stderr for assertion in (
                        'manager->GetName() == expected',
                        'media::pulse::calls == (try_pulse ? 1 : 0)')), failed.stderr
                    print('Reproduced: original factory attempts Pulse for explicit native ALSA')
        print('Actual factory ASan/UBSan: 8640 cases passed; no device IO')


if __name__ == '__main__':
    main()
