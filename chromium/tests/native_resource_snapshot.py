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
"""Bound native proc observations; no command-line/body logging or silent fallback."""
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import subprocess

FIELDS={'Pss','Rss','Swap','SwapPss','Pss_Anon','Pss_File','Pss_Shmem','Private_Clean','Private_Dirty','Anonymous'}

def _integer(value,minimum=0):return type(value) is int and minimum<=value<2**64

def decode_snapshot(raw,runtime):
    assert type(raw) is str and 0<len(raw)<=128*1024,'Unbounded resource snapshot'
    def unique(pairs):
        result={}
        for key,value in pairs:
            assert key not in result,'Duplicate resource snapshot field'
            result[key]=value
        return result
    value=json.loads(raw,object_pairs_hook=unique)
    assert set(value)=={'version','atomic','complete','identity_passes','selection','runtime_hex',
        'begin_ns','end_ns','clock_ticks','foreign','listed_pids','system','processes'}
    assert type(value['version']) is int and value['version']==1
    assert value['atomic'] is False and value['complete'] is True
    assert type(value['identity_passes']) is int and value['identity_passes']==2
    assert value['selection']=='caller-pid-list'
    assert value['runtime_hex']==runtime.encode().hex()
    assert _integer(value['begin_ns'],1) and _integer(value['end_ns'],1)
    assert 0<value['end_ns']-value['begin_ns']<2_000_000_000
    assert _integer(value['clock_ticks'],1) and value['clock_ticks']<=1000000
    listed=value['listed_pids'];assert type(listed) is list and 1<=len(listed)<=64
    assert all(_integer(pid,1) and pid<=2147483647 for pid in listed) and len(set(listed))==len(listed)
    assert _integer(value['foreign']) and value['foreign']<=len(listed)
    assert set(value['system'])=={'MemAvailable','SwapFree'} and all(_integer(n) for n in value['system'].values())
    rows=value['processes'];assert type(rows) is list and len(rows)+value['foreign']==len(listed)
    processes={}
    for row in rows:
        assert set(row)=={'pid','birth','ticks','state','role','memory_kb'}
        assert _integer(row['pid'],1) and row['pid'] in listed and str(row['pid']) not in processes
        assert type(row['birth']) is str and re.fullmatch('[1-9][0-9]{0,19}',row['birth']) and int(row['birth'])<2**64
        assert _integer(row['ticks']) and row['state'] in ('R','S','D','I')
        assert type(row['role']) is str and re.fullmatch('[a-z-]{1,32}',row['role'])
        counters=row['memory_kb'];assert {'Pss','Rss','Swap','SwapPss'}<=set(counters)<=FIELDS
        assert all(_integer(n) for n in counters.values())
        processes[str(row['pid'])]=dict(birth=row['birth'],ticks=row['ticks'],state=row['state'],role=row['role'],**counters)
    roles={r['role'] for r in processes.values()}
    assert {'browser','renderer','weston'}<=roles,'Incomplete owned process sample roles='+','.join(sorted(roles))
    return dict(processes=processes,system=value['system'],pss_kb=sum(r['Pss'] for r in processes.values()),
        swap_pss_kb=sum(r['SwapPss'] for r in processes.values()),
        native_snapshot={key:val for key,val in value.items() if key not in ('processes','system','runtime_hex')})


def read_snapshot(shell,probe,runtime):
    assert type(probe) is str and re.fullmatch(r'/userdisk/pen-[A-Za-z0-9_.-]+/proc-resources',probe)
    assert type(runtime) is str and runtime.startswith('/userdisk/') and '\0' not in runtime
    command='/bin/timeout -s KILL 3 '+shlex.quote(probe)+' '+shlex.quote(runtime)+\
        ' $(pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader)'
    return decode_snapshot(shell(command),runtime)


def validate_calibration(before,reference,after):
    assert all(type(row['at']) in (int,float) and math.isfinite(row['at']) and row['at']>0 for row in (before,reference,after))
    assert before['at']<reference['at']<after['at']
    assert all(row['native_snapshot']['atomic'] is False for row in (before,after))
    identities=lambda row:{(pid,p['birth'],p['role']) for pid,p in row['processes'].items()}
    assert identities(before)==identities(reference)==identities(after),'Sampler calibration actors changed'
    for pid,middle in reference['processes'].items():
        assert before['processes'][pid]['ticks']<=middle['ticks']<=after['processes'][pid]['ticks'],'Sampler CPU counter order changed'
    totals=[row['pss_kb']+row['swap_pss_kb'] for row in (before,reference,after)]
    assert min(totals)>0 and (max(totals)-min(totals))/min(totals)<=.05,'Quiescent calibration memory changed by over five percent'
    return dict(before=before,legacy=reference,after=after,identity_matched=True,ticks_ordered=True,
        limits='Sequential quiescent samples, not atomic equality or an active memory/performance comparison.')


def build_probe(project,output):
    source=Path(project)/'tools/diagnostics/pen_proc_resource_snapshot.c'
    target=Path(output)/'proc-resources';assert not target.exists() and not target.is_symlink()
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(target)]
    subprocess.run(command,check=True,timeout=60)
    subprocess.run(['node',str(Path(project)/'scripts/verify_elf_abi.mjs'),str(target)],check=True,timeout=30)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
    return target,dict(source_sha256=sha,binary_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),command=command,
        observer='native-proc-v1',stops_peer=False,mutates_peer=False,atomic_snapshot=False,
        selection='caller-pid-list',internal_budget_seconds=2,external_deadline_seconds=3)
