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
"""Execute diagnostic launch fragments without starting a browser or device IO."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'runtime/run.sh'


class RunAudioLaunchTests(unittest.TestCase):
    def launch(self, engine='content_shell', **overrides):
        source = SCRIPT.read_text()
        configuration = source.split('AUDIO_BUFFER_FRAMES=', 1)
        self.assertEqual(len(configuration), 2, 'Missing diagnostic audio configuration')
        configuration = 'AUDIO_BUFFER_FRAMES=' + configuration[1].split('GPU_MODE=', 1)[0]
        start = source.index('set -- --pen-runtime ')
        end = source.index('browser=$!', start) + len('browser=$!')
        # Execute the real final launch branch; only setsid is replaced.
        fragment = '''set -eu
setsid() {
    printf 'CAPTURED_ARGV\\000'
    printf '%s\\000' "$@"
}
''' + configuration + source[start:end] + '\nwait "$browser"\n'
        with tempfile.TemporaryDirectory(prefix='pen audio launch ') as directory:
            environment = dict(PATH=os.defpath, ROOT=directory + '/runtime with spaces',
                VAR_DIR=directory + '/var with spaces', ENGINE=engine,
                MEMORY_POLICY='auto', COMPILER_PROFILE='auto', PRESSURE_POLICY='on',
                CHROMIUM_PANEL_WIDTH='960', CHROMIUM_PANEL_HEIGHT='266',
                renderer_status='cpu-off', profile='cpu', MPP_MODE='off',
                OUTPUT_MODE='exclusive', URL='https://example.test/audio?q=hello world')
            environment.update(overrides)
            result = subprocess.run(['sh', '-c', fragment], env=environment,
                capture_output=True, timeout=5)
            marker = b'CAPTURED_ARGV\0'
            self.assertLessEqual(result.stdout.count(marker), 1)
            arguments = result.stdout.partition(marker)[2].split(b'\0')[:-1]
            return result, [arg.decode() for arg in arguments], environment

    def test_defaults_reach_both_actual_launch_branches(self):
        for engine in ('content_shell', 'pen_browser'):
            with self.subTest(engine=engine):
                result, args, env = self.launch(engine)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(args[0], env['ROOT'] + '/' + engine)
                self.assertEqual(args[-1], env['URL'])
                self.assertEqual(args.count('--alsa-output-device=default'), 1)
                self.assertEqual(args.count('--audio-buffer-size=960'), 1)
                self.assertEqual([arg for arg in args if arg.startswith('--pen-audio-mixer=')],
                    ['--pen-audio-mixer=single'] if engine == 'pen_browser' else [])

    def test_buffer_overrides_and_zero_match_supervisor_range(self):
        for engine in ('content_shell', 'pen_browser'):
            for frames in ('0', '1', '480', '8192', '000'):
                with self.subTest(engine=engine, frames=frames):
                    result, args, _ = self.launch(engine, CHROMIUM_AUDIO_BUFFER_FRAMES=frames)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('--alsa-output-device=default', args)
                    self.assertEqual([arg for arg in args if arg.startswith('--audio-buffer-size=')],
                        ['--audio-buffer-size=' + frames] if int(frames) else [])

    def test_invalid_buffer_never_reaches_launch(self):
        for engine in ('content_shell', 'pen_browser'):
            for frames in ('', '-1', '8193', '960oops', '0x3c0', '960 ',
                           '999999999999999999999999999999999999'):
                with self.subTest(engine=engine, frames=frames):
                    result, args, _ = self.launch(engine, CHROMIUM_AUDIO_BUFFER_FRAMES=frames)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(args, [])

    def test_mixer_override_is_pen_browser_only(self):
        for mixer in ('single', 'upstream', '', 'invalid'):
            with self.subTest(engine='pen_browser', mixer=mixer):
                result, args, _ = self.launch('pen_browser', CHROMIUM_AUDIO_MIXER=mixer)
                if mixer in ('single', 'upstream'):
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('--pen-audio-mixer=' + mixer, args)
                else:
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(args, [])
            with self.subTest(engine='content_shell', mixer=mixer):
                result, args, _ = self.launch(CHROMIUM_AUDIO_MIXER=mixer)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(any(arg.startswith('--pen-audio-mixer') for arg in args))

    def test_controlled_restart_keeps_audio_without_appending_url(self):
        result, args, env = self.launch('pen_browser', CHROMIUM_CONTROLLED_RESTART='1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(env['URL'], args)
        self.assertIn('--alsa-output-device=default', args)
        self.assertIn('--audio-buffer-size=960', args)
        self.assertIn('--pen-audio-mixer=single', args)


if __name__ == '__main__':
    unittest.main()
