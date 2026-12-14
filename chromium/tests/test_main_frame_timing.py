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
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import analyze_main_frame_trace as main_trace

from analyze_main_frame_trace import analyze_rows,decode_events,trace_id,paint_tree_breakdown,analyze_cache_rows,IMPL,SEND,MAIN,DRAW,ABORT,PHASES,PAINT_TREE

MS=1_000_000


def fixture(upid=1,seq=2,main_id=100):
    base=upid*10000+seq*10
    def row(kind,ts,dur=0,**values):
        return dict(kind=kind,upid=upid,slice=base+len(rows),ts=ts*MS,dur=dur*MS,**values)
    rows=[]
    rows.append(row(IMPL,10,source=7,seq=seq,frame_ns=9*MS,deadline_ns=26*MS,interval_ns=17*MS))
    rows.append(row(SEND,11,main_id=main_id,source=7,seq=seq))
    rows.append(row(MAIN,12,5,main_id=main_id,seq=seq,cpu=4*MS))
    rows.append(row(DRAW,18,main_id=main_id,first_draw=True))
    phases=[dict(kind=PHASES[0],upid=upid,main_id=main_id,slice=base+4,ts=13*MS,dur=2*MS),
            dict(kind=PHASES[0],upid=upid,main_id=main_id,slice=base+5,ts=13*MS+500000,dur=MS),
            dict(kind=PHASES[1],upid=upid,main_id=main_id,slice=base+6,ts=12*MS,dur=MS)]
    return rows,phases


