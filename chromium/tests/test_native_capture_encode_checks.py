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
"""Reject CPU fallback and stale loader-only evidence in GPU capture trials."""
import copy
import ast
import json
from pathlib import Path
import shlex
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from native_capture_encode_checks import check_capture_gpu,validate_encoder_colors,capture_soak_metrics,run_capture_rtc_soak,capture_release_evidence,validate_capture_release,capture_renderer_memory


class CaptureGpuChecksTests(unittest.TestCase):
    def test_actual_collection_hook_requires_completed_source_and_always_closes_sampling(self):
        path=Path(__file__).with_name('native_capture_encode_checks.py');tree=ast.parse(path.read_text())
        node=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='sample_native_released')
        for allow,state,physical_idle in ((False,{},False),(True,dict(phase='live',sourceEnded=True,liveTracks=0),True),
                (True,dict(phase='completed',sourceEnded=False,liveTracks=0),True),
                (True,dict(phase='completed',sourceEnded=True,liveTracks=1),True),
                (True,dict(phase='completed',sourceEnded=True,liveTracks=0),False),
                (True,dict(phase='completed',sourceEnded=True,liveTracks=0),True)):
            native=Mock();client=object();reader=Mock(return_value={'counter-only':True})
            def collect(read,idle):
                assert idle() is True,'Not a stopped source'
                self.assertEqual(read(),reader.return_value)
            native.collect_stopped.side_effect=collect
            env=dict(native_samples=native,client=client,read=lambda:state,shell=object(),profile=object(),
                capture_renderer_memory=reader)
            exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),env)
            good=state==dict(phase='completed',sourceEnded=True,liveTracks=0) and physical_idle
            with patch('native_capture_frame_checks.capture_sources_idle',return_value=physical_idle):
                if allow and not good:
                    with self.assertRaises(AssertionError):env['sample_native_released'](allow)
                else:env['sample_native_released'](allow)
            native.snapshot.assert_called_once_with('released');native.close.assert_called_once_with()
            if not allow:native.collect_stopped.assert_not_called()
            if allow and good:reader.assert_called_once_with(client)
            else:reader.assert_not_called()

    def test_actual_collection_argument_gate_rejects_ordinary_or_long_runs(self):
        path=Path(__file__).with_name('miniapp_session_trial.py');tree=ast.parse(path.read_text())
        node=next(node for node in tree.body if isinstance(node,ast.Assert) and
            ast.unparse(node.test).startswith('not args.capture_rtc_gc_diagnostic'))
        code=compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec')
        good=dict(capture_rtc_gc_diagnostic=True,capture_rtc_native_sampling=True,
            capture_rtc_release_checks=True,capture_rtc_soak_seconds=60)
        exec(code,dict(args=SimpleNamespace(**good)))
        for changes in ({'capture_rtc_native_sampling':False},{'capture_rtc_release_checks':False},
                {'capture_rtc_soak_seconds':0},{'capture_rtc_soak_seconds':900}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                exec(code,dict(args=SimpleNamespace(**{**good,**changes})))

    def test_actual_high_heap_hook_is_opt_in_and_uses_counter_only_reader(self):
        path=Path(__file__).with_name('native_capture_encode_checks.py');tree=ast.parse(path.read_text())
        node=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='allocator_observation')
        native=Mock();native.receipt={'points':{'warm':dict(native_samples=1,weighted_native_bytes=65536)}}
        client=object();reader=Mock(return_value={'heap_bytes':{'embedderHeapUsedSize':7}})
        env=dict(allocator_trace=None,native_samples=native,client=client,capture_renderer_memory=reader)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),env)
        sample=dict(at=15);env['allocator_observation'](sample)
        observed,read=native.observe_heap.call_args.args
        self.assertIs(observed,sample);reader.assert_not_called()
        self.assertEqual(read(),reader.return_value);reader.assert_called_once_with(client)
        native.snapshot.assert_not_called()
        env['native_samples']=None;env['allocator_observation'](sample)
        self.assertEqual(native.observe_heap.call_count,1)

    def test_actual_native_warm_hook_rejects_empty_instrumentation_without_waiting_for_end(self):
        path=Path(__file__).with_name('native_capture_encode_checks.py');tree=ast.parse(path.read_text())
        node=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='allocator_observation')
        native=Mock();native.receipt={'points':{}}
        def empty(label):native.receipt['points'][label]=dict(native_samples=0,weighted_native_bytes=0)
        native.snapshot.side_effect=empty
        env=dict(allocator_trace=None,native_samples=native)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),env)
        env['allocator_observation'](dict(at=9));native.snapshot.assert_not_called()
        with self.assertRaisesRegex(AssertionError,'No live native allocation evidence'):
            env['allocator_observation'](dict(at=10))
        self.assertEqual(native.receipt['points']['warm']['native_samples'],0)
        native.receipt['points'].clear()
        native.snapshot.side_effect=lambda label:native.receipt['points'].update({label:dict(native_samples=1,weighted_native_bytes=65536)})
        env['allocator_observation'](dict(at=10));env['allocator_observation'](dict(at=15))
        self.assertEqual(native.snapshot.call_count,2)

    def test_actual_native_sampler_stops_before_reload_and_on_snapshot_failure(self):
        path=Path(__file__).with_name('native_capture_encode_checks.py');tree=ast.parse(path.read_text())
        owner=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='run_capture_encode_checks')
        nodes=[node for node in owner.body if isinstance(node,ast.FunctionDef) and node.name in ('released','sample_native_released')]
        events=[];native=Mock();native.close.side_effect=lambda:events.append('stop-sampling')
        client=Mock();client.call.side_effect=lambda *a:events.append('reload')
        env=dict(native_samples=native,client=client,read=lambda:dict(phase='idle'),
            wait=lambda check,label:check(),resource_sampler=Mock(),shell=Mock(),profile=object(),
            capture_release_evidence=lambda sampler,idle:events.append('source-idle'))
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),env)
        with patch('native_capture_frame_checks.capture_sources_idle',return_value=True):env['released']()
        self.assertEqual(events,['stop-sampling','reload','source-idle'])
        client.call.reset_mock();native.close.side_effect=RuntimeError('owned stop unavailable')
        with self.assertRaises(RuntimeError):env['released']()
        client.call.assert_not_called()
        events.clear();native.close.side_effect=lambda:events.append('stop-sampling')
        native.snapshot.side_effect=ValueError('profile failed')
        with self.assertRaises(ValueError):env['sample_native_released']()
        self.assertEqual(events,['stop-sampling'])

    def test_heap_diagnostic_reads_only_complete_finite_counters_without_gc_or_page_execution(self):
        heap=dict(usedSize=100,totalSize=200,embedderHeapUsedSize=300,backingStorageSize=400)
        dom=dict(documents=1,nodes=20,jsEventListeners=2)
        client=Mock();client.call.side_effect=[heap,dom]
        result=capture_renderer_memory(client)
        self.assertEqual(result['heap_bytes'],heap);self.assertEqual(result['dom'],dom)
        self.assertEqual([call.args for call in client.call.call_args_list],
            [('Runtime.getHeapUsage',),('Memory.getDOMCounters',)])
        for field,value in [('usedSize',201),('usedSize',float('nan')),('totalSize',True),
                ('embedderHeapUsedSize',-1),('backingStorageSize',None)]:
            bad=dict(heap);bad[field]=value;client.call.side_effect=[bad,dom]
            with self.subTest(field=field,value=value),self.assertRaises(AssertionError):capture_renderer_memory(client)
        for changed in [dict(nodes=-1),dict(documents=False),dict(jsEventListeners='1')]:
            client.call.side_effect=[heap,dict(dom,**changed)]
            with self.subTest(changed=changed),self.assertRaises(AssertionError):capture_renderer_memory(client)

    def test_actual_heap_sampler_keeps_process_binding_and_is_opt_in(self):
        path=Path(__file__).with_name('native_capture_encode_checks.py')
        tree=ast.parse(path.read_text())
        owner=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='run_capture_encode_checks')
        block=next(node for node in owner.body if isinstance(node,ast.If) and ast.unparse(node.test)=='heap_checks')
        code=compile(ast.Module(body=[block],type_ignores=[]),str(path),'exec')
        for enabled in (False,True):
            sample=dict(processes={'41':dict(role='renderer',birth='77')})
            original=Mock(return_value=sample);read=Mock(return_value=dict(heap_bytes={},dom={}))
            env=dict(heap_checks=enabled,resource_sampler=original,client=object(),result={},capture_renderer_memory=read)
            exec(code,env);actual=env['resource_sampler']()
            self.assertIs(actual,sample);original.assert_called_once_with()
            self.assertEqual(read.call_count,int(enabled))
            if enabled:
                self.assertTrue(env['result']['heap_diagnostics'])
                self.assertEqual((actual['renderer_memory']['pid'],actual['renderer_memory']['birth']),('41','77'))
                sample['processes']['42']=dict(role='renderer',birth='78')
                with self.assertRaisesRegex(AssertionError,'single-renderer'):env['resource_sampler']()
                self.assertEqual(read.call_count,1)
            else:self.assertNotIn('renderer_memory',sample)

    def test_release_evidence_requires_closed_physical_sources_and_real_detail_schema(self):
        snapshot=dict(version=2,pid=127,birth='99',complete=True,atomic=False,fd_count=80,named_dma_buf_fds=0,
            mpp_fds=0,retries=0,duration_ns=1000,consistent_passes=2,dma_objects=[])
        value=dict(gpu=dict(pid='127',birth='99',dma_object_snapshot=snapshot))
        samples=capture_release_evidence(lambda:value,lambda:True,sleep=lambda seconds:None)
        self.assertEqual(len(samples),3)
        with self.assertRaisesRegex(AssertionError,'still active'):
            capture_release_evidence(lambda:value,lambda:False)
        value=copy.deepcopy(value);value['gpu']['dma_object_snapshot']['complete']=False
        with self.assertRaises(AssertionError):capture_release_evidence(lambda:value,lambda:True)
    def soak_samples(self):
        result=[]
        for index in range(13):
            state=dict(phase='live',error='',guardFired=False,sourceEnded=False,trusted=True,liveTracks=2,
                configuration=dict(rtcSoakSeconds=60),connection='connected',remoteConnection='connected',
                outbound=dict(codec='video/H264',encoder='PenMppVideoEncoder',powerEfficient=True,frames=10+50*index,width=640,height=480),
                inbound=dict(codec='video/H264',decoder='ExternalDecoder (PenMppVideoDecoder)',frames=10+50*index,width=640,height=480),
                frame=dict(width=640,height=480),decodedFrames=10+50*index,decodedAudioFrames=4800+240000*index,
                audioInbound=dict(codec='audio/opus',packets=10+100*index),sent=9+index,received=9+index,echoed=9+index)
            processes={str(123+i):dict(role=role,birth='99') for i,role in enumerate(('browser','renderer','weston','supervisor','gpu'))}
            resources=dict(gpu=dict(pid='127',birth='99',descriptor_census='complete',descriptor_method='native-proc-v1',
                fd_count=80,named_dma_buf_fds=8,mpp_fds=2),processes=processes,pss_kb=300000,swap_pss_kb=0,
                system=dict(MemAvailable=300000))
            result.append(dict(at=index*5,state=state,resources=resources))
        return result

    def test_real_soak_validator_requires_native_progress_complete_census_and_fixed_growth_limits(self):
        rows=self.soak_samples();summary=capture_soak_metrics(rows,60)
        self.assertEqual(summary['encoded_fps'],10);self.assertTrue(summary['complete'])
        for fault in ('encoder','decoder','audio-stall','video-stall','heartbeat','restart','census','mpp','headroom','fds','dma','memory','duration','gap'):
            bad=copy.deepcopy(rows);last=bad[-1];s=last['state'];r=last['resources']
            if fault=='encoder':s['outbound']['encoder']='libx264'
            elif fault=='decoder':s['inbound']['decoder']='FFmpeg'
            elif fault=='audio-stall':s['decodedAudioFrames']=bad[-2]['state']['decodedAudioFrames']
            elif fault=='video-stall':s['inbound']['frames']=bad[-2]['state']['inbound']['frames']
            elif fault=='heartbeat':s['echoed']-=1
            elif fault=='restart':r['processes']['124']['birth']='100'
            elif fault=='census':r['gpu']['descriptor_census']='not_requested'
            elif fault=='mpp':r['gpu']['mpp_fds']=0
            elif fault=='headroom':r['system']['MemAvailable']=81919
            elif fault=='fds':r['gpu']['fd_count']=89
            elif fault=='dma':r['gpu']['named_dma_buf_fds']=13
            elif fault=='memory':r['pss_kb']+=32769
            elif fault=='duration':bad=bad[:-1]
            else:last['at']+=11
            with self.subTest(fault=fault),self.assertRaises(AssertionError):capture_soak_metrics(bad,60)

    def test_actual_soak_loop_uses_fresh_heartbeats_and_does_not_complete_a_failed_window(self):
        rows=self.soak_samples();clock=[0];ordinal=[8];index=[-1]
        def ping():
            ordinal[0]+=1;index[0]+=1;return ordinal[0]
        def read():return rows[min(index[0],12)]['state']
        def resources():return rows[min(index[0],12)]['resources']
        def sleep(seconds):clock[0]+=seconds
        result={}
        run_capture_rtc_soak(read,ping,resources,60,result,clock=lambda:clock[0],sleep=sleep)
        self.assertTrue(result['completed']);self.assertEqual(len(result['samples']),13)
        result={};clock[0]=0;index[0]=-1;ordinal[0]=8
        def failed():raise AssertionError('Protective resource stop')
        with self.assertRaisesRegex(AssertionError,'Protective resource stop'):
            run_capture_rtc_soak(read,ping,failed,60,result,clock=lambda:clock[0],sleep=sleep)
        self.assertFalse(result['completed'])
        result={};clock[0]=0;index[0]=-1;ordinal[0]=8
        observed=[]
        def trace_hook(sample):
            observed.append(sample)
            raise RuntimeError('Diagnostic failure, never a completed soak')
        with self.assertRaisesRegex(RuntimeError,'Diagnostic failure'):
            run_capture_rtc_soak(read,ping,resources,60,result,clock=lambda:clock[0],sleep=sleep,on_observation=trace_hook)
        self.assertEqual(len(observed),1);self.assertIs(observed[0],result['samples'][0])
        self.assertFalse(result['completed'])

    def test_v2_keeps_limits_on_sustained_floor_and_requires_an_independent_released_phase(self):
        rows=self.soak_samples()
        rows[8]['resources']['gpu']['fd_count']+=7
        rows[8]['resources']['gpu']['named_dma_buf_fds']+=7
        with self.assertRaises(AssertionError):capture_soak_metrics(rows,60)
        summary=capture_soak_metrics(rows,60,steady_release=True)
        self.assertEqual(summary['growth']['named_dma_buf_fds'],7)
        self.assertEqual(summary['floor_growth']['named_dma_buf_fds'],0)
        for index in (7,9):
            rows[index]['resources']['gpu']['fd_count']+=7
            rows[index]['resources']['gpu']['named_dma_buf_fds']+=7
        with self.assertRaisesRegex(AssertionError,'Sustained active'):capture_soak_metrics(rows,60,steady_release=True)
        base=self.soak_samples()[0]['resources']
        base['gpu']['dma_object_snapshot']=dict(version=2,pid=127,birth='99',complete=True,atomic=False,
            fd_count=80,named_dma_buf_fds=1,mpp_fds=2,retries=0,duration_ns=1000,consistent_passes=2,
            dma_objects=[dict(fd=9,device='8',inode='100',bytes=4096)])
        before=[copy.deepcopy(base) for _ in range(3)];after=copy.deepcopy(before)
        self.assertTrue(validate_capture_release(before,after)['verified'])
        for fault in ('export','fds','dma','memory','mpp','identity','partial'):
            bad=copy.deepcopy(after);gpu=bad[-1]['gpu']
            if fault=='export':gpu['dma_object_snapshot']['dma_objects'][0]['inode']='101'
            elif fault=='fds':gpu['fd_count']+=9
            elif fault=='dma':gpu['named_dma_buf_fds']+=5
            elif fault=='memory':bad[-1]['pss_kb']+=32769
            elif fault=='mpp':gpu['mpp_fds']+=1
            elif fault=='identity':bad[-1]['processes']['124']['birth']='100'
            else:gpu['dma_object_snapshot']['complete']=False
            with self.subTest(fault=fault),self.assertRaises(AssertionError):validate_capture_release(before,bad)
    def test_encoded_color_oracle_rejects_swaps_matrix_errors_and_missing_frames(self):
        for format,values in (('BGRX',([226,66,16],[28,196,48],[23,72,226])),
                              ('NV12',([100,90,200],[145,80,60],[80,200,100]))):
            frames=[dict(index=i,format=format,chroma=[dict(x=x,y=72,observed=list(v))
                for x,v in zip((72,136,200),values)]) for i in range(24)]
            self.assertEqual(validate_encoder_colors(dict(colorSamples=frames))['max_error'],0)
            for kind in ('swapped','matrix','missing','duplicate','position','nan'):
                changed=copy.deepcopy(frames)
                if kind=='swapped':changed[0]['chroma'][0]['observed'].reverse()
                elif kind=='matrix':changed[0]['chroma'][1]['observed'][1]+=28
                elif kind=='missing':changed.pop()
                elif kind=='duplicate':changed[-1]['index']=0
                elif kind=='position':changed[0]['chroma'][0]['x']+=1
                else:changed[0]['chroma'][0]['observed'][0]=float('nan')
                with self.subTest(format=format,kind=kind),self.assertRaises(AssertionError):
                    validate_encoder_colors(dict(colorSamples=changed))

    def source_block(self):
        path=Path(__file__).with_name('miniapp_session_trial.py')
        tree=ast.parse(path.read_text())
        return path,tree

    def test_actual_soak_preflight_binds_device_and_both_session_and_fixture_deadlines(self):
        path,tree=self.source_block()
        rule=next(n for n in tree.body if isinstance(n,ast.Assert) and isinstance(n.msg,ast.Constant)
            and 'Capture RTC soak requires the isolated' in str(n.msg.value))
        deadline=next(n for n in tree.body if isinstance(n,ast.Assert) and isinstance(n.msg,ast.Constant)
            and 'explicitly sufficient session deadline' in str(n.msg.value))
        call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='DevicePrivacyFixture')
        fixture=next(keyword.value for keyword in call.keywords if keyword.arg=='deadline_seconds')
        flags=dict(capture_rtc_soak_seconds=900,capture_encode_actions=True,capture_hw_encoder_actions=True,
            capture_gpu_actions=True,capture_device_profile='y07',capture_source='system')
        for seconds in (0,60,900):
            args=SimpleNamespace(**dict(flags,capture_rtc_soak_seconds=seconds))
            exec(compile(ast.Module(body=[rule,deadline],type_ignores=[]),str(path),'exec'),
                dict(args=args,receipt=dict(diagnostic_timeout_seconds=1800)))
            self.assertEqual(eval(compile(ast.Expression(fixture),str(path),'eval'),dict(args=args)),1800 if seconds else 600)
        for changes in ({'capture_hw_encoder_actions':False},{'capture_gpu_actions':False},
                {'capture_device_profile':'meb'},{'capture_source':'diagnostic'}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                exec(compile(ast.Module(body=[rule],type_ignores=[]),str(path),'exec'),dict(args=SimpleNamespace(**dict(flags,**changes))))
        with self.assertRaisesRegex(AssertionError,'explicitly sufficient'):
            exec(compile(ast.Module(body=[deadline],type_ignores=[]),str(path),'exec'),
                dict(args=SimpleNamespace(**flags),receipt=dict(diagnostic_timeout_seconds=600)))

    def test_actual_gpu_capture_admission_is_explicit_and_profile_bounded(self):
        path,tree=self.source_block()
        rule=next(n for n in tree.body if isinstance(n,ast.Assert) and isinstance(n.msg,ast.Constant)
            and 'Capture GPU needs hardware encoding' in str(n.msg.value))
        args=dict(capture_gpu_actions=True,gpu_actions=False,capture_hw_encoder_actions=False,
            capture_av_actions=True,capture_encode_actions=False,capture_frame_actions=False,
            capture_device_profile='y07',capture_source='system')
        code=compile(ast.Module(body=[rule],type_ignores=[]),str(path),'exec')
        exec(code,{'args':SimpleNamespace(**args)})
        exec(code,{'args':SimpleNamespace(**{**args,'capture_encode_actions':True,'capture_hw_encoder_actions':True})})
        for changes in ({'capture_source':'diagnostic'},{'capture_device_profile':'meb'},
                {'capture_frame_actions':True},{'capture_encode_actions':True},{'gpu_actions':True},
                {'capture_av_actions':False}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                exec(code,{'args':SimpleNamespace(**{**args,**changes})})

    def test_actual_capture_dispatch_brackets_lifecycle_and_encoder_with_real_gpu_checks(self):
        path,tree=self.source_block()
        block=next(n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test)=='args.capture_av_actions'
            and any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='run_capture_av_checks' for c in ast.walk(n)))
        code=compile(ast.Module(body=[block],type_ignores=[]),str(path),'exec')
        for encoder in (False,True):
            events=[];evidence={}
            namespace=dict(args=SimpleNamespace(capture_av_actions=True,capture_gpu_actions=True,capture_frame_actions=False,
                capture_encode_actions=encoder,capture_hw_encoder_actions=encoder,
                capture_auto_finalize_actions=False,capture_paused_finalize_actions=False,serial='fixture',capture_rtc_soak_seconds=0,
                capture_rtc_object_checks=False,capture_rtc_release_checks=False,capture_rtc_heap_checks=False,
                capture_rtc_allocator_trace=False,capture_rtc_native_sampling=False,capture_rtc_gpu_loss_actions=False,
                capture_rtc_gc_diagnostic=False),
                shell=lambda cmd:'gpu',q=shlex.quote,WORK='/owned/work',PKG='/owned/package',sys=sys,Path=Path,
                subprocess=subprocess,json=json,__file__=str(path),evidence=evidence,
                session='fixture',capture_profile=object(),inject=Mock())
            def checked(*args):events.append('gpu');return {'explicit-mock-boundary':True}
            with patch('native_capture_encode_checks.check_capture_gpu',side_effect=checked), \
                 patch('native_capture_encode_checks.run_capture_encode_checks',side_effect=lambda *a,**kw:events.append('encode')), \
                 patch('native_capture_av_checks.run_capture_av_checks',side_effect=lambda *a,**kw:events.append('lifecycle')), \
                 patch('subprocess.check_output',return_value='{}'):
                exec(code,namespace)
            self.assertEqual(events,['gpu','encode' if encoder else 'lifecycle','gpu'])
            self.assertEqual(len(evidence['capture_gpu_checks']),2)
            namespace['shell']=lambda cmd:'cpu-fallback'
            with patch('native_capture_av_checks.run_capture_av_checks') as lifecycle, \
                 patch('native_capture_encode_checks.run_capture_encode_checks') as encode, \
                 self.assertRaisesRegex(AssertionError,'silently fall back'):
                exec(code,namespace)
            lifecycle.assert_not_called();encode.assert_not_called()

    def run_probe(self, feature='enabled', renderer='ARM Mali-G52', pixels=None, leaked=False):
        scope={'scope':'scoped','processes':[
            {'role':role,'mali_maps':['/gpu/mali/lib/libmali.so.1'] if role in ('gpu','weston') or leaked else []}
            for role in ('browser','renderer','gpu','weston')]}
        probe={'renderer':renderer,'pixels':[64,128,191,255] if pixels is None else pixels,'error':0}
        closed=[]
        class Client:
            def __init__(self,url):self.url=url
            def close(self):closed.append(self.url)
            def call(self,method,params=None):
                if method=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':feature}}}
                return {'result':{'value':copy.deepcopy(probe)}}
        def get_json(url):
            return {'webSocketDebuggerUrl':'browser'} if url.endswith('/version') else [
                {'type':'page','webSocketDebuggerUrl':'page'}]
        try:
            with patch('cdp_client.Client',Client),patch('cdp_client.get_json',get_json):
                return check_capture_gpu('http://127.0.0.1:19381',scope)
        finally:
            if not leaked:self.assertIn('browser',closed)

    def test_real_features_pixels_and_scoped_mappings_required(self):
        self.assertEqual(self.run_probe()['webgl']['pixels'],[64,128,191,255])
        for kwargs in ({'feature':'disabled_software'}, {'renderer':'llvmpipe'},
                       {'pixels':[255,255,255,255]}, {'pixels':[]}, {'leaked':True}):
            with self.subTest(kwargs=kwargs),self.assertRaises((AssertionError,ValueError)):
                self.run_probe(**kwargs)


if __name__=='__main__':unittest.main()
