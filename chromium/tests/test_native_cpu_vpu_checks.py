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
"""Evidence parser rejection fixtures, not browser or hardware acceptance."""
import copy
import unittest
from native_cpu_vpu_checks import validate_cpu_vpu,cpu_copy_timings,compare_header


class CpuVpuChecks(unittest.TestCase):
    def test_full_temporal_header_cannot_be_replaced_by_a_center_pixel(self):
        frame={'header':{'rect':{'x':0,'y':0,'width':1280,'height':24},
            'planes':[{'offset':0,'stride':1280},{'offset':30720,'stride':1280}],
            'bytes':[80]*46080}}
        reference=bytes([80]*46080)
        self.assertEqual(compare_header(frame,reference)['max_error'],0)
        frame['header']['bytes'][100]=100
        with self.assertRaisesRegex(AssertionError,'timestamp'):compare_header(frame,reference)
        frame['header']['bytes']=[80]
        with self.assertRaises(AssertionError):compare_header(frame,reference)
    def test_native_timing_windows_must_be_complete_and_consistent(self):
        row='PenMppVideoDecoder cpu_copy samples=120 total_avg_ms=10 copy_avg_ms=8 sync_avg_ms=1 other_avg_ms=1 max_ms=12\n'
        self.assertEqual(cpu_copy_timings(row*2)['mean_ms']['copy_ms'],8)
        for bad in ('',row,row.replace('samples=120','samples=1')*2,row.replace('copy_avg_ms=8','copy_avg_ms=80')*2):
            with self.assertRaises(AssertionError):cpu_copy_timings(bad)

    def evidence(self):
        return {'media_events':[{'params':{'properties':[{'name':'kVideoDecoderName','value':'PenMppVideoDecoder'}]}}],
            'gpu':{'featureStatus':{'gpu_compositing':'disabled_software'}},
            'color':{'frame':{'format':'NV12','visible':{'width':1280,'height':720},
                'planes':[{'offset':0,'stride':2},{'offset':4,'stride':2}],'bytes':[100,100,100,100,180,70]}}}

    def test_decoder_and_actual_output_and_composition_are_not_preferences(self):
        log='PenMppVideoDecoder initialized codec=H264 low_delay=0 output=shm\n'
        good=self.evidence()
        self.assertEqual(validate_cpu_vpu(log,good)['center_nv12'],[100,100,100,100,180,70])
        for bad_log in ('',log.replace('shm','dmabuf'),log+'GPU process exited unexpectedly',log+'PenMppVideoDecoder failed stage=copy'):
            with self.assertRaises(AssertionError):validate_cpu_vpu(bad_log,good)
        for changes in ('decoder','gpu','format','bytes'):
            bad=copy.deepcopy(good)
            if changes=='decoder':bad['media_events'][0]['params']['properties'][0]['value']='FFmpegVideoDecoder'
            if changes=='gpu':bad['gpu']['featureStatus']['gpu_compositing']='enabled'
            if changes=='format':bad['color']['frame']['format']='BGRX'
            if changes=='bytes':bad['color']['frame']['bytes']=[100]
            with self.subTest(changes=changes),self.assertRaises(AssertionError):validate_cpu_vpu(log,bad)


if __name__=='__main__':unittest.main()