class MainFrameTimingTests(unittest.TestCase):
    def analyze(self,data):return analyze_rows(*data,9*MS,20*MS)

    def test_actual_reader_rejects_non_boolean_cache_opt_in_before_trace_io(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'receipt.json'
            for invalid in (None,0,1,'true',[]):
                meta=dict(main_frame_category=True,data_loss=False,format='proto',paint_cache_category=invalid)
                path.write_text(json.dumps(dict(restored=True,outcome='verified-four-direction-native-gpu',
                    modes=[dict(mode='native',performance_checks=[dict(sampling='edges',samples=[],chromium_pipeline_trace=meta)])])))
                with self.subTest(invalid=invalid),patch.object(main_trace,'digest',return_value=main_trace.PROCESSOR_SHA), \
                        patch.object(main_trace.subprocess,'run') as query, \
                        self.assertRaisesRegex(AssertionError,'Malformed cache category'):
                    main_trace.analyze(path,Path(root)/'unused-processor')
                query.assert_not_called()

    def cache_fixture(self):
        common=dict(upid=1,utid=2,main_id=100,main_slice=500,category='disabled-by-default-pen.paint_cache')
        rows=[dict(common,slice=1,kind='Pen.PaintCacheController',ts=100*MS,old_items=8,persistent=True),
            dict(common,slice=2,kind='Pen.PaintCacheSearch',ts=110*MS,dur=10*MS,cpu=6*MS,start_index=0,list_size=8),
            dict(common,slice=3,kind='Pen.PaintCacheSearchResult',ts=115*MS,parent_search=2,scan_end=5,found=True,next_index=4)]
        matches=[dict(upid=1,main_id=100,main_slice=500,terminal=DRAW)]
        return rows,matches

    def test_cache_search_requires_exact_ancestry_result_and_controller_evidence(self):
        rows,matches=self.cache_fixture();result=analyze_cache_rows(rows,matches)
        self.assertEqual((result['searches'],result['hits'],result['display_items_visited']),(1,1,5))
        self.assertEqual(result['search_wall']['p95_ms'],10)
        self.assertEqual(result['search_cpu']['p95_ms'],6)
        self.assertEqual(result['cohort_search_union']['drawn']['p95_ms'],10)
        common={k:rows[1][k] for k in ('upid','utid','main_id','main_slice','category')}
        nested=[dict(common,slice=4,kind='Pen.PaintCacheSearch',ts=112*MS,dur=4*MS,cpu=None,start_index=2,list_size=8),
            dict(common,slice=5,kind='Pen.PaintCacheSearchResult',ts=114*MS,parent_search=4,scan_end=8,found=False,next_index=8)]
        result=analyze_cache_rows(rows+nested,matches)
        self.assertEqual(result['display_items_visited'],11)
        self.assertEqual(result['per_main'][0]['search_union_ms'],10)
        self.assertEqual(result['cpu_missing'],1)
        self.assertEqual(result['search_cpu']['samples'],1)
        empty=analyze_cache_rows(rows[:1],matches)
        self.assertEqual(empty['searches'],0);self.assertIsNone(empty['search_wall'])

    def test_cache_trace_refuses_partial_mismatched_or_impossible_searches(self):
        rows,matches=self.cache_fixture();cases=[rows[1:],rows[:2],rows[:1]+rows[2:],rows+[rows[2]]]
        for index,key,value in ((1,'start_index',9),(1,'dur',-1),(1,'category','blink'),
                (1,'main_slice',501),(2,'parent_search',99),(2,'utid',3),(2,'ts',121*MS),
                (2,'scan_end',9),(2,'next_index',5),(2,'found',1),(2,'found',False)):
            data=copy.deepcopy(rows);data[index][key]=value;cases.append(data)
        for data in cases:
            with self.subTest(data=data),self.assertRaises(AssertionError):analyze_cache_rows(data,matches)
        for cpu in (-1,20*MS,True):
            data=copy.deepcopy(rows);data[1]['cpu']=cpu
            result=analyze_cache_rows(data,matches)
            self.assertEqual(result['cpu_inconsistent'],1);self.assertIsNone(result['search_cpu'])
            self.assertEqual(result['search_wall']['samples'],1)

    def test_cache_empty_miss_and_unindexed_live_tail_are_not_fabricated_failures(self):
        rows,matches=self.cache_fixture()
        for start,end,next_index in ((2,8,2),(8,8,8)):
            data=copy.deepcopy(rows)
            data[1]['start_index']=start
            data[2].update(scan_end=end,found=False,next_index=next_index)
            result=analyze_cache_rows(data,matches)
            self.assertEqual(result['display_items_visited'],end-start)
            self.assertEqual(result['misses'],1)

    def test_exact_64_bit_trace_fields_do_not_recover_a_truncated_integer_by_guessing(self):
        for value in (0,1,1<<32,(1<<63)+3,(1<<64)-1):
            self.assertEqual(trace_id(str(value),True),value)
        self.assertEqual(trace_id('-1'),(1<<64)-1)
        self.assertEqual(trace_id(str(-(1<<63))),(1<<63))
        for value in ('[NULL]','',True,'1.0','1e4','+1',' 1','01','-1',str(1<<64)):
            with self.subTest(value=value),self.assertRaises(AssertionError):trace_id(value,True)
        row=dict(slice='1',ts='10000000',dur='0',upid='1',kind=IMPL,cpu='[NULL]',
            impl_source='0',impl_seq='2',impl_source64='4294967296',impl_seq64='2',
            frame_us='9000.0',deadline_us='26000.0',interval_us='17000.0')
        self.assertEqual(decode_events([row])[0]['source'],4294967296)
        row['impl_source64']='[NULL]'
        with self.assertRaisesRegex(AssertionError,'exact 64-bit'):decode_events([row])

    def test_actual_analyzer_joins_explicit_ids_and_unions_nested_paint(self):
        result=self.analyze(fixture())
        self.assertEqual((result['frames'],result['drawn'],result['aborted']),(1,1,0))
        for name,expected in (('impl_to_send',1),('send_to_main',1),('main_wall',5),('main_cpu',4),
                ('main_to_first_draw',6),('deadline_remaining_at_impl',16),('deadline_remaining_at_main',14)):
            self.assertEqual(result['stages'][name]['p95_ms'],expected)
        self.assertEqual(result['lifecycle'][PHASES[0]]['p95_ms'],2)
        self.assertEqual(result['cohorts']['drawn']['main_cpu']['samples'],1)
        self.assertIsNone(result['cohorts']['aborted']['main_cpu'])

    def test_impl_side_redraws_do_not_duplicate_or_fabricate_first_draw(self):
        data=fixture()
        for index,timestamp in enumerate((19,20)):
            redraw=copy.deepcopy(data[0][3]);redraw.update(slice=900+index,ts=timestamp*MS,first_draw=False)
            data[0].append(redraw)
        result=self.analyze(data)
        self.assertEqual(result['drawn'],1);self.assertEqual(result['redraw_events_for_selected_main'],2)
        self.assertEqual(result['stages']['main_to_first_draw']['p95_ms'],6)
        data[0].pop(3)
        result=self.analyze(data)
        self.assertEqual(result['drawn'],0);self.assertEqual(result['no_terminal_in_trace'],1)
        self.assertIsNone(result['stages']['main_to_first_draw'])
        data=fixture();redraw=copy.deepcopy(data[0][3]);redraw.update(slice=901,ts=17*MS,first_draw=False)
        data[0].append(redraw)
        with self.assertRaisesRegex(AssertionError,'Redraw predates'):self.analyze(data)

    def test_real_draw_decoder_requires_both_fields_of_the_upstream_marker(self):
        row=dict(slice='1',ts='10000000',dur='0',upid='1',kind=DRAW,cpu='[NULL]',main_id='100',
            first_draw_source='4294967296',first_draw_seq='20')
        self.assertTrue(decode_events([row])[0]['first_draw'])
        row.update(first_draw_source='[NULL]',first_draw_seq='[NULL]')
        self.assertFalse(decode_events([row])[0]['first_draw'])
        row['first_draw_seq']='20'
        with self.assertRaisesRegex(AssertionError,'Incomplete first-draw'):decode_events([row])

    def test_renderer_identity_prevents_cross_oopif_association(self):
        a,b=fixture(),fixture(upid=2)
        result=self.analyze((a[0]+b[0],a[1]+b[1]))
        self.assertEqual(result['frames'],2)
        self.assertEqual({r['upid'] for r in result['matches']},{1,2})
        b[0].pop(1)
        with self.assertRaisesRegex(AssertionError,'Missing exact main-frame send'):
            self.analyze((a[0]+b[0],a[1]+b[1]))

    def test_missing_or_mismatched_ids_are_not_nearest_time_matches(self):
        cases=[]
        for index in (0,1):
            data=fixture();data[0].pop(index);cases.append(data)
        for index,key,value in ((1,'source',8),(1,'seq',3),(2,'seq',3),(1,'main_id',101),(2,'upid',3)):
            data=fixture();data[0][index][key]=value;cases.append(data)
        for data in cases:
            with self.subTest(data=data),self.assertRaises(AssertionError):self.analyze(data)

    def test_duplicate_ambiguous_incomplete_and_reversed_scopes_are_refused(self):
        cases=[]
        for index in (0,1,2,3):
            data=fixture();duplicate=copy.deepcopy(data[0][index]);duplicate['slice']+=100;data[0].append(duplicate);cases.append(data)
        for index,key,value in ((2,'dur',-1),(2,'ts',10*MS),(3,'ts',11*MS),(1,'seq',True)):
            data=fixture();data[0][index][key]=value;cases.append(data)
        data=fixture();data[0][3]['slice']=data[0][2]['slice'];cases.append(data)
        data=fixture();abort=copy.deepcopy(data[0][3]);abort.update(kind=ABORT,slice=99);data[0].append(abort);cases.append(data)
        for data in cases:
            with self.subTest(data=data),self.assertRaises(AssertionError):self.analyze(data)

    def test_absent_or_inconsistent_cpu_does_not_change_wall_samples(self):
        for cpu,key in ((None,'missing_cpu'),(9*MS,'inconsistent_cpu'),(-1,'inconsistent_cpu'),(True,'inconsistent_cpu')):
            data=fixture();data[0][2]['cpu']=cpu
            result=self.analyze(data)
            self.assertEqual(result[key],1);self.assertIsNone(result['stages']['main_cpu'])
            self.assertEqual(result['stages']['main_wall']['p95_ms'],5)

    def test_expired_deadlines_remain_signed_observations(self):
        data=fixture();data[0][0]['deadline_ns']=9*MS+500000
        result=self.analyze(data)
        self.assertEqual((result['expired_at_impl'],result['expired_at_main']),(1,1))
        self.assertEqual(result['stages']['deadline_remaining_at_main']['p95_ms'],-2.5)

    def test_drawn_aborted_and_unknown_frames_are_not_mixed(self):
        data=fixture();data[0][3]['kind']=ABORT
        result=self.analyze(data)
        self.assertEqual((result['drawn'],result['aborted']),(0,1))
        self.assertIsNone(result['stages']['main_to_first_draw'])
        self.assertEqual(result['cohorts']['aborted']['main_wall']['p95_ms'],5)
        data[0].pop()
        result=self.analyze(data)
        self.assertEqual(result['no_terminal_in_trace'],1)
        self.assertEqual(result['drawn']+result['aborted'],0)

    def test_lifecycle_parent_bounds_duplicates_and_missing_values_are_checked(self):
        for change in (dict(upid=3),dict(ts=11*MS),dict(dur=10*MS),dict(dur=-1)):
            data=fixture();data[1][0].update(change)
            with self.subTest(change=change),self.assertRaises(AssertionError):self.analyze(data)
        data=fixture();data[1].append(copy.deepcopy(data[1][0]))
        with self.assertRaises(AssertionError):self.analyze(data)
        data=fixture();data[1].clear()
        self.assertTrue(all(value is None for value in self.analyze(data)['lifecycle'].values()))

    def test_only_complete_main_scopes_inside_the_window_are_selected(self):
        rows,phases=fixture();rows2,phases2=fixture(seq=5,main_id=101)
        for row in rows2:row['ts']+=20*MS
        for phase in phases2:phase['ts']+=20*MS
        result=self.analyze((rows+rows2,phases+phases2))
        self.assertEqual(result['frames'],1)
        with self.assertRaisesRegex(AssertionError,'No complete main frame'):
            analyze_rows(rows,phases,15*MS,16*MS)

    def test_paint_tree_subtraction_uses_per_frame_interval_union_not_phase_quantiles(self):
        data=fixture()
        def phase(kind,start,duration):
            return dict(kind=kind,upid=1,main_id=100,slice=900+len(data[1]),ts=int(start*MS),dur=int(duration*MS))
        for kind,start,duration in ((PAINT_TREE,13,2),(PAINT_TREE,13.5,1),
                ('CullRectUpdate',12,1.5),('CullRectUpdate',13.25,.5),
                ('PaintController::commitNewDisplayItems',14.5,.25),
                ('PaintArtifactCompositor::Update',15,1)):
            data[1].append(phase(kind,start,duration))
        result=self.analyze(data)['cohorts']['drawn']['paint_tree']
        self.assertEqual(result['total_ms']['p95_ms'],2)
        self.assertEqual(result['accounted_ms']['p95_ms'],1)
        self.assertEqual(result['unattributed_ms']['p95_ms'],1)
        self.assertIsNone(self.analyze(fixture())['cohorts']['drawn']['paint_tree']['total_ms'])

    def test_disjoint_paint_trees_do_not_subtract_work_between_them(self):
        children=[dict(kind=kind,ts=start,dur=duration) for kind,start,duration in
            ((PAINT_TREE,0,10),(PAINT_TREE,20,10),('CullRectUpdate',5,20),
             ('PaintController::commitNewDisplayItems',25,5),('PaintArtifactCompositor::Update',0,30))]
        self.assertEqual(paint_tree_breakdown(children),
            dict(total_ms=20/1e6,accounted_ms=15/1e6,unattributed_ms=5/1e6))
        self.assertIsNone(paint_tree_breakdown(children[2:]))

    def test_native_paint_reporter_is_union_accounted_only_inside_paint_tree(self):
        children=[dict(kind=kind,ts=start,dur=duration) for kind,start,duration in
            ((PAINT_TREE,10,20),('Paint',12,12),('Paint',15,5),
             ('CullRectUpdate',9,5),('PaintController::commitNewDisplayItems',22,4),
             ('Paint',40,10))]
        self.assertEqual(paint_tree_breakdown(children),
            dict(total_ms=20/1e6,accounted_ms=16/1e6,unattributed_ms=4/1e6))
        data=fixture()
        data[1].append(dict(kind='Paint',upid=1,main_id=100,slice=950,ts=13*MS,dur=MS))
        result=self.analyze(data)
        self.assertEqual(result['cohorts']['drawn']['lifecycle']['Paint']['p95_ms'],1)
        self.assertIsNone(self.analyze(fixture())['cohorts']['drawn']['lifecycle']['Paint'])

    def test_recording_decoder_requires_opt_in_category_and_exact_frame_identity(self):
        from analyze_main_frame_trace import decode_lifecycle_phases
        row=dict(kind='Paint',category='devtools.timeline',slice='9',ts='100',dur='20',upid='3',main_id='4294967297')
        decoded=decode_lifecycle_phases([row],True)
        self.assertEqual(decoded,[dict(kind='Paint',slice=9,ts=100,dur=20,upid=3,main_id=4294967297)])
        for changed,enabled in ((row,False),({**row,'category':'cc'},True),({**row,'main_id':'4.0'},True),
                ({**row,'kind':'Other'},True),(row,1)):
            with self.subTest(changed=changed,enabled=enabled),self.assertRaises(AssertionError):
                decode_lifecycle_phases([changed],enabled)
        self.assertEqual(decode_lifecycle_phases([{**row,'kind':'CullRectUpdate','category':'blink,benchmark'}],False)[0]['kind'],
            'CullRectUpdate')


if __name__=='__main__':unittest.main()
