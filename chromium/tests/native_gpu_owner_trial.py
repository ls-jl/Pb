#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded native-owner component trial, without installing/starting a browser.

The native worker alone may call module syscalls. Y07 requires existing-only and
receives no KO. A timeout is observation, never permission to force a module out.
"""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import shutil
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from gpu_module_trial import added_kernel_lines, proc_birth, unexpected_taint
from remote_shell import checked_shell,RemoteShellProtocolError
from pm_device_evidence import verify_callbacks,verify_deep_evidence,kernel_faults
from stock_mali_trial import probe_payload, validate_candidate

SERIALS = ('MEB0400008900794','MEA2300009007113','7G12000010905426')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def build_pm_actor(output,project=None):
    """Build only the diagnostic actor; no device, owner or PM operation occurs."""
    project=Path(project or Path(__file__).resolve().parents[2]).resolve()
    output=Path(output).resolve(strict=True)
    sys.path.insert(0,str(project/'chromium'))
    from sdk_config import SDKConfig
    from browser_pm_inputs import SOURCES, actor_command
    config=SDKConfig()
    assert output.is_relative_to(config.work) and output.is_dir()
    assert shutil.disk_usage(output).free>=20*1024**3+16*1024**2, 'Preserve20GiB build reserve'
    compiler=config.clangxx
    sources=[project/name for name in SOURCES]
    inputs={str(path):sha(path) for path in sources}
    binary=output/'pm-device-test'
    assert not binary.exists() and not binary.is_symlink()
    command=actor_command(project,binary)
    environment=dict(os.environ)
    for name in ('LD_LIBRARY_PATH','LD_PRELOAD','LD_AUDIT','CPATH','C_INCLUDE_PATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH'):
        environment.pop(name,None)
    compiler_path=Path(shutil.which(compiler)).resolve()
    compiler_hash=sha(compiler_path)
    compiler_version=subprocess.check_output([str(compiler_path),'--version'],env=environment,text=True,timeout=10)
    with (output/'pm-device-build.log').open('x') as log:
        subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT,env=environment,timeout=120)
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],
            check=True,stdout=log,stderr=subprocess.STDOUT,env=environment,timeout=30)
    assert all(sha(path)==digest for path,digest in inputs.items()), 'PM diagnostic changed during build'
    assert sha(compiler_path)==compiler_hash, 'PM compiler changed during build'
    return binary,dict(command=command,inputs=inputs,sha256=sha(binary),
        compiler=dict(path=str(compiler_path),sha256=compiler_hash,version=compiler_version),
        physical_suspend_accepted=False,browser_suspend_accepted=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',choices=SERIALS,required=True)
    for name in ('runtime','owner-build','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('mali-link','helper-build','stock-module','kernel-exports','source-kit'):
        parser.add_argument('--'+name,type=Path)
    parser.add_argument('--existing-only',action='store_true')
    parser.add_argument('--diagnostic-owner',action='store_true',help='Only the fixed diagnostic fault cohort; no system-driver borrowing')
    pm_group=parser.add_mutually_exclusive_group()
    pm_group.add_argument('--pm-devices-test',action='store_true',help='Explicit bound-driver PM devices callbacks, not physical deep suspend')
    pm_group.add_argument('--rtc-preflight-only',action='store_true',help='Exclusive short awake alarm/restore test; do not load a GPU driver')
    pm_group.add_argument('--pm-deep-test',action='store_true',help='Explicit bound idle driver deep-sleep cycle with a verified RTC wake alarm')
    pm_group.add_argument('--gpu-reset-test',action='store_true',help='Three synchronous resets with one retained offscreen EGL context; not fatal injection')
    pm_group.add_argument('--gpu-fault-test',action='store_true',help='One owned diagnostic init failure; not a physical GPU hang')
    parser.add_argument('--allow-reversible-driver-trial',action='store_true')
    args=parser.parse_args()
    if args.gpu_fault_test and not args.diagnostic_owner:
        parser.error('GPU fault test requires --diagnostic-owner')
    if args.diagnostic_owner and (args.existing_only or args.serial=='7G12000010905426'):
        parser.error('Diagnostic owner requires an owned driver, never Y07/system Mali')
    if args.serial=='7G12000010905426' and not args.existing_only:
        parser.error('Y07 must use existing-only; never stage a replacement module')
    pm_enabled=args.pm_devices_test or args.pm_deep_test
    if args.diagnostic_owner and (pm_enabled or args.rtc_preflight_only or args.gpu_reset_test):
        parser.error('Diagnostic owner supports baseline or its explicit init-failure test only')
    if (pm_enabled or args.rtc_preflight_only) and args.existing_only:
        parser.error('PM devices test requires this trial to own the bound driver')
    if args.gpu_reset_test and args.existing_only:
        parser.error('GPU reset requires the owned driver; never reset a stock/foreign driver')
    bound_diagnostic=pm_enabled or args.gpu_reset_test or args.gpu_fault_test
    if not args.existing_only and (not args.allow_reversible_driver_trial or not all(
            (args.mali_link,args.helper_build,args.stock_module,args.kernel_exports,args.source_kit))):
        parser.error('Owned trial requires explicit permission and linked/helper/stock/export inputs')
    build=json.loads((args.owner_build/'build-manifest.json').read_text())
    expected_policy='stock-owned-diagnostic-fault-v1' if args.diagnostic_owner else 'stock-owned-development-v1'
    if build.get('profile', 'stock-owned-development-v1')!=expected_policy:
        raise ValueError('Native worker profile does not match the explicit trial scope')
    project=Path(__file__).resolve().parents[2]
    if build.get('outcome')!='built' or not build.get('sources_unchanged') or any(
            sha(project/name)!=digest for name,digest in build['sources'].items()) or any(
            sha(args.owner_build/name)!=digest for name,digest in build['outputs'].items()):
        raise ValueError('Changed or incomplete native worker build')
    runtime=json.loads((args.runtime/'runtime-manifest.json').read_text())
    declared={row['path']:row['sha256'] for row in runtime['files']}
    payload=probe_payload(args.runtime)
    for name in ('lib/libglib-2.0.so.0','lib/libpcre2-8.so.0'):
        path=args.runtime/name
        if sha(path)!=declared[name]:raise ValueError('Changed native-worker dependency')
        payload[name]=(path,declared[name])
    payload['libexec/pen-gpu-owner']=(args.owner_build/'pen-gpu-owner',build['outputs']['pen-gpu-owner'])
    if not args.existing_only:
        sys.path.insert(0,str(project/'chromium'))
        from gpu_owner_inputs import candidate,SOURCE_MANIFEST
        cohort=candidate(args.mali_link,args.helper_build,args.source_kit,diagnostic=args.diagnostic_owner)
        if args.diagnostic_owner and build.get('stock_inputs')!=cohort:
            raise ValueError('Diagnostic worker was not built for these exact source/module inputs')
        payload[SOURCE_MANIFEST]=(args.source_kit/'SOURCE-MANIFEST.json',cohort['source_delivery']['manifest_sha256'])
        from inspect_gpu_module import inspect,verify
        linked=json.loads((args.mali_link/'receipt.json').read_text())
        helper=json.loads((args.helper_build/'receipt.json').read_text())
        exports=json.loads(args.kernel_exports.read_text())['exports']
        power=args.helper_build/'module/pen-gpu-supply/pen_gpu_power.ko'
        platform=power.with_name('pen_gpu_platform.ko')
        mali=args.mali_link/'module/bifrost_kbase.ko'
        meta=verify(power,args.stock_module,exports,'helper-devfreq')
        factory=verify(platform,args.stock_module,exports,'platform')
        validate_candidate(linked,inspect(mali),meta,inspect(args.stock_module))
        if factory['metadata'].get('version')!='guarded-platform-4':raise ValueError('DMA-return helper required')
        for path,digest in linked['inputs_sha256'].items():
            if sha(path)!=digest:raise ValueError('Changed linked driver input: '+path)
        for name,path in (('pen_gpu_power.ko',power),('pen_gpu_platform.ko',platform)):
            if sha(path)!=helper['modules'][name]['sha256']:raise ValueError('Unpaired helper build')
        for path in (power,platform,mali):payload['gpu/modules/5.10.160/'+path.name]=(path,sha(path))
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    pm_build=None
    if pm_enabled or args.rtc_preflight_only:
        binary,pm_build=build_pm_actor(args.output,project)
        payload['libexec/pm-device-test']=(binary,sha(binary))
    reset_build=None
    if args.gpu_reset_test or args.gpu_fault_test:
        source_manifest=json.loads((args.source_kit/'SOURCE-MANIFEST.json').read_text())
        revision=source_manifest['upstream']['revision']
        uapi=args.output/'uapi';uapi.mkdir()
        headers={}
        for name in ('mali_kbase_ioctl.h','jm/mali_kbase_jm_ioctl.h'):
            content=subprocess.check_output(['git','--git-dir',str(args.source_kit/'reference.git'),'show',
                revision+':include/uapi/gpu/arm/bifrost/'+name])
            target=uapi/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
            headers[name]=sha(target)
        sources=[Path(__file__).with_name(name) for name in ('gpu_reset_test.cc','gpu_reset_sequence.h','gpu_bound_identity.h')]
        if args.gpu_fault_test:sources.append(Path(__file__).with_name('gpu_fault_sequence.h'))
        inputs={str(path):sha(path) for path in sources}
        sdk='/srv/Pb-build/sdk/debian12-arm64'
        gcc='/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1'
        binary=args.output/'gpu-reset-test'
        compiler=Path(shutil.which('clang++-18')).absolute()
        linker=Path(shutil.which('ld.lld-18')).absolute()
        toolchain=dict(compiler=str(compiler),compiler_sha256=sha(compiler),linker=str(linker),linker_sha256=sha(linker),
            version=subprocess.check_output([str(compiler),'--version'],text=True).strip())
        command=[str(compiler),'--target=aarch64-buildroot-linux-gnu','--gcc-toolchain='+gcc,'--sysroot='+sdk,
            '--ld-path='+str(linker),'-O2','-std=c++17','-Wall','-Wextra','-Werror',
            '-DMALI_USE_CSF=0','-I'+str(uapi),'-I'+sdk+'/usr/include/libdrm',str(sources[0]),
            '-lEGL','-lGLESv2','-lgbm','-ldrm','-o',str(binary)]
        if args.gpu_fault_test:command.insert(1,'-DPEN_GPU_FAULT_DIAGNOSTIC=1')
        with (args.output/'gpu-reset-build.log').open('x') as log:
            subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
            subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
        if any(sha(path)!=digest for path,digest in inputs.items()):raise RuntimeError('Reset diagnostic changed during build')
        if sha(compiler)!=toolchain['compiler_sha256'] or sha(linker)!=toolchain['linker_sha256']:
            raise RuntimeError('Reset diagnostic compiler/linker changed during build')
        payload['libexec/gpu-reset-test']=(binary,sha(binary))
        reset_build=dict(command=command,inputs=inputs,uapi=headers,revision=revision,toolchain=toolchain,
            sha256=sha(binary),fatal_recovery_accepted=False)
    token=secrets.token_hex(8);session=secrets.token_hex(16)
    remote='/userdisk/pen-native-gpu-owner-'+token;work=remote+'/work'
    report=dict(kind='native-gpu-owner-component-trial-v1',serial=args.serial,remote=remote,
        worker_manifest_sha256=sha(args.owner_build/'build-manifest.json'),actor_sha256=sha(__file__),
        payload={name:digest for name,(_,digest) in payload.items()},cases=[],status='preflight',restored=False,
        browser_gpu_accepted=False,supervisor_integration_accepted=False,
        evidence_checker_sha256=sha(Path(__file__).with_name('pm_device_evidence.py')))
    if pm_build:report['pm_device_helper']=pm_build
    if reset_build:report['gpu_reset_helper']=reset_build
    if reset_build:report['reset_evidence_sha256']=sha(Path(__file__).with_name('gpu_fault_evidence.py' if args.gpu_fault_test else 'gpu_reset_evidence.py'))
    process=None;created=False;durable_owner=None;pm_pending=False;reset_pending=False
    def save():
        path=args.output/'receipt.tmp'
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,'w') as stream:json.dump(report,stream,indent=2)
        path.replace(args.output/'receipt.json')
    def adb(*values,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,values)],text=True,timeout=timeout).replace('\r','')
    def sh(command):return checked_shell(command,lambda wrapped:adb('shell',wrapped)).strip()
    def observe(command):
        # Read-only reconnects observe the same operation. Never replay a mutation.
        while True:
            try:
                if sh('cat /proc/sys/kernel/random/boot_id')!=report['before']['boot']:
                    raise RuntimeError('Boot changed during PM observation')
                return sh(command)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,RemoteShellProtocolError):
                report['pm_observation']='waiting-for-same-device-transport';save();time.sleep(.5)
    def read(path):
        command='if test -f '+shlex.quote(path)+'; then cat '+shlex.quote(path)+'; fi'
        return observe(command) if bound_diagnostic and 'before' in report else sh(command)
    def pm_stats():
        return tuple(int(read('/sys/power/suspend_stats/'+name)) for name in ('success','fail'))
    def snapshot():
        miniapp={pid:proc_birth(sh('cat /proc/'+pid+'/stat')) for pid in sh('pidof miniapp').split()}
        return dict(boot=sh('cat /proc/sys/kernel/random/boot_id'),miniapp=miniapp,
            taint=int(sh('cat /proc/sys/kernel/tainted')),modules=sh('cat /proc/modules'),
            node=sh('if test -c /dev/mali0; then stat -c %i /dev/mali0; fi'),
            platform=sh('if test -d /sys/bus/platform/devices/ff320000.gpu; then stat -L -c %i /sys/bus/platform/devices/ff320000.gpu; fi'),
            override=sh('if test -f /sys/bus/platform/devices/ff320000.gpu/driver_override; then cat /sys/bus/platform/devices/ff320000.gpu/driver_override; fi'),
            rail_users=sh('for d in /sys/class/regulator/regulator.*; do if test -r "$d/name" && '
                'test "$(cat "$d/name")" = vdd_cpu_npu_gpu; then cat "$d/num_users"; fi; done'))
    def state():
        raw=read(work+'/gpu-owner-state');parsed=configparser.ConfigParser(interpolation=None)
        parsed.read_string(raw)
        return dict(parsed['owner'])
    def wait_pm_return(cancel_waiting=False):
        nonlocal pm_pending
        if cancel_waiting:
            observe('true')
            ready=read(work+'/pm-device-test-ready').splitlines()
            if len(ready)==6 and ready[-1]=='ready':
                if not ready[0].isdigit() or proc_birth(sh('cat /proc/'+ready[0]+'/stat'))!=ready[1]:
                    raise RuntimeError('Cannot cancel an unverified PM helper')
                sh('exec 3<>'+shlex.quote(work+'/pm-device-control')+'; printf "cancel\\n" >&3; exec 3>&-')
        while observe('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); '
                'if test "$e" = '+shlex.quote(remote+'/libexec/pm-device-test')+'; then echo pending; fi; done'):
            report['pm_observation']='waiting-for-remote-operation-return';save();time.sleep(.25)
        pm_pending=False
    def stop_durable():
        nonlocal durable_owner
        if durable_owner is None:return
        if pm_pending:wait_pm_return(cancel_waiting=True)
        if reset_pending:wait_reset_return(cancel_waiting=True)
        observe('true')
        current=state()
        if (current['session']!=session or current['generation']!=str(durable_owner['generation']) or
                current['boot']!=report['before']['boot']):raise RuntimeError('Durable owner identity changed')
        pid=current['pid']
        if current['phase']!='complete':
            if sh('readlink /proc/'+pid+'/exe')!=remote+'/libexec/pen-gpu-owner' or proc_birth(
                    sh('cat /proc/'+pid+'/stat'))!=current['birth']:raise RuntimeError('Durable worker identity changed')
            sh('exec 3<>'+shlex.quote(work+'/owner-control')+'; printf "stop\\n" >&3; exec 3>&-')
        while observe('if test -e /proc/'+pid+'/exe; then readlink /proc/'+pid+'/exe; fi')==remote+'/libexec/pen-gpu-owner':
            report['pm_observation']='waiting-for-native-owner-return';save();time.sleep(.1)
        final=state()
        if final['phase']!='complete' or read(work+'/gpu-owner-exit').splitlines()!=[
                session,str(durable_owner['generation']),pid,'released']:
            raise RuntimeError('Durable owner did not return its resources')
        durable_owner=None
    def wait_reset_return(cancel_waiting=False):
        nonlocal reset_pending
        if cancel_waiting:
            ready=read(work+'/gpu-reset-ready').splitlines()
            if len(ready)==6 and ready[-1]=='ready':
                if not ready[0].isdigit() or proc_birth(sh('cat /proc/'+ready[0]+'/stat'))!=ready[1]:
                    raise RuntimeError('Cannot cancel an unverified reset helper')
                sh('exec 3<>'+shlex.quote(work+'/gpu-reset-control')+'; printf "cancel\\n" >&3; exec 3>&-')
        while True:
            status=read(work+'/gpu-reset-child-exit').strip()
            if status:
                if not status.isdecimal() or not 0<=int(status)<=255:raise RuntimeError('Invalid reset child completion')
                reset_pending=False;return int(status)
            report['reset_observation']='waiting-for-the-same-reset-child-return';save();time.sleep(.25)
    def run_case(index,expected):
        nonlocal process,durable_owner,pm_pending,reset_pending
        case=dict(generation=index,expected=expected,state='launching');report['cases'].append(case);save()
        command=('exec env -i PATH=/usr/bin:/bin LANG=C HOME='+work+' TMPDIR='+work+
                 ' LD_LIBRARY_PATH='+remote+'/lib CHROMIUM_GPU_MODE=auto CHROMIUM_DRM_DEVICE=/dev/dri/card0 '+remote+'/libexec/pen-gpu-owner '+
                 remote+' '+work+' '+session+' '+str(index))
        with (args.output/('worker-'+str(index)+'.log')).open('x') as log:
            durable=bound_diagnostic and expected=='gpu'
            if durable:
                durable_owner=dict(generation=index)
                control=shlex.quote(work+'/owner-control')
                sh('umask 077; mkfifo '+control+'; exec 3<>'+control+'; setsid '+command[5:]+
                    ' <&3 3>&- >'+shlex.quote(work+'/worker-native.log')+' 2>&1 & '
                    'n=0; while test "$(sed -n 2p '+shlex.quote(work+'/gpu-owner-ready')+' 2>/dev/null)" != '+str(index)+
                    '; do n=$((n+1)); test "$n" -lt 450 || exit 70; sleep 0.1; done')
                process=None
            else:
                process=subprocess.Popen(['adb','-s',args.serial,'shell',command],stdin=subprocess.PIPE,
                    stdout=log,stderr=subprocess.STDOUT,text=True)
            deadline=time.monotonic()+45
            while time.monotonic()<deadline:
                ack=read(work+'/gpu-owner-ready').splitlines()
                if len(ack)==4 and ack[:2]==[session,str(index)] and ack[2].isdigit():break
                if process is not None and process.poll() is not None:raise RuntimeError('Native worker exited before ready publication')
                time.sleep(.1)
            else:raise RuntimeError('Ready observation timed out; native operation is not declared terminal')
            if ack[3]!=expected:raise RuntimeError('Native worker selected '+ack[3]+' instead of '+expected)
            active=state();case.update(state='ready',pid=ack[2],birth=active['birth'],journal=active,profile=ack[3]);save()
            borrowed='1' if args.existing_only else '0'
            owned=3 if expected=='gpu' and not args.existing_only else 0
            if (active['session']!=session or active['generation']!=str(index) or active['pid']!=ack[2] or
                    active['borrowed']!=borrowed or active['uncertain']!='0' or active['operation']!='-1' or
                    sum(':' in active['module'+str(i)] for i in range(3))!=owned):
                raise RuntimeError('Native ready journal does not prove this ownership mode/session')
            if sh('readlink /proc/'+ack[2]+'/exe')!=remote+'/libexec/pen-gpu-owner' or proc_birth(
                    sh('cat /proc/'+ack[2]+'/stat'))!=active['birth']:raise RuntimeError('Native process identity changed')
            if pm_enabled and expected=='gpu':
                original={name:read(path) for name,path in (
                    ('pm_test','/sys/power/pm_test'),('pm_print_times','/sys/power/pm_print_times'),
                    ('control','/sys/bus/platform/devices/ff320000.gpu/power/control'))}
                before_kernel=sh('dmesg')
                before_stats=pm_stats() if args.pm_deep_test else None
                parameters=[remote,ack[2],active['birth'],active['boot'],active['module2'].split(':')[2],active['trial']]
                command='exec env LD_LIBRARY_PATH='+shlex.quote(remote+'/lib')+' '+shlex.quote(remote+'/libexec/pm-device-test')+' '+' '.join(map(shlex.quote,parameters))
                if args.pm_deep_test:command+=' --deep'
                sh('umask 077; mkfifo '+shlex.quote(work+'/pm-device-control'))
                pm_pending=True
                launch='umask 077; setsid '+command[5:]+' </dev/null >'+shlex.quote(work+'/pm-device-native.log')+' 2>&1 &'
                sh(launch+' n=0; while test ! -f '+shlex.quote(work+'/pm-device-test-ready')+
                    '; do n=$((n+1)); test "$n" -lt 450 || exit 71; sleep 0.1; done')
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    ready=read(work+'/pm-device-test-ready').splitlines()
                    if len(ready)==6:break
                    time.sleep(.1)
                else:raise RuntimeError('No native PM helper ready identity')
                if (ready[2:]!=[active['boot'],active['module2'].split(':')[2],active['trial'],'ready'] or
                        not ready[0].isdigit() or sh('readlink /proc/'+ready[0]+'/exe')!=remote+'/libexec/pm-device-test' or
                        proc_birth(sh('cat /proc/'+ready[0]+'/stat'))!=ready[1]):
                    raise RuntimeError('PM helper identity mismatch')
                case['pm_helper_identity']=ready;save()
                try:sh('exec 3<>'+shlex.quote(work+'/pm-device-control')+'; printf "go\\n" >&3; exec 3>&-')
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired,RemoteShellProtocolError):
                    # USB may re-enumerate during the single already-launched PM call.
                    report['pm_observation']='lost-launch-reply';save()
                observe('true')
                if read(work+'/pm-device-test-ready').splitlines()==ready:
                    # The native helper consumes go once; a lost write reply is safe to retry
                    # only while that same verified helper still publishes ready.
                    sh('exec 3<>'+shlex.quote(work+'/pm-device-control')+'; printf "go\\n" >&3; exec 3>&-')
                wait_pm_return()
                (args.output/'pm-device-test.log').write_text(read(work+'/pm-device-native.log'))
                terminal=read(work+'/pm-device-test-result')
                current={name:read(path) for name,path in (
                    ('pm_test','/sys/power/pm_test'),('pm_print_times','/sys/power/pm_print_times'),
                    ('control','/sys/bus/platform/devices/ff320000.gpu/power/control'))}
                field='pm_deep' if args.pm_deep_test else 'pm_devices'
                case[field]=dict(original=original,after=current,
                    terminal=terminal,kernel_added=added_kernel_lines(before_kernel,observe('dmesg')),
                    same_owner=state()==active,physical_suspend_accepted=False);save()
                if terminal!='PM_DEVICE_TEST attempted=1 kernel_returned=1 restored=1 probe_returned=1' or current!=original:
                    raise RuntimeError('PM devices transaction failed or settings were not restored')
                if state()!=active:raise RuntimeError('GPU owner changed across bound PM test')
                if args.pm_deep_test:
                    native=json.loads(read(work+'/pm-device-deep-result.json'))
                    after_stats=pm_stats()
                    case[field].update(native=native,before_stats=before_stats,after_stats=after_stats,
                        wakeup_irq=read('/sys/power/pm_wakeup_irq'))
                    case[field]['callback_evidence']=verify_deep_evidence(case[field]['kernel_added'],
                        active['trial'],native,before_stats,after_stats)
                else:case[field]['callback_evidence']=verify_callbacks(case[field]['kernel_added'],active['trial'])
                save()
            if (args.gpu_reset_test or args.gpu_fault_test) and expected=='gpu':
                reset_stats=pm_stats();reset_kernel=sh('dmesg')
                control=shlex.quote(work+'/gpu-reset-control')
                sh('umask 077; mkfifo '+control)
                parameters=[remote,ack[2],active['birth'],active['boot'],active['module2'].split(':')[2],active['trial']]
                invocation=('env -i PATH=/usr/bin:/bin LANG=C HOME='+shlex.quote(work)+' TMPDIR='+shlex.quote(work)+
                    ' LD_LIBRARY_PATH='+shlex.quote(remote+'/gpu/mali/lib:'+remote+'/lib')+
                    ' LD_PRELOAD='+shlex.quote(remote+'/gpu/mali/lib/libpen-mali-gbm-compat.so')+' '+
                    shlex.quote(remote+'/libexec/gpu-reset-test')+' '+' '.join(map(shlex.quote,parameters)))
                # The detached shell waits for real child/group exit before publishing status.
                job=invocation+'; code=$?; printf "%d\\n" "$code" >'+shlex.quote(work+'/gpu-reset-child-exit')
                reset_pending=True
                sh('umask 077; setsid sh -c '+shlex.quote(job)+' </dev/null >'+
                    shlex.quote(work+'/gpu-reset-native.log')+' 2>&1 & '
                    'n=0; while test ! -f '+shlex.quote(work+'/gpu-reset-ready')+'; do '
                    'test ! -f '+shlex.quote(work+'/gpu-reset-child-exit')+' || exit 72; '
                    'n=$((n+1)); test "$n" -lt 450 || exit 73; sleep 0.1; done')
                ready=read(work+'/gpu-reset-ready').splitlines()
                if (len(ready)!=6 or ready[2:]!=[active['boot'],active['module2'].split(':')[2],active['trial'],'ready'] or
                        not ready[0].isdigit() or sh('readlink /proc/'+ready[0]+'/exe')!=remote+'/libexec/gpu-reset-test' or
                        proc_birth(sh('cat /proc/'+ready[0]+'/stat'))!=ready[1]):raise RuntimeError('Reset helper identity mismatch')
                case['reset_helper_identity']=ready;save()
                sh('exec 3<>'+control+'; printf "go\\n" >&3; exec 3>&-')
                code=wait_reset_return()
                result=json.loads(read(work+'/gpu-reset-result.json'))
                case['gpu_reset']=dict(result=result,child_code=code,same_owner=state()==active,fatal_recovery_accepted=False)
                (args.output/'gpu-reset.log').write_text(read(work+'/gpu-reset-native.log'))
                save()
                if args.gpu_fault_test:
                    from gpu_fault_evidence import verify_result
                else:
                    from gpu_reset_evidence import verify_result
                case['gpu_reset']['verified']=verify_result(result)
                if code or state()!=active:raise RuntimeError('Reset failed or changed native owner')
                if pm_stats()!=reset_stats or any('PM: suspend entry' in line for line in added_kernel_lines(reset_kernel,sh('dmesg'))):
                    raise RuntimeError('System suspend overlaps the reset observation')
            if durable:
                stop_durable();log.write(read(work+'/worker-native.log'))
            else:
                process.stdin.write('stop\n');process.stdin.flush();process.stdin.close()
                process.wait(timeout=45)
            terminal=state();exit_ack=read(work+'/gpu-owner-exit').splitlines()
            if (exit_ack!=[session,str(index),ack[2],'released'] or terminal['phase']!='complete' or
                    terminal['uncertain']!='0' or any(':' in terminal['module'+str(i)] for i in range(3))):
                raise RuntimeError('Native worker has no matching completed resource-return ACK')
            case.update(state='complete',terminal=terminal,exit_ack=exit_ack,
                adb_code=None if durable else process.returncode,transport_independent=durable);save()
    try:
        if sh('uname -m; uname -r').splitlines()!=['aarch64','5.10.160']:raise RuntimeError('Unsupported target')
        sh('test -z "$(pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess)"')
        report.update(before=snapshot(),kernel_before=sh('dmesg'));save()
        if not report['before']['miniapp']:raise RuntimeError('MiniApp must remain running during the component trial')
        if bool(report['before']['node'])!=args.existing_only:raise RuntimeError('GPU node does not match trial ownership mode')
        sh('umask 077; mkdir -m 700 '+remote+' && mkdir -m 700 '+work+' && printf %s '+token+' > '+remote+'/owner')
        created=True
        for name,(path,digest) in payload.items():
            target=remote+'/'+name
            sh('mkdir -p -m 700 '+shlex.quote(str(Path(target).parent)))
            adb('push',path,target,timeout=90)
            if sh('sha256sum '+shlex.quote(target)).split()[0]!=digest:raise RuntimeError('Payload transfer changed')
            sh('chmod '+('700' if name.startswith('libexec/') else '600')+' '+shlex.quote(target))
        sh('printf %s '+session+' > '+work+'/browser-session; chmod 600 '+work+'/browser-session')
        if args.rtc_preflight_only or args.pm_deep_test:
            before_alarm=read('/sys/class/rtc/rtc0/wakealarm')
            report['rtc_preflight']=dict(before_alarm=before_alarm);save()
            response=sh('exec env LD_LIBRARY_PATH='+shlex.quote(remote+'/lib')+' '+
                shlex.quote(remote+'/libexec/pm-device-test')+' --rtc-preflight '+shlex.quote(report['before']['boot']))
            after_alarm=read('/sys/class/rtc/rtc0/wakealarm')
            report['rtc_preflight'].update(response=response,after_alarm=after_alarm);save()
            if response!='RTC_PREFLIGHT fired=1 restored=1' or after_alarm!=before_alarm:
                raise RuntimeError('RTC preflight did not fire/restore')
        if not args.rtc_preflight_only and args.existing_only:run_case(1,'gpu')
        elif not args.rtc_preflight_only:
            run_case(1,'cpu-unavailable')  # First prove native transport/ABI with loading disabled.
            sh('printf "%s\\n" '+expected_policy+' > '+remote+'/gpu-kernel-policy; chmod 600 '+remote+'/gpu-kernel-policy')
            run_case(2,'gpu')
        report['status']='rtc-preflight-passed' if args.rtc_preflight_only else 'component-passed'
    except BaseException as error:
        report.update(status='failed',error=str(error));save()
    finally:
        try:
            if durable_owner is not None:stop_durable()
            if process is not None and process.poll() is None:
                try:process.stdin.write('stop\n');process.stdin.flush();process.stdin.close()
                except (BrokenPipeError,ValueError):pass
                process.wait(timeout=45)
            after=snapshot();report.update(after=after,kernel_after=sh('dmesg'))
            if 'before' in report:
                before=report['before']
                for key in ('boot','miniapp','modules','node','platform','override','rail_users'):
                    if before[key]!=after[key]:raise RuntimeError('Unrestored observed resource: '+key)
                if unexpected_taint(before['taint'],after['taint']):raise RuntimeError('Unexpected kernel taint')
                report['kernel_added']=added_kernel_lines(report['kernel_before'],report['kernel_after'])
                if args.gpu_fault_test and report.get('status')=='component-passed':
                    from gpu_fault_evidence import remaining_kernel_faults
                    trial=next(case['journal']['trial'] for case in report['cases'] if case.get('profile')=='gpu')
                    faults=remaining_kernel_faults(report['kernel_added'],trial)
                else:faults=kernel_faults(report['kernel_added'])
                if faults:raise RuntimeError('New kernel/GPU diagnostic requires review')
            if created:
                if sh('cat '+remote+'/owner')!=token:raise RuntimeError('Trial directory owner changed')
                sh('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in '+remote+'/*) exit 1;; esac; done')
                sh('rm -rf '+remote)
            report['restored']=True
        except BaseException as error:report['cleanup_error']=str(error)
        save()
    print(json.dumps({k:report.get(k) for k in ('serial','status','error','restored','cleanup_error')},indent=2))
    return 0 if report['status'] in ('component-passed','rtc-preflight-passed') and report['restored'] else 1


if __name__=='__main__':raise SystemExit(main())
