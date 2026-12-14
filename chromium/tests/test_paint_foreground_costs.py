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
"""Exercise the production attribution reader with nested and invalid clocks."""
import unittest

from analyze_paint_layer_trace import analyze_layers
from test_paint_layer_trace import frame,rows,scope

def measured():
    value=rows()
    for row in value:row.update(thread_ts=None,thread_cpu=None,same_phase_parent=None)
    value[4].update(thread_ts=1000,thread_cpu=20)
    return value

class ForegroundCostTests(unittest.TestCase):
    def read(self,values):return analyze_layers(values,[frame()],foreground_costs=True)['foreground_costs']

    def test_layer_self_work_conserves_the_original_tree_union(self):
        result=self.read(measured());value,=result['per_main']
        self.assertEqual(value['layer_self_ms'],.0001)
        self.assertEqual(value['leaf_self_ms'],.00004)
        self.assertEqual(value['container_self_ms'],.00006)
        self.assertEqual(value['foreground_wall_ms'],.00003)
        self.assertEqual(value['foreground_cpu_ms'],.00002)
        self.assertEqual(value['foreground_non_cpu_ms'],.00001)
        self.assertEqual(value['cpu_status'],'complete')

    def test_nested_same_phase_cpu_is_not_added_or_clamped(self):
        value=measured();child=scope(106,'Pen.PaintLayerPhase',140,10,103,5)
        child.update(thread_ts=1001,thread_cpu=100,same_phase_parent=104);value.append(child)
        result=self.read(value);sample,=result['per_main']
        self.assertEqual(sample['foreground_cpu_ms'],.00002)
        self.assertEqual(result['phase_cpu_inconsistent'],1)
        self.assertEqual(sample['outer_foreground_scopes'],1)

    def test_invalid_outer_cpu_stays_unknown_without_removing_wall(self):
        for stamp,cpu,status in ((1000,31,'inconsistent'),(1000,-1,'inconsistent'),
                                 (None,20,'missing'),(1000,None,'missing'),(True,20,'inconsistent')):
            value=measured();value[4].update(thread_ts=stamp,thread_cpu=cpu)
            with self.subTest(stamp=stamp,cpu=cpu):
                sample,=self.read(value)['per_main']
                self.assertEqual(sample['foreground_wall_ms'],.00003)
                self.assertIsNone(sample['foreground_cpu_ms']);self.assertIsNone(sample['foreground_non_cpu_ms'])
                self.assertEqual(sample['cpu_status'],status)

    def test_overlapping_siblings_and_foreign_phase_ancestors_refuse(self):
        child=scope(106,'Pen.PaintLayer',150,30,100)
        child.update(thread_ts=None,thread_cpu=None,same_phase_parent=None)
        value=measured()+[child]
        with self.assertRaisesRegex(AssertionError,'siblings'):self.read(value)
        for parent in (999,104,105):
            value=measured();value[4]['same_phase_parent']=parent
            with self.subTest(parent=parent),self.assertRaises(AssertionError):self.read(value)

    def test_disjoint_wall_with_overlapping_cpu_is_unknown_not_an_apparent_saving(self):
        value=measured();child=scope(106,'Pen.PaintLayerPhase',170,5,100,5)
        child.update(thread_ts=1015,thread_cpu=5,same_phase_parent=None);value.append(child)
        sample,=self.read(value)['per_main']
        self.assertEqual(sample['cpu_status'],'overlapping-clock')
        self.assertIsNone(sample['foreground_cpu_ms']);self.assertEqual(sample['foreground_wall_ms'],.000035)

    def test_default_reader_is_unchanged_and_missing_fields_cannot_be_zero(self):
        before=analyze_layers(rows(),[frame()]);after=analyze_layers(measured(),[frame()])
        self.assertEqual(before,after);self.assertNotIn('foreground_costs',after)
        value=measured();value[4].pop('thread_cpu')
        with self.assertRaisesRegex(AssertionError,'CPU fields'):self.read(value)

    def test_unobserved_foreground_is_not_a_zero_cpu_frame(self):
        value=measured();value[4]['phase']=2
        result=self.read(value);sample,=result['per_main']
        self.assertIsNone(sample['foreground_wall_ms']);self.assertIsNone(sample['foreground_cpu_ms'])
        self.assertEqual(sample['cpu_status'],'not-observed');self.assertEqual(result['cpu_complete_frames'],0)
        self.assertIsNone(result['distributions']['foreground_wall_with_cpu_ms'])

if __name__=='__main__':unittest.main()
