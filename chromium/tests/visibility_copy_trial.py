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
"""Bounded Y07 private-buffer RGA experiment; no app install or DRM commit."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import shlex
import statistics
import subprocess
import time

from ordinary_package_trial import verify_ordinary_archive,new_kernel_diagnostics
from remote_shell import checked_shell
from native_process_sample import stat_identity


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_probe(directory):
    directory=directory.resolve(strict=True)
    manifest=json.loads((directory/'manifest.json').read_text())
    assert manifest['kind']=='visibility_copy_probe' and manifest['header_revision']=='97bff5e9c49d6ec2edfb245993cc77425db85bea'
    assert not any('PEN_VIS_COPY_ABI' in flag for flag in manifest['compile_command'])
    assert '--target=aarch64-linux-gnu' in manifest['compile_command']
    assert manifest['production_runtime_modified'] is False
    assert set(manifest['outputs'])=={'probe','librga.so.2','libdrm.so.2','RGA-headers-COPYING'}
    library='8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c'
    assert manifest['library_sha256']==manifest['outputs']['librga.so.2']==library
    assert manifest['probe_sha256']==manifest['outputs']['probe']
    fingerprint=hashlib.sha256(json.dumps(manifest['inputs'],sort_keys=True).encode()).hexdigest()
    assert manifest['input_fingerprint']==fingerprint and directory.name=='visibility-copy-probe-'+fingerprint[:16]
    project=Path(__file__).resolve().parents[2]
    for name in ('chromium/tests/pen-visibility-copy-probe.c','scripts/build_chromium_visibility_copy_probe.py'):
        assert str(project/name) in manifest['inputs']
    for name,sha in manifest['inputs'].items():assert digest(Path(name))==sha,'Stale experiment build'
    for name,sha in manifest['outputs'].items():assert digest(directory/name)==sha
    return manifest


def wait_probe_stopped(shell,executable):
    deadline=time.monotonic()+40
    while True:
        live=[]
        for pid in shell('pidof probe || true').split():
            assert pid.isdecimal()
            if shell('readlink /proc/'+pid+'/exe 2>/dev/null || true')==executable:live.append(pid)
        if not live:return
        assert time.monotonic()<deadline,'Owned bounded probe is still live; preserve its files'
        time.sleep(.2)


def run_probe(shell,adb,directory,remote,output):
    """One finite experiment. A rejected copy never becomes a successful row."""
    q=shlex.quote;manifest=verify_probe(directory);shell('mkdir -m 700 '+q(remote))
    for name,sha in manifest['outputs'].items():
        adb('push',directory/name,remote+'/'+name)
        assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==sha
        shell('chmod '+('700' if name=='probe' else '600')+' '+q(remote+'/'+name))
    assert '--kill-after' in shell('/bin/timeout --help')
    command='LD_LIBRARY_PATH='+q(remote)+' /bin/timeout -k 2s 30s '+q(remote+'/probe')+' '+q(remote+'/librga.so.2')+' 54 568 1210 12'
    started=time.monotonic();status=0
    try:
        try:raw=shell(command,45)
        except subprocess.CalledProcessError as error:status=error.returncode;raw=error.output or ''
        output.write_text(raw+'\n')
        result=dict(exit_code=status,seconds=time.monotonic()-started,log_sha256=digest(output),
            manifest_sha256=digest(directory/'manifest.json'),executable=remote+'/probe',
            outcome='verified' if not status else 'rejected')
        if not status:result['summary']=summarize(raw,12)
        return result
    finally:wait_probe_stopped(shell,remote+'/probe')


def summarize(text,rounds):
    rows=[json.loads(line) for line in text.splitlines() if line.startswith('{"kind":')]
    patterns=[row for row in rows if row['kind']=='owned_pattern']
    primary=[row for row in rows if row['kind']=='primary_copy']
    assert len(patterns)==6 and len(primary)==rounds and len(rows)==6+rounds,'Incomplete hardware trial'
    assert {(row['width'],row['height'],row['transparent']) for row in patterns}=={
        (w,h,t) for w,h in ((568,1210),(1210,568),(960,266)) for t in (False,True)}
    assert [row['round'] for row in primary]==list(range(rounds))
    for row in rows:
        assert row['all_pixel_words_equal'] is True
        for field in ('direct_scan_ns','direct_sync_ns','copy_ns','cached_scan_ns','cached_sync_ns'):
            assert type(row[field]) is int and 0<row[field]<2_000_000_000
    for row in patterns:
        assert row['source_unchanged'] is True and type(row['transparent']) is bool
    for row in primary:
        assert (row['width'],row['height'])==(568,1210)
        assert type(row['source_pitch']) is int and 568*4<=row['source_pitch']<=65536 and not row['source_pitch']%4
        assert type(row['round']) is int and type(row['fb']) is int and 0<row['fb']<=0xffffffff
        assert row['binding_and_object_stable'] is True and row['source_stable_samples']==2
        assert type(row['import_ns']) is int and 0<row['import_ns']<2_000_000_000
        assert type(row['alpha_or']) is int and 0<=row['alpha_or']<=255
    def metric(values):
        ordered=sorted(values)
        return dict(mean_ms=statistics.mean(values)/1e6,median_ms=statistics.median(values)/1e6,
            p95_ms=ordered[min(len(ordered)-1,math.floor(len(ordered)*.95))]/1e6)
    metrics={k:metric([row[k] for row in primary]) for k in
        ('direct_scan_ns','direct_sync_ns','import_ns','copy_ns','cached_scan_ns','cached_sync_ns')}
    components=[row['import_ns']+row['copy_ns']+row['cached_scan_ns']+row['cached_sync_ns'] for row in primary]
    return dict(patterns=patterns,primary=primary,metrics=metrics,copy_components=metric(components),
        direct_components=metric([row['direct_scan_ns']+row['direct_sync_ns'] for row in primary]),
        limits=['Static source samples, not dynamic-source synchronization/authority or browser performance acceptance.',
            'CPU sync is measured separately; component times exclude DRM snapshots, verification and cleanup, not total gate speedup.',
            'The scan deliberately reads the complete frame even if opaque; no input permission is granted.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--probe-directory',required=True,type=Path)
    parser.add_argument('--baseline-archive',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();q=shlex.quote
    assert args.serial=='7G12000010905426','This collector is measured Y07 only; never use a phone or guess another SKU'
    package,_=verify_ordinary_archive(args.baseline_archive,True)
    project=Path(__file__).resolve().parents[2]
    for name,sha in package['source_inputs'].items():assert digest(project/name)==sha,'Stale baseline package source'
    verify_probe(args.probe_directory)
    def adb(*command,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],text=True,stdin=subprocess.DEVNULL,timeout=timeout).replace('\r','')
    def shell(command,timeout=30):return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def read(path):return shell('cat '+q(path)+' 2>/dev/null || true')
    assert shell('uname -m')=='aarch64' and shell('hostname')=='YoudaoDictionaryPen-426'
    config=json.loads(read('/etc/miniapp/resources/cfg.json'));s=config['screen']
    assert tuple(s[k] for k in ('width','height','direction','tp_direction'))==(568,1210,180,180)
    assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    for root in ('/userdisk/secondary','/userdisk','/userdata'):
        assert shell('test ! -e '+q(root+'/miniapp/data/mini_app/pkg/8001237796221269')+' && echo absent')=='absent'
    assert '--kill-after' in shell('/bin/timeout --help')
    miniapp=shell('pidof miniapp');assert miniapp.isdecimal();identity=stat_identity(read('/proc/'+miniapp+'/stat'))
    taint=read('/proc/sys/kernel/tainted');crash=read('/tmp/app_crash_count');kernel=read('/proc/version')
    dmesg= shell('dmesg');before_state=read('/sys/kernel/debug/dri/0/state')
    assert re.search(r'plane\[54\]:[^\n]*\n\s+crtc=video_port0\n\s+fb=[1-9][0-9]*',before_state)
    assert int(re.search(r'^MemAvailable:\s+([0-9]+)',read('/proc/meminfo'),re.M)[1])>=192*1024
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    result=dict(kind='y07_static_primary_copy_diagnostic',outcome='preparing',restored=False,
        serial=args.serial,kernel=kernel,miniapp_pid=int(miniapp),miniapp_birth=identity['birth'],
        baseline_archive_sha256=package['archive_sha256'],baseline_archive_installed=False,
        probe_manifest_sha256=digest(args.probe_directory/'manifest.json'),collector_sha256=digest(Path(__file__)),
        production_runtime_modified=False,physical_scanout_accepted=False,full_adaptation_accepted=False)
    remote='/userdisk/pen-visibility-copy-'+secrets.token_hex(8);created=False
    def verify_host():
        assert shell('pidof miniapp')==miniapp
        after=stat_identity(read('/proc/'+miniapp+'/stat'))
        assert after['birth']==identity['birth'] and after['state'] not in ('T','t','Z')
        clients=read('/sys/kernel/debug/dri/0/clients').splitlines()[1:]
        assert len(clients)==1 and clients[0].split()[:4]==['miniapp',miniapp,'0','y']
        assert read('/proc/sys/kernel/tainted')==taint and read('/tmp/app_crash_count')==crash
    try:
        verify_host();shell('mkdir -m 700 '+q(remote));created=True
        experiment=run_probe(shell,adb,args.probe_directory,remote+'/copy',args.output/'probe.log')
        result['probe']=experiment;assert experiment['outcome']=='verified','Copy experiment was rejected'
        result['probe_seconds']=experiment['seconds'];result['summary']=experiment['summary']
        result['outcome']='verified-private-patterns-and-static-primary'
    except BaseException as error:
        result.update(outcome='failed',error=type(error).__name__+': '+str(error)[:256]);raise
    finally:
        try:
            wait_probe_stopped(shell,remote+'/copy/probe')
            verify_host()
            after=read('/sys/kernel/debug/dri/0/state')
            plane_fbs={p:int(fb) for p,fb in re.findall(r'plane\[(\d+)\]:[^\n]*\n\s*crtc=[^\n]*\n\s*fb=(\d+)',after)}
            assert plane_fbs.keys()=={'54','75','89','103'} and plane_fbs['54']>0 and all(plane_fbs[p]==0 for p in ('75','89','103'))
            result['new_kernel_diagnostics']=new_kernel_diagnostics(dmesg,shell('dmesg'))
            assert not result['new_kernel_diagnostics']
            if created:shell('rm -rf '+q(remote))
            result.update(restored=True,owned_probe_live=False,temporary_directory_removed=created,plane_fbs_after=plane_fbs,
                source_pixels_written=False,drm_commit_requested=False,miniapp_paused=False)
        finally:
            result['probe_log_sha256']=digest(args.output/'probe.log') if (args.output/'probe.log').exists() else None
            (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
