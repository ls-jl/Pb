#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Calibrate the real reader/processor with typed synthetic Perfetto packets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import analyze_main_frame_trace as reader

SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
PROCESSOR=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3')
PROTO=SOURCE/'third_party/protobuf/python'
GENERATED=SOURCE/'out/dictpen-arm64/gen/third_party/perfetto/protos'
DESCRIPTORS=[GENERATED/'perfetto/trace/trace.descriptor',GENERATED/'third_party/chromium/chrome_track_event.descriptor']
BASE=1_000_000_000
MS=1_000_000
SOURCE_ID=1<<32
SEQUENCE=(1<<32)+2
MAIN_ID=(1<<63)+100


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def schema():
    os.environ['PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION']='python'
    sys.path.insert(0,str(PROTO))
    from google.protobuf import descriptor_pb2,descriptor_pool,message_factory
    import google.protobuf
    assert Path(google.protobuf.__file__).resolve().is_relative_to(PROTO.resolve()),'Use the pinned vendored runtime'
    files={}
    for path in DESCRIPTORS:
        for item in descriptor_pb2.FileDescriptorSet.FromString(path.read_bytes()).file:
            if item.name in files:assert files[item.name].SerializeToString()==item.SerializeToString()
            else:files[item.name]=item
    pool=descriptor_pool.DescriptorPool()
    for item in files.values():pool.Add(item)
    main=pool.FindExtensionByName('perfetto.protos.ChromeTrackEvent.main_frame_pipeline')
    return message_factory.GetMessageClass(pool.FindMessageTypeByName('perfetto.protos.Trace')),main


def fixture(Trace,extension,case):
    trace=Trace()
    packet=trace.packet.add(trusted_packet_sequence_id=1,sequence_flags=1)
    packet.clock_snapshot.primary_trace_clock=3
    for clock in (3,6):packet.clock_snapshot.clocks.add(clock_id=clock,timestamp=BASE)
    process=trace.packet.add().track_descriptor
    process.uuid=11;process.process.pid=1000;process.process.process_name='Renderer'
    thread=trace.packet.add().track_descriptor
    thread.uuid=12;thread.parent_uuid=11
    thread.thread.pid=1000;thread.thread.tid=1001;thread.thread.thread_name='CrRendererMain'
    def event(name,at,kind=3,category='benchmark',fields=None):
        packet=trace.packet.add(timestamp=BASE+at*MS,timestamp_clock_id=3,trusted_packet_sequence_id=1)
        e=packet.track_event;e.type=kind;e.track_uuid=12
        if kind!=2:
            e.name=name;e.categories.append(category)
        for key,value in (fields or {}).items():
            a=e.debug_annotations.add(name=key)
            if type(value) is bool:a.bool_value=value
            else:a.uint_value=value
        return e
    impl=event(reader.IMPL,10,1)
    args=impl.debug_annotations.add(name='args')
    for key,value in (('source_id64',str(SOURCE_ID)),('sequence_number64',str(SEQUENCE))):
        args.dict_entries.add(name=key,string_value=value)
    for key,value in (('frame_time_us',(BASE+9*MS)/1000),('deadline_us',(BASE+26*MS)/1000),('interval_us',17000.0)):
        args.dict_entries.add(name=key,double_value=value)
    send=event(reader.SEND,11).Extensions[extension]
    send.main_frame_id=MAIN_ID;send.step=1
    send.begin_frame_id.source_id=SOURCE_ID;send.begin_frame_id.sequence_number=SEQUENCE
    event('',11,2)
    main=event(reader.MAIN,12,1,fields={'begin_frame_id':SEQUENCE}).Extensions[extension]
    main.main_frame_id=MAIN_ID;main.step=2
    category='disabled-by-default-pen.paint_cache'
    if case not in ('no-controller','category-off'):
        event('Pen.PaintCacheController',13,category=category,fields={'persistent':True,'old_items':8})
    if case not in ('orphan-result','category-off'):
        event('Pen.PaintCacheSearch',14,1,category,{'start_index':0,'list_size':8})
    if case not in ('missing-result','category-off'):
        event('Pen.PaintCacheSearchResult',15,category=category,
            fields={'scan_end':9 if case=='bad-range' else 8 if case=='miss' else 5,
                'found':case!='miss','next_index':2 if case=='miss' else 4})
    if case not in ('orphan-result','category-off'):event('',16,2,category)
    event('',17,2)
    drawn=event(reader.DRAW,18).Extensions[extension]
    drawn.main_frame_id=MAIN_ID;drawn.step=10
    drawn.last_begin_frame_id_during_first_draw.source_id=SOURCE_ID
    drawn.last_begin_frame_id_during_first_draw.sequence_number=SEQUENCE
    return trace.SerializeToString()


