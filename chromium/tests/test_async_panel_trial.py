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
"""Trial-oracle and fail-before-ADB tests; not physical callback acceptance."""
from copy import deepcopy
import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from native_async_panel_checks import validate_case


class AsyncPanelTrialTests(unittest.TestCase):
    def test_capture_argument_uses_the_primary_snapshot_filename_contract(self):
        source=Path(__file__).with_name('native_async_panel_checks.py').read_text()
        calls=[node for node in ast.walk(ast.parse(source)) if isinstance(node,ast.Call)
               and isinstance(node.func,ast.Name) and node.func.id=='capture']
        self.assertEqual(len(calls),1)
        expression=compile(ast.Expression(calls[0].args[0]),'<actual capture argument>','eval')
        for operation in ('bookmark','preference'):
            name=eval(expression,{'__builtins__':{}},{'operation':operation})
            self.assertEqual(name,'async-'+operation+'-editor.png')

    def test_actual_observation_checker_rejects_missing_or_failed_evidence(self):
        good=dict(operation='bookmark',lock_seconds=.9,editor_opened_while_locked=True,
            commit_observed=True,same_request_after_commit=True,editor_rebuilds_after_commit=0,
            owned_cancelled=True,home_url_unchanged=True,observed_seconds=1.1)
        for operation in ('bookmark','preference'):validate_case({**good,'operation':operation})
        for key in good:
            bad=deepcopy(good);del bad[key]
            with self.subTest(missing=key),self.assertRaises((AssertionError,KeyError)):validate_case(bad)
        failures={'operation':'other','lock_seconds':1.5,'editor_opened_while_locked':False,
            'commit_observed':False,'same_request_after_commit':False,'editor_rebuilds_after_commit':1,
            'owned_cancelled':False,'home_url_unchanged':False,'observed_seconds':.99}
        for key,value in failures.items():
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_case({**good,key:value})
        for key in ('commit_observed','same_request_after_commit','owned_cancelled'):
            with self.subTest(non_boolean=key),self.assertRaises(AssertionError):validate_case({**good,key:'true'})

    def test_subtrial_requires_its_isolated_settings_parent_before_adb(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);marker=root/'adb-called'
            fake=root/'adb'
            fake.write_text('#!/bin/sh\ntouch "$ADB_CALLED"\nexit 99\n');fake.chmod(0o755)
            collector=Path(__file__).with_name('second_sku_platform_trial.py')
            for flags in ([],['--gpu-actions'],['--settings-actions']):
                command=[sys.executable,str(collector),'--serial','fixture','--archive',str(root/'missing.amr'),
                    '--injector',str(root/'missing-injector'),'--output',str(root/'output'),
                    '--async-panel-actions',*flags]
                result=subprocess.run(command,text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],ADB_CALLED=str(marker)))
                self.assertNotEqual(result.returncode,0)
                self.assertIn('AssertionError',result.stderr)
                self.assertFalse(marker.exists(),'Invalid subtrial reached ADB')
                self.assertFalse((root/'output').exists())


if __name__=='__main__':unittest.main()
