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
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import analyze_paint_cpu_trace as reader
from analyze_main_frame_trace import ABORT
from main_task_budget import analyze_main_tasks
from paint_cpu_budget import budget_query, decode_budget_rows
from test_paint_cpu_budget import fixture, matches


class MainTaskBudgetTests(unittest.TestCase):
    def read(self, rows=None, frames=None):
        return analyze_main_tasks(rows if rows is not None else fixture(), frames or matches())

    def test_direct_children_partition_excludes_nested_reporters(self):
        rows=fixture();original=copy.deepcopy(rows)
        report=self.read(rows);part=report['per_owner'][0]
        self.assertEqual((part['cpu_ms'],part['observed_child_cpu_ms'],part['unreported_cpu_ms']),(8,5.5,2.5))
        self.assertEqual([child['slice'] for child in part['children']],[101,104])
        self.assertEqual(part['unreported_wall_ms'],3)
        self.assertEqual(report['summaries'][0]['complete_partitions'],1)
        self.assertFalse(report['performance_accepted'])
        self.assertEqual(rows,original)

    def test_lifecycle_partitions_remain_separate_from_their_main_parent(self):
        rows=fixture();owner=copy.deepcopy(rows[0]);owner.update(slice=200,parent_id=100,
            kind='WebFrameWidgetImpl::UpdateLifecycle',depth=1,ts=101000000,dur=8000000,
            thread_ts=11000000,thread_cpu=6500000,main_id=None)
        for row in rows[1:]:
            row['depth']+=1
            if row['parent_id']==100:row['parent_id']=200
        result=self.read(rows+[owner]);parts={p['owner']:p for p in result['per_owner']}
        self.assertEqual(parts['ProxyMain::BeginMainFrame']['unreported_cpu_ms'],1.5)
        self.assertEqual(parts['WebFrameWidgetImpl::UpdateLifecycle']['unreported_cpu_ms'],1)
        self.assertEqual(len(result['summaries']),2)

    def test_missing_invalid_and_outside_parent_clocks_do_not_form_a_partition(self):
        for key,value,status in [('thread_cpu',None,'missing'),('thread_cpu',6000001,'inconsistent'),
                ('thread_ts',9999999,'outside-parent-clock'),('thread_cpu',True,'inconsistent')]:
            rows=fixture();rows[1][key]=value
            with self.subTest(key=key,value=value):
                part=self.read(rows)['per_owner'][0]
                self.assertFalse(part['partition_complete'])
                self.assertIsNone(part['unreported_cpu_ms'])
                self.assertIsNone(part['observed_child_cpu_ms'])
                self.assertEqual(part['children'][0]['cpu_status'],status)
                self.assertEqual(part['children'][0]['wall_ms'],6)

    def test_parent_clock_failure_and_child_overlap_are_preserved(self):
        rows=fixture();rows[0]['thread_ts']=None
        part=self.read(rows)['per_owner'][0]
        self.assertEqual(part['cpu_status'],'missing')
        self.assertEqual(part['children'][0]['cpu_status'],'parent-missing')
        rows=fixture();rows[4]['thread_ts']=15500000
        report=self.read(rows);part=report['per_owner'][0]
        self.assertTrue(part['overlapping_child_cpu'])
        self.assertFalse(part['partition_complete'])
        self.assertIsNone(part['unreported_cpu_ms'])
        self.assertIsNone(report['summaries'][0]['cpu_total_ms'])

    def test_wall_or_identity_violation_still_fails_the_existing_actual_validator(self):
        for key,value in [('parent_id',999),('track_id',88),('upid',99),('depth',256)]:
            rows=fixture();rows[1][key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):self.read(rows)
        rows=fixture();rows[4]['ts']=106000000
        with self.assertRaisesRegex(AssertionError,'direct wall'):self.read(rows)

    def test_aborted_unknown_and_drawn_cohorts_do_not_share_totals(self):
        rows=fixture();extra=[]
        for row in fixture():
            item=copy.deepcopy(row);item.update(main_slice=300,slice=row['slice']+200,
                parent_id=None if row['parent_id'] is None else row['parent_id']+200,
                ts=row['ts']+30000000,thread_ts=row['thread_ts']+30000000)
            if row['slice']==100:item['main_id']=18
            extra.append(item)
        report=self.read(rows+extra,matches()+[dict(main_slice=300,upid=2,main_id=18,terminal=ABORT)])
        self.assertEqual([(s['cohort'],s['cpu_total_ms']) for s in report['summaries']],[('drawn',8),('aborted',8)])
        report=self.read(rows,[dict(main_slice=100,upid=2,main_id=17,terminal=None)])
        self.assertEqual(report['summaries'][0]['cohort'],'no-terminal')

    def test_real_sql_tree_and_missing_owner_are_not_replaced_by_a_model(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        db.executescript('''CREATE TABLE slice(id,parent_id,name,category,track_id,ts,dur,thread_ts,thread_dur,arg_set_id);
          CREATE TABLE thread_track(id,utid);CREATE TABLE thread(utid,upid);CREATE TABLE process(upid,name);
          INSERT INTO thread_track VALUES(1,3);INSERT INTO thread VALUES(3,2);INSERT INTO process VALUES(2,'Renderer');''')
        db.create_function('extract_arg',2,lambda arg,key:'17' if arg==100 else None)
        for row in fixture():
            db.execute('INSERT INTO slice VALUES(?,?,?,?,?,?,?,?,?,?)',tuple(row[k] for k in
                ('slice','parent_id','kind','category','track_id','ts','dur','thread_ts','thread_cpu'))+(row['slice'],))
        decoded=decode_budget_rows([dict(r) for r in db.execute(budget_query([100]))]);db.close()
        self.assertEqual(self.read(decoded),self.read())
        self.assertNotIn('PrePaint',[s['owner'] for s in self.read()['summaries']])

    def test_actual_optional_reader_preserves_default_reference_and_coarse_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);trace=root/'trace.pftrace';trace.write_bytes(b'synthetic trace fixture')
            path=root/'receipt.json';path.write_text(json.dumps({'modes':[{'mode':'native','performance_checks':[
                dict(round=0,chromium_pipeline_trace=dict(file=trace.name,sha256=hashlib.sha256(trace.read_bytes()).hexdigest()))]}]}))
            reference=dict(processor_sha256='mocked IO, not device evidence',rounds=[dict(mode='native',round=0,
                paint_recording_category=True,matches=matches())]);original=copy.deepcopy(reference)
            buffer=io.StringIO();writer=csv.DictWriter(buffer,fieldnames=list(fixture()[0]));writer.writeheader();writer.writerows(fixture())
            def query(command,**kwargs):
                self.assertEqual(command[3],budget_query([100]));return SimpleNamespace(stdout=buffer.getvalue())
            with patch.object(reader,'reference_analyze',return_value=reference),patch.object(reader.subprocess,'run',side_effect=query):
                baseline=reader.analyze(path,Path('processor'));extended=reader.analyze(path,Path('processor'),main_tasks=True)
            self.assertEqual(reference,original)
            self.assertEqual(baseline['reference'],extended['reference'])
            self.assertEqual(baseline['rounds'][0]['budget'],extended['rounds'][0]['budget'])
            self.assertNotIn('main_tasks',baseline['rounds'][0])
            self.assertEqual(extended['rounds'][0]['main_tasks'],self.read())
            self.assertIn('main_task_budget.py',extended['source_sha256'])
            for value in (1,None,'true'):
                with self.assertRaises(AssertionError):reader.analyze(path,Path('processor'),main_tasks=value)


if __name__=='__main__':unittest.main()
