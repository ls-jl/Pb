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
import copy
import unittest

from compare_dense_performance import summarize_trial
from compare_native_performance import compare_metrics
from miniapp_rotation_trial import scanout_point
import test_compare_native_performance as native_fixtures


class DenseComparisonTests(unittest.TestCase):
    def fixture(self):
        trial=native_fixtures.ComparisonTests().trial()
        mode=dict(panel=[568,1210],toolbar_height=80,output_rotation=180)
        workload=dict(kind='dense',durationMs=20000,cards=480,uniqueImages=96,decodedImages=480,nodes=2500)
        trial['workload']=workload
        result=trial['result'];result.update(workload=workload,elapsedMs=20010,width=568,height=1130,updates=601,
            updateFps=601000/20010,photoSamples=[dict(x=20,y=20,rgb=[10,20,30])])
        trial['samples']=trial['samples'][:21]
        for index,sample in enumerate(trial['samples']):sample['at']=index
        trial['edge_samples'][-1]['sample']['at']=21
        trial['commit_snapshots']=trial['commit_snapshots'][:21]
        trial['headroom_kb']=[300*1024]*21
        trial['final_image_pixels']=[dict(point=list(scanout_point(20,100,568,1210,180)),expected=[10,20,30],actual=[10,20,30],error=0)]
        return trial,mode

    def test_actual_recomputation_uses_raw_samples_and_kms_not_summaries(self):
        trial,mode=self.fixture();value=summarize_trial(trial,mode,True)
        self.assertEqual(value['stable_pss_swap_mib'],256)
        self.assertEqual(value['peak_pss_swap_mib'],256)
        self.assertAlmostEqual(value['kms_fps'],30)
        trial['edge_samples'][-1]['sample']['pss_kb']=280*1024
        self.assertEqual(summarize_trial(trial,mode,True)['peak_pss_swap_mib'],280)

    def test_bad_pixels_short_coverage_fake_fps_and_traces_are_refused(self):
        trial,mode=self.fixture();cases=[]
        value=copy.deepcopy(trial);value['final_image_pixels'][0]['actual']=[250,250,250];cases.append(value)
        value=copy.deepcopy(trial);value['final_image_pixels'][0]['point']=[0,0];cases.append(value)
        value=copy.deepcopy(trial);value['samples']=value['samples'][:12];cases.append(value)
        value=copy.deepcopy(trial);value['result']['updateFps']=999;cases.append(value)
        value=copy.deepcopy(trial);value['frame_trace']={};cases.append(value)
        value=copy.deepcopy(trial);value['samples'][5]['processes']['1']['birth']='foreign';cases.append(value)
        value=copy.deepcopy(trial);value['renderer']['compositing']='disabled_software';cases.append(value)
        for value in cases:
            with self.subTest(keys=value.keys()),self.assertRaises(AssertionError):summarize_trial(value,mode,True)

    def test_absolute_and_relative_gates_are_not_relaxed_for_this_sku(self):
        trial,mode=self.fixture();row=summarize_trial(trial,mode,True)
        old={key:dict(row) for key in ('native','rotate90')}
        self.assertTrue(compare_metrics(old,copy.deepcopy(old))['passed'])
        for key,value in (('page_fps',25),('kms_fps',25),('kms_p95_ms',row['kms_p95_ms']*1.06),('peak_pss_swap_mib',280)):
            changed=copy.deepcopy(old);changed['native'][key]=value
            self.assertFalse(compare_metrics(old,changed)['passed'])


if __name__=='__main__':unittest.main()
