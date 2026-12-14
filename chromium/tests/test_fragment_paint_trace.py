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
from analyze_fragment_paint_trace import analyze_fragments,FRAGMENT_TRACE_CATEGORY,NAMES,LAYER_NAMES,LAYER_CATEGORY


def rows():
    result=[]
    for identity,kind,ts,dur,parent,cpu_ts,cpu in (
            (100,NAMES[0],100,100,None,10,60),(101,NAMES[1],120,70,100,20,40),
            (102,NAMES[2],130,30,101,25,10),(103,NAMES[3],170,10,101,45,5)):
        result.append(dict(slice=identity,kind=kind,category=FRAGMENT_TRACE_CATEGORY,ts=ts,dur=dur,
            parent_fragment=parent,thread_ts=cpu_ts,thread_cpu=cpu,upid=1,utid=2,main_id=7,
            main_slice=50,main_ts=50,main_dur=300,phase=5))
    return result


class FragmentTraceTests(unittest.TestCase):
    frames=[dict(upid=1,main_id=7,main_slice=50,terminal='MainFrame.Draw')]

    def test_nested_wall_and_cpu_are_exclusive_with_conservation(self):
        result=analyze_fragments(rows(),self.frames);r,=result['per_main']
        self.assertAlmostEqual(r['fragment_union_ms'],.0001)
        self.assertEqual(r['inclusive_union_ms'][NAMES[1]],.00007)
        self.assertEqual(r['exclusive_wall_ms'],dict(zip(NAMES,[.00003,.00003,.00003,.00001])))
        self.assertEqual(r['exclusive_cpu_ms'],dict(zip(NAMES,[.00002,.000025,.00001,.000005])))

    def test_missing_cpu_preserves_wall_and_missing_frames_are_not_zero(self):
        values=rows();values[2]['thread_cpu']=None
        result=analyze_fragments(values,self.frames+[dict(self.frames[0],main_id=8,main_slice=51)])
        self.assertEqual((result['selected_main_frames'],result['observed_main_frames']),(2,1))
        r,=result['per_main'];self.assertIsNone(r['exclusive_cpu_ms']);self.assertEqual(r['fragment_union_ms'],.0001)
        values=rows();values[2]['thread_ts']=999
        self.assertIsNone(analyze_fragments(values,self.frames)['per_main'][0]['exclusive_cpu_ms'])
        values=rows();values[0]['thread_cpu']=99
        self.assertIsNone(analyze_fragments(values,self.frames)['per_main'][0]['exclusive_cpu_ms'])

    def test_invalid_ancestry_bounds_siblings_phase_or_duplicates_fail(self):
        for index,changes in ((0,dict(dur=-1)),(0,dict(parent_fragment=102)),(0,dict(phase=True)),
                (0,dict(main_ts=101)),(0,dict(category='blink')),(0,dict(kind='unknown')),
                (1,dict(parent_fragment=999)),(1,dict(utid=3)),(1,dict(main_slice=49)),
                (2,dict(ts=99)),(3,dict(ts=140))):
            values=copy.deepcopy(rows());values[index].update(changes)
            with self.subTest(changes=changes),self.assertRaises(AssertionError):analyze_fragments(values,self.frames)
        for values in ([],rows()+rows()[:1]):
            with self.assertRaises(AssertionError):analyze_fragments(values,self.frames)

    def test_combined_tree_does_not_charge_embedded_layers_to_replaced(self):
        # Replaced -> layer -> layer phase -> text, with a sibling cached layer.
        # Fragment-only attribution would incorrectly retain the layer work in
        # replaced's self time. Cross-family ancestry must exclude that work.
        values=[]
        for identity,kind,ts,dur,parent in (
                (100,NAMES[3],100,100,None),
                (101,LAYER_NAMES[0],110,70,100),
                (102,LAYER_NAMES[4],120,50,101),
                (103,NAMES[2],130,10,102),
                (104,LAYER_NAMES[0],180,10,100)):
            row=dict(rows()[0],slice=identity,kind=kind,ts=ts,dur=dur,parent_fragment=parent,
                category=LAYER_CATEGORY if kind in LAYER_NAMES else FRAGMENT_TRACE_CATEGORY,
                phase=5 if kind in NAMES or kind==LAYER_NAMES[4] else None,
                thread_ts=None,thread_cpu=None)
            values.append(row)
        result=analyze_fragments(values,self.frames,paint_tree=True);frame,=result['per_main']
        self.assertAlmostEqual(frame['fragment_union_ms'],.0001)
        self.assertEqual(frame['exclusive_wall_ms'],{NAMES[3]:.00002,LAYER_NAMES[0]:.00003,
            LAYER_NAMES[4]:.00004,NAMES[2]:.00001})
        self.assertAlmostEqual(sum(frame['exclusive_wall_ms'].values()),.0001)
        self.assertIsNone(frame['exclusive_cpu_ms'])
        with self.assertRaises(AssertionError):analyze_fragments(values,self.frames)

    def test_combined_tree_rejects_wrong_categories_and_phase_metadata(self):
        valid=dict(rows()[0],kind=LAYER_NAMES[0],category=LAYER_CATEGORY,phase=None)
        analyze_fragments([valid],self.frames,paint_tree=True)
        for changes in (dict(category=FRAGMENT_TRACE_CATEGORY),dict(phase=5),
                dict(kind=LAYER_NAMES[4],phase=None),dict(kind=LAYER_NAMES[4],phase=True)):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                analyze_fragments([dict(valid,**changes)],self.frames,paint_tree=True)


if __name__=='__main__':unittest.main()
