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
"""Explicit short V8 attribution; sanitized scopes, never FPS acceptance."""
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time

from memory_trace import read_trace_stream

CATEGORIES = ('v8', 'disabled-by-default-v8.compile')
GC = frozenset(('V8.GCScavenger', 'V8.GCMinorMS', 'V8.GCFinalizeMCReduceMemory',
    'V8.GCFinalizeMCMeasureMemory', 'V8.GCFinalizeMC', 'V8.GCCompactor',
    'MinorGC', 'MajorGC', 'V8.GCIncrementalMarking', 'V8.GCIncrementalMarkingStart'))
PRESSURE = frozenset(('V8.CheckMemoryPressure', 'V8.MemoryPressureNotification'))
COMPILE = frozenset(('V8.Compile', 'V8.CompileEval', 'V8.CompileCode', 'V8.CompileCodeBackground',
    'V8.CompileDeserialize', 'V8.OptimizeNonConcurrent', 'V8.OptimizeConcurrentPrepare',
    'V8.OptimizeCode', 'V8.OptimizeConcurrentDispose', 'V8.OptimizeConcurrentFinalize',
    'V8.MaglevPrepare', 'V8.MaglevConcurrentPrepare', 'V8.MaglevTask',
    'V8.FinalizeBackgroundCompileTask', 'V8.CollectSourcePositions'))


def number(value, low=0):
    assert type(value) in (int, float) and math.isfinite(value) and value >= low
    return value


def union_us(spans):
    merged = []
    for begin, end in sorted(spans):
        assert number(begin) <= number(end)
        if merged and begin <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], end)
        else: merged.append([begin, end])
    return sum(end-begin for begin, end in merged)


def sanitize(raw, session, renderer_pid):
    assert type(raw) is bytes and len(raw) <= 8*1024*1024
    assert re.fullmatch('[0-9a-f]{32}', session)
    assert type(renderer_pid) is int and renderer_pid > 1
    value = json.loads(raw)
    assert type(value) is dict and type(value.get('traceEvents')) is list
    assert len(value['traceEvents']) <= 100000
    markers = {}; scopes = []; stacks = {}; unmatched = 0; discarded = 0
    for event in value['traceEvents']:
        assert type(event) is dict
        marker = event.get('args', {}).get('sync_id') if type(event.get('args')) is dict else None
        labels = {'pen-v8-'+session+'-'+label: label for label in ('begin', 'end')}
        if event.get('name') == 'clock_sync' and marker in labels:
            label = labels[marker]
            assert label not in markers, 'Duplicate V8 clock marker'
            markers[label] = number(event['ts'])
            continue
        if event.get('pid') != renderer_pid:
            discarded += 1; continue
        phase = event.get('ph')
        if phase not in ('B', 'E', 'X'):
            discarded += 1; continue
        pid, tid = event['pid'], event.get('tid')
        assert type(pid) is int and type(tid) is int and pid > 1 and tid > 0
        stamp = number(event.get('ts')); key = (pid, tid)
        name = event.get('name')
        categories = event.get('cat', '')
        assert type(categories) is str
        allowed = type(name) is str and name in GC | COMPILE | PRESSURE and bool(set(categories.split(',')) & set(CATEGORIES))
        if phase == 'B':
            stack = stacks.setdefault(key, []); assert len(stack) < 512
            stack.append((name if allowed else None, stamp))
            if not allowed: discarded += 1
        elif phase == 'E':
            stack = stacks.setdefault(key, [])
            if not stack:
                unmatched += 1; continue
            opened, start = stack.pop(); assert start <= stamp
            if opened is not None and name:
                assert name == opened, 'Mismatched V8 begin/end scope'
            if opened is not None:
                scopes.append(dict(name=opened, pid=pid, tid=tid, begin_us=start, end_us=stamp))
        elif allowed:
            duration = number(event.get('dur'))
            scopes.append(dict(name=name, pid=pid, tid=tid, begin_us=stamp, end_us=stamp+duration))
        else: discarded += 1
    unmatched += sum(len(stack) for stack in stacks.values())
    assert set(markers) == {'begin', 'end'} and markers['begin'] < markers['end'], 'Missing ordered V8 clock markers'
    # Keep only complete scopes within the explicit marker window. Partial
    # boundary scopes stay counted as unknown, never as a zero-duration GC.
    contained = [row for row in scopes if markers['begin'] <= row['begin_us'] <= row['end_us'] <= markers['end']]
    assert len(contained) <= 50000
    return dict(version=2, session=session, renderer_pid=renderer_pid, markers_us=markers,
        retained_scope_names=sorted(GC | COMPILE | PRESSURE),
        scopes=sorted(contained, key=lambda r: (r['begin_us'], r['tid'], r['end_us'])),
        unmatched_boundary_events=unmatched, boundary_scopes_excluded=len(scopes)-len(contained),
        discarded_events=discarded, raw_bytes=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest(),
        args_retained=False, raw_retained=False, performance_accepted=False)


