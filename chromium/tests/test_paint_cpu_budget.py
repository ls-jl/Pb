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
"""Production recursive SQL and CPU accounting; synthetic clocks, real SQLite."""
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

from analyze_main_frame_trace import MAIN,DRAW,ABORT
from paint_cpu_budget import budget_query,decode_budget_rows,analyze_budget
import analyze_paint_cpu_trace as reader


def fixture():
    def row(identity,parent,kind,ts,dur,cpu_ts,cpu,depth):
        return dict(main_slice=100,depth=depth,slice=identity,parent_id=parent,kind=kind,
            category='devtools.timeline' if kind=='Paint' else 'blink',track_id=1,ts=ts,dur=dur,
            thread_ts=cpu_ts,thread_cpu=cpu,upid=2,utid=3,process='Renderer',main_id=17 if identity==100 else None)
    return [row(100,None,MAIN,100000000,10000000,10000000,8000000,0),
        row(101,100,'Paint',101000000,6000000,11000000,5000000,1),
        row(102,101,'wrapper',102000000,2000000,12000000,1000000,2),
        row(103,102,'Paint',102500000,1000000,12500000,500000,3),
        row(104,100,'CullRectUpdate',107500000,1000000,16500000,500000,1)]


def matches():return [dict(main_slice=100,upid=2,main_id=17,terminal=DRAW)]


