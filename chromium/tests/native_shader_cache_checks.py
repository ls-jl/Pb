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
"""Owned GPU cache roots and native Profile switches, not a speedup claim."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import time
import zipfile

from cdp_client import Client, get_json
from native_profile_geometry import ProfileGeometry

FAMILIES=('ShaderCache','GrShaderCache','GraphiteDawnCache','GPUPersistentCache')


def verify_archive(archive,receipt,project):
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
    assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
    manifest=json.loads(raw)
    assert manifest['engine']=='pen_browser'
    assert manifest['engine_build']['kind']=='completed_engine_build_v1'
    assert manifest['engine_build']['outputs']['pen_browser']==manifest['unstripped_content_sha256']
    inputs=manifest['embedder_inputs']
    for name in ('pen_shader_cache.h','pen_browser_client.h','pen_browser_client.cc',
            'pen_browser_main_parts.h','pen_browser_main_parts.cc'):
        assert inputs['pen_browser/'+name]==hashlib.sha256((project/'chromium/embedder'/name).read_bytes()).hexdigest(), \
            'Shader cache trial requires its rebuilt, source-bound embedder'
    encoded=(json.dumps(inputs,indent=2,sort_keys=True)+'\n').encode()
    assert hashlib.sha256(encoded).hexdigest()==manifest['engine_build']['inputs']['embedder_inputs']


def cache_histograms(histograms):
    result={'disk_hits':0,'memory_hits':0,'no_disk':0,'available':0,'unavailable':0,'load_samples':0,'histograms':[]}
    seen=set()
    for histogram in histograms:
        name=histogram['name']
        if not name.startswith('GPU.PersistentCache.') or not name.endswith(('.LoadResult','.Load.CacheAvailable')):continue
        assert name not in seen,'Repeated GPU cache histogram'
        seen.add(name);buckets=histogram['buckets'];total=0;previous=-1
        for bucket in buckets:
            low,high,count=(bucket[k] for k in ('low','high','count'))
            assert all(type(v) is int for v in (low,high,count)) and 0<=low<high and count>=0
            assert low>=previous,'Overlapping GPU histogram buckets'
            previous=high;total+=count
            if name.endswith('.LoadResult'):
                assert high==low+1 and low in (0,1,2,3,10,11),'Unknown source enum in GPU cache histogram'
                key={1:'no_disk',10:'memory_hits',11:'disk_hits'}.get(low)
            else:
                assert high==low+1 and low in (0,1)
                key='available' if low else 'unavailable'
            if key:result[key]+=count
        assert type(histogram['count']) is int and histogram['count']==total
        if name.endswith('.LoadResult'):result['load_samples']+=total
        result['histograms'].append(histogram)
    return result


def snapshot(shell,work,session,profile):
    assert type(profile) is int and profile in (0,1,2)
    q=shlex.quote
    assert shell('cat '+q(work+'/browser-session'))==shell('cat '+q(work+'/browser-ready'))==session
    assert shell('cat '+q(work+'/input-enabled'))=='1' and shell('cat '+q(work+'/gpu-profile'))=='gpu'
    logs=shell('cat '+q(work+'/chromium.log'))
    matches=re.findall(r'Pen shader cache ready profile=(\d+) guest=([01]) persistent=([01])',logs)
    assert matches and tuple(map(int,matches[-1]))==(profile,int(profile==0),int(profile!=0)), \
        'Profile cache root was not prepared before GPU startup'
    base=work+'/chromium'
    guest=base+'/profiles/guest/gpu-cache'
    assert shell('test -e '+q(guest)+' -o -L '+q(guest)+' && echo present || echo absent')=='absent'
    root=base+'/profiles/p'+str(profile)+'/gpu-cache' if profile else None
    directories={};files=[]
    if root:
        owner=shell('stat -c %u '+q(base))
        assert owner.isdecimal()
        for name,path in [('',root),*((name,root+'/'+name) for name in FAMILIES)]:
            assert shell('test -d '+q(path)+' -a ! -L '+q(path))==''
            identity=shell("stat -c '%d:%i:%a:%u' "+q(path))
            values=identity.split(':')
            assert len(values)==4 and all(v.isdecimal() for v in values) and values[2:]==['700',owner]
            directories[name]=identity
        assert not shell('find '+q(root)+' -type l -print'),'Shader cache contains a symlink'
        files=shell('find '+q(root)+' -type f -print').splitlines()
        assert len(files)<=1024 and all(p.startswith(root+'/') and not any(ord(c)<32 for c in p) for p in files)
        files=[p[len(root)+1:] for p in files]
    version=get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl']
    browser=Client(version)
    try:hist=browser.call('Browser.getHistograms',{'query':'GPU.PersistentCache.','delta':False})['histograms']
    finally:browser.close()
    counters=cache_histograms(hist)
    assert counters['load_samples']>0,'GPU histogram samples unavailable, not a zero-hit observation'
    if not profile:assert counters['disk_hits']==0,'Guest reused persistent GPU programs'
    return dict(profile=profile,root=root,directories=directories,files=files,
        counters=counters,browser_endpoint=version,session=session,guest_directory_absent=True)


def ready_marker(shell,path):
    q=shlex.quote
    return shell('test -d '+q(str(Path(path).parent))+' -a -x '+q(str(Path(path).parent))+' || exit 70; '
        'if [ -L '+q(path)+' ]; then exit 71; elif [ -f '+q(path)+' ]; then cat '+q(path)+
        '; elif [ -e '+q(path)+' ]; then exit 72; else printf ""; fi')


def validate_shader_restart(initial,warm,home_exit):
    """A new native Browser/GPU with the same persistent cache, not a reload."""
    assert home_exit['session']==initial['session'] and home_exit['reason']=='host_stop'
    assert type(home_exit['code']) is int and home_exit['code']==143 and home_exit['shutdown']=='orderly'
    assert warm['phase']=='warm-restart' and initial.get('phase','initial')=='initial'
    endpoints=[];gpus=[];roots=[]
    for row in (initial,warm):
        assert (row['mode'],row['panel'],row['toolbar_height'],row['output_rotation'])==('native',[568,1210],80,180)
        assert re.fullmatch('[0-9a-f]{32}',row['session'])
        assert type(row['supervisor_pid']) is int and row['supervisor_pid']>0
        before,after=(row[key] for key in ('shader_cache_before','shader_cache_after'))
        for sample in (before,after):
            assert type(sample['profile']) is int and sample['profile']==1 and sample['session']==row['session']
            assert sample['root'].endswith('/profiles/p1/gpu-cache')
            assert type(sample['counters']['load_samples']) is int and sample['counters']['load_samples']>0
            assert re.fullmatch(r'\d+:\d+:700:\d+',sample['directories'][''])
            assert sample['files'] and re.fullmatch(r'ws://127\.0\.0\.1:19381/devtools/browser/[0-9a-f-]{36}',sample['browser_endpoint'])
        assert (before['root'],before['directories'][''],before['browser_endpoint'])== \
            (after['root'],after['directories'][''],after['browser_endpoint'])
        endpoints.append(before['browser_endpoint']);roots.append((before['root'],before['directories']['']))
        info=row['gpu_evidence']['information']
        assert info['featureStatus']['gpu_compositing']=='enabled' and 'Mali' in info['auxAttributes']['glRenderer']
        gpu=[p for p in row['gpu_evidence']['scope']['processes'] if p['role']=='gpu']
        assert len(gpu)==1 and type(gpu[0]['pid']) is int and gpu[0]['pid']>0
        assert type(gpu[0]['birth']) is str and gpu[0]['birth'].isdecimal()
        gpus.append((gpu[0]['pid'],gpu[0]['birth']))
        trials=row['performance_checks']
        assert len(trials)==1 and type(trials[0]['round']) is int and trials[0]['round']==0
        meta=trials[0]['chromium_pipeline_trace']
        assert meta['shader_timing_category'] is True and meta['shader_category_registered'] is True
        assert meta['shader_category_name']=='disabled-by-default-skia.shaders' and meta['data_loss'] is False
        assert trials[0]['workload']['kind']=='dense-touch' and trials[0]['workload']['durationMs']==10000
    assert initial['session']!=warm['session'] and initial['supervisor_pid']!=warm['supervisor_pid']
    assert initial['page']['url'] and initial['page']['url']==warm['page']['url']
    assert endpoints[0]!=endpoints[1] and gpus[0]!=gpus[1] and roots[0]==roots[1]
    hits=warm['shader_cache_before']['counters']['disk_hits']
    assert type(hits) is int and hits>0,'Warm Browser has no observed persistent-cache reuse'
    return dict(profile=1,same_cache_inode=True,new_browser=True,new_gpu=True,program_key_identity_proven=False)


def run_profile_switches(shell,inject,read_page,work,current,url,evidence):
    assert (current['mode'],current['width'],current['height'],current['rotation'])==('native',568,1210,180)
    q=shlex.quote;geometry=ProfileGeometry(568,1210,180,tuple(current['crop']))
    def wait(predicate,message):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            try:
                value=predicate()
                if value:return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(message)
    def log():return shell('cat '+q(work+'/chromium.log'))
    checks=[snapshot(shell,work,current['session'],1)]
    for profile,row in ((2,1),(0,2),(1,0),(0,2),(1,0)):
        old=checks[-1]['browser_endpoint'];offset=len(log())
        inject('tap',geometry.button(4));inject('tap',geometry.menu(3))
        wait(lambda:'Pen list panel=10 ' in log()[offset:],'Profile menu did not open')
        offset=len(log());inject('tap',geometry.row(row))
        marker=f'Pen shader cache ready profile={profile} guest={int(profile==0)} persistent={int(profile!=0)}'
        def restarted():
            if marker not in log()[offset:] or shell('cat '+q(work+'/input-enabled'))!='1':return False
            if ready_marker(shell,work+'/browser-ready')!=current['session']:return False
            endpoint=get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl']
            return endpoint if endpoint!=old else False
        wait(restarted,'Profile cache restart did not produce a new Browser')
        target=next(p for p in get_json('http://127.0.0.1:19381/json/list') if p['type']=='page')
        # Guest's ordinary Home may differ; only diagnostic navigation follows.
        client=Client(target['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':url})
        finally:client.close()
        wait(lambda:(page:=read_page()) and page.get('result') and page['url']==url,'Owned fixture did not return')
        time.sleep(1.2)  # Let the existing bounded asynchronous cache writer run.
        checks.append(snapshot(shell,work,current['session'],profile))
        assert shell("awk '{print $22}' /proc/"+current['owner']['pid']+'/stat')==current['owner']['starttime']
    roots={row['profile']:row['directories'][''].split(':')[:2] for row in checks if row['profile']}
    assert roots[1]!=roots[2],'Profiles share a GPU cache directory inode'
    assert checks[-1]['counters']['disk_hits']>0,'No actual persistent-cache reuse after Browser restart'
    assert checks[-1]['files'],'No GPU cache files persisted'
    evidence['shader_cache_profile_checks']=checks
    evidence['shader_cache_profile_verified']=True
