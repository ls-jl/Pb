# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import hashlib
import unittest
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import Mock,patch
from native_performance_checks import summarize_commits,sampling_plan,memory_results,run_performance_checks,SyncExperimentWindow
from native_process_sample import parse_sample, stat_identity
from miniapp_rotation_trial import performance_observation_directory,performance_fixture_inputs


class PerformanceTests(unittest.TestCase):
    def sync_owner(self):
        return dict(session='1'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',
            geometry=(936,236,270),engine_sha256='a'*64,driver_sha256='b'*64,context_generation=1)

    def test_sync_window_requires_one_complete_active_identity_bound_interval(self):
        owner=self.sync_owner();window=SyncExperimentWindow(owner)
        for at in range(60):
            self.assertFalse(window.observe(dict(owner=owner,visible=True,phase='active',at=at)))
        self.assertTrue(window.observe(dict(owner=owner,visible=True,phase='active',at=60)))
        self.assertEqual(window.result(),dict(accepted=True,reason='',samples=61,active_seconds=60))

    def test_sync_window_never_resumes_after_hidden_loading_or_owner_change(self):
        owner=self.sync_owner()
        cases=[dict(visible=False),dict(phase='loading'),dict(phase='finished'),dict(phase='reconnecting'),
            dict(owner=dict(owner,browser_birth='31')),dict(owner=dict(owner,context_generation=2)),
            dict(at=float('nan')),dict(at=10),dict(at=True)]
        for change in cases:
            window=SyncExperimentWindow(owner)
            window.observe(dict(owner=owner,visible=True,phase='active',at=0))
            self.assertFalse(window.observe(dict(dict(owner=owner,visible=True,phase='active',at=1),**change)))
            for at in range(2,100):
                self.assertFalse(window.observe(dict(owner=owner,visible=True,phase='active',at=at)))
            self.assertFalse(window.result()['accepted']);self.assertNotEqual(window.result()['reason'],'')

    def test_sync_window_freezes_nested_owner_geometry(self):
        owner=self.sync_owner();owner['geometry']=list(owner['geometry'])
        window=SyncExperimentWindow(owner)
        owner['geometry'][0]=280
        self.assertFalse(window.observe(dict(owner=owner,visible=True,phase='active',at=0)))
        self.assertEqual(window.result()['reason'],'owner_changed')

    def test_physical_runner_uses_real_gesture_helper_and_only_edge_memory(self):
        for size in ((960,222),(568,1130)):
            with self.subTest(size=size):self.physical_runner(size)

    def test_native_stack_probe_starts_once_only_after_active_and_always_closes(self):
        self.physical_runner((568,1130),stacks=True)

    def test_untraced_physical_runner_samples_active_resources_without_starting_traces(self):
        self.physical_runner((568,1130),untraced=True)

    def test_explicit_native_sampler_calibrates_only_before_the_timed_workload(self):
        self.physical_runner((568,1130),untraced=True,native=True)

    def test_physical_sampling_trace_and_stack_mixes_fail_before_any_client(self):
        for sampling,trace,stacks in (('edges',None,None),('full',lambda _:None,None),('full',None,Mock())):
            with self.subTest(sampling=sampling,trace=bool(trace),stacks=bool(stacks)),\
                patch('cdp_client.Client') as client,patch('cdp_client.get_json') as read:
                with self.assertRaises(AssertionError):
                    run_performance_checks('fixture',None,'/owned',None,{},0,'7','99',sampling=sampling,
                        duration_ms=10000,heavy=True,physical_inject=lambda *_:None,trace_control=trace,
                        accelerated=True,expected_size=(568,1130),stack_sampler=stacks)
                client.assert_not_called();read.assert_not_called()

    def physical_runner(self,size,stacks=False,untraced=False,native=False):
        now=[0.];began=[None];injected=[];samples=[];controls=[]
        probe_calls=[]
        accelerated=stacks or untraced
        config={'kind':'dense-touch','durationMs':10000,'cards':480,'uniqueImages':96,'decodedImages':480,'nodes':2400}
        def phase():return 'ready' if began[0] is None else 'warmup' if now[0]-began[0]<3 else 'active' if now[0]-began[0]<13 else 'finished'
        def probe():
            rows=[]
            for i in range(len(injected)):
                for j,kind in enumerate(('touchstart','touchmove','scroll','touchend')):
                    rows.append(dict(type=kind,id=i,timestamp=100+i*100+j*10,received=104+i*100+j*10,
                        x=size[0]//2,y=100,width=size[0],height=size[1],scrollY=i*20))
            return dict(version=1,overflow=0,invalid=0,active=0,lateStarts=0,starts=len(injected),ends=len(injected),
                cancels=0,maxTouches=1,automaticScrollCalls=0,width=size[0],height=size[1],minY=0,
                maxY=len(injected)*20,scrollY=len(injected)*20,rows=rows,photoSamples=[{'x':10,'y':50}])
        class Client:
            def __init__(self,*_):pass
            def close(self):pass
            def call(self,method,params=None):
                if method=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':'enabled' if accelerated else 'disabled_software'},'auxAttributes':{'glRenderer':'Mali fixture'}}}
                if method=='SystemInfo.getProcessInfo':return {'processInfo':[{'type':'renderer','id':42}]}
                expression=params['expression']
                if expression=='window.startBenchmark()':began[0]=now[0];return {'result':{'value':True}}
                if expression=='window.trustedScrollProbe()':return {'result':{'value':probe()}}
                return {'result':{'value':{'manual':True,'progress':{'phase':phase(),'elapsedMs':max(0,now[0]-(began[0] or 0)-3)*1000},'config':config,
                    'result':{'width':size[0],'height':size[1],'elapsedMs':10010,'workload':config} if phase()=='finished' else None}}}
        def sample(*_,**options):
            samples.append(phase())
            probe_calls.append((phase(),options.get('native_probe')))
            if native:now[0]+=.01
            value={'at':now[0],'pss_kb':100000,'swap_pss_kb':0,'sampling_seconds':.1,
                'system':{'MemAvailable':300000},'processes':{str(i):{'role':r,'birth':'1','ticks':int(now[0]*100)} for i,r in enumerate(('browser','renderer','weston')+(('gpu',) if accelerated else ()))}}
            if options.get('native_probe'):value['native_snapshot']=dict(atomic=False,clock_ticks=100)
            return value
        def inject(*args):injected.append(args);now[0]+=.18
        def stats():
            count=max(0,int((now[0]-(began[0] or 0)-3)*30))
            return {'clock_ticks':100,'commits':count,'sampled_ns':int((now[0]+1)*1e9),'clock_errors':0,
                'commit_total_ns':count*1000,'commit_max_ns':1000,'intervals_ns':[33333333]*min(128,count)}
        def page(url):return [{'type':'page','webSocketDebuggerUrl':'fixture'}] if url.endswith('/json/list') else {'webSocketDebuggerUrl':'fixture'}
        def shell(command):return {'pidof miniapp':'7',"awk '{print $22}' /proc/7/stat":'99',
            "awk '{print $3}' /proc/7/stat":'S',"awk '/^MemAvailable:/ {print $2}' /proc/meminfo":'300000'}[command]
        evidence={}
        class Thread:
            def __init__(self,target,**_):self.target=target
            def start(self):self.target()
            def join(self,**_):pass
            def is_alive(self):return False
        def wait(delay):now[0]+=delay;return False
        stack_calls=[]
        class Sampler:
            def prepare(self,processes):self.assert_processes(processes);self_check('prepare','ready')
            def assert_processes(self,processes):assert processes==[{'type':'renderer','id':42}]
            def start(self):self_check('start','active')
            def finish(self):self_check('finish','finished');return {'intrusive':True}
            def close(self):stack_calls.append('close')
        def self_check(name,wanted):self.assertEqual(phase(),wanted);stack_calls.append(name)
        with patch('cdp_client.Client',Client),patch('cdp_client.get_json',side_effect=page),\
            patch('native_performance_checks.sample_processes',side_effect=sample),\
            patch('native_performance_checks.time.monotonic',side_effect=lambda:now[0]),\
            patch('native_performance_checks.time.sleep',side_effect=lambda seconds:now.__setitem__(0,now[0]+seconds)),\
            patch('native_physical_scroll.threading.Thread',Thread),\
            patch('native_physical_scroll.threading.Event.wait',side_effect=wait),\
            patch('native_performance_checks.subprocess.check_output',return_value='{"scoped":true}'),\
            patch('native_frame_trace.analyze_trace',return_value={'verified':True}):
            run_performance_checks('fixture',shell,'/owned',stats,evidence,0,'7','99',sampling='full' if untraced else 'edges',
                duration_ms=10000,heavy=True,trace_control=None if untraced else lambda op:controls.append(op) or {},physical_inject=inject,expected_size=size,
                accelerated=accelerated,stack_sampler=Sampler() if stacks else None,
                process_sampler='/userdisk/pen-owned/proc-resources' if native else None)
        trial=evidence['performance_checks'][0]
        self.assertEqual(samples[0],'ready');self.assertEqual(samples[-1],'finished')
        if untraced:
            self.assertGreaterEqual(samples.count('active'),10);self.assertTrue(trial['memory'])
            self.assertNotIn('frame_trace',trial);self.assertNotIn('input_gate_summary',trial)
            self.assertFalse(trial['physical_measurement']['tracing'])
            self.assertEqual(trial['physical_measurement']['resource_sampling'],'full')
            self.assertIn('sampling overhead remains',trial['limits'][0])
        else:self.assertEqual(samples,['ready','finished']);self.assertIsNone(trial['memory'])
        self.assertEqual(controls,[] if untraced else ['start','stop','read'])
        if native:
            self.assertEqual(trial['process_sampling_driver'],'native-proc-v1')
            self.assertTrue(trial['sampler_calibration']['identity_matched'])
            self.assertEqual([phase for phase,probe in probe_calls if probe is None],['ready'])
            self.assertTrue(all(probe=='/userdisk/pen-owned/proc-resources' for phase,probe in probe_calls if phase=='active'))
        self.assertEqual(trial['physical_scroll']['result']['gestures'],len(injected))
        self.assertGreaterEqual(len(injected),6)
        self.assertTrue(all(args[0]=='short-swipe' for args in injected))
        points=((480,205),(480,90)) if size==(960,222) else ((284,900),(284,500))
        self.assertEqual(injected[0],('short-swipe',*points))
        self.assertEqual(stack_calls,['prepare','start','finish','close'] if stacks else [])

    def test_failed_stack_cleanup_does_not_mask_original_measurement_error(self):
        stack=Mock();stack.close.side_effect=RuntimeError('cleanup failed');evidence={}
        with patch('cdp_client.Client') as client,patch('cdp_client.get_json',return_value=[{'type':'page','webSocketDebuggerUrl':'fixture'}]):
            with self.assertRaisesRegex(RuntimeError,'measurement failed'):
                run_performance_checks('fixture',None,'/owned',lambda:(_ for _ in ()).throw(RuntimeError('measurement failed')),evidence,0,'7','99',
                    sampling='edges',duration_ms=10000,heavy=True,physical_inject=lambda *_:None,trace_control=lambda _:None,
                    accelerated=True,stack_sampler=stack,expected_size=(568,1130))
        stack.close.assert_called_once();stack.prepare.assert_not_called()
        self.assertIn('native_stack_cleanup_error',evidence['performance_checks'][0])

    def test_unknown_physical_geometry_is_refused_before_client_or_device_access(self):
        with patch('cdp_client.Client') as client,patch('cdp_client.get_json') as read:
            with self.assertRaisesRegex(AssertionError,'measured native SKU'):
                run_performance_checks('fixture',None,'/owned',None,{},0,'7','99',sampling='edges',
                    duration_ms=10000,heavy=True,trace_control=lambda _:None,physical_inject=lambda *_:None,expected_size=(1210,524))
            client.assert_not_called();read.assert_not_called()

    def test_fixture_fingerprints_follow_the_served_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory=Path(root)
            names=('rotation-seat.html','rotation-webgl.js','compare-scroll.html','native-webgl-performance.html')
            for name in names:(directory/name).write_bytes(('fixture:'+name).encode())
            expected={name:hashlib.sha256((directory/name).read_bytes()).hexdigest() for name in names}
            self.assertEqual(performance_fixture_inputs(directory,True),expected)
            self.assertEqual(set(performance_fixture_inputs(directory)),set(names[:3]))
            (directory/names[0]).write_bytes(b'changed served page')
            self.assertNotEqual(performance_fixture_inputs(directory,True)[names[0]],expected[names[0]])
            (directory/names[-1]).unlink()
            with self.assertRaises(FileNotFoundError):performance_fixture_inputs(directory,True)

    def test_rotation_observations_are_exclusive_per_direction(self):
        with tempfile.TemporaryDirectory() as root:
            output=Path(root)
            for mode in ('native','rotate90','rotate180','rotate270'):
                directory=performance_observation_directory(output,mode)
                evidence=directory/'performance-0-scope-observation.json'
                evidence.write_text(mode)
                with self.assertRaises(FileExistsError):performance_observation_directory(output,mode)
                self.assertEqual(evidence.read_text(),mode)
            self.assertEqual(len(list(output.glob('*/performance-0-scope-observation.json'))),4)
            with self.assertRaises(AssertionError):performance_observation_directory(output,'../other')

    def test_failed_stats_probe_closes_the_real_runner_client(self):
        closed=[]
        class Client:
            def __init__(self,*_):pass
            def close(self):closed.append(True)
        with patch('cdp_client.Client',Client),patch('cdp_client.get_json',return_value=[{'type':'page','webSocketDebuggerUrl':'fixture'}]):
            with self.assertRaisesRegex(RuntimeError,'stats failed'):
                run_performance_checks('fixture',None,'/owned',lambda:(_ for _ in ()).throw(RuntimeError('stats failed')),{},0,'7','99')
        self.assertEqual(closed,[True])

    def test_context_loss_is_not_reported_as_a_completed_performance_sample(self):
        started=[];closed=[];evidence={}
        class Client:
            def __init__(self,*_):pass
            def close(self):closed.append(True)
            def call(self,method,params=None):
                if method=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':'disabled_software'}}}
                if params['expression']=='window.startBenchmark()':started.append(True);return {'result':{'value':True}}
                return {'result':{'value':{'manual':True,'progress':{'phase':'failed' if started else 'ready','reason':'context_lost'}}}}
        def page(url):return [{'type':'page','webSocketDebuggerUrl':'fixture'}] if url.endswith('/json/list') else {'webSocketDebuggerUrl':'fixture'}
        with patch('cdp_client.Client',Client),patch('cdp_client.get_json',side_effect=page),\
             patch('native_performance_checks.sample_processes',return_value={'system':{'MemAvailable':300000}}):
            with self.assertRaisesRegex(AssertionError,'context_lost'):
                run_performance_checks('fixture',None,'/owned',lambda:{'clock_ticks':100},evidence,0,'7','99',sampling='edges')
        self.assertEqual(len(closed),2)
        self.assertIsNone(evidence['performance_checks'][0]['result'])
        self.assertNotIn('presentation',evidence['performance_checks'][0])

    def test_fixed_pair_order_and_invalid_rounds(self):
        for gpu in (False,True):
            self.assertEqual(sampling_plan('paired',6,gpu),['full','edges','edges','full','full','edges'])
            self.assertEqual(sampling_plan('full',3,gpu),['full']*3)
            for policy,count in (('paired',3),('paired',5),('full',6),('edges',2),('unknown',3)):
                with self.subTest(policy=policy,count=count),self.assertRaises(AssertionError):sampling_plan(policy,count,gpu)
        with self.assertRaises(AssertionError):sampling_plan('full',1,False)
        self.assertEqual(sampling_plan('full',1,True),['full'])

    def test_edge_snapshots_cannot_be_reported_as_active_or_peak_memory(self):
        row={'pss_kb':100,'swap_pss_kb':20,'sampling_seconds':.2,
            'processes':{str(i):{'role':role,'birth':'99'} for i,role in enumerate(('browser','renderer','weston','gpu'))}}
        trial={'sampling':'edges','samples':[],
            'edge_samples':[{'phase':phase,'sample':copy.deepcopy(row)} for phase in ('before','after')]}
        memory_results(trial,100)
        self.assertIsNone(trial['memory']);self.assertIsNone(trial['sampling_mean_ms'])
        self.assertNotIn('peak_pss_mib',trial['edge_memory'][0])
        for update in ({'samples':[row]},{'edge_samples':trial['edge_samples'][:1]}):
            with self.assertRaises(AssertionError):memory_results({**trial,**update},100)
        changed=copy.deepcopy(trial);changed['edge_samples'][-1]['sample']['processes']['1']['birth']='100'
        with self.assertRaisesRegex(AssertionError,'Core process restarted'):memory_results(changed,100)
        changed=copy.deepcopy(trial);changed['edge_samples'][0]['sample']['native_snapshot']={'clock_ticks':250}
        with self.assertRaisesRegex(AssertionError,'Native CPU clock'):memory_results(changed,100)

    def test_actual_runner_never_collects_active_smaps_in_edges_mode(self):
        for mode,traced,dense,size,duration,webgl in (('full',False,False,(960,222),20000,False),
                ('edges',False,False,(960,222),20000,False),('edges',True,False,(960,222),20000,False),
                ('full',False,True,(266,880),60000,False),('full',False,False,(960,222),20000,True),
                ('edges',False,False,(266,880),60000,True)):
            now=[0.];began=[None];observed=[]
            config={'kind':'dense','durationMs':duration,'cards':480,'uniqueImages':96,'decodedImages':480} if dense else None
            if webgl:config={'kind':'webgl-mixed','durationMs':duration,'drawCalls':64,'textureBytes':16384,'canvas2d':True}
            trace_calls=[]
            def trace(operation):trace_calls.append(operation);return {'fixture':True}
            def phase():
                if began[0] is None:return 'ready'
                elapsed=now[0]-began[0]
                return 'warmup' if elapsed<3 else 'active' if elapsed<3+duration/1000 else 'finished'
            class Client:
                def __init__(self,*_):pass
                def close(self):pass
                def call(self,method,params=None):
                    if method=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':'enabled' if webgl else 'disabled_software'},'auxAttributes':{'glRenderer':'Mali fixture'}}}
                    assert method=='Runtime.evaluate'
                    if params['expression']=='window.verifyWebGLBenchmark()':return {'result':{'value':{'pixel':[230,153,51,255],'expected':[230,153,51,255],'error':0,'x':10,'y':10}}}
                    if params['expression']=='window.startBenchmark()':began[0]=now[0];return {'result':{'value':True}}
                    return {'result':{'value':{'manual':True,'progress':{'phase':phase()},
                        'config':config,'result':{'width':size[0],'height':size[1],'updateFps':30,
                            'workload':config,'elapsedMs':duration} if phase()=='finished' else None}}}
            def sample(*_):
                observed.append(phase())
                return {'at':now[0],'pss_kb':100000,'swap_pss_kb':0,'sampling_seconds':.2,
                    'processes':{str(i):{'role':role,'birth':'99','ticks':int(now[0]*100)}
                        for i,role in enumerate(('browser','renderer','weston','gpu'))},'system':{'MemAvailable':300000}}
            def shell(command):
                return {'pidof miniapp':'7',"awk '{print $22}' /proc/7/stat":'99',
                    "awk '{print $3}' /proc/7/stat":'S',"awk '/^MemAvailable:/ {print $2}' /proc/meminfo":'300000'}[command]
            def stats():
                count=max(0,int((now[0]-(began[0] or 0)-3)*30))
                return {'clock_ticks':100,'commits':count,'sampled_ns':int((now[0]+1)*1e9),
                    'clock_errors':0,'commit_total_ns':count*1000,'commit_max_ns':1000,
                    'intervals_ns':[33333333]*min(count,128)}
            def page(url):return [{'type':'page','webSocketDebuggerUrl':'fixture'}] if url.endswith('/json/list') else {'webSocketDebuggerUrl':'fixture'}
            evidence={}
            with patch('cdp_client.Client',Client),patch('cdp_client.get_json',side_effect=page),\
                 patch('native_performance_checks.sample_processes',side_effect=sample),\
                 patch('native_performance_checks.time.monotonic',side_effect=lambda:now[0]),\
                 patch('native_performance_checks.time.sleep',side_effect=lambda seconds:now.__setitem__(0,now[0]+seconds)),\
                 patch('native_performance_checks.subprocess.check_output',return_value='{"fixture":true}') as scope,\
                 patch('native_frame_trace.analyze_trace',return_value={'verified':True}) as analysis:
                run_performance_checks('fixture',shell,'/owned',stats,evidence,0,'7','99',sampling=mode,
                    trace_control=trace if traced else None,expected_size=size,duration_ms=duration,heavy=dense,
                    webgl=webgl,accelerated=webgl,
                    mapping_probe=('/userdisk/pen-owned/proc-maps','a'*64) if webgl else None)
                if webgl:
                    command=scope.call_args.args[0]
                    self.assertEqual(command[-4:],['--map-probe','/userdisk/pen-owned/proc-maps','--map-probe-sha256','a'*64])
                else:scope.assert_not_called()
                if traced:analysis.assert_called_once()
                else:analysis.assert_not_called()
            result=evidence['performance_checks'][0]
            self.assertEqual(observed[0],'ready');self.assertEqual(observed[-1],'finished')
            if mode=='edges':self.assertEqual(observed,['ready','finished']);self.assertIsNone(result['memory'])
            else:self.assertGreaterEqual(observed.count('active'),10);self.assertTrue(result['memory'])
            self.assertGreaterEqual(len(result['commit_snapshots']),10)
            self.assertAlmostEqual(result['presentation']['kms_commit_fps'],30)
            self.assertEqual(trace_calls,['start','stop','read'] if traced else [])
            self.assertEqual('webgl_pixels' in result,webgl)

    def test_failed_trace_stop_does_not_mask_the_measurement_error_or_leak_client(self):
        started=[];calls=[];closed=[];evidence={}
        class Client:
            def __init__(self,*_):pass
            def close(self):closed.append(True)
            def call(self,method,params=None):
                if method=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':'disabled_software'}}}
                if params['expression']=='window.startBenchmark()':started.append(True);return {'result':{'value':True}}
                if started:raise RuntimeError('measurement failed')
                return {'result':{'value':{'manual':True,'progress':{'phase':'ready'}}}}
        def control(operation):
            calls.append(operation)
            if operation=='stop':raise subprocess.CalledProcessError(1,'fixture')
        def page(url):return [{'type':'page','webSocketDebuggerUrl':'fixture'}] if url.endswith('/json/list') else {'webSocketDebuggerUrl':'fixture'}
        with patch('cdp_client.Client',Client),patch('cdp_client.get_json',side_effect=page),\
             patch('native_performance_checks.sample_processes',return_value={'system':{'MemAvailable':300000}}):
            with self.assertRaisesRegex(RuntimeError,'measurement failed'):
                run_performance_checks('fixture',None,'/owned',lambda:{'clock_ticks':100},evidence,0,'7','99',
                    sampling='edges',trace_control=control)
        self.assertEqual(calls,['start','stop']);self.assertEqual(len(closed),2)
        self.assertTrue(evidence['performance_checks'][0]['trace_stop_failed'])

    def snapshot(self,count,at):
        return {'commits':count,'sampled_ns':at,'clock_errors':0,'commit_total_ns':count*1000,
            'commit_max_ns':1000,'intervals_ns':[30000000]*min(128,count)}

    def test_commit_window_deduplicates_overlap_and_excludes_idle(self):
        rows=[self.snapshot(5,1000000000),self.snapshot(15,1300000000),self.snapshot(25,1600000000)]
        rows[0]['intervals_ns'][0]=9000000000
        result=summarize_commits(rows)
        self.assertEqual(result['kms_completed_commits'],20)
        self.assertAlmostEqual(result['kms_commit_fps'],100/3)
        self.assertEqual(result['interval_p95_ms'],30)
        self.assertEqual(result['interval_p99_ms'],30)
        self.assertEqual(result['over_50ms_percent'],0)
        self.assertEqual(result['atomic_mean_ms'],.001)

    def test_missing_or_stale_interval_evidence_cannot_pass(self):
        good=[self.snapshot(5,1000000000),self.snapshot(15,1300000000),self.snapshot(25,1600000000)]
        for field,value in (('clock_errors',1),('commits',4),('sampled_ns',900000000),('intervals_ns',[])):
            rows=copy.deepcopy(good);rows[1][field]=value
            with self.subTest(field=field),self.assertRaises(AssertionError):summarize_commits(rows)

    def process(self,pid,exe,command='',birth='100',after='100',state='S'):
        def stat(birth):
            fields=[state]+['0']*21;fields[11]='12';fields[12]='3';fields[19]=birth
            return str(pid)+' (worker name) '+' '.join(fields)
        return f'PID={pid}\nEXE={exe}\nCMD={command}\nBEFORE={stat(birth)}\nPss: 1024 kB\nRss: 4096 kB\nSwap: 200 kB\nSwapPss: 100 kB\nAFTER={stat(after)}\nEND\n'

    def test_owned_stable_pss_not_rss_or_foreign_processes(self):
        root='/owned/runtime'
        raw=self.process(1,root+'/pen_browser')+self.process(2,root+'/pen_browser','--type=renderer')+self.process(3,root+'/weston')
        raw+=self.process(4,'/foreign/pen_browser')+self.process(5,root+'/pen_browser','--type=renderer',after='101')
        raw+='MemAvailable: 500000 kB\nSwapFree: 200000 kB\n'
        result=parse_sample(raw,root)
        self.assertEqual(result['pss_kb'],3072);self.assertEqual(result['swap_pss_kb'],300)
        self.assertEqual(set(result['processes']),{'1','2','3'})
        self.assertNotIn('command',result['processes']['1'])
        with self.assertRaises(AssertionError):parse_sample(raw.replace('SwapPss: 100 kB\n',''),root)
        with self.assertRaises(AssertionError):parse_sample(raw.replace('(worker name) S','(worker name) T'),root)

    def test_vanished_or_truncated_process_has_an_explicit_failure(self):
        for raw in ('', '123 (worker)', '123 (worker) S 0'):
            with self.subTest(raw=raw), self.assertRaisesRegex(AssertionError, 'process identity'):
                stat_identity(raw)

    def test_residency_counters_are_optional_and_never_double_counted(self):
        root='/owned/runtime'
        raw=self.process(1,root+'/pen_browser')+self.process(2,root+'/pen_browser','--type=renderer')+self.process(3,root+'/weston')
        raw+='MemAvailable: 500000 kB\nSwapFree: 200000 kB\n'
        baseline=parse_sample(raw,root)
        self.assertNotIn('Pss_File',baseline['processes']['1'])
        fields={'Pss_Anon':600,'Pss_File':300,'Pss_Shmem':124,
            'Private_Clean':20,'Private_Dirty':500,'Anonymous':700}
        extra=''.join(f'{key}: {value} kB\n' for key,value in fields.items())
        measured=parse_sample(raw.replace('AFTER=',extra+'AFTER='),root)
        self.assertEqual(measured['pss_kb'],baseline['pss_kb'])
        self.assertEqual(measured['swap_pss_kb'],baseline['swap_pss_kb'])
        for process in measured['processes'].values():
            for key,value in fields.items():self.assertEqual(process[key],value)
        for bad in ('Pss_File: -1 kB\n','Pss_Anon: unknown kB\n'):
            with self.assertRaises((ValueError,AssertionError)):
                parse_sample(raw.replace('AFTER=',bad+'AFTER='),root)


if __name__=='__main__':unittest.main()
