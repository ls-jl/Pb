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
import unittest
from native_gate_trace import read_gate_trace, analyze_gate_trace,VISIBILITY_PHASES
from test_native_frame_trace import evidence


def logged(frame, rows, idle_skips=None):
    meta=dict(version=1,started_ns=frame['started_ns'],stopped_ns=frame['stopped_ns'],
        count=len(rows),dropped=0,clock_errors=0)
    if idle_skips is not None:meta['idle_skips']=idle_skips
    return '\n'.join(['[time] Pen gate trace meta: '+json.dumps(meta)]+[
        '[time] Pen gate trace row: '+json.dumps(dict(trace_ns=meta['started_ns'],index=i,**row))
        for i,row in enumerate(rows)])+'\n'


class GateTraceTests(unittest.TestCase):
    def cost_fixture(self,count=1):
        frame,_=evidence(True)
        gate=logged(frame,[dict(begin_ns=frame['started_ns']+10,end_ns=frame['started_ns']+10010,
            visibility_ns=9000,source=2,state=0,allowed=1)] if count else [],idle_skips=1)
        meta=dict(version=1,trace_ns=frame['started_ns'],samples=count,states=[count,0,0,0,0],
            clock_errors=0,fault_samples=count,minor_faults=count*10,major_faults=0)
        rows=[dict(trace_ns=frame['started_ns'],phase=i,total_us=count,max_us=count) for i in range(len(VISIBILITY_PHASES))]
        return frame,gate,meta,rows

    def costs(self,gate,meta,rows):
        return gate+'Pen visibility cost meta: '+json.dumps(meta)+'\n'+''.join(
            'Pen visibility cost row: '+json.dumps(row)+'\n' for row in rows)

    def test_profile_is_optional_clock_bound_and_never_synthesizes_missing_samples(self):
        for count in (0,1):
            frame,gate,meta,rows=self.cost_fixture(count)
            result=read_gate_trace(self.costs(gate,meta,rows),frame)['visibility_cost']
            self.assertEqual(result['samples'],count)
            self.assertEqual(result['phases']['scan']['mean_ms'],.001 if count else None)
            self.assertEqual(result['minor_faults_per_observed_sample'],10 if count else None)
            self.assertAlmostEqual(result['unattributed_ms'],.002 if count else 0)
        self.assertNotIn('visibility_cost',read_gate_trace(gate,frame))

    def test_profile_rejects_truncation_duplicates_clock_errors_and_inconsistent_totals(self):
        frame,gate,meta,rows=self.cost_fixture()
        cases=[(meta,rows[:-1]),(meta,rows+[rows[0]]),({**meta,'clock_errors':1},rows),
            ({**meta,'samples':True},rows),({**meta,'samples':2},rows),({**meta,'states':[0]*5},rows),
            ({**meta,'fault_samples':2},rows),({**meta,'fault_samples':0},rows)]
        large=copy.deepcopy(rows);large[0].update(total_us=900,max_us=900);cases.append((meta,large))
        for changed,values in cases:
            with self.subTest(changed=changed,values=values),self.assertRaises(AssertionError):
                read_gate_trace(self.costs(gate,changed,values),frame)
        missing=gate+''.join('Pen visibility cost row: '+json.dumps(row)+'\n' for row in rows)
        with self.assertRaisesRegex(AssertionError,'metadata'):read_gate_trace(missing,frame)

    def test_copy_results_are_optional_bounded_observations_not_grants(self):
        frame,gate,meta,rows=self.cost_fixture()
        for value in (0,1):
            parsed=read_gate_trace(self.costs(gate,{**meta,'copy_results':value},rows),frame)
            self.assertEqual(parsed['visibility_cost']['copy_results'],value)
        for value in (True,-1,2,'1',None):
            with self.subTest(value=value),self.assertRaises(AssertionError):
                read_gate_trace(self.costs(gate,{**meta,'copy_results':value},rows),frame)

    def test_actual_durations_overlap_and_noncausal_boundary(self):
        frame,stats=evidence(True,tail=True)
        late=frame['records'][100]
        rows=[dict(begin_ns=late['repaint_ns']-15_000_000,end_ns=late['repaint_ns']-1_000_000,
            visibility_ns=13_000_000,source=1,state=0,allowed=1)]
        raw=logged(frame,rows)
        parsed=read_gate_trace(raw,frame)
        result=analyze_gate_trace(parsed,frame,stats,True)
        self.assertEqual(result['checks'],1)
        self.assertEqual(result['check_duration']['p95_ms'],14)
        self.assertEqual(result['visibility_duration']['p95_ms'],13)
        self.assertEqual(result['slow_frames'],1)
        self.assertEqual(result['slow_frames_with_gate'],1)
        self.assertEqual(result['max_frame_gate_overlap_ms'],14)
        self.assertEqual(result['sources'],dict(timer=1,evdev=0,gesture=0,completion=0))
        # Multiple earlier windows must not contaminate the selected clock interval.
        older=copy.deepcopy(frame);older['started_ns']-=1
        self.assertEqual(read_gate_trace(logged(older,rows)+raw,frame),parsed)
        shifted=[dict(rows[0],begin_ns=frame['records'][98]['repaint_ns'],
            end_ns=frame['records'][98]['repaint_ns']+14_000_000)]
        result=analyze_gate_trace(read_gate_trace(logged(frame,shifted),frame),frame,stats,True)
        self.assertEqual(result['slow_frames_with_gate'],0)

    def test_missing_older_backend_is_not_a_success(self):
        frame,_=evidence()
        self.assertIsNone(read_gate_trace('old platform log\n',frame))
        with self.assertRaises(AssertionError):read_gate_trace(logged(frame,[]),frame)

    def test_explicit_idle_skips_allow_zero_checks_but_not_missing_or_invalid_evidence(self):
        frame,stats=evidence()
        gate=read_gate_trace(logged(frame,[],idle_skips=80),frame)
        result=analyze_gate_trace(gate,frame,stats,False)
        self.assertEqual(result['checks'],0);self.assertEqual(result['idle_skips_in_trace'],80)
        self.assertIsNone(result['check_duration']);self.assertIsNone(result['visibility_duration'])
        self.assertEqual(result['all_frames_with_gate'],0)
        for skips in (0,True,-1,2**32,'80'):
            with self.subTest(skips=skips),self.assertRaises(AssertionError):
                read_gate_trace(logged(frame,[],idle_skips=skips),frame)
        for change in ({'clock_errors':1},{'count':1},{'stopped_ns':1},{'idle_skips':None}):
            with self.subTest(change=change),self.assertRaises(AssertionError):
                analyze_gate_trace({**gate,**change},frame,stats,False)

    def test_truncated_duplicate_stale_clock_and_invalid_fields_fail(self):
        frame,_=evidence()
        row=dict(begin_ns=frame['started_ns']+10,end_ns=frame['started_ns']+20,
            visibility_ns=5,source=2,state=1,allowed=0)
        valid=logged(frame,[row])
        meta_line,row_line=valid.splitlines()
        for broken in (meta_line+'\n',valid+row_line+'\n',valid+meta_line+'\n',
            valid.replace('"dropped": 0','"dropped": 1'),
            valid.replace('"clock_errors": 0','"clock_errors": 1'),
            valid.replace('"index": 0','"index": 2'),
            valid.replace('"stopped_ns": '+str(frame['stopped_ns']), '"stopped_ns": 1')):
            with self.subTest(broken=broken),self.assertRaises(AssertionError):read_gate_trace(broken,frame)
        for key,value in (('source',5),('state',6),('allowed',2),('begin_ns',0),
            ('visibility_ns',11),('end_ns',row['begin_ns']-1),('end_ns',2**64),('allowed',True)):
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):
                read_gate_trace(logged(frame,[dict(row,**{key:value})]),frame)
        with self.assertRaises(AssertionError):read_gate_trace(logged(frame,[row,row]),frame)
        with self.assertRaises(json.JSONDecodeError):read_gate_trace(meta_line+'\nPen gate trace row: {bad}\n',frame)

    def test_no_in_window_gate_is_not_invented(self):
        frame,stats=evidence()
        row=dict(begin_ns=frame['started_ns']+1,end_ns=frame['started_ns']+2,
            visibility_ns=0,source=3,state=4,allowed=0)
        with self.assertRaises(AssertionError):
            analyze_gate_trace(read_gate_trace(logged(frame,[row]),frame),frame,stats,False)


if __name__=='__main__':unittest.main()
