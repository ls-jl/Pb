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
"""Ordinary package without CDP/DRM lease/deadline; optional loopback capture site."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import re
import shlex
import subprocess
import time
import secrets
import zipfile
from native_session_readiness import presented_identity
from miniapp_rotation_trial import raw_point,EXPECTED,verify_launch_archive
from native_ime_limit_checks import scene_gate_ready
from native_app_registry import fresh_test_home
from remote_shell import checked_shell

APP='8001237796221269'
PKG='/userdisk/secondary/miniapp/data/mini_app/pkg/'+APP
WORK=PKG+'/data/browser/chromium'
RUNTIME=PKG+'/a/assets/browser-runtime'
PROJECT=Path(__file__).resolve().parents[2]

def ordinary_configuration(receipt,manifest,gpu=False):
    assert receipt.get('appid')==manifest.get('appid')==APP
    props=manifest.get('props',{})
    expected={'gpu_mode':'auto' if gpu else 'off','distribution_variant':'gpu-private' if gpu else 'cpu-clean','diagnostic_capture':False,
        'diagnostics':False,'diagnostic_timeout_seconds':0,'touch_trial':True,
        'keyboard_backend':'auto','test_url':'','gpu_startup_override':''}
    assert all(key in receipt and type(receipt[key]) is type(value) and receipt[key]==value
        for key,value in expected.items()),'Explicit ordinary configuration required'
    expected_props={'browser_engine':'chromium','development_no_sandbox':True,'browser_gpu_mode':'auto' if gpu else 'off',
        'browser_diagnostic_capture':False,'browser_diagnostics':False,'browser_diagnostic_timeout_seconds':0,
        'browser_input_enabled':True,'keyboard_backend':'auto','browser_test_url':'',
        'browser_gpu_startup_override':''}
    assert all(key in props and type(props[key]) is type(value) and props[key]==value
        for key,value in expected_props.items()),'Sealed MiniApp flags do not match ordinary receipt'

def listening_ports(raw):
    lines=raw.splitlines()
    assert lines and 'local_address' in lines[0],'Unreadable socket table'
    ports=set()
    for line in lines[1:]:
        fields=line.split();assert len(fields)>=4,'Malformed socket table'
        if fields[3]=='0A':ports.add(int(fields[1].rsplit(':',1)[1],16))
    return ports

def ordinary_taint_transition(before,after,gpu,module_log):
    assert before.isdecimal() and after.isdecimal(),'Unknown kernel taint state'
    start,current=int(before),int(after)
    changed=start^current
    if changed:
        assert gpu and changed==4096 and (current&start)==start and all(line in module_log.splitlines()
            for line in ('Pen GPU owner: loaded owned module=pen_gpu_power',
                         'Pen GPU owner: loaded owned module=pen_gpu_platform',
                         'Pen GPU owner: loaded owned module=bifrost_kbase')), 'Unexpected kernel taint transition'
    return dict(before=start,after=current,owned_out_of_tree_added=bool(changed))

def new_kernel_diagnostics(before,after):
    anchor=before.splitlines()[-16:];lines=after.splitlines()
    assert len(anchor)==16,'Insufficient kernel log baseline'
    positions=[i for i in range(len(lines)-15) if lines[i:i+16]==anchor]
    assert len(positions)==1,'Kernel log continuity lost or ambiguous'
    return [line for line in lines[positions[0]+16:] if re.search(
        r'WARNING:|BUG:|Oops:|Underflow of regulator enable count',line)]

def global_keyboard_open(app_log,request_id,kind='address'):
    assert kind in ('address','web_input')
    rows=re.findall(r'keyboard global request id='+re.escape(request_id)+r' kind='+re.escape(kind)+r' uuid=([^\s]*)(?=\s|$)',app_log)
    if not rows:return None
    assert len(rows)==1 and rows[0] not in ('','empty'),'Missing UUID or repeated global open for this request'
    # A UUID proves only acceptance, never visibility or successful input.
    return {'uuid':rows[0]}

def global_keyboard_terminal(app_log,native_log,request_id,expected):
    assert expected in ('confirmed','cancelled')
    native=re.findall(r'Pen keyboard completion id='+re.escape(request_id)+r' status=(\S+)(?=\s|$)',native_log)
    ready=re.findall(r'keyboard backend ready backend=global evidence=(confirmed|cancelled) id='
        +re.escape(request_id)+r'(?=\s|$)',app_log)
    for values in (native,ready):
        assert not values or values==[expected],'Duplicate or unexpected terminal for this request'
    if not native or not ready:return None
    hidden=bool(re.search(r'keyboard backend ready backend=global evidence=page_hide id='
        +re.escape(request_id)+r'(?=\s|$)',app_log))
    return {'terminal':expected,'page_hide_observed':hidden}

def launcher_button(width,height,pixel):
    assert (width,height) in ((960,266),(568,1210)),'Unexpected framework capture geometry'
    points=[(x,y) for y in range(height) for x in range(width)
        if max(abs(a-b) for a,b in zip(pixel((x,y)),(121,214,107)))<=3]
    assert len(points)>2000,'No actual launcher button in MiniApp capture'
    left=min(x for x,y in points);right=max(x for x,y in points)
    top=min(y for x,y in points);bottom=max(y for x,y in points)
    assert 108<=right-left+1<=114 and 32<=bottom-top+1<=38,'Ambiguous launcher control'
    return (left+right)/2,(top+bottom)/2

def require_image_module():
    from PIL import Image
    return Image

def verify_ordinary_archive(path,gpu=False):
    receipt=json.loads((path.parent/'package-receipt.json').read_text())
    with path.open('rb') as stream:archive_hash=hashlib.file_digest(stream,'sha256').hexdigest()
    assert archive_hash==receipt['archive_sha256'],'Archive differs from its receipt'
    with zipfile.ZipFile(path) as archive:
        assert len(archive.namelist())==len(set(archive.namelist()))
        assert {'assets/browser-runtime/pen_browser','assets/browser-runtime/browser-supervisor',
            'assets/browser-runtime/libexec/browser-spawn','libs/libjsapi_browser_12345.so'}<=set(archive.namelist()),'Incomplete native runtime'
        ordinary_configuration(receipt,json.loads(archive.read('manifest.json')),gpu)
        assert hashlib.sha256(archive.read('libs/libjsapi_browser_12345.so')).hexdigest()==receipt['jsapi_sha256'], 'JSAPI differs from its receipt'
        runtime_manifest=archive.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(runtime_manifest).hexdigest()==receipt['runtime_manifest_sha256']
        metadata=json.loads(runtime_manifest)
        assert 'pen_browser/pen_renderer_status.h' in metadata.get('embedder_inputs',{}),'Rebuild for native renderer status evidence before this collector is used'
        assert metadata['distribution_variant']==('gpu-private' if gpu else 'cpu-clean')
        assert metadata.get('mpp_backend')=='direct','Disputed decoder is not accepted in this candidate'
        assert not any('wpe-runtime' in name or 'WPEWebKit' in name or 'content_shell' in name or 'libv4l-rkmpp' in name
            for name in archive.namelist()),'Another engine or disputed decoder escaped into ordinary package'
        if not gpu:
            assert not any('/gpu/mali/' in name or name.endswith('.ko') for name in archive.namelist()),'Private GPU escaped into CPU package'
        assert 'assets/browser-runtime/run.sh' not in archive.namelist()
    return receipt,metadata

def verify_ordinary_launch_archive(path,gpu=False):
    receipt=json.loads((path.parent/'package-receipt.json').read_text())
    verify_launch_archive(path,receipt)
    return verify_ordinary_archive(path,gpu)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--gpu-actions',action='store_true',help='Actual scoped Mali profile; CPU fallback is not GPU acceptance')
    parser.add_argument('--retained-gpu-ownership',type=Path,help='Explicit same-boot Orange ownership receipt; preserve its existing modules')
    parser.add_argument('--capture-actions',action='store_true',help='Ordinary camera/PDM consent; GPU requires explicit retained Orange ownership')
    parser.add_argument('--capture-frame-actions',action='store_true',help='Separate measured X7 cross-origin source-ownership trial')
    parser.add_argument('--capture-send-actions',action='store_true',help='Separate ordinary CPU/native real-source independent RTC sender')
    parser.add_argument('--capture-send-software-actions',action='store_true',help='Explicit measured decoder-only Orange H264 software control; never native MPP acceptance')
    parser.add_argument('--ime-long-text-actions',action='store_true',help='Natural global-keyboard long-field confirm/edit/cancel on the measured native X7')
    parser.add_argument('--host-scene-observation',action='store_true',help='Bounded read-only authority observer during the isolated capture round')
    parser.add_argument('--remote-media-host',type=Path,help='Explicit owned host Chrome receiver for the real-source trial only')
    parser.add_argument('--fixture-directory',type=Path,help='Owned loopback-only ordinary capture fixture')
    parser.add_argument('--browser-mode',choices=tuple(EXPECTED),default='native',help='Measured display preference for isolated ordinary capture')
    args=parser.parse_args();q=shlex.quote
    assert not args.capture_send_software_actions or (args.capture_send_actions and args.serial=='MEB0400008900794' and
        not args.gpu_actions and args.browser_mode=='native'),'Software send control belongs only to the isolated native Orange CPU sender'
    assert not args.retained_gpu_ownership or (args.gpu_actions and args.serial=='MEB0400008900794'), \
        'Retained legacy GPU requires the explicit measured Orange GPU trial'
    assert not args.ime_long_text_actions or (args.serial=='MEB0400008900794' and args.browser_mode=='native' and
        (not args.gpu_actions or args.retained_gpu_ownership) and not args.capture_actions and not args.capture_frame_actions and not args.capture_send_actions and
        not args.host_scene_observation and not args.remote_media_host and args.fixture_directory), \
        'Long-field IME requires its isolated measured native X7 path; GPU also requires retained ownership'
    needs_fixture=args.capture_actions or args.ime_long_text_actions
    assert not args.host_scene_observation or args.capture_actions,'Host-scene observation belongs to an explicit capture trial'
    assert not args.capture_send_actions or (args.capture_actions and not args.capture_frame_actions and
        not args.gpu_actions and args.browser_mode=='native' and args.remote_media_host and args.serial=='MEB0400008900794'), \
        'Real-source sender requires isolated native CPU capture and an explicit host receiver'
    assert bool(args.remote_media_host)==args.capture_send_actions,'Host receiver only belongs to the real-source trial'
    assert not args.capture_frame_actions or (args.capture_actions and (not args.gpu_actions or args.retained_gpu_ownership) and args.serial=='MEB0400008900794'), \
        'Ordinary cross-origin capture requires the measured X7 capture path; GPU needs retained ownership'
    assert bool(args.fixture_directory)==needs_fixture
    assert args.browser_mode=='native' or (args.capture_actions and (not args.gpu_actions or args.retained_gpu_ownership)),'Rotated ordinary mode requires an isolated measured capture trial'
    gpu_capture=args.capture_actions and args.gpu_actions
    assert not gpu_capture or (args.retained_gpu_ownership and args.serial=='MEB0400008900794'), \
        'GPU capture requires the explicit measured retained Orange trial'
    panel_width,panel_height,panel_rotation=EXPECTED[args.browser_mode]
    receipt,metadata=verify_ordinary_launch_archive(args.archive,args.gpu_actions)
    if args.retained_gpu_ownership:
        assert metadata.get('gpu_kernel_policy')=='existing-device-only','Retained module trial must never autoload or unload'
        with zipfile.ZipFile(args.archive) as package:
            assert not any(name.endswith('.ko') for name in package.namelist()),'Retained module trial must not package a KO'
    if args.capture_actions:
        assert metadata.get('capture_policy')=='system-ask'
        if args.capture_send_actions:
            assert receipt.get('mpp_encoder') is True and metadata.get('mpp_encoder_inputs',{}).get('inputs',{}).get('kind')=='native-production-mpp-encoder' and \
                metadata['mpp_encoder_inputs']['inputs'].get('encoder_abi_version')==2, \
                'Real-source send needs the packaged native encoder'
        assert metadata.get('embedder_inputs',{}).get('pen_browser/pen_web_dialog_state.h')==hashlib.sha256(
            (PROJECT/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest(),'Consent geometry header differs from the packaged engine'
    Image=require_image_module()
    archive_hash=receipt['archive_sha256']
    def adb(*command,timeout=90):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],stdin=subprocess.DEVNULL,
            text=True,encoding='utf-8',errors='surrogateescape',timeout=timeout).replace('\r','')
    def shell(command,timeout=90):
        return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def stopped():return not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true')
    sockets={}
    def ports():
        ipv4=listening_ports(shell('cat /proc/net/tcp'))
        ipv6=shell("if [ -e /proc/net/tcp6 ]; then cat /proc/net/tcp6; else echo IPV6_TABLE_ABSENT; fi")
        sockets['ipv6_table_available']=ipv6!='IPV6_TABLE_ABSENT'
        return ipv4|(listening_ports(ipv6) if sockets['ipv6_table_available'] else set())
    architecture,hostname=shell('uname -m'),shell('hostname')
    assert architecture=='aarch64' and hostname.startswith('YoudaoDictionaryPen-'),'Unsupported dictionary-pen architecture or host'
    assert not shell('pidof pen_browser weston browser-supervisor pen-vis-copy wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    for root in (PKG,PKG.replace('/secondary/','/'),'/userdata/miniapp/data/mini_app/pkg/'+APP):
        assert shell('test -e '+q(root)+' -o -L '+q(root)+' && echo occupied || echo fresh')=='fresh', \
            'Preserve existing test app/data in either installation root'
    cfg=json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    screen=cfg['screen'];touch=cfg['device']['tp']
    if args.capture_actions:
        from capture_trial_profile import capture_trial_profile
        capture_trial_profile('meb').validate(args.serial,screen)
    assert (screen['width'],screen['height'],screen['direction'],screen['tp_direction'],screen['tp_xoffset'],screen['tp_yoffset'])==(960,266,270,270,113,0),'Other SKU needs its own physical collector'
    assert isinstance(touch,str) and touch.startswith('/dev/input/')
    registry=json.loads(shell('cat /etc/miniapp/resources/local_packages.json'))
    home=fresh_test_home(registry,APP)
    assert 9222 not in ports(),'Existing debugger port is not owned by this trial'
    if needs_fixture:assert 49153 not in ports(),'Loopback fixture port is already occupied'
    from retained_gpu_trial import RetainedGpuTrial
    module_guard=RetainedGpuTrial(shell,args.serial,args.retained_gpu_ownership,metadata.get('gpu_kernel_policy'))
    miniapp=shell('pidof miniapp');assert miniapp.isdecimal()
    birth=shell("awk '{print $22}' /proc/"+miniapp+'/stat')
    crash=shell('cat /tmp/app_crash_count');taint=shell('cat /proc/sys/kernel/tainted')
    kernel_before=shell('dmesg') if args.gpu_actions else ''
    def verify_host():
        assert shell('pidof miniapp')==miniapp and shell("awk '{print $22}' /proc/"+miniapp+'/stat')==birth, 'MiniApp identity changed'
        assert shell('cat /tmp/app_crash_count')==crash,'Framework crash counter changed'
        observed=shell('cat /proc/sys/kernel/tainted')
        evidence['taint_transition']=ordinary_taint_transition(taint,observed,args.gpu_actions,
            log() if observed!=taint else '')
    args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    remote='/userdisk/pen-ordinary-'+str(time.time_ns());installed=False;created=False;owner=None;keyboard=None
    device_fixture=mic_route=camera_format=receiver=forward_port=host_probe=None
    launched=False
    capture_token=secrets.token_hex(16) if needs_fixture else ''
    capture_geometry=None
    evidence={'kind':'ordinary_gpu_miniapp_trial' if args.gpu_actions else 'ordinary_cpu_miniapp_trial','archive_sha256':archive_hash,
        'device':dict(serial=args.serial,architecture=architecture,hostname=hostname,screen=screen,touch_device=touch),
        'home_app_id':home,'crash_counter_before':crash,'taint_before':taint,
        'miniapp_pid':miniapp,'miniapp_birth':birth,'outcome':'preflight','restored':False,
        'no_cdp_client':not args.capture_send_actions,'no_pen_cdp_client':True,
        'host_cdp_client':args.capture_send_actions,'no_drm_capture_client':True,
        'no_fixture_server':not needs_fixture,'offline_home':'about:blank','socket_tables':sockets}
    evidence['module_guard']=module_guard.receipt
    evidence['module_guard_source_sha256']=hashlib.sha256(Path(__file__).with_name('retained_gpu_trial.py').read_bytes()).hexdigest()
    evidence['collector_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('ordinary_package_trial.py','native_session_readiness.py','native_ime_limit_checks.py',
            'miniapp_rotation_trial.py','collect_gpu_scope.py','rotation_chrome_fixture.cc','native_app_registry.py')}
    evidence['fixture_store_source_sha256']=hashlib.sha256((PROJECT/'chromium/embedder/pen_browser_store.cc').read_bytes()).hexdigest()
    headroom_checks=True;last_headroom_check=0
    if gpu_capture:
        from ordinary_lifecycle_trial import record_headroom
        evidence['headroom_observation']={}
        for name in ('ordinary_lifecycle_trial.py','native_rotated_chrome_checks.py'):
            evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    def memory_guard(startup=False):
        nonlocal last_headroom_check
        if not gpu_capture or not headroom_checks:return
        now=time.monotonic()
        if startup or now-last_headroom_check>=.5:
            record_headroom(shell('cat /proc/meminfo'),evidence['headroom_observation'],(192 if startup else 80)*1024)
            last_headroom_check=now
    def capture_shell(command):
        memory_guard()
        value=shell(command)
        memory_guard()
        return value
    if args.ime_long_text_actions:
        for name in ('ordinary_ime_long_checks.py','ordinary_capture_frame_checks.py','device_privacy_fixture.py','privacy_http.c'):
            evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.capture_actions:
        if args.host_scene_observation:
            for name in ('capture_host_probe.py','capture_host_probe.cc'):
                evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('ordinary_capture_checks.py','device_privacy_fixture.py','privacy_http.c','capture_trial_profile.py',
                'native_capture_audio_checks.py','native_capture_camera_checks.py'):
            evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        if args.capture_frame_actions:
            for name in ('ordinary_capture_frame_checks.py','native_capture_frame_checks.py'):
                evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        if args.capture_send_actions:
            for name in ('ordinary_capture_send_checks.py','ordinary_capture_frame_checks.py','native_capture_frame_checks.py',
                    'native_remote_rtc.py','native_media_resources.py','native_process_sample.py','native_mpp_codec_trial.py','native_fd_snapshot.py'):
                evidence['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        evidence['capture_geometry_source_sha256']=hashlib.sha256((PROJECT/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest()
    if args.gpu_actions:(args.output/'kernel-before.txt').write_text(kernel_before+'\n')
    def wait(test,label,seconds=15):
        limit=time.monotonic()+seconds
        while time.monotonic()<limit:
            memory_guard()
            result=test()
            if result:return result
            time.sleep(.1)
        raise AssertionError(label)
    def log():return shell('cat '+q(WORK+'/chromium.log'))
    def inject(x,y,raw=False,panel=False):
        memory_guard()
        verify_host()
        info=shell(q(remote+'/touch')+' '+q(touch)+' info; echo INPUT_STATUS:$?').splitlines()
        assert info[-1]=='INPUT_STATUS:0' and json.loads(info[0])['active_contacts']==0,'Another contact is active'
        if not raw:
            viewport=(panel_width,panel_height,panel_rotation) if panel else (960,266,270)
            x,y=raw_point(x,y,*viewport,crop=(113,378,0,960))
        assert shell(q(remote+'/touch')+' '+q(touch)+f' tap {x} {y}; echo INPUT_STATUS:$?')=='INPUT_STATUS:0','Touch command failed'
        time.sleep(.3)
    def choose_panel(x,y,number,panel=False):
        offset=len(log());inject(x,y,panel=panel)
        wait(lambda:re.search(r'Pen panel='+str(number)+r' epoch=',log()[offset:]),'Native panel '+str(number)+' did not open')
    def finish_fixture_home(trial,session):
        start=time.monotonic();shell('miniapp_cli start '+home+' index')
        wait(stopped,'Ordinary Home did not stop fixture session')
        trial['home_cleanup_seconds']=round(time.monotonic()-start,3)
        exits=re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log(),re.MULTILINE)
        trial['exit_status']=next(json.loads(row) for row in reversed(exits) if json.loads(row).get('session')==session)
        assert trial['exit_status']['reason']=='host_stop' and trial['exit_status']['shutdown']=='orderly'
        assert 'storage callbacks completed' in log() and 9222 not in ports()
        return session
    def renderer_checks(trial,panel_layout=False):
        from native_rotated_chrome_checks import chrome_points
        width,height=(panel_width,panel_height) if panel_layout else (960,266)
        points=chrome_points(width,height,80 if width<height else 44)
        choose_panel(*points['buttons'][2],1,panel=panel_layout)
        choose_panel(*points['buttons'][4],2,panel=panel_layout)
        choose_panel(*points['menu'][5],3,panel=panel_layout)
        offset=len(log());choose_panel(*points['rows'][0],4,panel=panel_layout)
        def renderer_status():
            rows=re.findall(r'Pen renderer status=(\S+) essential=([01]) hardware=([01]) compositing=(\S+) mali=([01])',log()[offset:])
            if not rows:return None
            result=rows[-1]
            if args.gpu_actions:return result if result==('gpu','1','1','enabled','1') else None
            return result if result[0]=='cpu-off' else None
        trial['renderer_status']=wait(renderer_status,'No actual native renderer state matching the requested profile')
        scope='scoped' if args.gpu_actions else 'cpu-vpu-released'
        trial['driver_scope']=json.loads(subprocess.check_output([sys.executable,
            str(Path(__file__).with_name('collect_gpu_scope.py')),'--serial',args.serial,'--runtime',RUNTIME,'--scope',scope],
            stdin=subprocess.DEVNULL,text=True,timeout=45))
        inject(*points['buttons'][4],panel=panel_layout)
    def exercise_round(index,previous):
        nonlocal owner,keyboard,host_probe
        owner=None
        trial={'index':index}
        evidence.setdefault('rounds',[]).append(trial)
        before_name='launcher-before-'+str(index)+'.png'
        shell('miniapp_cli capture '+q(remote+'/'+before_name))
        adb('pull',remote+'/'+before_name,args.output/before_name)
        image=Image.open(args.output/before_name).convert('RGB')
        point=launcher_button(*image.size,image.getpixel)
        trial['launcher_start']={'point':point,'physical_click':True,'capture':before_name}
        memory_guard(startup=True)
        start=time.monotonic();inject(*point)
        def ready():
            session=shell('cat '+q(WORK+'/browser-session')+' 2>/dev/null || true')
            marker=shell('cat '+q(WORK+'/browser-ready')+' 2>/dev/null || true')
            identity=presented_identity(session,marker,shell('cat '+q(WORK+'/browser.pid')+' 2>/dev/null || true'),previous,RUNTIME,WORK)
            if not identity:return None
            pid=identity['pid']
            assert shell('readlink /proc/'+pid+'/exe')==RUNTIME+'/browser-supervisor'
            assert shell("awk '{print $22}' /proc/"+pid+'/stat')==identity['starttime']
            return session,identity
        session,owner=wait(ready,'No fresh native first presentation',30)
        trial.update(session=session,owner=owner,ready_seconds=round(time.monotonic()-start,3))
        assert shell('cat '+q(WORK+'/gpu-profile'))==('gpu' if args.gpu_actions else 'cpu-off'),'Actual startup profile differs; do not accept CPU fallback as GPU'
        assert shell('test ! -e '+q(WORK+'/capture-endpoint')+' && echo absent')=='absent'
        assert 9222 not in ports(),'Ordinary runtime opened the CDP listener'
        commands=[]
        for pid in shell('pidof pen_browser').split():
            if shell('readlink /proc/'+pid+'/exe')!=RUNTIME+'/pen_browser':continue
            command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
            assert not any(flag in command for flag in ('--remote-debugging','--pen-diagnostics','--pen-diagnostic-timeout'))
            commands.append({'pid':pid,'kind':re.search(r'--type=([^ ]+)',command)[1] if '--type=' in command else 'browser'})
        assert commands
        trial['ordinary_processes']=commands
        if args.ime_long_text_actions:
            if args.gpu_actions:renderer_checks(trial)
            from ordinary_ime_long_checks import run_ordinary_ime_long
            def track_request(value):
                nonlocal keyboard
                keyboard=value
            run_ordinary_ime_long(shell,inject,WORK,session,capture_token,trial,track_request,
                global_keyboard_open,global_keyboard_terminal)
            return finish_fixture_home(trial,session)
        if args.capture_actions:
            if args.host_scene_observation:
                from capture_host_probe import CaptureHostProbe
                host_probe=CaptureHostProbe(args.serial,shell,adb,remote,WORK,session,args.output)
                trial['host_scene_observer']=host_probe.start()
            assert shell('cat '+q(WORK+'/display-mode'))==args.browser_mode
            text=shell('cat '+q(WORK+'/weston.log'))
            matches=re.findall(r'panel=(\d+)x(\d+) rotation=(\d+) crop=(-?\d+)\.\.(-?\d+),(-?\d+)\.\.(-?\d+)',text)
            assert matches and tuple(map(int,matches[-1]))==(panel_width,panel_height,panel_rotation,113,378,0,960),'Ordinary display resolver differs from measured mode'
            trial['browser_mode']=args.browser_mode
            if args.gpu_actions:renderer_checks(trial,True)
            if args.capture_send_actions:
                from ordinary_capture_send_checks import run_ordinary_capture_send
                from native_fd_snapshot import snapshot_fds
                run_ordinary_capture_send(shell,lambda x,y:inject(x,y,panel=True),WORK,RUNTIME,session,
                    capture_token,capture_geometry,trial,receiver,
                    fd_reader=lambda pid,birth,exe:snapshot_fds(shell,remote+'/proc-fds',pid,birth,exe),
                    software_encoder=args.capture_send_software_actions)
            elif args.capture_frame_actions:
                from ordinary_capture_frame_checks import run_ordinary_capture_frame as capture_checks
            else:
                from ordinary_capture_checks import run_ordinary_capture as capture_checks
            if not args.capture_send_actions:
                capture_checks(capture_shell,lambda x,y:inject(x,y,panel=True),WORK,RUNTIME,session,capture_token,capture_geometry,trial)
            return finish_fixture_home(trial,session)
        renderer_checks(trial)
        app_log='/userdata/applog/YD_PEN_APP.log'
        log_offset=int(shell('stat -c %s '+q(app_log)))
        learned=shell('cat '+q(WORK+'/keyboard/backend.json')+' 2>/dev/null || true')
        trial['backend_learned_before_open']=bool(learned)
        assert bool(learned)==bool(index),'Auto discovery did not survive the ordinary page lifecycle'
        inject(210,22)
        def request():
            raw=shell('cat '+q(WORK+'/keyboard/requests/current.json')+' 2>/dev/null || true')
            value=json.loads(raw) if raw else None
            return value if value and value.get('session')==session and value.get('kind')=='address' else None
        keyboard=wait(request,'No ordinary native address keyboard request')
        assert keyboard.get('text')=='about:blank','Ordinary editor did not use the owned offline home'
        wait(lambda:shell('cat '+q(WORK+'/input-enabled'))=='0','IME did not own foreground')
        def keyboard_log():
            assert int(shell('stat -c %s '+q(app_log)))>=log_offset,'Framework log truncated during keyboard trial'
            return shell('tail -c +'+str(log_offset+1)+' '+q(app_log))
        accepted=wait(lambda:global_keyboard_open(keyboard_log(),keyboard['id']),
            'No global call acceptance for this exact keyboard request')
        enables=shell('cat '+q(WORK+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        terminal='confirmed' if index==0 else 'cancelled'
        time.sleep(1)
        native_offset=len(log())
        assert not re.search(r'Pen keyboard completion id='+re.escape(keyboard['id'])+r'(?=\s|$)',log()),'Keyboard completed before physical terminal action'
        assert shell('cat '+q(WORK+'/input-enabled'))=='0','IME authority ended before physical terminal action'
        inject(*( (339,64) if index==0 else (148,925) ),raw=True)
        completion=wait(lambda:global_keyboard_terminal(keyboard_log(),log()[native_offset:],keyboard['id'],terminal),
            'Natural IME '+terminal+' did not complete in both bridge and browser')
        wait(lambda:shell('cat '+q(WORK+'/input-enabled'))=='1' and scene_gate_ready(shell('cat '+q(WORK+'/weston.log')),enables),'IME did not return scene authority')
        backend=json.loads(shell('cat '+q(WORK+'/keyboard/backend.json')))
        assert backend.get('backend')=='global','Valid terminal did not persist the global backend'
        (args.output/('round-'+str(index)+'-keyboard.log')).write_text(keyboard_log()+'\n')
        trial['keyboard']={'kind':'address','backend':'global','natural_confirm':index==0,
            'natural_cancel':index==1,'unchanged_text':True,'request_id':keyboard['id'],
            'call_accepted':bool(accepted),'terminal_evidence':completion}
        keyboard=None
        choose_panel(920,22,2)
        log_offset=int(shell('stat -c %s '+q(app_log)))
        start=time.monotonic();inject(840,22)
        wait(stopped,'Native power did not stop children')
        trial['power_cleanup_seconds']=round(time.monotonic()-start,3)
        receipts=re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log(),re.MULTILINE)
        status=next(json.loads(row) for row in reversed(receipts) if json.loads(row).get('session')==session)
        assert status['reason']=='user_shutdown' and status['code']==74,status
        assert 'storage callbacks completed' in log()
        returned=wait(lambda:shell('tail -c +'+str(log_offset+1)+' '+q(app_log)+" | grep 'wpe leave frame:' || true"),'No MiniApp exit-return notification')
        assert '浏览器已关闭' in returned,returned
        time.sleep(.6)
        after_name='launcher-after-'+str(index)+'.png'
        shell('miniapp_cli capture '+q(remote+'/'+after_name));adb('pull',remote+'/'+after_name,args.output/after_name)
        after=Image.open(args.output/after_name).convert('RGB')
        new_point=launcher_button(*after.size,after.getpixel)
        def label(frame,center):
            x,y=map(int,center);return frame.crop((x-54,y-15,x+54,y+15)).tobytes()
        assert label(image,point)==label(after,new_point),'Launcher button remains in busy label state'
        trial['launcher_label_restored']=True
        trial.update(launcher_capture=after_name,return_message='浏览器已关闭',exit_status=status)
        for name in ('chromium.log','weston.log'):
            adb('pull',WORK+'/'+name,args.output/('round-'+str(index)+'-'+name),timeout=30)
        return session
    try:
        memory_guard(startup=True)
        if args.capture_actions:
            from native_capture_audio_checks import owned_mic_route
            from native_capture_camera_checks import owned_camera_format
            candidate=owned_mic_route(shell,evidence);candidate.__enter__();mic_route=candidate
            candidate=owned_camera_format(shell,evidence);candidate.__enter__();camera_format=candidate
        shell('mkdir -m 700 '+q(remote));created=True
        if needs_fixture:
            from device_privacy_fixture import DevicePrivacyFixture
            fixture_name='ime-controls.html' if args.ime_long_text_actions else 'remote-rtc-seat.html' if args.capture_send_actions else 'capture-frame.html' if args.capture_frame_actions else 'capture-ordinary.html'
            device_fixture=DevicePrivacyFixture(args.serial,adb,shell,args.fixture_directory.resolve(strict=True),remote,args.output,
                (fixture_name,),rtc_session=capture_token if args.capture_send_actions else None)
            evidence['device_fixture']=device_fixture.start()
            if args.capture_send_actions:
                from native_remote_rtc import HostCaptureReceiver,HostSoftwareCaptureReceiver,FixedRTCSession
                evidence['signaling_forward_attempted']=True
                forward_port=adb('forward','tcp:0','tcp:49153').strip()
                assert forward_port.isdecimal() and 1024<=int(forward_port)<=65535,'No owned signaling forward'
                evidence['signaling_forward']=dict(host_port=int(forward_port),device_port=49153,serial=args.serial)
                receiver_class=HostSoftwareCaptureReceiver if args.capture_send_software_actions else HostCaptureReceiver
                receiver=receiver_class('http://127.0.0.1:'+forward_port,FixedRTCSession(capture_token),args.output,args.remote_media_host)
        adb('push',args.archive,remote+'/test.amr')
        # A framework install can outlive its CLI; this fresh app is already
        # owned and must be uninstalled even if the reply never arrives.
        installed=True
        assert '"ret": 0' in shell('miniapp_cli install '+q(remote+'/test.amr'),timeout=180)
        evidence['install_response_confirmed']=True
        binary=args.output/'touch'
        subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
            '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
            str(PROJECT/'tools/diagnostics/evdev_touch_injector.c'),'-o',str(binary)],check=True,timeout=30)
        subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
        adb('push',binary,remote+'/touch');shell('chmod 700 '+q(remote+'/touch'))
        fixture=args.output/'fixture';sdk='/srv/Pb-build/sdk/debian12-arm64'
        subprocess.run(['clang++-18','--target=aarch64-buildroot-linux-gnu',
            '--gcc-toolchain=/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1','--sysroot='+sdk,
            '-fuse-ld=lld-18','-std=c++17','-O2','-Wall','-Wextra','-Werror',
            '-I'+str(PROJECT/'chromium/embedder'),'-I'+sdk+'/usr/include/glib-2.0',
            '-I'+sdk+'/usr/lib/aarch64-linux-gnu/glib-2.0/include',
            str(PROJECT/'chromium/tests/rotation_chrome_fixture.cc'),str(PROJECT/'chromium/embedder/pen_browser_store.cc'),
            '-lsqlite3','-lglib-2.0','-o',str(fixture)],check=True,timeout=120)
        subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(fixture)],check=True,timeout=30)
        if args.capture_send_actions:
            from native_fd_snapshot import build_probe
            probe,evidence['fd_probe']=build_probe(PROJECT,args.output)
            adb('push',probe,remote+'/proc-fds');shell('chmod 700 '+q(remote+'/proc-fds'))
        evidence['helpers']={name:hashlib.sha256((args.output/name).read_bytes()).hexdigest()
            for name in ('touch','fixture')+(('proc-fds',) if args.capture_send_actions else ())}
        adb('push',fixture,remote+'/fixture');shell('chmod 700 '+q(remote+'/fixture'))
        launched=True
        shell('miniapp_cli start '+APP+' browser');time.sleep(1)
        assert stopped(),'Launcher auto-started browser'
        shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK))
        if args.ime_long_text_actions:
            fixture_url='http://127.0.0.1:49153/ime-controls.html?long=1&ordinary=1&session='+capture_token
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/fixture')+' '+q(WORK+'/chromium')+' '+q(fixture_url)+' ime-long; echo SEED_STATUS:$?')
            assert seeded.splitlines()==['IME_LONG_FIXTURE_READY','SEED_STATUS:0'],'Fresh long-field fixture setup failed'
            evidence['offline_home']=fixture_url
        elif args.capture_actions:
            fixture_url='http://127.0.0.1:49153/'+fixture_name+('?role=sender&producer=pen&source=capture&session=' if args.capture_send_actions else '?session=')+capture_token+('&ordinary=1' if args.capture_frame_actions else '')
            if args.capture_send_software_actions:fixture_url+='&encoder=software'
            setup=(('capture-send-software' if args.capture_send_software_actions else 'capture-send') if args.capture_send_actions else
                ('capture-frame-portrait' if panel_width<panel_height else 'capture-frame') if args.capture_frame_actions else
                'capture-portrait' if panel_width<panel_height else 'capture')
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/fixture')+' '+q(WORK+'/chromium')+' '+q(fixture_url)+' '+setup+'; echo SEED_STATUS:$?').splitlines()
            assert len(seeded)==3 and seeded[0]=='CAPTURE_UI_FIXTURE_READY' and seeded[-1]=='SEED_STATUS:0',seeded
            capture_geometry=json.loads(seeded[1]);evidence['offline_home']=fixture_url
            assert capture_geometry['panel']==[panel_width,panel_height]
            shell('printf "%s\\n" '+q(args.browser_mode)+' > '+q(WORK+'/display-mode')+'; chmod 600 '+q(WORK+'/display-mode'))
        else:
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/fixture')+' '+q(WORK+'/chromium')+' --ordinary-ui; echo SEED_STATUS:$?')
            assert seeded.splitlines()==['ORDINARY_UI_FIXTURE_READY','SEED_STATUS:0'],'Fresh offline ordinary fixture failed'
        evidence['owned_fresh_offline_data_seeded']=True
        previous=''
        for index in range(1 if needs_fixture else 2):previous=exercise_round(index,previous)
        evidence['outcome']=('verified-ordinary-gpu-ime-long-text' if args.gpu_actions else 'verified-ordinary-cpu-ime-long-text') if args.ime_long_text_actions else 'verified-ordinary-cpu-software-source-send' if args.capture_send_software_actions else 'verified-ordinary-cpu-real-source-send' if args.capture_send_actions else ('verified-ordinary-orange-gpu-cross-origin-capture' if gpu_capture else 'verified-ordinary-cpu-cross-origin-capture') if args.capture_frame_actions else ('verified-ordinary-orange-gpu-capture' if gpu_capture else 'verified-ordinary-cpu-capture') if args.capture_actions else 'verified-ordinary-gpu-start-ui-ime-power' if args.gpu_actions else 'verified-ordinary-cpu-start-ui-ime-power'
    except BaseException as error:
        evidence.update(outcome='failed',error=str(error));raise
    finally:
        headroom_checks=False
        try:
            if keyboard and installed:
                try:
                    raw=shell('cat '+q(WORK+'/keyboard/requests/current.json')+' 2>/dev/null || true')
                    current=json.loads(raw) if raw else None
                    if current and current.get('id')==keyboard['id'] and current.get('session')==keyboard['session']:
                        inject(148,925,raw=True)
                except (AssertionError,ValueError,subprocess.SubprocessError) as error:
                    evidence['keyboard_cleanup_error']=str(error)
            if not args.capture_actions or launched:shell('miniapp_cli start '+home+' index')
            if owner:
                pid=owner['pid']
                if shell("awk '{print $22}' /proc/"+pid+'/stat 2>/dev/null || true')==owner['starttime'] and shell('readlink /proc/'+pid+'/exe 2>/dev/null || true')==RUNTIME+'/browser-supervisor':
                    shell('kill -TERM '+pid)
            limit=time.monotonic()+15
            while not stopped() and time.monotonic()<limit:time.sleep(.1)
            if receiver:
                try:
                    receiver.close();evidence['host_receiver_identity']=receiver.identity
                    evidence['host_receiver_closed']=receiver.process is None or receiver.process.poll() is not None
                except BaseException as error:evidence['host_receiver_cleanup_error']=str(error)
            if forward_port and forward_port.isdecimal():
                try:
                    adb('forward','--remove','tcp:'+forward_port);evidence['signaling_forward_removed']=True
                except BaseException as error:evidence['signaling_forward_cleanup_error']=str(error)
            if device_fixture:device_fixture.close()
            if host_probe:
                try:
                    host_probe.close();evidence['host_scene_observer_closed']=True
                    evidence['host_scene_observer_summary']=host_probe.summary()
                except BaseException as error:evidence['host_scene_observer_cleanup_error']=str(error)
            # Logs are copied after shutdown but before uninstall. A slow log
            # transfer must not delay releasing live device resources.
            if installed:
                for name in ('chromium.log','weston.log'):
                    try:
                        subprocess.run(['adb','-s',args.serial,'pull',WORK+'/'+name,str(args.output/name)],
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
                    except subprocess.SubprocessError as error:
                        evidence.setdefault('log_copy_errors',[]).append(str(error))
            if stopped():
                if installed:shell('miniapp_cli uninstall '+APP)
                if created:shell('rm -rf '+q(remote))
            if mic_route:mic_route.__exit__(None,None,None)
            if camera_format:camera_format.__exit__(None,None,None)
            evidence['test_app_absent']=shell('test ! -e '+q(PKG+'/a')+' -a ! -e '+q(PKG+'/b')+' && echo absent')=='absent'
            install_settled=not installed or evidence.get('install_response_confirmed',False)
            evidence['restored']=install_settled and evidence['test_app_absent'] and stopped() and shell('pidof miniapp')==miniapp and shell("awk '{print $22}' /proc/"+miniapp+'/stat')==birth
            evidence['modules']=shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
            evidence['taint']=shell('cat /proc/sys/kernel/tainted')
            evidence['crash_counter_after']=shell('cat /tmp/app_crash_count')
            saved_log=args.output/'chromium.log'
            if args.gpu_actions:
                kernel_after=shell('dmesg');(args.output/'kernel-after.txt').write_text(kernel_after+'\n')
                evidence['new_kernel_diagnostics']=new_kernel_diagnostics(kernel_before,kernel_after)
            evidence['taint_transition']=ordinary_taint_transition(taint,evidence['taint'],args.gpu_actions,
                saved_log.read_text() if saved_log.exists() else '')
            evidence['restored']=evidence['restored'] and evidence['crash_counter_after']==crash and not evidence.get('new_kernel_diagnostics') and not evidence.get('host_receiver_cleanup_error') and not evidence.get('signaling_forward_cleanup_error') and not evidence.get('host_scene_observer_cleanup_error')
            if evidence.get('signaling_forward_attempted'):evidence['restored']=evidence['restored'] and evidence.get('signaling_forward_removed') is True
            evidence['module_guard']=module_guard.verify_after()
            evidence['module_guard_verified']=True
            evidence['owned_cleanup_complete']=evidence['restored'] and evidence['module_guard_verified']
            assert evidence['owned_cleanup_complete'],'Owned cleanup incomplete or install outcome unconfirmed; reconcile before retrying'
        except BaseException as error:
            evidence.update(restored=False,cleanup_error=str(error));raise
        finally:
            (args.output/'receipt.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))

if __name__=='__main__':main()
