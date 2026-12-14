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
from unittest.mock import Mock, patch

from poki_v8_trace import CATEGORIES, PokiV8Trace, overlap_bounds, sanitize, summarize

SESSION='a'*32


def marker(label, stamp):
    return dict(name='clock_sync', ph='c', pid=1, tid=1, ts=stamp,
        args=dict(sync_id='pen-v8-'+SESSION+'-'+label))


class V8TraceTests(unittest.TestCase):
    def raw(self, events=()):
        return json.dumps(dict(traceEvents=[marker('begin',100),*events,marker('end',1000)])).encode()

    def event(self, **changes):
        return dict(name='V8.GCScavenger',cat='v8',pid=42,tid=42,ph='X',ts=200,dur=300,**changes)

    def test_whitelist_strips_args_metadata_urls_stacks_and_other_processes(self):
        secret='private-input-and-auth-token'
        rows=[dict(self.event(),args=dict(text=secret,stack=secret,url=secret)),
            dict(self.event(),name=secret),dict(self.event(),pid=43),
            dict(name='thread_name',ph='M',pid=42,tid=42,args=dict(name=secret)),
            dict(self.event(),name='V8.CompileCode',cat=CATEGORIES[1],ts=550,dur=20)]
        value=sanitize(self.raw(rows),SESSION,42)
        self.assertEqual(len(value['scopes']),2)
        self.assertEqual(value['discarded_events'],3)
        self.assertNotIn(secret,json.dumps(value))
        self.assertFalse(value['args_retained']); self.assertFalse(value['raw_retained'])
        self.assertFalse(value['performance_accepted'])

    def test_begin_end_nesting_is_per_thread_and_wall_union_does_not_sum_nested_gc(self):
        rows=[dict(self.event(),ph='B',ts=150),
            dict(self.event(),name='not retained',ph='B',ts=200),
            dict(self.event(),ph='E',ts=250),dict(self.event(),ph='E',ts=500),
            dict(self.event(),ts=200,dur=100),
            dict(self.event(),tid=99,ph='B',ts=600),dict(self.event(),tid=99,ph='E',ts=700),
            dict(self.event(),ph='E',ts=750),dict(self.event(),ph='B',ts=800)]
        value=sanitize(self.raw(rows),SESSION,42)
        self.assertEqual(value['unmatched_boundary_events'],2)
        summary=summarize(value)
        self.assertEqual(summary['groups']['gc']['by_thread']['42']['wall_union_ms'],.350)
        self.assertEqual(summary['groups']['gc']['by_thread']['99']['wall_union_ms'],.100)
        self.assertEqual(summary['groups']['compile']['scopes'],0)

    def test_missing_malformed_or_partial_scopes_are_not_invented_as_zero(self):
        value=sanitize(self.raw([dict(self.event(),ts=50,dur=2000)]),SESSION,42)
        self.assertEqual(value['scopes'],[]); self.assertEqual(value['boundary_scopes_excluded'],1)
        for update in (dict(dur=-1),dict(dur=float('nan')),dict(ts=float('inf')),dict(tid=True)):
            with self.subTest(update=update),self.assertRaises(AssertionError):
                sanitize(self.raw([self.event()|update]),SESSION,42)
        with self.assertRaises(AssertionError):sanitize(b'{"traceEvents":[]}',SESSION,42)
        with self.assertRaises(AssertionError):sanitize(self.raw([marker('begin',200)]),SESSION,42)
        with self.assertRaises(AssertionError):sanitize(self.raw(),SESSION,True)
        with self.assertRaisesRegex(AssertionError,'Mismatched'):
            sanitize(self.raw([dict(self.event(),ph='B'),
                dict(self.event(),ph='E',name='V8.CompileCode',ts=500)]),SESSION,42)

    def test_outer_gc_incremental_and_pressure_scopes_are_retained_without_enabling_more_categories(self):
        names=('MajorGC','MinorGC','V8.GCIncrementalMarking','V8.GCIncrementalMarkingStart',
            'V8.CheckMemoryPressure','V8.MemoryPressureNotification')
        value=sanitize(self.raw([dict(self.event(),name=name,cat='devtools.timeline,v8') for name in names]),SESSION,42)
        self.assertEqual({r['name'] for r in value['scopes']},set(names))
        self.assertEqual(value['version'],2)
        self.assertTrue(set(names)<=set(value['retained_scope_names']))
        self.assertEqual(summarize(value)['groups']['pressure']['scopes'],2)

    def test_clock_uncertainty_and_nested_intervals_use_union_not_sum_or_nearest_offset(self):
        spans=[dict(begin_us=10,end_us=30),dict(begin_us=20,end_us=40)]
        result=overlap_bounds(spans,[20_000,50_000],[-10_000,20_000])
        self.assertEqual((result['min_ns'],result['max_ns']),(10000,30000))
        self.assertEqual(overlap_bounds([], [1,2],[-3,3])['max_ns'],0)
        # A peak can occur inside, not at either clock-offset endpoint.
        result=overlap_bounds([dict(begin_us=0,end_us=10)],[20_000,30_000],[0,40_000])
        self.assertEqual((result['min_ns'],result['max_ns']),(0,10000))
        for span,gap,offset in (([dict(begin_us=20,end_us=10)],[1,2],[0,1]),
                                 ([],[2,1],[0,1]),([],[1,2],[float('nan'),1])):
            with self.assertRaises(AssertionError):overlap_bounds(span,gap,offset)

    def make(self,path,*,clock=None):
        browser=Mock(); browser.call.return_value=dict(categories=list(CATEGORIES))
        guard=Mock(); native=Mock(side_effect=clock or [100_000,200_000,900_000,1_100_000])
        trace=PokiV8Trace(browser,path,SESSION,42,guard,native)
        return trace,browser,guard

    def test_trace_is_bounded_opt_in_sanitized_and_clock_bound_before_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'scopes.json'
            trace,browser,guard=self.make(path)
            trace.start()
            config=next(c.args[1] for c in browser.call.call_args_list if c.args[0]=='Tracing.start')
            self.assertEqual(config['traceConfig']['includedCategories'],list(CATEGORIES))
            self.assertEqual(config['traceConfig']['traceBufferSizeInKb'],2048)
            self.assertTrue(config['traceConfig']['enableArgumentFilter'])
            self.assertFalse(config['traceConfig']['enableSampling'])
            self.assertFalse(config['traceConfig']['enableSystrace'])
            with patch('poki_v8_trace.read_trace_stream',return_value=self.raw([self.event()])) as read:
                receipt=trace.finish()
            read.assert_called_once_with(browser,limit=8*1024*1024)
            stored=json.loads(path.read_text()); self.assertEqual(stored['native_offset_bounds_ns'],[0,100_000])
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertFalse(receipt['raw_retained']); self.assertFalse(receipt['performance_accepted'])
            browser.close.assert_called_once(); self.assertEqual(guard.call_count,4)
            trace.close(); browser.close.assert_called_once()

    def test_identity_clock_stream_and_deadline_failures_cannot_publish_evidence(self):
        for failure in ('identity','clock','stream','deadline'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/'scopes.json'
                clock=[1,2,3,4] if failure=='clock' else None
                trace,browser,guard=self.make(path,clock=clock)
                trace.start()
                if failure=='identity':guard.side_effect=RuntimeError('stale')
                stream=Mock(return_value=self.raw())
                if failure=='stream':stream.side_effect=RuntimeError('data loss')
                monotonic=Mock(return_value=trace.started+31 if failure=='deadline' else trace.started+20)
                with patch('poki_v8_trace.read_trace_stream',stream),patch('poki_v8_trace.time.monotonic',monotonic):
                    with self.assertRaises((RuntimeError,AssertionError)):trace.finish()
                self.assertFalse(path.exists()); browser.close.assert_called_once()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'existing'; path.write_text('original')
            with self.assertRaises(AssertionError):self.make(path)
            self.assertEqual(path.read_text(),'original')


if __name__=='__main__':unittest.main()
