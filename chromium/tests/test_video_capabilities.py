#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual query-only diagnostic through injected syscalls, not capture acceptance."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class VideoCapabilitiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-video-query-')
        cls.binary = Path(cls.temporary.name) / 'fixture'
        subprocess.run([*shlex.split(os.environ.get('HOST_CC', 'cc')), '-std=c11', '-O1',
            '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
            str(ROOT / 'chromium/tests/video_capabilities_fixture.c'), '-o', str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def run_query(self, scenario, code=0, arguments=('--device', '/dev/video30')):
        result = subprocess.run([str(self.binary), scenario, *arguments],
            capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
        if code == 64:
            self.assertEqual(result.stdout, '')
            return
        self.assertEqual(result.stderr, '')
        value = json.loads(result.stdout)
        self.assertTrue(value['query_only'])
        self.assertFalse(value['streaming_tested'])
        self.assertEqual(value['schema'], 1)
        return value

    def test_real_multiplane_path_and_bounded_strings(self):
        value = self.run_query('multi')
        self.assertTrue(value['complete'])
        self.assertEqual(value['driver'], 'D' * 16)
        self.assertEqual(value['card'], 'test"\n\\\xff')
        self.assertEqual([q['type'] for q in value['queues']], [9])
        self.assertEqual([f['name'] for f in value['queues'][0]['formats']], ['NV12', 'NM12'])
        self.assertEqual(value['queues'][0]['formats'][1]['description'], 'F' * 32)

    def test_single_and_dual_queues(self):
        self.assertEqual([q['type'] for q in self.run_query('single')['queues']], [1])
        self.assertEqual([q['type'] for q in self.run_query('both')['queues']], [1, 9])

    def test_effective_caps_do_not_promote_output_nodes(self):
        value = self.run_query('no-capture')
        self.assertEqual(value['queues'], [])
        self.assertFalse(value['streaming_advertised'])

    def test_query_and_path_failures(self):
        for scenario, error in (('open-error', 13), ('stat-error', 5), ('regular', 19), ('query-error', 25)):
            with self.subTest(scenario=scenario):
                value = self.run_query(scenario, 1)
                self.assertEqual(value['errno'], error)
                self.assertFalse(value['complete'])

    def test_interrupted_queries_are_bounded(self):
        self.assertTrue(self.run_query('interrupt')['complete'])
        self.assertEqual(self.run_query('interrupt-stuck', 1)['errno'], 4)

    def test_enum_error_keeps_partial_results_and_is_not_end_of_list(self):
        value = self.run_query('enum-error', 2)
        self.assertFalse(value['complete'])
        queue = value['queues'][0]
        self.assertEqual(len(queue['formats']), 1)
        self.assertEqual(queue['errno'], 5)
        self.assertFalse(queue['truncated'])

    def test_empty_exact_limit_and_truncated_enumeration(self):
        self.assertEqual(self.run_query('empty')['queues'][0]['formats'], [])
        exact = self.run_query('exact-limit')['queues'][0]
        self.assertEqual(len(exact['formats']), 64)
        self.assertTrue(exact['complete'])
        self.assertFalse(exact['truncated'])
        truncated = self.run_query('overflow', 2)['queues'][0]
        self.assertEqual(len(truncated['formats']), 64)
        self.assertTrue(truncated['truncated'])
        self.assertFalse(truncated['complete'])

    def test_unsupported_paths_are_rejected_before_open(self):
        for path in ('/dev/null', '/dev/video', '/dev/video-1', '/dev/video4096',
                     '/dev/video30/../mem', '/dev/video+1', '/tmp/video30'):
            with self.subTest(path=path):
                self.run_query('invalid', 64, ('--device', path))
        for arguments in ((), ('--device',), ('--stream', '/dev/video30'),
                          ('--device', '/dev/video30', '--stream')):
            self.run_query('invalid', 64, arguments)


if __name__ == '__main__':
    unittest.main()
