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
"""Actual stock-owned media admission, before any device or archive access."""
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest

import miniapp_rotation_trial as trial


def options(**changes):
    fields=dict(serial='MEA2300009007113',device_profile='y02',fixture_directory=Path('/fixture'),
        gpu_actions=True,native_stock_gpu=True,native_stock_passive_power=False,
        native_stock_power_rounds=0,native_stock_home_rounds=0,stock_gpu_owner=None,
        retained_gpu_ownership=None,media_actions=False,hevc_mse_actions=False,
        media_native_only=False,remote_media_host=None)
    return SimpleNamespace(**{**fields,**changes})


def package(**changes):
    fields=dict(mpp_backend='direct',mpp_cpu_output=False,mpp_cpu_cacheable=False,mpp_hevc=True,
        distribution_variant='gpu-private',test_url='http://127.0.0.1:49153/rotation-seat.html?gpu=1',
        diagnostic_timeout_seconds=600,gpu_startup_override='')
    return {**fields,**changes}


class NativeStockMediaTests(unittest.TestCase):
    def test_scope_selects_only_measured_native_ownership_and_one_workload(self):
        self.assertEqual(trial.native_stock_scope(options()),'rotation')
        self.assertEqual(trial.native_stock_scope(options(media_actions=True)),'h264')
        self.assertEqual(trial.native_stock_scope(options(media_actions=True,media_native_only=True)),'h264')
        self.assertEqual(trial.native_stock_scope(options(hevc_mse_actions=True)),'hevc-mse')
        self.assertEqual(trial.native_stock_scope(options(serial='MEB0400008900794',
            device_profile='x7-landscape',media_actions=True)),'h264')
        for changes in ({'serial':'7G12000010905426'},{'device_profile':'y07'},
                {'serial':'MEB0400008900794'},{'gpu_actions':False},{'native_stock_gpu':False},
                {'stock_gpu_owner':Path('/parent')},{'retained_gpu_ownership':Path('/legacy')},
                {'fixture_directory':None},{'media_actions':True,'hevc_mse_actions':True},
                {'media_actions':True,'native_stock_power_rounds':1},
                {'hevc_mse_actions':True,'native_stock_home_rounds':1},
                {'media_actions':True,'native_stock_passive_power':True},
                {'media_actions':True,'remote_media_host':Path('/sender')},
                {'media_actions':True,'performance_trace':True},
                {'hevc_mse_actions':True,'media_native_only':True}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                trial.native_stock_scope(options(**changes))

    def test_gpu_h264_preflight_does_not_require_the_cpu_output_capability(self):
        trial.validate_h264_media_package(package(),True)
        trial.validate_h264_media_package(package(mpp_cpu_output=True,mpp_cpu_cacheable=True),True)
        cpu=package(distribution_variant='cpu-clean',mpp_cpu_output=True,mpp_cpu_cacheable=True)
        trial.validate_h264_media_package(cpu,False)
        for value,accelerated in ((package(mpp_backend='legacy'),True),
                (package(distribution_variant='cpu-clean'),True),
                ({**cpu,'mpp_cpu_output':False},False),({**cpu,'mpp_cpu_cacheable':False},False)):
            with self.subTest(value=value,accelerated=accelerated),self.assertRaises(AssertionError):
                trial.validate_h264_media_package(value,accelerated)

    def test_stock_media_package_requires_exact_owned_fixture_and_bounded_policy(self):
        for scope in ('h264','hevc-mse'):
            trial.validate_native_stock_media_package(package(),scope)
            for change in ({'test_url':'http://192.0.2.1:49153/rotation-seat.html?gpu=1'},
                    {'test_url':'http://127.0.0.1:49153/rotation-seat.html?gpu=1&extra=1'},
                    {'test_url':'http://127.0.0.1:49153/media-seat.html?gpu=1'},
                    {'diagnostic_timeout_seconds':0},
                    {'diagnostic_timeout_seconds':1800},{'gpu_startup_override':'off'}):
                with self.subTest(scope=scope,change=change),self.assertRaises(AssertionError):
                    trial.validate_native_stock_media_package(package(**change),scope)
        with self.assertRaises(AssertionError):trial.validate_native_stock_media_package(package(),'unbounded')

    def test_actual_cli_reaches_archive_validation_only_for_the_new_isolated_media_scopes(self):
        common=[sys.executable,str(Path(trial.__file__)),'--serial','MEA2300009007113',
            '--archive','/not-a-package/test.amr','--output','/unused','--device-profile','y02',
            '--gpu-actions','--native-stock-gpu','--fixture-directory','/missing']
        for flag in ('--media-actions','--hevc-mse-actions'):
            good=subprocess.run(common+[flag],capture_output=True,text=True,timeout=5)
            self.assertNotEqual(good.returncode,0)
            self.assertIn('package-receipt.json',good.stderr)
            bad=subprocess.run(common+[flag,'--performance-trace'],capture_output=True,text=True,timeout=5)
            self.assertIn('Native stock GPU trial must remain isolated',bad.stderr)
            self.assertNotIn('package-receipt.json',bad.stderr)


if __name__=='__main__':unittest.main()
