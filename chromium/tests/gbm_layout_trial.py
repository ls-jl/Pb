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
"""Measured-pen offscreen EGL/RGA layout matrix; no app install or KMS commits."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import time

from copy_worker_trial import idle_rga
from native_process_sample import stat_identity
from ordinary_package_trial import new_kernel_diagnostics
from remote_shell import checked_shell
from retained_gpu_trial import RetainedGpuTrial

PROJECT=Path(__file__).resolve().parents[2]
SIZES=((1,1),(64,64),(568,1210),(1210,568),(960,266),(266,960))
FORMATS=(0x34325241,0x34324241)


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def summarize(raw,destinations=1,case_range=(1,36)):
    assert type(destinations) is int and destinations in (1,2)
    assert type(case_range) is tuple and all(type(v) is int for v in case_range)
    assert case_range in ((1,36),(1,18),(19,36))
    first,last=case_range
    rows=[json.loads(s) for s in raw.splitlines() if s.startswith('{"kind":')]
    assert len(rows)==last-first+2 and rows[-1]['kind']=='layout_complete' and rows[-1]['cases']==last-first+1
    assert rows[-1].get('first',1)==first and rows[-1].get('last',36)==last
    assert type(rows[-1].get('first',1)) is int and type(rows[-1].get('last',36)) is int
    assert type(rows[-1]['cases']) is int and type(rows[-1]['failed']) is int
    assert type(rows[-1].get('destinations',1)) is int and rows[-1].get('destinations',1)==destinations
    assert rows[-1]['drm_commit'] is False and rows[-1]['production_eligible'] is False
    failed=0;verified=0;rejected=0
    for local_index,row in enumerate(rows[:-1]):
        index=first-1+local_index
        width,height=SIZES[index//6];format=FORMATS[(index//3)%2];method=index%3
        assert all(type(row[k]) is int for k in ('sequence','width','height','format','method'))
        assert row['kind']=='layout_case' and row['sequence']==index+1
        assert (row['width'],row['height'],row['format'],row['method'])==(width,height,format,method)
        status=row['status']
        if status=='allocation_rejected':
            assert type(row['errno']) is int;rejected+=1;continue
        assert type(row['pitch']) is int and type(row['planes']) is int
        if status in ('verified','allocation_only'):
            assert all(type(row[k]) is int for k in ('modifier','export_bytes','gpu_frames','rga_copies','source_y_flipped'))
            assert row['pitch']>=width*4 and row['pitch']%4==0 and row['planes']==1
            assert row['modifier'] in (0,0x00ffffffffffffff)
            if status=='verified':
                assert width>=16 and height>=16 and row['gpu_frames']==3 and row['rga_copies']==12*destinations
                assert row['source_y_flipped'] in (0,1) and row['export_bytes']>=row['pitch']*height;verified+=1
            else:assert (width,height)==(1,1) and row['gpu_frames']==row['rga_copies']==0
        else:
            assert status in ('layout_bounds','export','image_api','egl_image','fbo','reference','gpu_pixels','rga_pixels')
            failed+=1
    assert rows[-1]['failed']==failed
    return dict(cases=rows[:-1],verified=verified,allocation_rejected=rejected,failed=failed,
        production_eligible=False)


def summarize_segments(raws):
    assert len(raws)==2,'Both bounded matrix segments are required'
    parts=[summarize(raw,2,case_range) for raw,case_range in zip(raws,((1,18),(19,36)))]
    return dict(cases=parts[0]['cases']+parts[1]['cases'],
        **{key:sum(part[key] for part in parts) for key in ('verified','allocation_rejected','failed')},
        segments=2,production_eligible=False)


def run_cleanup_checks(result,checks,cleanup):
    errors=[];completed=False;passed=[]
    try:
        for name,check in checks:
            try:check();passed.append(name)
            except Exception as error:errors.append(dict(check=name,error=type(error).__name__+': '+str(error)))
        completed=True
    finally:
        removed=False
        try:
            cleanup();removed=True
        except Exception as error:
            errors.append(dict(check='owned_files',error=type(error).__name__+': '+str(error)))
        finally:
            result.update(restored=completed and removed and not errors,cleanup_checks_passed=passed,
                          cleanup_errors=errors,cleanup_incomplete=not completed or not removed)
    return errors


def verify_probe(root):
    m=json.loads((root/'manifest.json').read_text())
    assert m['kind']=='gbm_layout_probe_v1' and m['production_runtime_modified'] is False
    assert m['hardware_browser_accepted'] is False and m['no_drm_commit_imports'] is True
    assert set(m['outputs'])=={'probe','librga.so.2','RGA-headers-COPYING'}
    assert all(digest(Path(k))==v for k,v in m['inputs'].items())
    assert all(digest(root/k)==v for k,v in m['outputs'].items())
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=m['inputs'],flags=m['flags']),sort_keys=True).encode()).hexdigest()
    assert m['input_fingerprint']==fingerprint and root.name=='gbm-layout-probe-'+fingerprint[:16]
    for name in ('chromium/tests/pen-gbm-layout-probe.c','chromium/runtime/pen-gpu-probe.c','chromium/tests/gbm-layout-oracle.h'):
        assert str(PROJECT/name) in m['inputs']
    return m


def verify_rga_selection(probe, source_requested):
    binding=probe.get('rga_source')
    assert bool(binding)==source_requested,'Explicit source-RGA selection must match the built probe'
    if not binding:
        return None
    sys.path.insert(0,str(PROJECT/'chromium'))
    from rga_source import verify_candidate
    candidate=Path(binding['candidate'])
    manifest=verify_candidate(candidate)
    assert digest(candidate/'rga-manifest.json')==binding['manifest_sha256']
    assert manifest['input_fingerprint']==binding['input_fingerprint']
    assert probe['header_revision'] is None
    assert probe['rga_destinations']==2
    assert probe['rga_segments']==2
    assert digest(candidate/'lib/librga.so.2')==binding['library_sha256']==probe['outputs']['librga.so.2']
    assert '-I'+str(candidate/'include/rga') in probe['flags']
    for header in ('im2d.h','im2d_type.h','im2d_single.h','im2d_buffer.h'):
        name='include/rga/'+header
        assert probe['inputs'].get(str(candidate/name))==manifest['files'][name], 'Source-RGA probe used different API headers'
    assert str(candidate/'rga-manifest.json') in probe['inputs']
    return binding


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True,choices=('7G12000010905426','MEB0400008900794'))
    parser.add_argument('--probe',required=True,type=Path);parser.add_argument('--runtime',required=True,type=Path)
    parser.add_argument('--ownership',type=Path);parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--source-rga',action='store_true',help='Explicitly qualify the separately source-built userspace library')
    args=parser.parse_args();probe=verify_probe(args.probe)
    source_rga=verify_rga_selection(probe,args.source_rga)
    subprocess.run([sys.executable,str(PROJECT/'chromium/verify_runtime.py'),str(args.runtime),'--read-only'],check=True)
    def adb(*command,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],stdin=subprocess.DEVNULL,text=True,timeout=timeout).replace('\r','')
    def shell(command,timeout=30):return checked_shell(command,lambda w:adb('shell',w,timeout=timeout)).strip()
    def read(path):return shell('cat '+shlex.quote(path)+' 2>/dev/null || true')
    assert shell('uname -m')=='aarch64' and shell('uname -r')=='5.10.160'
    assert shell('test -c /dev/mali0 && echo present')=='present','No GPU node; never load modules here'
    if args.serial=='MEB0400008900794':assert args.ownership,'Retained same-boot Orange ownership required'
    gpu=RetainedGpuTrial(shell,args.serial,args.ownership,'existing-device-only')
    cfg=json.loads(read('/etc/miniapp/resources/cfg.json'))['screen']
    expected=(568,1210,180) if args.serial=='7G12000010905426' else (960,266,270)
    assert tuple(cfg[k] for k in ('width','height','direction'))==expected
    assert not shell('pidof probe pen_browser weston browser-supervisor pen-gpu-probe wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    assert '--kill-after' in shell('/bin/timeout --help')
    miniapp=shell('pidof miniapp');birth=stat_identity(read('/proc/'+miniapp+'/stat'))['birth']
    before={k:read(p) for k,p in dict(boot='/proc/sys/kernel/random/boot_id',taint='/proc/sys/kernel/tainted',
        crash='/tmp/app_crash_count',drm='/sys/kernel/debug/dri/0/state',clients='/sys/kernel/debug/dri/0/clients').items()}
    kernel=shell('dmesg')
    def rga_idle():return idle_rga(read('/proc/rkrga/mm_session'),read('/proc/rkrga/request_manager'))
    rga_idle();assert gpu.idle()==('suspended','0')
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    remote='/tmp/pen-gbm-layout-'+secrets.token_hex(8);created=False
    payload={n:(args.probe/n,sha) for n,sha in probe['outputs'].items()}
    for name in ('lib/libdrm.so.2','lib/libgcc_s.so.1','gpu/mali/lib/libmali.so.1','gpu/mali/lib/libgbm.so.1',
                 'gpu/mali/lib/libEGL.so.1','gpu/mali/lib/libGLESv2.so.2','gpu/mali/lib/libpen-mali-gbm-compat.so'):
        payload[name]=(args.runtime/name,digest(args.runtime/name))
    result=dict(kind='offscreen_gbm_layout_trial_v1',serial=args.serial,boot=before['boot'],outcome='preparing',
        restored=False,browser_installed=False,drm_commit_requested=False,rga_source=source_rga,
        before=before,owned_directory=remote,
        probe_manifest_sha256=digest(args.probe/'manifest.json'),runtime_manifest_sha256=digest(args.runtime/'runtime-manifest.json'),
        collector_inputs={str(p.relative_to(PROJECT)):digest(p) for p in (Path(__file__),PROJECT/'chromium/tests/retained_gpu_trial.py',
            PROJECT/'chromium/tests/remote_shell.py',PROJECT/'chromium/tests/copy_worker_trial.py',PROJECT/'chromium/tests/native_process_sample.py',PROJECT/'chromium/tests/ordinary_package_trial.py')},
        payload={n:sha for n,(_,sha) in payload.items()})
    (args.output/'before.json').write_text(json.dumps(before,indent=2)+'\n')
    (args.output/'kernel-before.log').write_text(kernel+'\n')
    try:
        shell('mkdir -m 700 '+shlex.quote(remote));created=True
        for name,(path,sha) in payload.items():
            target=remote+'/'+name;shell('mkdir -p -m 700 '+shlex.quote(str(Path(target).parent)))
            adb('push',path,target);assert shell('sha256sum '+shlex.quote(target)).split()[0]==sha
            shell('chmod '+('700' if name=='probe' else '600')+' '+shlex.quote(target))
        command=('env -i PATH=/usr/bin:/bin LANG=C LD_LIBRARY_PATH='+shlex.quote(remote+'/gpu/mali/lib:'+remote+'/lib')+
            ' LD_PRELOAD='+shlex.quote(remote+'/gpu/mali/lib/libpen-mali-gbm-compat.so')+
            ' /bin/timeout -k 2s 65s '+shlex.quote(remote+'/probe')+' '+shlex.quote(remote+'/librga.so.2'))
        raws=[];result['executions']=[]
        flags=('--both-rgb-orders-first-half','--both-rgb-orders-second-half') if source_rga else ('',)
        for index,flag in enumerate(flags):
            try:raw=shell(command+(' '+flag if flag else ''),timeout=75);status=0
            except subprocess.CalledProcessError as error:raw=error.output or '';status=error.returncode
            name='probe-'+str(index)+'.log' if source_rga else 'probe.log'
            (args.output/name).write_text(raw+'\n')
            result['probe_exit']=status
            result['executions'].append(dict(flag=flag,status=status,log=name))
            raws.append(raw)
            if source_rga:
                segment=summarize(raw,2,((1,18),(19,36))[index])
                result['executions'][-1]['summary']=segment
                assert status==0 and segment['failed']==0,'Source-RGA segment failed; do not run more work'
                rga_idle()
        result['probe_exit']=status;result['matrix']=summarize_segments(raws) if source_rga else summarize(raw)
        assert status in (0,1) and (status==0)==(result['matrix']['failed']==0)
        result['outcome']=('completed-with-layout-failures' if status else
            'verified-offscreen-matrix' if result['matrix']['verified'] else 'completed-no-renderable-layout')
    except BaseException as error:
        result.update(outcome='failed',error=type(error).__name__+': '+str(error)[:256]);raise
    finally:
        primary_error=sys.exc_info()[0] is not None
        def probe_stopped():
            deadline=time.monotonic()+10
            while any(shell('readlink /proc/'+p+'/exe 2>/dev/null || true')==remote+'/probe' for p in shell('pidof probe || true').split()):
                assert time.monotonic()<deadline,'Owned probe remains; preserve files';time.sleep(.2)
        def identity():
            assert shell('pidof miniapp')==miniapp and stat_identity(read('/proc/'+miniapp+'/stat'))['birth']==birth
            result.update(miniapp_pid=int(miniapp),miniapp_birth=birth)
        def unchanged(key,path):
            value=read(path);result.setdefault('after',{})[key]=value
            assert value==before[key],key
        def gpu_released():
            for _ in range(40):
                if gpu.idle()==('suspended','0'):break
                time.sleep(.2)
            assert gpu.idle()==('suspended','0');result['gpu']=gpu.verify_after()
        def rga_released():result['rga_after']=rga_idle()
        def kernel_clean():
            after=shell('dmesg');(args.output/'kernel-after.log').write_text(after+'\n')
            result['new_kernel_diagnostics']=new_kernel_diagnostics(kernel,after)
            assert not result['new_kernel_diagnostics']
        def cleanup():
            probe_stopped()
            if created:shell('rm -r -- '+shlex.quote(remote))
            result['owned_files_removed']=True
        try:
            checks=[('probe_exit',probe_stopped),('miniapp_identity',identity)]
            for key,path in dict(boot='/proc/sys/kernel/random/boot_id',taint='/proc/sys/kernel/tainted',crash='/tmp/app_crash_count',
                drm='/sys/kernel/debug/dri/0/state',clients='/sys/kernel/debug/dri/0/clients').items():
                checks.append((key,lambda key=key,path=path:unchanged(key,path)))
            checks.extend((('gpu_released',gpu_released),('rga_released',rga_released),('kernel',kernel_clean)))
            errors=run_cleanup_checks(result,checks,cleanup)
            result['drm_state_unchanged']=result.get('after',{}).get('drm')==before['drm']
            if errors:
                result['outcome_before_cleanup_audit']=result['outcome'];result['outcome']='failed'
                if not primary_error:raise AssertionError('Final checks failed: '+','.join(error['check'] for error in errors))
        finally:
            if not result['restored'] and result['outcome'].startswith('verified'):
                result['outcome_before_cleanup_audit']=result['outcome'];result['outcome']='failed'
            (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('outcome','restored','probe_exit')}))


if __name__=='__main__':main()
