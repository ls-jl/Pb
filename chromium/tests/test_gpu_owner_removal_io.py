#!/usr/bin/env python3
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
"""Exercise actual LinuxOperations removal IO and control parsing under sanitizers.

Only the compile-time test peer and linker wrappers affect IO; no kernel module
operation is ever forwarded. All fixture files and executables are temporary.
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[2]
CHECK = re.compile(
    r'Pen GPU removal check: module=bifrost_kbase event=(\w+) '
    r'reason=([\w-]+) references=(\d+) elapsed_ms=(\d+) stop_requested=([01])'
)


class GpuOwnerRemovalIoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(prefix='pen-gpu-removal-build-')
        cls.addClassCleanup(cls.build.cleanup)
        flags = ['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                 '-pthread', '-I' + str(PROJECT / 'chromium/embedder')]
        flags += shlex.split(subprocess.check_output(['pkg-config', '--cflags', 'glib-2.0'], text=True))
        libs = shlex.split(subprocess.check_output(['pkg-config', '--libs', 'glib-2.0'], text=True))
        cls.binaries = {}
        for profile in ('stock', 'diagnostic'):
            binary = Path(cls.build.name) / profile
            command = flags + (['-DPEN_GPU_DIAGNOSTIC_OWNER=1'] if profile == 'diagnostic' else [])
            command += [str(Path(__file__).with_name('gpu_owner_removal_io_test.cc')),
                        str(PROJECT / 'chromium/embedder/pen_exit.cc'),
                        '-Wl,--wrap=open,--wrap=lstat,--wrap=stat,--wrap=realpath,--wrap=syscall,--wrap=nanosleep',
                        *libs, '-o', str(binary)]
            done = subprocess.run(command, capture_output=True, text=True, timeout=60)
            if done.returncode:
                raise AssertionError(done.stderr)
            cls.binaries[profile] = binary

    def run_case(self, binary, scenario, control, expected):
        with tempfile.TemporaryDirectory(prefix='pen-gpu-removal-io-') as temporary:
            environment = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                               UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
            environment.pop('LD_PRELOAD', None)
            done = subprocess.run([str(binary), temporary, scenario, control], capture_output=True,
                                  text=True, timeout=10, env=environment)
            self.assertEqual(done.returncode, 0, done.stderr)
            result = re.fullmatch(r'released=([01]) owned=([01]) deletes=([01]) sleeps=(\d+) ref_reads=(\d+)\n',
                                  done.stdout)
            self.assertIsNotNone(result, done.stdout)
            released, owned, deletes, sleeps, ref_reads = map(int, result.groups())
            success = scenario in ('ready', 'drop', 'drop-at-deadline') and control == 'stop'
            self.assertEqual((released, owned, deletes), (1, 0, 1) if success else (0, 1, 0))
            if control != 'stop' or scenario in ('ready', 'io-error', 'missing', 'malformed', 'negative', 'overflow'):
                self.assertEqual(sleeps, 0)
            elif scenario != 'busy':
                self.assertEqual(sleeps, 1, 'A rejected sample must stop the production wait immediately')
            lines = done.stderr.splitlines()
            if success:
                self.assertEqual(lines.pop(), 'Pen GPU owner: removed owned module=bifrost_kbase')
            observations = []
            times = []
            for line in lines:
                match = CHECK.fullmatch(line)
                self.assertIsNotNone(match, line)
                event, reason, references, elapsed, stop = match.groups()
                observations.append((event, reason, int(references), int(stop)))
                times.append(int(elapsed))
            self.assertEqual(observations, expected)
            if scenario == 'busy' and control == 'stop':
                self.assertGreater(sleeps, 0)
                self.assertGreaterEqual(times[-1], 2000)
            elif '-during-wait' in scenario or scenario in ('drop', 'drop-at-deadline'):
                if control == 'stop':
                    self.assertGreaterEqual(times[1], 2000 if scenario == 'drop-at-deadline' else 25)
            journal = (Path(temporary) / 'gpu-owner-state').read_text()
            self.assertIn('phase=complete\n' if success else 'phase=retained\n', journal)
            if expected:
                event, reason, _, _ = expected[-1]
                self.assertIn(f'reason=verify-{reason}-{event}\n', journal)
            if control in ('retain', 'malformed'):
                self.assertEqual(ref_reads, 0)

    def test_explicit_stop_ready_and_positive_to_zero_remove_once(self):
        for profile, binary in self.binaries.items():
            for scenario in ('ready', 'drop', 'drop-at-deadline'):
                with self.subTest(profile=profile, scenario=scenario):
                    expected = [('wait', 'references', 2, 1)] if scenario != 'ready' else []
                    expected += [('ready', 'ready', 0, 1), ('ready', 'ready', 0, 1)]
                    self.run_case(binary, scenario, 'stop', expected)

    def test_actual_control_parser_does_not_grant_wait_without_stop(self):
        for profile, binary in self.binaries.items():
            for control in ('retain', 'malformed', 'partial', 'eof', 'signal', 'none'):
                with self.subTest(profile=profile, control=control):
                    expected = [] if control in ('retain', 'malformed') else [('denied', 'references', 2, 0)]
                    self.run_case(binary, 'drop', control, expected)

    def test_retain_and_malformed_control_never_remove_even_with_zero_references(self):
        for profile, binary in self.binaries.items():
            for control in ('retain', 'malformed'):
                with self.subTest(profile=profile, control=control):
                    self.run_case(binary, 'ready', control, [])

    def test_unreadable_or_invalid_refcount_is_never_busy(self):
        for profile, binary in self.binaries.items():
            for scenario in ('io-error', 'missing', 'malformed', 'negative', 'overflow'):
                with self.subTest(profile=profile, scenario=scenario):
                    self.run_case(binary, scenario, 'stop', [('denied', 'refcount-unreadable', 0, 1)])

    def test_every_wait_sample_rechecks_production_identity_and_binding(self):
        reasons = {
            'io-error-during-wait': 'refcount-unreadable',
            'missing-during-wait': 'refcount-unreadable',
            'malformed-during-wait': 'refcount-unreadable',
            'identity-during-wait': 'module-identity',
            'note-during-wait': 'module-identity',
            'platform-during-wait': 'platform-identity',
            'binding-during-wait': 'gpu-binding',
            'override-during-wait': 'gpu-binding',
            'trial-during-wait': 'gpu-binding',
            'state-during-wait': 'module-not-live',
        }
        for profile, binary in self.binaries.items():
            for scenario, reason in reasons.items():
                with self.subTest(profile=profile, scenario=scenario):
                    self.run_case(binary, scenario, 'stop',
                                  [('wait', 'references', 2, 1), ('denied', reason, 0, 1)])

    def test_sustained_known_references_timeout_and_remain_owned(self):
        for profile, binary in self.binaries.items():
            with self.subTest(profile=profile):
                self.run_case(binary, 'busy', 'stop',
                              [('wait', 'references', 2, 1), ('timeout', 'references', 2, 1)])


if __name__ == '__main__':
    unittest.main()
