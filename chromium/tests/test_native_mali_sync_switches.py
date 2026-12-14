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
import unittest
from native_mali_sync_switches import baseline_switches,driver_default_switches,timing_switches,sync_timing_records,timing_interval_within


class Switches(unittest.TestCase):
    def test_driver_default_has_no_implicit_override(self):
        words=['exe','--type=gpu-process','--pen-diagnostics','--pen-webgl-sync-experiment=driver-default']
        for separator in ('\0',' ','\n'):
            for count in (1,2):
                value=driver_default_switches(separator.join(words+[words[-1]]*(count-1)))
                self.assertFalse(value['angle_overrides'])
                self.assertFalse(value['baseline_forced'])
        base=' '.join(words)
        for command in (None,'',base*1000,base.replace('gpu-process','renderer'),
            base.replace('=driver-default','=baseline'),base.replace('--pen-diagnostics','--pen-diagnostics=0'),
            base+' --enable-angle-features=',base+' --enable-angle-features=other',
            base+' --disable-angle-features=',base+' --disable-angle-features=webglDrawMemoryBarrier',
            base+' --pen-webgl-sync-timing',base+' --pen-webgl-sync-timing=0',
            base+' --pen-webgl-sync-experiment=baseline'):
            with self.subTest(command=str(command)[:40]),self.assertRaises(ValueError):driver_default_switches(command)
    def test_nul_argv_process_title_and_identical_copies(self):
        words=['/userdisk/test/pen_browser','--type=gpu-process','--pen-diagnostics',
               '--pen-webgl-sync-experiment=baseline','--enable-angle-features=webglDrawMemoryBarrier']
        for separator in ('\0',' ','\n'):
            for copies in (1,2,3):
                value=baseline_switches(separator.join(words+[words[-1]]*(copies-1)))
                self.assertTrue(value['baseline_forced'])
                self.assertEqual(value['identical_angle_copies'],copies)
                self.assertNotIn('/userdisk',str(value))

    def test_conflicting_missing_empty_and_unrelated_switches_reject(self):
        base='exe --type=gpu-process --pen-diagnostics --pen-webgl-sync-experiment=baseline --enable-angle-features=webglDrawMemoryBarrier'
        for command in ('',None,base*1000,base.replace('gpu-process','renderer'),
            base.replace('--pen-diagnostics','--pen-diagnostics=0'),
            base.replace('=baseline','=candidate'),base.replace('=webglDrawMemoryBarrier','='),
            base.replace('--enable-angle-features','--not-enable-angle-features'),
            base.replace('--enable-angle-features=webglDrawMemoryBarrier',''),
            base+' --enable-angle-features=other',base+' --enable-angle-features',
            base+' --pen-webgl-sync-experiment=',base+' --type=renderer',
            base+' --disable-angle-features=webglDrawMemoryBarrier',
            base+' --disable-angle-features=',base+' --pen-webgl-sync-timing'):
            with self.subTest(command=str(command)[:30]),self.assertRaises(ValueError):baseline_switches(command)

    def test_timed_baseline_is_explicit_and_not_an_untimed_sample(self):
        base='exe --type=gpu-process --pen-diagnostics --pen-webgl-sync-experiment=baseline --enable-angle-features=webglDrawMemoryBarrier,penWebglSyncTiming --pen-webgl-sync-timing'
        self.assertTrue(timing_switches(base)['timing'])
        with self.assertRaises(ValueError):baseline_switches(base)
        for command in (base.replace(' --pen-webgl-sync-timing',''),
                base+'=0',base+' --disable-angle-features=other',
                base.replace('=baseline','=driver-default')):
            with self.subTest(command=command),self.assertRaises(ValueError):timing_switches(command)

    def test_exact_timer_schema_and_partial_publication(self):
        row='Pen WebGL sync: context=1 interval_ns=2000000000 draws=400 clock_errors=0 prepare_calls=400 prepare_ns=100 prepare_max_ns=10 native_calls=400 native_ns=200 native_max_ns=20 barrier_calls=400 barrier_ns=300 barrier_max_ns=30\n'
        result=sync_timing_records('unrelated private URL/input not retained\n'+row+row[:-1])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['barrier_ns'],300)
        for bad in (row.replace('clock_errors=0','clock_errors=1'),
                row.replace('native_calls=400','native_calls=0'),
                row.replace('barrier_max_ns=30','barrier_max_ns=301'),
                row.replace('context=1','context=0'),row.replace('draws=400','draws=-1'),
                row.replace('context=1','context=18446744073709551616'),
                row.rstrip()+' url=secret\n'):
            with self.subTest(bad=bad[:50]),self.assertRaises(ValueError):sync_timing_records(bad)

    def test_long_stalls_are_not_discarded_if_wholly_in_the_running_phase(self):
        interval=dict(interval_ns=3000000000)
        self.assertTrue(timing_interval_within(interval,10,14))
        self.assertFalse(timing_interval_within(interval,10,12))
        for value in (None,0,-1,3.0,True,2**65):
            with self.subTest(value=value),self.assertRaises(ValueError):
                timing_interval_within(dict(interval_ns=value),10,14)
        with self.assertRaises(ValueError):timing_interval_within(interval,float('nan'),14)


if __name__=='__main__':unittest.main()
