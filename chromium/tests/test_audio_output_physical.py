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
"""Prove the real resampler fake-output failure and native-only correction."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
FILE = 'media/audio/audio_output_resampler.cc'
PATCH = ROOT / 'chromium/patches/0580-pen-no-silent-fake-output-fallback.patch'


def method(text, signature):
    start = text.index(signature)
    return text[start:text.index('\n}\n', start) + 3]


def extracted(text):
    begin = text.index('enum class OpenStreamResult {')
    end = text.index('\n}  // namespace', begin)
    return '\n'.join((text[begin:end],
        method(text, 'void AudioOutputResampler::Reinitialize()'),
        method(text, 'bool AudioOutputResampler::OpenStream()')))


def main():
    if not SOURCE.is_dir():
        print('SKIP actual resampler fixture: set CHROMIUM_SOURCE to pinned checkout')
        return
    revision = json.loads((ROOT / 'chromium/sources.json').read_text())['chromium']['revision']
    raw = subprocess.check_output(['git', '-C', str(SOURCE), 'show', revision + ':' + FILE],
        env=dict(os.environ, GIT_NO_LAZY_FETCH='1'))
    assert hashlib.sha256(raw).hexdigest() == '14a802796c84311a83aa16c3b973113ad788c90f9a29169256abe0015f18c436'
    with tempfile.TemporaryDirectory(prefix='pen-audio-physical-') as temporary:
        directory = Path(temporary)
        target = directory / FILE
        target.parent.mkdir(parents=True)
        target.write_bytes(raw)
        subprocess.run(['git', 'apply', '--check', str(PATCH)], cwd=directory, check=True)
        subprocess.run(['git', 'apply', str(PATCH)], cwd=directory, check=True)
        for label, text in [('control', raw.decode()), ('patched', target.read_text())]:
            (directory / 'audio_output_physical.inc').write_text(extracted(text))
            binary = directory / label
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-DPEN_AUDIO_BACKEND_POLICY=1', '-DEXPECT_NATIVE_GUARD=' + str(int(label == 'patched')),
                '-I' + str(directory), '-I' + str(ROOT / 'chromium/embedder'),
                str(Path(__file__).with_name('audio_output_physical_test.cc')), '-o', str(binary)],
                check=True, timeout=90)
            subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    main()
