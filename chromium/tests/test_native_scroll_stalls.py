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
import sqlite3
import unittest

from native_scroll_stalls import attribute_scroll_stalls,attribute_input_phases
from analyze_scroll_stalls import gpu_command_query,GPU_COMMANDS


class ScrollStallTests(unittest.TestCase):
    def test_actual_command_query_finds_render_pass_linking_not_only_raster_flush(self):
        with sqlite3.connect(':memory:') as database:
            database.executescript('''
                CREATE TABLE slice(id INTEGER,name TEXT,ts INTEGER,dur INTEGER,track_id INTEGER);
                CREATE TABLE thread_track(id INTEGER,utid INTEGER);
                CREATE TABLE thread(utid INTEGER,upid INTEGER,name TEXT);
                INSERT INTO thread VALUES(10,3,'CrGpuMain'),(11,99,'CrGpuMain');
                INSERT INTO thread_track VALUES(20,10),(21,11);
            ''')
            rows = [(1,GPU_COMMANDS[0],20000000,60000000,20),
                    (2,GPU_COMMANDS[1],90000000,78000000,20),
                    (3,'driver_link_program',100000000,56000000,20),
                    (4,GPU_COMMANDS[1],90000000,78000000,21),
                    (5,GPU_COMMANDS[0],20000000,49999999,20),
                    (6,GPU_COMMANDS[1],5000000,80000000,20),
                    (7,GPU_COMMANDS[1],180000000,80000000,20),
                    (8,GPU_COMMANDS[0],30000000,-1,20)]
            database.executemany('INSERT INTO slice VALUES(?,?,?,?,?)', rows)
            found=database.execute(gpu_command_query(3,10000000,200000000)).fetchall()
            self.assertEqual([(row[0],row[1]) for row in found],[(1,GPU_COMMANDS[0]),(2,GPU_COMMANDS[1])])
            # Reproduce the old blind spot using the same actual SQL and data.
            old=gpu_command_query(3,10000000,200000000).replace(
                "s.name IN ('"+"','".join(GPU_COMMANDS)+"')", "s.name='"+GPU_COMMANDS[0]+"'")
            self.assertEqual([row[0] for row in database.execute(old)],[1])
        for arguments in ((True,1,2),(3,0,2),(3,2,2),(3,3,2),(3,'1',2)):
            with self.subTest(arguments=arguments),self.assertRaises(AssertionError):gpu_command_query(*arguments)

    def data(self):
        event=dict(event_slice=1,gpu_upid=3,generated_ns=100,kms_ns=300,type='GESTURE_SCROLL_UPDATE',
            display_id='18446744073709551615',native_serial=50)
        phases=[dict(event=1,event_ts=100,event_dur=200,phase=10,name='SubmitToPresentation',ts=150,dur=150),
                dict(event=1,event_ts=100,event_dur=200,phase=11,name='Swap',ts=180,dur=80)]
        return [event],phases,[dict(id=20,gpu_upid=3,ts=190,dur=60)]

    def test_nested_scopes_are_separate_not_added_and_endpoint_touch_is_not_overlap(self):
        events,phases,stalls=self.data()
        stalls.append(dict(id=21,gpu_upid=3,ts=300,dur=50))
        result=attribute_scroll_stalls(events,phases,stalls)
        overlap=result['rows'][0]['stall_intersections']
        self.assertEqual(len(overlap),1)
        self.assertEqual(overlap[0]['overlap_ms'],.00006)
        self.assertEqual([p['overlap_ms'] for p in overlap[0]['phases']],[.00006,.00006])

    def test_foreign_process_is_not_assigned_to_the_event(self):
        events,phases,stalls=self.data();stalls[0]['gpu_upid']=4
        self.assertEqual(attribute_scroll_stalls(events,phases,stalls)['events_overlapping_owned_gpu_stall'],0)

    def test_coalesced_inputs_keep_both_event_and_presented_frame_counts(self):
        events,phases,stalls=self.data()
        events.append(dict(events[0],event_slice=2))
        phases += [dict(p,event=2,phase=p['phase']+10) for p in phases]
        result=attribute_scroll_stalls(events,phases,stalls)
        self.assertEqual((result['events'],result['unique_presented_frames']),(2,1))
        self.assertEqual(result['events_overlapping_owned_gpu_stall'],2)

    def test_missing_duplicate_foreign_and_reversed_phase_evidence_fails(self):
        for change in ('missing','duplicate','owner','generated','duration','end','stall_duplicate','stall_reversed','bool_id'):
            events,phases,stalls=copy.deepcopy(self.data())
            if change=='missing':phases=[]
            elif change=='duplicate':phases.append(phases[0])
            elif change=='owner':phases[0]['event']=9
            elif change=='generated':phases[0]['event_ts']=101
            elif change=='duration':phases[0]['dur']=-1
            elif change=='end':phases[0]['dur']=151
            elif change=='stall_duplicate':stalls.append(stalls[0])
            elif change=='stall_reversed':stalls[0]['dur']=-1
            else:events[0]['event_slice']=True
            with self.subTest(change=change),self.assertRaises(AssertionError):attribute_scroll_stalls(events,phases,stalls)

    def test_input_objects_are_not_rewritten_and_zero_stalls_is_an_explicit_result(self):
        data=self.data();before=copy.deepcopy(data)
        result=attribute_scroll_stalls(data[0],data[1],[])
        self.assertEqual(data,before)
        self.assertEqual(result['events_overlapping_owned_gpu_stall'],0)
        self.assertEqual(result['rows'][0]['stall_intersections'],[])

    def phase_data(self):
        events,phases,_=self.data()
        events[0].pop('gpu_upid')
        phases[0].update(parent=1,depth=1)
        phases[1].update(parent=10,depth=2)
        return events,phases

    def test_phase_only_unions_repeated_names_and_preserves_signed_feedback_tail(self):
        events,phases=self.phase_data()
        phases.append(dict(phases[1],phase=12,ts=200,dur=60))
        before=copy.deepcopy((events,phases));result=attribute_input_phases(events,phases)
        row=result['rows'][0]
        self.assertEqual((events,phases),before)
        self.assertEqual(row['phases']['Swap'],.00008)
        self.assertEqual(row['phase_union_ms'],.00015)
        self.assertEqual(row['unscoped_root_ms'],.00005)
        self.assertFalse(result['gpu_stalls_inspected'])
        events[0]['kms_ns']=250
        self.assertEqual(attribute_input_phases(events,phases)['rows'][0]['event_end_to_kms_ms'],-.00005)

    def test_phase_only_keeps_coalesced_events_and_fails_unknown_or_cyclic_parents(self):
        events,phases=self.phase_data()
        events.append(dict(events[0],event_slice=2))
        phases += [dict(p,event=2,phase=p['phase']+10,parent=2 if p['depth']==1 else p['parent']+10) for p in phases]
        result=attribute_input_phases(events,phases)
        self.assertEqual((result['events'],result['unique_presented_frames']),(2,1))
        for changes in (dict(parent=99),dict(parent=11),dict(depth=3),dict(depth=True),dict(ts=149),dict(event_dur=201)):
            bad=copy.deepcopy(phases);bad[1].update(changes)
            with self.subTest(changes=changes),self.assertRaises(AssertionError):attribute_input_phases(events,bad)

    def test_phase_only_rejects_shared_or_nested_root_identity_and_invalid_name(self):
        events,phases=self.phase_data()
        for name in ('',None,'x'*257):
            bad=copy.deepcopy(phases);bad[0]['name']=name
            with self.assertRaises(AssertionError):attribute_input_phases(events,bad)
        events.append(dict(events[0],event_slice=2))
        shared=copy.deepcopy(phases)+[dict(phases[0],event=2,parent=2)]
        with self.assertRaisesRegex(AssertionError,'multiple input owners'):attribute_input_phases(events,shared)
        nested=copy.deepcopy(phases);nested[0]['phase']=2
        nested[1]['parent']=2
        nested.append(dict(phases[0],event=2,parent=2,phase=20))
        with self.assertRaisesRegex(AssertionError,'Nested joined input root'):attribute_input_phases(events,nested)


if __name__=='__main__':unittest.main()
