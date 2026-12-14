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
"""Join explicit display IDs to verified native presentation records."""
from native_frame_trace import distribution

POST='STEP_BACKEND_SEND_BUFFER_POST_SUBMIT'
FINISH='STEP_BACKEND_FINISH_BUFFER_SWAP'
SCROLL_TYPES={'FIRST_GESTURE_SCROLL_UPDATE','GESTURE_SCROLL_UPDATE','INERTIAL_GESTURE_SCROLL_UPDATE'}


def join_display_presentations(graphics,records):
    displays={}
    for event in graphics:
        if event.get('display') is None:continue
        frame=displays.setdefault(str(event['display']),{})
        assert event['step'] not in frame,'Duplicate graphics pipeline step'
        assert type(event['ts']) is int and event['ts']>0
        frame[event['step']]=event['ts']
        if event.get('backend') is not None:
            backend=event['backend'];assert type(backend) is int and backend>=0
            assert frame.get('backend',backend)==backend
            frame['backend']=backend
    completed={}
    for identity,frame in displays.items():
        if not {POST,FINISH,'backend'}<=frame.keys():continue
        assert frame[POST]<=frame[FINISH]
        assert frame['backend'] not in completed,'More than one output uses the same backend ID'
        completed[frame['backend']]={**frame,'display':identity}
    fresh=[];seen=set()
    for row in records:
        if not row['client_serial'] or row['client_serial'] in seen:continue
        assert type(row['client_serial']) is int and type(row['client_ns']) is int and type(row['atomic_done_ns']) is int
        assert 0<row['client_ns']<=row['atomic_done_ns']
        seen.add(row['client_serial']);fresh.append(row)
    assert fresh and completed,'No complete source/native pipeline'
    first=fresh[0]
    candidates={backend-first['client_serial'] for backend,frame in completed.items()
        if frame[POST]<=first['client_ns']<=frame[FINISH]}
    offsets=[]
    for offset in candidates:
        if all(row['client_serial']+offset in completed and
            completed[row['client_serial']+offset][POST]<=row['client_ns']<=completed[row['client_serial']+offset][FINISH]
            for row in fresh):offsets.append(offset)
    assert len(offsets)==1,'Native/backend serial relation is missing or ambiguous'
    offset=offsets[0];native={}
    for row in fresh:
        identity=completed[row['client_serial']+offset]['display']
        assert identity not in native
        native[identity]=row
    return native,offset


def join_input_presentations(graphics,records,inputs):
    native,offset=join_display_presentations(graphics,records)
    counts={};latencies={};matches=[];event_ids=set()
    for event in inputs:
        kind=event['type']
        if kind not in SCROLL_TYPES:continue
        assert type(event['id']) is int and event['id']>=0
        assert event['id'] not in event_ids,'Duplicate EventLatency slice'
        event_ids.add(event['id'])
        assert type(event['ts']) is int and event['ts']>0
        group=counts.setdefault(kind,{'total':0,'no_display_id':0,'outside_native_trace':0,'matched':0})
        group['total']+=1
        if event.get('display') is None:group['no_display_id']+=1;continue
        identity=str(event['display'])
        if identity not in native:group['outside_native_trace']+=1;continue
        frame=native[identity]
        assert event['ts']<=frame['atomic_done_ns'],'Input timestamp is later than its presentation'
        delay=(frame['atomic_done_ns']-event['ts'])/1e6
        latencies.setdefault(kind,[]).append(delay);group['matched']+=1
        matches.append({'event_slice':event['id'],'type':kind,'display_id':identity,
            'generated_ns':event['ts'],'native_serial':frame['serial'],'kms_ns':frame['atomic_done_ns'],
            'generated_to_kms_ms':delay})
    assert counts.get('FIRST_GESTURE_SCROLL_UPDATE',{}).get('matched',0)>=6,'Insufficient actual scroll/presentation links'
    return {'native_frames':len(native),'serial_offset':offset,'coverage':counts,
        'generated_to_kms':{kind:distribution(values) for kind,values in latencies.items()},'matches':matches,
        'limits':['Generation is Chromium input timing, not proof of a hardware interrupt timestamp.',
            'Display IDs join input/frame flows; a unique constant backend/native serial relation is verified.',
            'Unlinked/coalesced/terminated events are reported, not assigned fabricated presentation times.',
            'KMS completion is not physical per-pixel/camera evidence; this is an instrumented sample.']}
