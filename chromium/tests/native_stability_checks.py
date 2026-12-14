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
"""Continuous owned-runtime observations; no cache/GC or production policy changes."""
from native_media_resources import fd_counts
from native_process_sample import sample_processes, stat_identity
import math

CORE=('browser','renderer','weston','supervisor','gpu')

def between_window_activity(read_page,inject,expected_url,toolbar):
    """One authenticated fixture click before measurement, never a wake override."""
    assert type(toolbar) is int and toolbar in (44,80)
    before=read_page()
    assert before and before['url']==expected_url and before['result']['trusted'] is True
    clicks=list(before['result']['clicks'])
    assert len(clicks)<100, 'Fixture click history must not wrap'
    size=(before['width'],before['height'])
    assert all(type(value) is int and value>0 for value in size)
    targets=[target for target in before['targets'] if target['id']=='tl']
    assert len(targets)==1, 'Missing or duplicate fixture target'
    target=targets[0]
    x,y,w,h=(target[key] for key in ('x','y','width','height'))
    assert all(type(value) in (int,float) and math.isfinite(value) for value in (x,y,w,h))
    assert 0<=x<x+w<=size[0] and 0<=y<y+h<=size[1], 'Fixture target is outside content'
    point=(x+w/2,toolbar+y+h/2)
    # The caller's normal injector checks live host authority and contacts.
    inject('tap',point)
    after=read_page()
    assert after and after['url']==expected_url and (after['width'],after['height'])==size
    assert after['result']['trusted'] is True and after['result']['clicks']==clicks+['tl'], \
        'No unique trusted between-window fixture click'
    return dict(phase='between_windows_only',target='tl',point=list(point),trusted=True,
        before_clicks=len(clicks),after_clicks=len(after['result']['clicks']),
        system_sleep_settings_changed=False,foreground_override=False)

def sample_stability_resources(shell,runtime,fd_reader=None):
    result=sample_processes(shell,runtime)
    descriptors={}
    for pid,process in result['processes'].items():
        if process['role'] not in CORE:continue
        expected=runtime+'/'+{'weston':'weston','supervisor':'browser-supervisor'}.get(process['role'],'pen_browser')
        if fd_reader:
            from native_fd_snapshot import validate_snapshot
            snapshot=validate_snapshot(fd_reader(pid,process['birth'],expected),pid,process['birth'])
            observed={key:snapshot[key] for key in ('fd_count','named_dma_buf_fds')}
            observed.update(descriptor_method='native-proc-v1',descriptor_duration_ns=snapshot['duration_ns'],
                descriptor_snapshot_retries=snapshot['retries'],descriptor_atomic=False)
        else:
            observed=fd_counts(shell('ls -l /proc/'+pid+'/fd'))
        after=stat_identity(shell('cat /proc/'+pid+'/stat'))
        assert after['birth']==process['birth'] and after['state'] not in ('T','t','Z'),'Core identity changed during FD observation'
        assert shell('readlink /proc/'+pid+'/exe').strip()==expected,'Core executable changed during FD observation'
        descriptors[pid]={'role':process['role'],'birth':process['birth'],'descriptor_census':'complete',**observed}
    assert result['pss_kb']+result['swap_pss_kb']<=640*1024,'Stability test exceeds 640MiB PSS+SwapPss'
    assert result['system']['MemAvailable']>=80*1024,'Stability test has insufficient system headroom'
    result['descriptors']=descriptors
    return result

def summarize_stability(trials,released):
    assert len(trials)==len(released)==15,'Require fifteen complete one-minute windows'
    assert [t['round'] for t in trials]==[s['round'] for s in released]==list(range(15))
    all_samples=[]
    for trial in trials:
        assert trial['sampling']=='full' and not trial.get('frame_trace')
        result=trial['result']
        assert result['workload']['durationMs']==60000 and 60000<=result['elapsedMs']<61000
        samples=trial['samples'];assert len(samples)>=20,'Insufficient active observations'
        times=[s['at'] for s in samples]
        assert times[-1]-times[0]>=50 and all(0<b-a<=4 for a,b in zip(times,times[1:])),'Active observation coverage/gaps are invalid'
        all_samples.extend(samples)
    idle=[s['resources'] for s in released]
    all_samples+=idle
    roles=CORE if any(p['role']=='gpu' for s in all_samples for p in s['processes'].values()) else CORE[:-1]
    for role in roles:
        identities=[{(pid,p['birth']) for pid,p in s['processes'].items() if p['role']==role} for s in all_samples]
        assert identities[0] and all(i==identities[0] for i in identities),'Core process cohort changed: '+role
        for sample in idle:
            expected={(pid,p['birth']) for pid,p in sample['processes'].items() if p['role']==role}
            actual={(pid,p['birth']) for pid,p in sample['descriptors'].items() if p['role']==role}
            assert expected==actual,'Incomplete core FD observation: '+role
            assert all(p.get('descriptor_census')=='complete' for p in sample['descriptors'].values()
                if p['role']==role),'Incomplete core descriptor census: '+role
    assert all(s['pss_kb']+s['swap_pss_kb']<=640*1024 and s['system']['MemAvailable']>=80*1024 for s in all_samples)
    # Fixed before measurement, matching the existing media plateau screen.
    # Exclude exactly the first two rounds, never a favorable chosen baseline.
    warm=idle[2:];growth={}
    for role in roles:
        counts=[sum(p['fd_count'] for p in s['descriptors'].values() if p['role']==role) for s in warm]
        dma=[sum(p['named_dma_buf_fds'] for p in s['descriptors'].values() if p['role']==role) for s in warm]
        growth[role]={'fd_growth':max(counts)-counts[0],'named_dma_growth':max(dma)-dma[0],
            'fd_range':[min(counts),max(counts)],'named_dma_range':[min(dma),max(dma)]}
        assert growth[role]['fd_growth']<=8 and growth[role]['named_dma_growth']<=4,'Released-phase descriptor growth: '+role
    memory=[s['pss_kb']+s['swap_pss_kb'] for s in warm]
    assert max(memory)-memory[0]<=32*1024,'Released-phase PSS+SwapPss grows beyond 32MiB'
    return {'active_seconds':sum(t['result']['elapsedMs'] for t in trials)/1000,'windows':15,
        'minimum_available_kb':min(s['system']['MemAvailable'] for s in all_samples),
        'peak_pss_swap_pss_kb':max(s['pss_kb']+s['swap_pss_kb'] for s in all_samples),
        'released_growth':growth,'released_memory_growth_kb':max(memory)-memory[0],
        'limits':['Fixed warm-up plateau screen, not proof of absence of every leak.',
            'FDs are descriptors, not unique GPU/DRM allocations; PSS excludes unaccounted kernel/driver memory.',
            'Native resources remain alive across windows; fixture frames are deliberately recreated.'],
        'verified':True}
