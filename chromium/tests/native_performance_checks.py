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
"""Views/MiniApp active benchmark; RAF and KMS metrics remain distinct."""
import math
import copy
import json
from pathlib import Path
import subprocess
import sys
import statistics
import time
from native_process_sample import sample_processes


class SyncExperimentWindow:
    """One uninterrupted foreground workload, never a sum of short attempts."""
    owner_fields = frozenset({'session','browser_pid','browser_birth','renderer','geometry',
                             'engine_sha256','driver_sha256','context_generation'})

    def __init__(self, owner, seconds=60):
        if set(owner) != self.owner_fields or seconds not in (20,60):
            raise ValueError('Incomplete sync-window owner or duration')
        self.owner = copy.deepcopy(owner)
        self.seconds = seconds
        self.first = self.last = None
        self.samples = 0
        self.reason = ''
        self.complete = False

    def observe(self, sample):
        if self.reason or self.complete:
            return self.complete
        reason = ''
        at = sample.get('at')
        if sample.get('owner') != self.owner:
            reason = 'owner_changed'
        elif sample.get('visible') is not True:
            reason = 'not_foreground'
        elif sample.get('phase') != 'active':
            reason = 'phase_changed'
        elif type(at) not in (int,float) or not math.isfinite(at):
            reason = 'invalid_clock'
        elif self.last is not None and (at <= self.last or at - self.last > 3):
            reason = 'observation_gap'
        if reason:
            self.reason = reason
            return False
        if self.first is None:
            self.first = at
        self.last = at
        self.samples += 1
        self.complete = self.last - self.first >= self.seconds
        return self.complete

    def result(self):
        return dict(accepted=self.complete and not self.reason,
                    reason=self.reason or ('' if self.complete else 'insufficient_active_duration'),
                    samples=self.samples,
                    active_seconds=0 if self.first is None else self.last-self.first)


class GameExperimentWindow(SyncExperimentWindow):
    """Game-only admission: explicit phase evidence, not just an animated canvas."""
    owner_fields = SyncExperimentWindow.owner_fields | frozenset({
        'renderer_processes','target_id','context_unique_id'})

    def __init__(self, owner, seconds=60):
        super().__init__(owner, seconds)
        processes = owner['renderer_processes']
        if seconds != 60 or type(processes) is not dict or not processes or any(
                type(pid) is not str or not pid.isdecimal() or int(pid) <= 0 or
                type(birth) is not str or not birth.isdecimal() or int(birth) <= 0
                for pid,birth in processes.items()) or any(
                type(owner[key]) is not str or not owner[key] or len(owner[key]) > 256
                for key in ('target_id','context_unique_id')):
            raise ValueError('Missing game renderer/context identity or duration')

    def observe(self, sample):
        checked = dict(sample)
        if sample.get('game_context_alive') is not True:
            checked['phase'] = 'game_context_missing'
        elif sample.get('tutorial_active') is not False:
            checked['phase'] = 'tutorial_or_unknown'
        elif sample.get('running') is not True:
            checked['phase'] = 'not_running'
        return super().observe(checked)


