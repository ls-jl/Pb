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
"""Bound native contact starts to first-scroll display links, not nearest frames."""
import math
import re
from native_frame_trace import distribution


def _integer(value):
    return type(value) is int and 0 < value < 2**63


def contact_timing(log, injections, dom_rows, stopped_ns):
    assert type(log) is str and 0 < len(log) <= 4*1024**2
    assert type(injections) is list and 1 <= len(injections) <= 64 and _integer(stopped_ns)
    source=[dict(kind=int(k),id=int(i),x=float(x),y=float(y),stamp=int(t)) for k,i,x,y,t in re.findall(
        r'Pen gesture decode type=([13]) id=(\d+) x=([-\d.]+) y=([-\d.]+) source_ms=\d+ source_us=(\d+)',log)]
    wire=[dict(kind=int(k),id=int(i),x=float(x),y=float(y),stamp=int(t),observed=int(o)) for k,i,x,y,t,o in re.findall(
        r'Pen gesture delivery type=([13]) id=(\d+) x=([-\d.]+) y=([-\d.]+) wire_us=(\d+) observed_us=(\d+)',log)]
    assert 0 < len(source) <= 192 and 0 < len(wire) <= 192
    for row in source+wire:
        assert _integer(row['id']) and _integer(row['stamp'])
        assert 'observed' not in row or _integer(row['observed'])
        assert all(math.isfinite(row[k]) and abs(row[k]) <= 100000 for k in ('x','y'))
    assert type(dom_rows) is list and len(dom_rows) <= 2048
    assert not any(r['type']=='touchcancel' for r in dom_rows),'Cancelled contacts are not complete source-to-scroll samples'
    assert sum(r['type'] in ('touchstart','touchend') for r in dom_rows)==2*len(injections)
    contacts=[];previous=0
    for index,injection in enumerate(injections):
        assert type(injection['index']) is int and injection['index']==index
        native=injection['native'];assert native['clock']=='CLOCK_MONOTONIC'
        assert type(native['guarded_swipe_status']) is int and native['guarded_swipe_status']==0
        window=native['window_ns'];assert type(window) is list and len(window)==2
        lower,upper=window
        assert _integer(lower) and _integer(upper) and previous < lower < upper <= stopped_ns
        previous=upper
        rows=[r for r in source if lower//1000 <= r['stamp'] <= upper//1000]
        assert len(rows)==2 and [r['kind'] for r in rows]==[1,3] and rows[0]['id']==rows[1]['id'], \
            'Missing/ambiguous source endpoints in the recorded injector window'
        assert rows[0]['stamp'] < rows[1]['stamp']
        contacts.append(dict(index=index,source_id=rows[0]['id'],source=rows))
    offsets=[];used=set()
    for index,contact in enumerate(contacts):
        lower=contact['source'][0]['stamp']
        upper=contacts[index+1]['source'][0]['stamp'] if index+1<len(contacts) else stopped_ns//1000
        # Disjoint source-contact windows, not nearest-time/coordinate guesses.
        # A delivery crossing the next physical DOWN is deliberately unproved.
        rows=[r for r in wire if lower <= r['observed'] < upper]
        assert len(rows)==2 and [r['kind'] for r in rows]==[1,3] and rows[0]['id']==rows[1]['id'], \
            'Missing/ambiguous delivery endpoints; no nearest contact assignment'
        assert rows[0]['observed'] <= rows[1]['observed'] and rows[0]['stamp'] < rows[1]['stamp']
        assert rows[0]['id'] not in used;used.add(rows[0]['id'])
        shift=[];dom=[]
        for original,delivered in zip(contact['source'],rows):
            assert (original['x'],original['y'])==(delivered['x'],delivered['y'])
            assert original['stamp'] <= delivered['stamp'] <= delivered['observed']
            shift.append(delivered['stamp']-original['stamp'])
            matches=[r for r in dom_rows if r['type']==('touchstart' if delivered['kind']==1 else 'touchend')
                and type(r['id']) is int and r['id']==delivered['id']]
            assert len(matches)==1,'Missing/ambiguous wire-to-DOM contact identity'
            row=matches[0];assert type(row['timestamp']) in (int,float) and math.isfinite(row['timestamp']) and row['timestamp']>0
            offsets.append(delivered['stamp']//1000-row['timestamp']);dom.append(row['timestamp'])
        contact.update(wire_id=rows[0]['id'],wire=rows,dom_timestamps=dom,
            endpoint_shift_us=shift,constant_endpoint_shift=shift[0]==shift[1])
    spread=max(offsets)-min(offsets)
    assert spread <= 1.01,'Unproved native-protocol/DOM clock relation'
    intervals=[(c['wire'][0]['stamp']//1000*1000000,c['wire'][1]['stamp']//1000*1000000) for c in contacts]
    assert all(a[1] < b[0] for a,b in zip(intervals,intervals[1:])), 'Overlapping contacts at Wayland clock precision'
    return dict(contacts=contacts,dom_epoch_spread_ms=spread,
        down_protocol_shift=distribution([c['endpoint_shift_us'][0]/1000 for c in contacts]),
        native_source_down_to_notify=distribution([(c['wire'][0]['observed']-c['source'][0]['stamp'])/1000 for c in contacts]),
        limits=['Observed time is sampled before the native Weston notify call, not Chromium listener dispatch.'])


def first_scroll_timing(contact_report, matches):
    assert type(matches) is list and len(matches) <= 10000
    contacts=contact_report['contacts'];selected=[];unassigned=[];seen=set();owned=set()
    for row in matches:
        if row['type']!='FIRST_GESTURE_SCROLL_UPDATE':continue
        identity=row['event_slice'];assert _integer(identity) and identity not in seen;seen.add(identity)
        generated,kms=row['generated_ns'],row['kms_ns']
        assert _integer(generated) and _integer(kms) and generated <= kms
        candidates=[c for c in contacts if c['wire'][0]['stamp']//1000*1000000 <= generated <= c['wire'][1]['stamp']//1000*1000000]
        if not candidates:unassigned.append(identity);continue
        assert len(candidates)==1 and candidates[0]['index'] not in owned,'Ambiguous/repeated first scroll for a contact'
        contact=candidates[0];owned.add(contact['index'])
        source=contact['source'][0]['stamp']*1000
        assert source <= kms
        selected.append(dict(contact=contact['index'],event_slice=identity,display_id=row['display_id'],
            source_down_ns=source,generated_ns=generated,kms_ns=kms,
            source_down_to_kms_ms=(kms-source)/1e6,generated_to_kms_ms=(kms-generated)/1e6))
    return dict(contacts=len(contacts),matched=len(selected),unassigned_events=unassigned,
        unmatched_contacts=[c['index'] for c in contacts if c['index'] not in owned],matches=selected,
        source_down_to_first_scroll_kms=distribution([r['source_down_to_kms_ms'] for r in selected]) if selected else None,
        limits=['Unique disjoint contact intervals at the recorded millisecond Wayland clock precision, never nearest-frame matching.',
            'Starts at decoded native DOWN: includes down-to-motion, admission, gesture and browser processing.',
            'Does not infer an original MOVE timestamp or subtract endpoint shifts from Chromium events.',
            'Unassigned events/contacts remain unknown; KMS completion is not an optical or hardware-interrupt measurement.'])
