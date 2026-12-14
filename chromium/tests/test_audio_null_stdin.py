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
"""Replay production code, real Linux FDs and explicit reporting boundaries."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))

class AudioStdinTests(unittest.TestCase):
    def test_actual_close_policy_and_ownership(self):
        revision=json.loads((PROJECT/'chromium/sources.json').read_text())['chromium']['revision']
        files=('base/files/scoped_file_linux.cc','base/files/scoped_file.h','media/audio/alsa/audio_manager_alsa.cc')
        with tempfile.TemporaryDirectory(prefix='pb-audio-stdin-') as temporary:
            root=Path(temporary)
            for name in files:
                target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(subprocess.check_output(['git','-C',str(SOURCE),'show',revision+':'+name],
                    env=dict(os.environ,GIT_NO_LAZY_FETCH='1')))
            for name in (PROJECT/'chromium/patches/series').read_text().splitlines():
                subprocess.run(['git','apply',*('--include='+p for p in files),
                    str(PROJECT/'chromium/patches'/name)],cwd=root,check=True,timeout=30)
            text=(root/files[0]).read_text()
            (root/'null_stdin_actual.inc').write_text('\n'.join(line for line in text.splitlines() if not line.startswith('#include'))+'\n')
            binary=root/'test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-rdynamic','-I'+str(root),
                str(PROJECT/'chromium/tests/null_stdin_test.cc'),'-ldl','-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=20,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            manager=(root/files[2]).read_text()
            constructor=manager.split('AudioManagerAlsa::AudioManagerAlsa(',1)[1].split('AudioManagerAlsa::~AudioManagerAlsa',1)[0]
            self.assertIn('if (UsesPenOutputControl()) {',constructor)
            self.assertIn('base::subtle::PreserveNullStdin()',constructor)
            self.assertEqual(manager.count('PreserveNullStdin()'),1)
            predicate=manager.split('bool UsesPenOutputControl() {',1)[1].split('\n}',1)[0]
            for required in ('UsesPenAudioService()','"firmware"','"default"'):
                self.assertIn(required,predicate)
            self.assertIn('audio.mojom.AudioService',manager.split('bool UsesPenAudioService()',1)[1].split('\n}',1)[0])

if __name__=='__main__':unittest.main()