class PaintCpuTests(unittest.TestCase):
    def read(self,rows=None,frames=None):return analyze_budget(rows or fixture(),frames or matches())

    def test_nested_paint_is_counted_once_and_same_frame_cpu_is_subtracted(self):
        budget=self.read();phase=budget['per_main'][0]['phases']['Paint']
        self.assertEqual((phase['root_scopes'],phase['nested_scopes']), (1,1))
        self.assertEqual((phase['wall_ms'],phase['cpu_ms'],phase['non_cpu_ms']),(6,5,1))
        self.assertEqual(budget['per_main'][0]['outside_paint_cpu_ms'],3)
        self.assertEqual(budget['cohorts']['drawn']['paired_frames'],1)

    def test_invalid_nested_counter_does_not_replace_the_valid_outer_measurement(self):
        rows=fixture();rows[3]['thread_cpu']=99999999
        phase=self.read(rows)['per_main'][0]['phases']['Paint']
        self.assertEqual(phase['cpu_ms'],5)
        self.assertEqual(phase['nested_clock_statuses'],{'inconsistent':1})

    def test_missing_or_invalid_outer_cpu_stays_unknown_with_wall_retained(self):
        for key,value,status in (('thread_cpu',None,'missing'),('thread_cpu',6000001,'inconsistent'),
                ('thread_ts',-1,'inconsistent'),('thread_cpu',True,'inconsistent')):
            rows=fixture();rows[1][key]=value
            with self.subTest(key=key,value=value):
                result=self.read(rows);phase=result['per_main'][0]['phases']['Paint']
                self.assertEqual(phase['cpu_status'],status)
                self.assertEqual(phase['wall_ms'],6);self.assertIsNone(phase['cpu_ms'])
                self.assertIsNone(result['per_main'][0]['outside_paint_cpu_ms'])
                self.assertEqual(result['cohorts']['drawn']['unknown_paint_frames'],1)

    def test_main_clock_error_and_missing_phase_do_not_become_zero_cpu(self):
        rows=fixture();rows[0]['thread_cpu']=10000001
        self.assertEqual(self.read(rows)['per_main'][0]['phases']['Paint']['cpu_status'],'inconsistent')
        result=self.read([fixture()[0]])
        self.assertEqual(result['phases']['Paint']['status_counts'],{'not-observed':1})
        self.assertIsNone(result['phases']['Paint']['wall_all_observed'])

    def test_clock_escape_and_sibling_cpu_overlap_are_not_clamped(self):
        rows=fixture();rows[1]['thread_ts']=9999999
        self.assertEqual(self.read(rows)['per_main'][0]['phases']['Paint']['cpu_status'],'outside-main-clock')
        rows=fixture();extra=copy.deepcopy(rows[1]);extra.update(slice=105,ts=108000000,dur=1000000,
            thread_ts=15900000,thread_cpu=1000000);rows.append(extra)
        self.assertEqual(self.read(rows)['per_main'][0]['phases']['Paint']['cpu_status'],'overlapping-clock')

    def test_identity_ancestry_and_wall_fail_closed(self):
        for index,key,value in ((0,'main_id',18),(0,'process','GPU'),(1,'upid',99),(1,'utid',9),
                (1,'track_id',9),(1,'parent_id',999),(1,'parent_id',103),(1,'depth',256),
                (1,'dur',-1),(1,'ts',99999999),(1,'dur',20000000),(1,'category','unrelated')):
            rows=fixture();rows[index][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):self.read(rows)
        for rows in (fixture()+[fixture()[1]],fixture()[1:]):
            with self.assertRaises(AssertionError):self.read(rows)

    def test_recursive_sql_executes_and_does_not_import_foreign_trees(self):
        database=sqlite3.connect(':memory:');database.row_factory=sqlite3.Row
        database.executescript('''CREATE TABLE slice(id,parent_id,name,category,track_id,ts,dur,thread_ts,thread_dur,arg_set_id);
          CREATE TABLE thread_track(id,utid);CREATE TABLE thread(utid,upid);CREATE TABLE process(upid,name);
          INSERT INTO thread_track VALUES(1,3);INSERT INTO thread VALUES(3,2);INSERT INTO process VALUES(2,'Renderer');''')
        database.create_function('extract_arg',2,lambda args,key:'17' if args==100 else None)
        for row in fixture():
            database.execute('INSERT INTO slice VALUES(?,?,?,?,?,?,?,?,?,?)',
                tuple(row[key] for key in ('slice','parent_id','kind','category','track_id','ts','dur','thread_ts','thread_cpu'))+(row['slice'],))
        database.execute("INSERT INTO slice VALUES(999,NULL,'foreign','blink',1,1,1,1,1,999)")
        rows=[dict(row) for row in database.execute(budget_query([100]))]
        self.assertEqual(self.read(decode_budget_rows(rows)),self.read())
        database.close()

    def test_query_id_validation_rejects_injection_and_duplicates(self):
        for invalid in ([],[True],[0],[-1],['100 OR 1'],[100,100]):
            with self.subTest(invalid=invalid),self.assertRaises(AssertionError):budget_query(invalid)
        for invalid in (dict(main_slice=True,upid=2,main_id=17,terminal=DRAW),
                dict(main_slice=100,upid=2,main_id=17,terminal='unproved-draw')):
            with self.assertRaises(AssertionError):self.read(frames=[invalid])

    def test_actual_reader_preserves_reference_and_requires_explicit_paint_and_bound_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);trace=root/'test.pftrace';trace.write_bytes(b'fixture, not device evidence')
            digest=hashlib.sha256(trace.read_bytes()).hexdigest()
            path=root/'receipt.json'
            path.write_text(json.dumps({'modes':[{'mode':'native','performance_checks':[{
                'round':0,'chromium_pipeline_trace':{'file':trace.name,'sha256':digest}}]}]}))
            reference={'processor_sha256':'verified-by-reference','rounds':[dict(mode='native',round=0,
                paint_recording_category=True,matches=matches())]}
            original=copy.deepcopy(reference)
            output=io.StringIO();writer=csv.DictWriter(output,fieldnames=list(fixture()[0]));writer.writeheader()
            for row in fixture():writer.writerow(row)
            def query(command,**kwargs):
                self.assertEqual(command[:3],['processor','query',str(trace)])
                self.assertEqual(command[3],budget_query([100]))
                return SimpleNamespace(stdout=output.getvalue())
            with patch.object(reader,'reference_analyze',return_value=reference),\
                    patch.object(reader.subprocess,'run',side_effect=query) as processor:
                report=reader.analyze(path,Path('processor'),True)
                self.assertEqual(reference,original)
                self.assertEqual(report['reference'],original)
                self.assertEqual(report['rounds'][0]['budget'],self.read())
                self.assertFalse(report['performance_accepted'])
                reference['rounds'][0]['paint_recording_category']=False;processor.reset_mock()
                with self.assertRaisesRegex(AssertionError,'actual Paint'):reader.analyze(path,Path('processor'),True)
                processor.assert_not_called()
                reference['rounds'][0]['paint_recording_category']=True;trace.write_bytes(b'changed')
                with self.assertRaises(AssertionError):reader.analyze(path,Path('processor'),True)

    def test_different_frame_cohorts_are_not_pooled_as_drawn_work(self):
        rows=fixture();other=[]
        for row in fixture():
            value=copy.deepcopy(row)
            value.update(main_slice=200,slice=row['slice']+100,parent_id=None if row['parent_id'] is None else row['parent_id']+100,
                ts=row['ts']+20000000,thread_ts=row['thread_ts']+20000000)
            if row['slice']==100:value['main_id']=18
            other.append(value)
        result=self.read(rows+other,matches()+[dict(main_slice=200,upid=2,main_id=18,terminal=ABORT)])
        self.assertEqual((result['cohorts']['drawn']['paired_frames'],result['cohorts']['aborted']['paired_frames']),(1,1))


if __name__=='__main__':unittest.main()