def summarize_game_updates(samples, first_index, last_index, window, *, phase_model=None):
    """Latch only the accepted game window, excluding later resource queries."""
    assert isinstance(window,GameExperimentWindow) and window.result()['accepted'], 'No complete game window'
    assert type(first_index) is int and type(last_index) is int and 0<=first_index<last_index<len(samples)
    rows=samples[first_index:last_index+1]
    phases=[];clocks=[]
    if phase_model is not None:
        from poki_phase_model import BoundPokiPhase
        assert isinstance(phase_model,BoundPokiPhase)
        assert window.owner['session']==phase_model.session and window.owner['context_unique_id']==phase_model.unique_context
    for index,row in enumerate(rows):
        assert row.get('observerBreakdown') is None and row.get('observer_breakdown') is None, \
            'Timed observer diagnostics are not performance samples'
        assert type(row.get('at')) in (int,float) and math.isfinite(row['at'])
        assert type(row.get('frame')) is int and row['frame']>=0
        if phase_model is None:
            assert row.get('runner',{}).get('move')==2 and row.get('tutorial',{}).get('active') is False
        else:
            phase=phase_model.classify(row);assert phase['active']
            phases.append(phase['phase'])
        clocks.append(row['at'] if phase_model is None else phase_model.observation_seconds(row))
        if index:
            assert row['at']>rows[index-1]['at'] and row['frame']>=rows[index-1]['frame']
            assert clocks[index]>clocks[index-1]
    duration=clocks[-1]-clocks[0]
    assert duration>=60 and math.isclose(duration,window.result()['active_seconds'],rel_tol=0,abs_tol=1e-6)
    frames=rows[-1]['frame']-rows[0]['frame']
    result=dict(first_sample_index=first_index,last_sample_index=last_index,seconds=duration,
        first_frame=rows[0]['frame'],last_frame=rows[-1]['frame'],updates=frames,updates_per_second=frames/duration)
    if phases:
        result.update(clock='game_performance_now',host_request_seconds=rows[-1]['at']-rows[0]['at'])
        seconds={name:0 for name in ('running','flight')};updates=dict(seconds);transition_seconds=0
        for index in range(1,len(rows)):
            delta=clocks[index]-clocks[index-1]
            if phases[index]!=phases[index-1]:transition_seconds+=delta
            else:
                seconds[phases[index]]+=delta
                updates[phases[index]]+=rows[index]['frame']-rows[index-1]['frame']
        result['phase_mix']=dict(samples={name:phases.count(name) for name in seconds},
            bracketed_seconds=seconds,bracketed_updates=updates,transition_seconds=transition_seconds,
            limits='Sample-bracketed phases, not atomic phase transition timestamps or matched-cohort acceptance.')
    return result


def sampling_plan(policy,rounds,accelerated):
    assert policy in ('full','edges','paired')
    if policy=='paired':
        assert rounds==6,'Three predetermined full/edges pairs require six rounds'
        return ['full','edges','edges','full','full','edges']
    assert rounds in ((1,3) if accelerated else (3,))
    return [policy]*rounds


def memory_results(trial,clock_ticks):
    mode=trial['sampling'];samples=trial['samples']
    series=([trial['edge_samples'][0]['sample']] if trial['edge_samples'] else [])+samples+(
        [trial['edge_samples'][-1]['sample']] if trial['edge_samples'] else [])
    assert series
    roles=('browser','renderer','weston')+ (('gpu',) if any(
        process['role']=='gpu' for row in series for process in row['processes'].values()) else ())
    if any(p['role']=='visibility-copy' for row in series for p in row['processes'].values()):roles+=('visibility-copy',)
    for sample in series:
        if 'native_snapshot' in sample:assert sample['native_snapshot']['clock_ticks']==clock_ticks,'Native CPU clock differs from frame metrics'
    for role in roles:
        identities=[{(pid,process['birth']) for pid,process in row['processes'].items() if process['role']==role} for row in series]
        assert identities[0] and all(value==identities[0] for value in identities),'Core process restarted during benchmark: '+role
    if mode=='edges':
        assert not samples and len(trial['edge_samples'])==2
        assert [row['phase'] for row in trial['edge_samples']]==['before','after']
        trial['memory']=None
        trial['sampling_mean_ms']=None
    else:
        from comparison_metrics import summary
        assert mode=='full' and len(samples)>=10
        trial['memory']=summary({'samples':samples},clock_ticks=int(clock_ticks))
        trial['memory']['peak_pss_plus_swap_pss_mib']=max((s['pss_kb']+s['swap_pss_kb'])/1024 for s in samples)
        trial['sampling_mean_ms']=statistics.mean(s['sampling_seconds'] for s in samples)*1000
    trial['edge_memory']=[{'phase':row['phase'],'pss_kb':row['sample']['pss_kb'],
        'swap_pss_kb':row['sample']['swap_pss_kb'],'sampling_seconds':row['sample']['sampling_seconds']}
        for row in trial['edge_samples']]


