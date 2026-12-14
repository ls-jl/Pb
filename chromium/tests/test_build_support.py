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
"""Exercise the retained build helpers without compiling or touching devices."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SUPPORT = Path(__file__).resolve().parents[1] / 'build-support'


class BuildSupportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_helper(self, name, *args):
        return subprocess.run([sys.executable, str(SUPPORT / name), *map(str, args)],
                              capture_output=True, text=True, timeout=15)

    def audit(self, revision, name='src/'):
        manifest = self.root / 'deps.json'
        manifest.write_text(json.dumps(dict(solutions={name: dict(
            was_processed=True, scm='git', revision=revision)})))
        return self.run_helper('audit_deps.py', '--source', self.root,
                               '--manifest', manifest)

    def test_relocated_dependency_receipt(self):
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Fixture',
                        '-c', 'user.email=fixture@example.invalid', 'commit', '-q',
                        '--allow-empty', '-m', 'Fixture'], check=True)
        revision = subprocess.check_output(['git', '-C', str(self.root),
                                            'rev-parse', 'HEAD'], text=True).strip()
        result = self.audit(revision)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['checked'], 1)
        self.assertNotEqual(self.audit('0' * 40).returncode, 0)

    def test_dependency_path_escape_rejected(self):
        self.assertNotEqual(self.audit('0' * 40, 'src/../outside').returncode, 0)

    def stage(self, reserve, program):
        status = self.root / 'logs' / 'stage.json'
        result = self.run_helper('run_checked.py', '--reserve-gb', reserve,
            '--cwd', self.root, '--log', self.root / 'logs' / 'stage.log',
            '--status', status, '--', sys.executable, '-c', program)
        return result, json.loads(status.read_text()), status.stat().st_mode & 0o777

    def test_stage_success_and_private_receipt(self):
        result, receipt, mode = self.stage(0, 'print("fixture")')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(receipt['state'], 'completed')
        self.assertEqual(mode, 0o600)

    def test_stage_preserves_failure(self):
        result, receipt, _ = self.stage(0, 'raise SystemExit(9)')
        self.assertEqual(result.returncode, 9)
        self.assertEqual(receipt['state'], 'failed')

    def test_disk_guard_does_not_start_child(self):
        marker = self.root / 'unexpected-child'
        result, receipt, _ = self.stage(10**9,
            'from pathlib import Path; Path(' + repr(str(marker)) + ').touch()')
        self.assertEqual(result.returncode, 75)
        self.assertEqual(receipt['state'], 'not_started')
        self.assertFalse(marker.exists())

    def test_environment_paths_follow_override(self):
        build = self.root / 'build-root'
        result = subprocess.run(['bash', '-c',
            'source "$1"; printf "%s\\n" "$CHROMIUM_BUILD_ROOT" "$HOME" "$GIT_CONFIG_GLOBAL"',
            'fixture', str(SUPPORT / 'env.sh')], capture_output=True, text=True, check=True,
            env={**os.environ, 'CHROMIUM_BUILD_ROOT': str(build),
                 'GIT_CONFIG_GLOBAL': str(self.root / 'gitconfig')})
        self.assertEqual(result.stdout.splitlines(),
                         [str(build), str(build / 'home'), str(self.root / 'gitconfig')])


if __name__ == '__main__':
    unittest.main()