def summarize(value):
    groups = {}
    for label, names in (('gc', GC), ('compile', COMPILE), ('pressure', PRESSURE)):
        selected = [row for row in value['scopes'] if row['name'] in names]
        by_thread = {}
        for tid in sorted({row['tid'] for row in selected}):
            rows = [row for row in selected if row['tid'] == tid]
            by_thread[str(tid)] = dict(scopes=len(rows),
                wall_union_ms=union_us([(r['begin_us'], r['end_us']) for r in rows])/1000,
                largest_scope_ms=max((r['end_us']-r['begin_us'] for r in rows), default=0)/1000,
                by_name=dict(Counter(r['name'] for r in rows)))
        groups[label] = dict(scopes=len(selected), by_thread=by_thread)
    return dict(groups=groups, limits=[
        'Whitelisted complete V8 scopes only; absent events are not proof that no related work occurred.',
        'Nested scopes are unioned per thread. GC/compile groups and parallel thread wall times are not additive CPU time.',
        'Timing diagnostics can perturb compilation/GC and are excluded from performance acceptance.'])


def overlap_bounds(scopes, gap_ns, offset_ns):
    """Exact min/max union overlap under one bounded constant clock offset."""
    assert len(gap_ns) == len(offset_ns) == 2
    begin, end = gap_ns; low, high = offset_ns
    assert number(begin) < number(end) and number(low, -float('inf')) <= number(high, -float('inf'))
    spans = sorted((number(r['begin_us'])*1000, number(r['end_us'])*1000) for r in scopes)
    merged = []
    for a, b in spans:
        assert a <= b
        if merged and a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a,b])
    # The overlap of a translated interval union changes slope only when one
    # of its edges crosses a gap edge. Do not add independent per-scope bounds.
    points = {low,high}
    for a,b in merged:
        points.update(v for v in (begin-a,begin-b,end-a,end-b) if low <= v <= high)
    values = [sum(max(0,min(end,b+v)-max(begin,a+v)) for a,b in merged) for v in points]
    return dict(min_ns=min(values),max_ns=max(values),clock_offset_ns=[low,high])


class PokiV8Trace:
    def __init__(self, browser, path, session, renderer_pid, guard, native_clock):
        self.browser = browser; self.path = Path(path); self.session = session
        self.renderer_pid = renderer_pid; self.guard = guard; self.native_clock = native_clock
        self.active = False; self.closed = False; self.receipt = None
        self.brackets = {}; self.started = None
        try:
            assert self.path.parent.is_dir() and not self.path.exists() and not self.path.is_symlink()
            assert re.fullmatch('[0-9a-f]{32}', session)
            assert type(renderer_pid) is int and renderer_pid > 1
            guard()
            categories = browser.call('Tracing.getCategories')['categories']
            assert type(categories) is list and set(CATEGORIES) <= set(categories)
        except BaseException:
            browser.close(); self.closed = True; raise

    def marker(self, label):
        before = self.native_clock()
        assert type(before) is int and before > 0
        self.browser.call('Tracing.recordClockSyncMarker', {'syncId':'pen-v8-'+self.session+'-'+label})
        after = self.native_clock()
        assert type(after) is int and before <= after
        self.brackets[label] = [before, after]

    def start(self):
        assert not self.closed and not self.active and self.started is None
        self.guard()
        self.browser.call('Tracing.start', {
            'transferMode':'ReturnAsStream', 'streamFormat':'json',
            'traceConfig':{'recordMode':'recordUntilFull', 'traceBufferSizeInKb':2048,
                'enableSampling':False, 'enableSystrace':False, 'enableArgumentFilter':True,
                'includedCategories':list(CATEGORIES), 'excludedCategories':['*']}})
        self.active = True; self.started = time.monotonic()
        try: self.marker('begin')
        except BaseException:
            self.close(); raise

    def finish(self):
        assert self.active and not self.closed and self.receipt is None
        try:
            assert 0 <= time.monotonic()-self.started <= 30, 'V8 trace missed its short stop budget'
            self.guard(); self.marker('end')
            data = read_trace_stream(self.browser, limit=8*1024*1024)
            self.active = False
            self.guard()
            value = sanitize(data, self.session, self.renderer_pid)
            # Marker timing brackets establish rather than assume the JSON
            # timestamp origin. Require the same constant offset at both ends.
            low = max(self.brackets[k][0]-value['markers_us'][k]*1000 for k in ('begin','end'))
            high = min(self.brackets[k][1]-value['markers_us'][k]*1000 for k in ('begin','end'))
            assert low <= high, 'V8 and native clocks cannot be consistently aligned'
            value.update(native_marker_brackets=self.brackets, native_offset_bounds_ns=[low,high])
            encoded = (json.dumps(value, separators=(',',':'))+'\n').encode()
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd,'wb') as stream: stream.write(encoded)
            self.receipt = dict(file=self.path.name, sha256=hashlib.sha256(encoded).hexdigest(),
                bytes=len(encoded), summary=summarize(value), raw_retained=False,
                native_offset_uncertainty_ns=high-low, performance_accepted=False)
            return self.receipt
        finally: self.close()

    def close(self):
        if self.closed: return
        try:
            if self.active:
                try: read_trace_stream(self.browser, limit=0)
                except Exception: pass
        finally:
            self.active = False; self.closed = True; self.browser.close()