def summarize_commits(snapshots):
    assert len(snapshots)>=3
    first,last=snapshots[0],snapshots[-1]
    assert not any(value['clock_errors'] for value in snapshots),'Invalid presentation clock'
    count=last['commits']-first['commits'];elapsed=(last['sampled_ns']-first['sampled_ns'])/1e9
    assert elapsed>0 and count>0
    seen=first['commits'];intervals=[]
    previous=first
    for value in snapshots[1:]:
        assert value['sampled_ns']>previous['sampled_ns'],'Query clock went backwards'
        assert value['commits']>=seen,'Commit counter went backwards'
        oldest=value['commits']-len(value['intervals_ns'])+1
        assert oldest<=seen+1,'Presentation interval ring overflowed between queries'
        for serial,interval in enumerate(value['intervals_ns'],oldest):
            if serial>seen:
                assert interval>0
                intervals.append(interval/1e6)
        seen=value['commits']
        previous=value
    ordered=sorted(intervals)
    return {'kms_completed_commits':count,'covered_seconds':elapsed,'kms_commit_fps':count/elapsed,
            'interval_p50_ms':ordered[len(ordered)//2],
            'interval_p95_ms':ordered[min(len(ordered)-1,math.floor(len(ordered)*.95))],
            'interval_p99_ms':ordered[min(len(ordered)-1,math.floor(len(ordered)*.99))],
            'over_50ms_percent':100*sum(value>50 for value in ordered)/len(ordered),
            'atomic_mean_ms':(last['commit_total_ns']-first['commit_total_ns'])/count/1e6,
            'lifetime_atomic_max_ms':last['commit_max_ns']/1e6}


def run_performance_checks(endpoint,shell,runtime,frame_stats,evidence,round_number,host_pid,host_birth,accelerated=False,serial='',sampling='full',observation_directory=None,trace_control=None,expected_size=(960,222),duration_ms=20000,heavy=False,webgl=False,physical_inject=None,mapping_probe=None,stack_sampler=None,process_sampler=None):
    from cdp_client import Client,get_json
    assert sampling in ('full','edges')
    assert duration_ms in ((10000,) if physical_inject else (20000,60000)) and len(expected_size)==2 and min(expected_size)>0
    assert not physical_inject or (heavy and ((sampling=='edges' and trace_control) or
        (sampling=='full' and trace_control is None))), 'Physical scroll requires traced edges or untraced full sampling'
    assert not stack_sampler or (physical_inject and accelerated and duration_ms==10000 and
        sampling=='edges' and trace_control),'Native stack sampling requires the bounded intrusive GPU physical diagnostic'
    assert not process_sampler or (physical_inject and sampling=='full' and trace_control is None), \
        'Native process sampler requires the isolated untraced physical workload'
    if physical_inject:
        from native_physical_scroll import physical_scroll_geometry
        physical_scroll_geometry(expected_size)  # Reject unknown SKU geometry before opening CDP.
    assert not webgl or (accelerated and not heavy)
    target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    physical=None
    if physical_inject:
        from native_physical_scroll import PhysicalScroll
        physical=PhysicalScroll(physical_inject,client,expected_size)
    trial={'round':round_number,'sampling':sampling,'samples':[],'edge_samples':[],
        'commit_snapshots':[],'headroom_kb':[],'result':None}
    trial['process_sampling_driver']='native-proc-v1' if process_sampler else 'legacy-shell'
    def resource_sample():
        return sample_processes(shell,runtime,native_probe=process_sampler) if process_sampler else sample_processes(shell,runtime)
    if physical:
        trial['physical_measurement']=dict(tracing=trace_control is not None,resource_sampling=sampling,
            limits='CDP polling, process sampling and native metrics still have overhead; not an ordinary or optical measurement.')
    evidence.setdefault('performance_checks',[]).append(trial)
    tracing=False;stacks_started=False
    try:
        ticks=frame_stats()['clock_ticks']
        assert isinstance(ticks,int) and ticks>0,'Unknown target CPU tick frequency'
        def read():
            return client.call('Runtime.evaluate',{'expression':
                '({progress:window.benchmarkProgress,result:window.benchmarkResult,config:window.benchmarkConfig,manual:typeof window.startBenchmark==="function"})',
                'returnByValue':True})['result'].get('value')
        deadline=time.monotonic()+10
        initial=None
        while time.monotonic()<deadline:
            initial=read()
            if initial and initial.get('progress') and initial['progress']['phase']!='loading':break
            time.sleep(.1)
        assert initial and initial.get('progress') and initial['progress']['phase']!='loading','Benchmark fixture did not finish preparation'
        assert initial['progress']['phase']!='failed','Benchmark fixture preparation failed'
        trial['workload']=initial.get('config')
        if webgl:
            assert trial['workload']=={'kind':'webgl-mixed','durationMs':duration_ms,'drawCalls':64,'textureBytes':16384,'canvas2d':True}
        if heavy:
            assert trial['workload'] and trial['workload']['kind']==('dense-touch' if physical else 'dense') and trial['workload']['durationMs']==duration_ms
            assert trial['workload']['cards']==480 and trial['workload']['uniqueImages']==96 and trial['workload']['decodedImages']==480
        manual=bool(initial['manual']);trial['manual_start']=manual
        assert sampling!='edges' or manual,'Edges-only sampling requires an explicitly started fixture'
        assert not trace_control or (manual and sampling=='edges')
        browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:
            gpu=browser.call('SystemInfo.getInfo')['gpu']
            stack_processes=browser.call('SystemInfo.getProcessInfo')['processInfo'] if stack_sampler else None
        finally:browser.close()
        compositor=gpu['featureStatus']['gpu_compositing']
        assert compositor==('enabled' if accelerated else 'disabled_software'),'Unexpected compositor mode'
        trial['renderer']={'compositing':compositor,'gl_renderer':gpu.get('auxAttributes',{}).get('glRenderer',''),
            'features':{key:value for key,value in gpu['featureStatus'].items() if key in
                ('gpu_compositing','rasterization','canvas_oop_rasterization','webgl','webgl2','video_decode')}}
        if accelerated:
            assert 'Mali' in trial['renderer']['gl_renderer'],'GPU was not the Mali renderer'
            command=[sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',serial,'--runtime',runtime,'--scope','scoped']
            if mapping_probe:
                probe,digest=mapping_probe
                command+=['--map-probe',probe,'--map-probe-sha256',digest]
            if observation_directory:
                trial['mali_scope_observation_file']='performance-'+str(round_number)+'-scope-observation.json'
                command+=['--observation-file',str(observation_directory/trial['mali_scope_observation_file'])]
            trial['mali_scope']=json.loads(subprocess.check_output(command,stdin=subprocess.DEVNULL,text=True,timeout=45))
        if manual:
            if stack_sampler:stack_sampler.prepare(stack_processes)
            assert read()['progress']['phase']=='ready','Benchmark started during preflight'
            if process_sampler:
                from native_resource_snapshot import validate_calibration
                before=resource_sample();reference=sample_processes(shell,runtime);after=resource_sample()
                trial['sampler_calibration']=validate_calibration(before,reference,after)
            trial['edge_samples'].append({'phase':'before','sample':resource_sample()})
            assert read()['progress']['phase']=='ready'
            if trace_control:trace_control('start');tracing=True
            if physical:physical.start()
            assert client.call('Runtime.evaluate',{'expression':'window.startBenchmark()','returnByValue':True})['result'].get('value') is True
        deadline=time.monotonic()+duration_ms/1000+20
        while time.monotonic()<deadline:
            value=read()
            if not value or not value.get('progress'):
                time.sleep(.1);continue
            assert value['progress']['phase']!='failed','Benchmark failed during measurement: '+str(value['progress'])
            assert shell('pidof miniapp').strip()==host_pid and shell("awk '{print $22}' /proc/"+host_pid+'/stat').strip()==host_birth
            assert shell("awk '{print $3}' /proc/"+host_pid+'/stat').strip() not in ('T','t','Z'),'MiniApp was paused or exited'
            if value['progress']['phase']=='active':
                if stack_sampler and not stacks_started:
                    elapsed=value['progress']['elapsedMs'];assert type(elapsed) in (int,float) and 0<=elapsed<500
                    stack_sampler.start();stacks_started=True;trial['native_stacks_start_elapsed_ms']=elapsed
                available=shell("awk '/^MemAvailable:/ {print $2}' /proc/meminfo").strip()
                assert available.isdecimal() and int(available)>=80*1024,'Protective stop: insufficient/unknown available system memory'
                trial['headroom_kb'].append(int(available))
                if physical:physical.step(value['progress']['elapsedMs'])
                if trace_control and hasattr(trace_control,'tick'):trace_control.tick(value['progress']['elapsedMs'])
                if sampling=='full':
                    sample=resource_sample()
                    assert sample['system']['MemAvailable']>=80*1024,'Protective stop: insufficient available system memory'
                    assert sample['pss_kb']+sample['swap_pss_kb']<=640*1024,'Protective stop: browser group exceeds 640MiB PSS+SwapPss'
                    trial['samples'].append(sample)
                trial['commit_snapshots'].append(frame_stats())
            if value.get('result'):
                trial['result']=value['result'];break
            time.sleep(.1 if physical else 1)
        assert trial['result'] and len(trial['commit_snapshots'])>=10,'Benchmark did not complete enough active samples'
        assert (trial['result']['width'],trial['result']['height'])==tuple(expected_size),'Benchmark layout differs from native content'
        if heavy or webgl:
            assert trial['result']['workload']==trial['workload'],'Workload changed during measurement'
            assert duration_ms<=trial['result']['elapsedMs']<duration_ms+1000,'Workload did not complete its intended duration'
        if trace_control:
            trace_control('stop');tracing=False
            trial['frame_trace']=trace_control('read')
            from native_frame_trace import analyze_trace
            trial['frame_trace_summary']=analyze_trace(trial['frame_trace'],trial['commit_snapshots'],accelerated)
            if trial['frame_trace'].get('input_gate_trace') is not None:
                from native_gate_trace import analyze_gate_trace
                trial['input_gate_summary']=analyze_gate_trace(trial['frame_trace']['input_gate_trace'],
                    trial['frame_trace'],trial['commit_snapshots'],accelerated)
                alpha=trial['frame_trace']['input_gate_trace'].get('alpha_timing_trace')
                if alpha is not None:
                    from native_alpha_trace import analyze_alpha_trace
                    trial['alpha_timing_summary']=analyze_alpha_trace(alpha)
        if manual:trial['edge_samples'].append({'phase':'after','sample':resource_sample()})
        assert all(row['sample']['system']['MemAvailable']>=80*1024 for row in trial['edge_samples'])
        memory_results(trial,ticks)
        trial['presentation']=summarize_commits(trial['commit_snapshots'])
        if physical:trial['physical_scroll']=physical.finish()
        if stack_sampler:
            assert stacks_started
            trial['native_stacks']=stack_sampler.finish()
        if webgl:
            pixels=client.call('Runtime.evaluate',{'expression':'window.verifyWebGLBenchmark()','returnByValue':True})['result'].get('value')
            assert pixels and pixels['error']==0 and pixels['expected']==[230,153,51,255]
            assert 0<=pixels['x']<expected_size[0] and 0<=pixels['y']<expected_size[1]
            assert len(pixels['pixel'])==4 and max(abs(a-b) for a,b in zip(pixels['pixel'],pixels['expected']))<=3,'WebGL readback failed'
            trial['webgl_pixels']=pixels
        trial['limits']=[(('Trusted physical short swipes with 30Hz decorative updates; traced diagnostic, not untraced performance.' if trace_control else
            'Trusted physical short swipes without native/Chromium tracing; CDP/metrics/active-resource sampling overhead remains, not ordinary performance.') if physical else 'Programmatic 30Hz mixed WebGL/Canvas2D, not real-game compatibility or physical touch latency.' if webgl else 'Programmatic 30Hz scrolling, not physical touch latency.'),
            'KMS atomic completion rate is not photodiode/camera proof of panel refresh.',
            'Same installation; later rounds are warm site data, not fresh Profiles.']
        if sampling=='edges':trial['limits'].append('No active PSS/CPU samples: edge snapshots are not peak or steady-state memory evidence.')
        if stack_sampler:trial['limits'].append('Explicit native thread interruptions: not untraced performance or an unbiased CPU-time profile.')
    finally:
        cleanup_error=None
        if stack_sampler:
            pending=sys.exc_info()[0] is not None
            try:stack_sampler.close()
            except Exception as error:
                trial['native_stack_cleanup_error']=str(error)
                if not pending:cleanup_error=error
        if physical:
            pending=sys.exc_info()[0] is not None
            try:physical.close()
            except Exception as error:
                trial['physical_scroll_cleanup_error']=str(error)
                if not pending:cleanup_error=error
        if physical and 'physical_scroll' not in trial:
            trial['physical_scroll_failure']={'gestures':physical.gestures,'last_probe':physical.last_probe,
                'injections':physical.injections,'train_error':str(physical.error) if physical.error else ''}
        try:
            if tracing:
                try:trace_control('stop')
                except (OSError,RuntimeError,AssertionError,ValueError,subprocess.SubprocessError):trial['trace_stop_failed']=True
        finally:
            client.close()
            if cleanup_error:raise cleanup_error
