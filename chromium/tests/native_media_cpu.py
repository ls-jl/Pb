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
"""Two bounded owned-process/thread snapshots, not a formal performance run."""
import time
import math
from native_process_sample import sample_processes,stat_identity


def shared_region_backing(raw):
    result={'tmpfs_regions':0,'other_regions':0}
    for line in raw.splitlines():
        fields=line.split(None,5)
        if len(fields)!=6 or '/.org.chromium.' not in fields[5]:continue
        result['tmpfs_regions' if fields[5].startswith('/dev/shm/') else 'other_regions']+=1
    return result


def parse_threads(raw):
    result={}
    for line in raw.splitlines():
        tid,separator,rest=line.partition(' (')
        assert separator and tid.isdecimal() and tid not in result,'Malformed thread identity'
        result[tid]={**stat_identity(line),'name':rest[:rest.rfind(')')]}
    assert result,'Missing thread counters'
    return result


def sample_cpu(shell,runtime):
    result=sample_processes(shell,runtime);result['threads']={};result['shared_backing']={}
    for pid,process in result['processes'].items():
        if process['role'] not in ('renderer','gpu','weston'):continue
        raw=shell('for task in /proc/'+pid+'/task/*; do cat "$task/stat" 2>/dev/null || true; done')
        result['threads'][pid]=parse_threads(raw)
        result['shared_backing'][pid]=shared_region_backing(shell('cat /proc/'+pid+'/maps'))
        identity=stat_identity(shell('cat /proc/'+pid+'/stat'))
        assert identity['birth']==process['birth'] and identity['state'] not in ('T','t','Z')
    result['completed_at']=time.monotonic()
    return result


def summarize_cpu(samples,clock_ticks):
    assert len(samples)==2 and isinstance(clock_ticks,int) and clock_ticks>0
    before,after=samples;elapsed=after['at']-before['at'];assert elapsed>0
    processes=[];threads=[]
    for pid,current in after['processes'].items():
        old=before['processes'].get(pid)
        if not old or old['birth']!=current['birth']:continue
        ticks=current['ticks']-old['ticks'];assert ticks>=0
        processes.append({'role':current['role'],'cpu_one_core_percent':100*ticks/clock_ticks/elapsed})
        for tid,thread in after['threads'].get(pid,{}).items():
            previous=before['threads'].get(pid,{}).get(tid)
            if not previous or thread['birth']!=previous['birth']:continue
            ticks=thread['ticks']-previous['ticks'];assert ticks>=0
            threads.append({'role':current['role'],'name':thread['name'],
                'cpu_one_core_percent':100*ticks/clock_ticks/elapsed})
    assert {'renderer','gpu','weston'}<={row['role'] for row in processes}
    return {'seconds':elapsed,'clock_ticks':clock_ticks,'processes':processes,
        'top_threads':sorted(threads,key=lambda row:row['cpu_one_core_percent'],reverse=True)[:10],
        'limits':['Diagnostic snapshots add observation overhead; not a three-repeat comparison.',
            'Short-lived/new threads are absent from thread deltas, but retained process totals include them.']}


def summarize_video_intervals(value):
    assert value['capacity']==2048 and not value['overflow']
    values=value['intervals_ms']
    assert 240<=len(values)<=2048 and all(isinstance(x,(float,int)) and math.isfinite(x) and x>0 for x in values)
    elapsed=0;steady=[]
    for interval in values:
        elapsed+=interval
        if elapsed>2000:steady.append(interval)
    assert len(steady)>=180
    ordered=sorted(steady)
    return {'callbacks':len(steady),'seconds':sum(steady)/1000,'fps':1000*len(steady)/sum(steady),
        'interval_p95_ms':ordered[min(len(ordered)-1,math.ceil(len(ordered)*.95)-1)],
        'limits':['Video-frame callback clock, not camera/photodiode panel FPS.',
            'First two seconds excluded by a fixed time rule, not selected after seeing the result.']}