def run():
    assert sha(PROCESSOR)==reader.PROCESSOR_SHA
    inputs={str(p):sha(p) for p in [*DESCRIPTORS,PROTO/'google/protobuf/__init__.py',
        Path(reader.__file__),Path(__file__)]}
    Trace,extension=schema();cases=[];baseline=None
    with tempfile.TemporaryDirectory(prefix='pen-cache-proto-') as directory:
        root=Path(directory)
        for case in ('good','miss','category-off','missing-result','orphan-result','no-controller','bad-range'):
            path=root/'fixture.pftrace';path.write_bytes(fixture(Trace,extension,case))
            meta=dict(format='proto',file=path.name,bytes=path.stat().st_size,sha256=sha(path),data_loss=False,
                main_frame_category=True,paint_category=True,paint_recording_category=True,
                input_scrolling_category=True,paint_cache_category=case!='category-off')
            # These are reader preconditions, not claims about a real device.
            receipt=dict(kind='synthetic_processor_calibration',synthetic=True,restored=True,
                outcome='verified-four-direction-native-gpu',modes=[dict(mode='native',performance_checks=[
                    dict(round=0,sampling='edges',samples=[],chromium_pipeline_trace=meta,
                         commit_snapshots=[dict(sampled_ns=BASE+9*MS),dict(sampled_ns=BASE+20*MS)])])])
            source=root/'fixture.json';source.write_text(json.dumps(receipt))
            if case in ('good','miss','category-off'):
                result=reader.analyze(source,PROCESSOR)
                row=result['rounds'][0]
                assert row['frames']==row['drawn']==1 and row['aborted']==0
                assert (row['matches'][0]['source'],row['matches'][0]['seq'],row['matches'][0]['main_id'])==(SOURCE_ID,SEQUENCE,MAIN_ID)
                assert result['performance_accepted'] is False
                cache=row.get('paint_cache')
                if case=='category-off':assert cache is None
                else:
                    assert cache['searches']==1 and cache['hits']==(case=='good')
                    assert cache['display_items_visited']==(5 if case=='good' else 8)
                    assert cache['search_wall']['p95_ms']==2 and cache['cpu_missing']==1 and cache['search_cpu'] is None
                unchanged={k:v for k,v in row.items() if k not in ('paint_cache','trace_sha256')}
                if baseline is None:baseline=unchanged
                else:assert unchanged==baseline,'Cache diagnostics changed existing frame results'
                cases.append(dict(case=case,outcome='parsed-exact-typed-ancestry',cache=cache))
            else:
                try:reader.analyze(source,PROCESSOR)
                except AssertionError as error:
                    expected={'missing-result':'Missing or orphaned cache result','orphan-result':'Ambiguous cache result',
                        'no-controller':'No source-bound cache controller evidence in selected main frames',
                        'bad-range':'Invalid cache scan range'}
                    assert str(error)==expected[case],str(error)
                    cases.append(dict(case=case,outcome='rejected',reason=str(error)))
                else:raise AssertionError('Malformed calibration unexpectedly accepted: '+case)
    assert all(sha(Path(p))==value for p,value in inputs.items())
    return dict(kind='synthetic_cache_trace_processor_calibration',processor_sha256=sha(PROCESSOR),
        inputs=inputs,cases=cases,hardware_accepted=False,performance_accepted=False,
        limits=['Pinned generated descriptors and pure-Python protobuf serialize typed packets, not handwritten wire bytes.',
                'Real production reader/SQL/TraceProcessor are executed; timestamps, process and frames are synthetic.',
                'No device, real Chromium emission, GPU, timing overhead or whole-browser acceptance.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not all(p.is_file() for p in [PROCESSOR,*DESCRIPTORS,PROTO/'google/protobuf/__init__.py']):
        if args.output:raise ValueError('Pinned processor, descriptors and vendored protobuf are required')
        print('SKIP typed cache processor calibration: provide the local SDK; no download')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
        print(json.dumps(result,indent=2))
