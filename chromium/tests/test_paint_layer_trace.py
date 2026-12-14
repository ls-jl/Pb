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

from analyze_paint_layer_trace import analyze_layers
from analyze_main_frame_trace import clip_layer_window,MAIN,IMPL

def frame():return dict(upid=1,main_id=7,main_slice=50,terminal='MainFrame.Draw')
def scope(identity,name,start,duration,parent=None,phase=None):
    return dict(slice=identity,kind=name,category='disabled-by-default-blink.debug',ts=start,dur=duration,
        upid=1,utid=2,main_id=7,main_slice=50,parent_layer=parent,phase=phase)
def rows():
    return [scope(100,'Pen.PaintLayer',100,100),scope(101,'Pen.PaintLayerCull',100,10,100),
        scope(102,'Pen.PaintLayerChildren',120,60,100),scope(103,'Pen.PaintLayer',130,40,100),
        scope(104,'Pen.PaintLayerPhase',135,30,103,5),scope(105,'Pen.PaintLayerPhase',180,20,100,2)]

class LayerTraceTests(unittest.TestCase):
    def test_only_an_accounted_final_open_frame_can_bound_the_short_window(self):
        complete=dict(kind=MAIN,dur=10,ts=100,upid=1,main_id=1,slice=1,seq=1)
        pending=dict(kind=MAIN,dur=-1,ts=200,upid=1,main_id=2,slice=2,seq=2)
        phases=[dict(upid=1,main_id=1,dur=1),dict(upid=1,main_id=2,dur=-1)]
        kept,known,end,metadata=clip_layer_window([complete,pending],phases,250)
        self.assertEqual(kept,[complete]);self.assertEqual(known,phases[:1]);self.assertEqual(end,200)
        self.assertEqual(metadata['phases_in_unfinished_main'],1)
        self.assertEqual(metadata['unfinished_frame_scopes'][0]['slice'],2)
        for changed,extra,tail in ((dict(pending,dur=-2),[],250),
                (dict(pending,main_id=0),[],250),(dict(pending,seq=0),[],250),(pending,[pending],250),
                (dict(pending,kind='Paint'),[],250),(pending,[dict(complete,ts=210)],250),
                (pending,[],199),(pending,[],2_000_000_000)):
            with self.subTest(changed=changed),self.assertRaises(AssertionError):
                clip_layer_window([complete,changed,*extra],phases,tail)
        with self.assertRaisesRegex(AssertionError,'retained main'):
            clip_layer_window([complete,pending],[dict(phases[0],dur=-1)],250)

    def test_nested_phases_are_unioned_not_added_as_a_fake_budget(self):
        result=analyze_layers(rows(),[frame()]);sample,=result['per_main']
        self.assertEqual(sample['scope_union_ms']['Pen.PaintLayer'],.0001)
        self.assertEqual(sample['scope_union_ms']['Pen.PaintLayerChildren'],.00006)
        self.assertEqual(sample['scope_union_ms']['Pen.PaintLayerPhase'],.00005)
        self.assertEqual(sample['phase_union_ms'],{2:.00002,5:.00003})
        self.assertNotIn('Pen.PaintLayerSubsequence',sample['scope_union_ms'])

    def test_unobserved_frames_and_outside_scopes_are_not_zero_samples(self):
        values=rows()+[dict(rows()[0],slice=999,main_id=99)]
        result=analyze_layers(values,[frame(),dict(frame(),main_id=8,main_slice=51)])
        self.assertEqual(result['selected_main_frames'],2);self.assertEqual(result['observed_main_frames'],1)
        self.assertEqual(result['outside_selected_events'],1)

    def test_actual_ancestry_identity_and_complete_scopes_are_required(self):
        changes=[(0,dict(dur=-1)),(0,dict(phase=0)),(0,dict(parent_layer=103)),
            (1,dict(parent_layer=None)),(1,dict(parent_layer=999)),(1,dict(main_slice=49)),
            (1,dict(utid=3)),(1,dict(ts=99)),(1,dict(dur=101)),(1,dict(kind='Paint')),
            (1,dict(category='blink')),(4,dict(phase=True)),(4,dict(phase=13))]
        for index,change in changes:
            values=copy.deepcopy(rows());values[index].update(change)
            with self.subTest(change=change),self.assertRaises(AssertionError):analyze_layers(values,[frame()])

    def test_old_empty_or_duplicate_scope_cannot_be_accepted(self):
        for values in ([],rows()+[rows()[0]],rows()[:1]):
            with self.subTest(values=values),self.assertRaises(AssertionError):analyze_layers(values,[frame()])

    def test_disjoint_same_phase_is_not_double_counted_on_overlap(self):
        values=rows()+[scope(106,'Pen.PaintLayerPhase',140,10,103,5)]
        result=analyze_layers(values,[frame()]);sample,=result['per_main']
        self.assertEqual(sample['phase_union_ms'][5],.00003)

if __name__=='__main__':unittest.main()
