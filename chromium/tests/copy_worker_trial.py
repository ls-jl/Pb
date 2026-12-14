#!/usr/bin/env python3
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
"""Y07-only finite private-buffer IPC/RGA trial; no app or DRM changes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import shlex
import statistics
import subprocess
import sys
import time

from ordinary_package_trial import new_kernel_diagnostics
from native_process_sample import stat_identity
from remote_shell import checked_shell
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from visibility_copy_policy import verify_candidate as verify_worker_candidate


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_candidate(directory):
    m=verify_worker_candidate(directory)
    project=Path(__file__).resolve().parents[2]
    required=('chromium/platform/pen-copy-client.c','chromium/platform/pen-copy-client.h',
        'chromium/platform/pen-copy-wire.h','chromium/platform/pen-copy-worker.c','chromium/platform/pen-time.h',
        'chromium/platform/pen-visibility-scan.h','chromium/tests/pen-copy-device.c',
        'scripts/build_chromium_copy_worker.py','scripts/build_chromium_visibility_copy_probe.py','scripts/verify_elf_abi.mjs')
    assert all(str(project/name) in m['inputs'] for name in required)
    return m


def summarize(text):
    messages=[json.loads(line) for line in text.splitlines() if line.startswith('{"kind":')]
    assert len(messages)==19 and messages[-1]['kind']=='worker_retirement'
    rows=messages[:-1];retirement=messages[-1]
    assert len(rows)==18 and [r['sequence'] for r in rows]==list(range(1,19))
    assert len({r['worker_pid'] for r in rows})==1
    for i,r in enumerate(rows):
        assert r['kind']=='worker_pattern' and r['all_pixel_words_equal'] is True and r['source_unchanged'] is True and r['mali_absent'] is True
        assert r['version']==2 and r['single_completion'] is True
        assert r['completion']==('readiness' if i%2 else 'sync-compat')
        assert (r['width'],r['height'])==((568,1210),(1210,568),(960,266))[i//6]
        assert type(r['transparent']) is bool and r['transparent']==bool(i%2)
        assert type(r['worker_pid']) is int and r['worker_pid']>1
        for key in ('direct_scan_sync_ns','copy_ipc_ns','cached_scan_sync_ns'):
            assert type(r[key]) is int and 0<r[key]<2_000_000_000
    assert retirement['version']==2 and retirement['worker_pid']==rows[0]['worker_pid']
    assert type(retirement['pending_callbacks']) is int and 0<retirement['pending_callbacks']<1000
    assert all(retirement.get(key) is True for key in ('fixed_deadline','stopped_before_request','exit_confirmed','pins_released_after_exit','no_respawn'))
    native=rows[1:6] # Excludes first spawn/load from steady-path components.
    return dict(rows=rows,retirement=retirement,startup_copy_ipc_ms=rows[0]['copy_ipc_ns']/1e6,
        native_direct_mean_ms=statistics.mean(r['direct_scan_sync_ns'] for r in native)/1e6,
        native_worker_and_cached_mean_ms=statistics.mean(r['copy_ipc_ns']+r['cached_scan_sync_ns'] for r in native)/1e6)


def idle_rga(mm,requests):
    buffers=re.search(r'^buffer count = ([0-9]+)$',mm,re.M)
    work=re.search(r'^request count = ([0-9]+)$',requests,re.M)
    assert buffers and work and buffers[1]=='0' and work[1]=='0','RGA resources still active or unavailable'
    return dict(buffers=0,requests=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--candidate',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();assert args.serial=='7G12000010905426','Y07 only; never select an attached phone'
    m=verify_candidate(args.candidate);q=shlex.quote
    def adb(*cmd,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,cmd)],text=True,stdin=subprocess.DEVNULL,timeout=timeout).replace('\r','')
    def shell(cmd,timeout=30):return checked_shell(cmd,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def read(path):return shell('cat '+q(path)+' 2>/dev/null || true')
    assert shell('uname -m')=='aarch64' and shell('hostname')=='YoudaoDictionaryPen-426'
    cfg=json.loads(read('/etc/miniapp/resources/cfg.json'));s=cfg['screen']
    assert tuple(s[k] for k in ('width','height','direction','tp_direction'))==(568,1210,180,180)
    names='probe pen-vis-copy pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess'
    assert not shell('pidof '+names+' || true')
    assert '--kill-after' in shell('/bin/timeout --help')
    miniapp=shell('pidof miniapp');assert miniapp.isdecimal();identity=stat_identity(read('/proc/'+miniapp+'/stat'))
    assert identity['state'] not in ('T','t','Z')
    taint=read('/proc/sys/kernel/tainted');crash=read('/tmp/app_crash_count');before=shell('dmesg')
    rga_before=idle_rga(read('/proc/rkrga/mm_session'),read('/proc/rkrga/request_manager'))
    assert int(re.search(r'^MemAvailable:\s+([0-9]+)',read('/proc/meminfo'),re.M)[1])>=192*1024
    remote='/userdisk/pen-copy-worker-'+secrets.token_hex(8);created=False
    args.output.mkdir(parents=True,mode=0o700,exist_ok=False)
    receipt=dict(kind='y07_private_copy_worker_trial',outcome='preparing',restored=False,serial=args.serial,
        miniapp_pid=int(miniapp),miniapp_birth=identity['birth'],manifest_sha256=digest(args.candidate/'manifest.json'),
        collector_sha256=digest(Path(__file__)),browser_installed=False,drm_commit_requested=False,
        input_authority_accepted=False,browser_performance_accepted=False,public_delivery_accepted=False,rga_before=rga_before)
    project=Path(__file__).resolve().parents[2]
    receipt['collector_inputs']={name:digest(project/name) for name in (
        'chromium/tests/copy_worker_trial.py','chromium/visibility_copy_policy.py','chromium/tests/remote_shell.py',
        'chromium/tests/native_process_sample.py','chromium/tests/ordinary_package_trial.py')}
    def host():
        assert shell('pidof miniapp')==miniapp and stat_identity(read('/proc/'+miniapp+'/stat'))['birth']==identity['birth']
        assert stat_identity(read('/proc/'+miniapp+'/stat'))['state'] not in ('T','t','Z')
        clients=read('/sys/kernel/debug/dri/0/clients').splitlines()[1:]
        assert len(clients)==1 and clients[0].split()[:4]==['miniapp',miniapp,'0','y']
        assert read('/proc/sys/kernel/tainted')==taint and read('/tmp/app_crash_count')==crash
    try:
        host();shell('mkdir -m 700 '+q(remote));created=True
        shell('mkdir -m 700 '+q(remote+'/root')+' '+q(remote+'/root/libexec')+' '+q(remote+'/root/lib')+' '+q(remote+'/root/libexec/visibility'))
        for name,sha in m['outputs'].items():
            parent=Path(name).parent
            if parent!=Path('.'):
                shell('mkdir -p '+q(remote+'/'+str(parent))+'; chmod 700 '+q(remote+'/'+str(parent)))
            adb('push',args.candidate/name,remote+'/'+name)
            assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==sha
            shell('chmod '+('700' if name in ('probe','root/libexec/pen-vis-copy') else '600')+' '+q(remote+'/'+name))
        trials=[]
        for number in range(3):
            raw=shell('/bin/timeout -k 2s 30s '+q(remote+'/probe')+' '+q(remote+'/root'),40)
            target=args.output/('trial-'+str(number)+'.log');target.write_text(raw+'\n')
            trials.append(dict(summary=summarize(raw),log_sha256=digest(target)))
        receipt.update(outcome='verified-private-worker-patterns',trials=trials)
    except BaseException as error:
        receipt.update(outcome='failed',error=type(error).__name__+': '+str(error)[:256]);raise
    finally:
        try:
            deadline=time.monotonic()+40
            while True:
                owned=[p for p in shell('pidof probe pen-vis-copy || true').split()
                    if shell('readlink /proc/'+p+'/exe 2>/dev/null || true').startswith(remote+'/')]
                if not owned:break
                assert time.monotonic()<deadline,'Owned worker still live; retain files and stop'
                time.sleep(.2)
            host()
            plane_fbs={p:int(fb) for p,fb in re.findall(r'plane\[(\d+)\]:[^\n]*\n\s*crtc=[^\n]*\n\s*fb=(\d+)',read('/sys/kernel/debug/dri/0/state'))}
            assert set(plane_fbs)=={'54','75','89','103'} and plane_fbs['54']>0 and all(not plane_fbs[p] for p in ('75','89','103'))
            receipt['new_kernel_diagnostics']=new_kernel_diagnostics(before,shell('dmesg'))
            assert not receipt['new_kernel_diagnostics']
            receipt['rga_after']=idle_rga(read('/proc/rkrga/mm_session'),read('/proc/rkrga/request_manager'))
            if created:shell('rm -rf '+q(remote))
            receipt.update(restored=True,owned_processes_stopped=True,plane_fbs_after=plane_fbs)
        finally:(args.output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
