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
"""Host-only evidence checks for CURRENT production touch timing and pacing.

Clean ordinary drags and bursts add no module-level delay. Admission retains
started-origin, and pending gesture replay appends new frames to its fixed
replay_start/replay_origin timeline. Two seeded cases assert the intentional
50ms offset across 64 contacts, exact event order and intra-contact timing,
then zero added delay for a fresh drag after the queues drain. They do not
require catching up by shortening inter-contact gaps or changing replay policy.

The fixture runs actual production translation units under ASan/UBSan with a
synthetic punctual 1ms clock and independently records callback time and event
timestamps. The 50ms seed and 20ms contact interval are test inputs, not device
measurements or latency budgets. This does not model the gate, event loop,
hardware, Aura touch slop, browser scrolling or Y02 end-to-end latency, and
cannot attribute the measured swipe-to-scroll delay to these modules.
Triple-tap, cancellation/lifetimes and existing production fixtures are retained.

Run: python3 chromium/tests/touch_latency_test.py -v
All compiler outputs go to a temporary directory, not the repository.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class TouchLatencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix='touch-latency-')
        cls.addClassCleanup(temporary.cleanup)
        cls.binary = Path(temporary.name) / 'fixture'
        flags = shlex.split(subprocess.check_output(
            ['pkg-config', '--cflags', '--libs', 'glib-2.0'], text=True))
        cls.env = dict(os.environ,
                       ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                       UBSAN_OPTIONS='halt_on_error=1')
        common = ['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                  '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                  '-I' + str(ROOT / 'chromium/platform')]
        gesture = [str(ROOT / 'chromium/platform/pen-gesture.c'),
                   str(ROOT / 'chromium/platform/browser-touch-gesture.c')]
        admission = [str(ROOT / 'chromium/platform/pen-admission.c')]
        subprocess.run(common + gesture + admission +
                       [str(Path(__file__).with_name('touch_latency_fixture.c'))] +
                       flags + ['-lm', '-o', str(cls.binary)], check=True, timeout=30)
        cls.baselines = []
        for name, sources in (
                ('gesture', gesture + [str(ROOT / 'chromium/tests/pen-gesture-test.c')]),
                ('admission', admission + [str(ROOT / 'chromium/tests/pen-admission-test.c')]),
                ('core', [str(ROOT / 'chromium/platform/browser-touch-gesture.c'),
                          str(ROOT / 'chromium/tests/browser-touch-gesture-test.c')])):
            binary = Path(temporary.name) / name
            subprocess.run(common + sources + flags + ['-lm', '-o', str(binary)],
                           check=True, timeout=30)
            cls.baselines.append(binary)

    def scenario(self, name):
        result = subprocess.run([str(self.binary), name], text=True, capture_output=True,
                                timeout=10, env=self.env)
        print(name + ': ' + result.stdout.strip(), flush=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_existing_production_fixtures(self):
        for binary in self.baselines:
            with self.subTest(binary=binary.name):
                result = subprocess.run([str(binary)], text=True, capture_output=True,
                                        timeout=10, env=self.env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ordinary_short_drags_and_bursts(self):
        self.scenario('short-drags')
        self.scenario('ordinary')

    def test_disabled_short_drags_and_bursts(self):
        self.scenario('ordinary-disabled')

    def test_live_admission_adds_no_delay(self):
        self.scenario('admission-live')

    def test_current_admission_retains_seeded_offset_until_drain(self):
        self.scenario('admission-retained-offset')

    def test_current_failed_pair_replay_retains_seeded_offset_until_drain(self):
        self.scenario('failed-pair-retained-offset')

    def test_double_finger_triple_tap(self):
        for name in ('triple', 'triple-staggered', 'triple-admitted',
                     'triple-staggered-admitted'):
            with self.subTest(scenario=name):
                self.scenario(name)


if __name__ == '__main__':
    unittest.main()
