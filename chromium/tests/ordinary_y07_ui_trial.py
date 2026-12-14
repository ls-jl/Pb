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
"""Ordinary Y07 package: actual launcher/menu/owned IME actions/power, no CDP.

Read-only primary snapshots inspect MiniApp controls only. They are not browser
pixel or physical tearing evidence. Do not use miniapp_cli capture on this SKU.
"""
import argparse
import hashlib
import json
import secrets
from pathlib import Path
import re
import shlex
import subprocess
import struct
import sys
import time

from miniapp_rotation_trial import raw_point,rotation_profile,read_crash_counter
from native_ime_limit_checks import scene_gate_ready
from native_primary_snapshot import snapshot
from native_rotated_chrome_checks import chrome_points
from native_session_readiness import presented_identity, scoped_identity
from native_app_registry import fresh_test_home
from ordinary_package_trial import APP, PKG, WORK, RUNTIME, PROJECT, verify_ordinary_launch_archive as verify_ordinary_archive, launcher_button, listening_ports
from remote_shell import checked_shell
from native_renderer_evidence import observe_renderer, renderer_summary


def failure_location(error):
    trace=error.__traceback__
    while trace and trace.tb_next:trace=trace.tb_next
    return dict(type=type(error).__name__,origin=dict(file=Path(trace.tb_frame.f_code.co_filename).name,
        function=trace.tb_frame.f_code.co_name,line=trace.tb_lineno) if trace else None)


def display_state(shell,require_awake=True,device_profile='y07'):
    assert device_profile in ('y07','x7-landscape','y02'),'Unknown measured backlight profile'
    base='/sys/class/backlight/'+('dcs-backlight' if device_profile=='y07' else 'backlight')+'/'
    power=shell('cat '+base+'bl_power').strip()
    brightness=shell('cat '+base+'actual_brightness').strip()
    assert power in ('0','4') and re.fullmatch('[0-9]{1,6}',brightness),'Unknown measured display state'
    state=dict(power=int(power),actual_brightness=int(brightness))
    if require_awake:
        assert state['power']==0 and state['actual_brightness']>0, \
            'The display must be awake before ordinary UI/Home; only measured Y07 supports the explicit wake diagnostic'
    return state


def validate_wake_result(value):
    assert type(value) is dict
    assert type(value.get('already_awake')) is bool and type(value.get('key_events')) is int
    if value['already_awake']:assert value==dict(already_awake=True,key_events=0),'Unexpected awake-key response'
    else:
        assert type(value.get('released')) is bool and type(value.get('awake')) is bool
        assert value==dict(already_awake=False,key_events=2,released=True,awake=True),'Unconfirmed wake-key pair'
    return value


def wake_for_launcher(shell,remote):
    value=validate_wake_result(json.loads(shell(shlex.quote(remote+'/wake')+
        ' /dev/input/by-path/rk805-pwrkey /sys/class/backlight/dcs-backlight/bl_power')))
    assert display_state(shell,False)['power']==0,'Wake did not publish normal display state'
    return value


def copy_scene_record(raw,session,expected_state=1):
    assert len(raw)==152,'Unexpected host-scene ABI'
    magic,version,observed,bound,state,width,height,count,opacity,*words=struct.unpack('<IIQ32s5I20i4x',raw)
    assert magic==0x50485331 and version==1 and observed>0 and bound==session.encode('ascii')
    assert expected_state is None or type(expected_state) is int and expected_state in (0,1)
    assert state in (0,1) and (expected_state is None or state==expected_state)
    assert (width,height)==(568,1210) and 0<=opacity<=1 and opacity<=count<=5
    assert state==1 or count==opacity==0,'Blocked host scene cannot reserve clear-input rectangles'
    rects=[words[index*4:index*4+4] for index in range(count)]
    assert all(x>=0 and y>=0 and w>0 and h>0 and x+w<=width and y+h<=height for x,y,w,h in rects)
    return dict(session=session,observed_us=observed,state=state,width=width,height=height,
        opacity_count=opacity,rectangles=rects,raw_sha256=hashlib.sha256(raw).hexdigest())


def read_copy_scene(shell,path,session,expected_state=1):
    # This firmware has checked shell RPC but no working exec-out service.
    # Hex preserves binary bytes without a raw shell's CR/LF transformations.
    assert shell('stat -c %a:%u:%s '+shlex.quote(path))=='600:0:152'
    text=shell('od -An -tx1 -v '+shlex.quote(path))
    assert len(text)<2048 and all(c in '0123456789abcdefABCDEF \t\r\n' for c in text)
    return copy_scene_record(bytes.fromhex(text),session,expected_state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--gpu-actions', action='store_true')
    parser.add_argument('--compositor-loss-actions',action='store_true',help='Separate presented GPU compositor-loss/reentry trial; no capture or keyboard actions')
    parser.add_argument('--visibility-copy-probe',type=Path,help='Explicit finite private-buffer experiment under the first ordinary native hole')
    parser.add_argument('--capture-frame-actions',action='store_true',help='Separate ordinary Y07 GPU source/consent/OOPIF/Home trial, without Pen CDP')
    parser.add_argument('--capture-send-actions',action='store_true',help='Separate measured Y07 GPU real-camera/PDM sender to an independent owned host')
    parser.add_argument('--capture-send-gpu-loss-actions',action='store_true',help='One owned GPU child fault in the same measured independent capture call')
    parser.add_argument('--capture-send-soak-seconds',type=int,choices=(0,900),default=0,help='Explicit native Y07 post-GPU-fault independent/resource window')
    parser.add_argument('--remote-media-host',type=Path,help='Explicit host Chrome receiver; never Pen CDP or host capture')
    parser.add_argument('--capture-control-center-actions',action='store_true',help='Explicit cross-origin source revocation and reconsent under the system control center')
    parser.add_argument('--ime-long-text-actions',action='store_true',help='Separate ordinary native Y07 GPU long-field real textarea edit/Done/Dismiss trial')
    parser.add_argument('--keyboard-reference',type=Path,help='Measured public Y07 keyboard images and restored language-toggle receipt')
    parser.add_argument('--fixture-directory',type=Path)
    parser.add_argument('--browser-mode',choices=('native','rotate90','rotate180','rotate270'),default='native')
    parser.add_argument('--wake-display',action='store_true',help='Explicit single verified power-key wake before launcher capture; no sysfs/settings writes')
    args = parser.parse_args(); q = shlex.quote
    assert not args.capture_send_soak_seconds or (args.capture_send_gpu_loss_actions and args.browser_mode=='native'), \
        'Post-fault soak requires the explicit native independent GPU-loss workload'
    assert not args.capture_send_gpu_loss_actions or (args.capture_send_actions and args.gpu_actions and
        args.serial=='7G12000010905426'), \
        'Independent capture GPU loss requires the isolated Y07 GPU sender'
    assert not args.capture_send_actions or (args.gpu_actions and args.serial=='7G12000010905426' and
        args.fixture_directory and args.remote_media_host and
        not args.capture_frame_actions and not args.capture_control_center_actions and not args.ime_long_text_actions and
        not args.keyboard_reference and not args.compositor_loss_actions and not args.visibility_copy_probe), \
        'Real-source Y07 sender requires isolated GPU capture and an explicit host receiver'
    assert bool(args.remote_media_host)==args.capture_send_actions,'Host receiver belongs only to the sender trial'
    assert not args.capture_control_center_actions or (args.capture_frame_actions and args.gpu_actions and
        args.serial=='7G12000010905426' and not args.ime_long_text_actions and
        not args.compositor_loss_actions and not args.visibility_copy_probe), \
        'Control-center capture requires the isolated measured Y07 GPU cross-origin path'
    assert not args.ime_long_text_actions or (args.gpu_actions and args.serial=='7G12000010905426' and
        args.browser_mode=='native' and args.keyboard_reference and args.fixture_directory and
        not args.capture_frame_actions and not args.compositor_loss_actions and not args.visibility_copy_probe), \
        'Long-field IME requires its isolated measured native Y07 GPU path and public keyboard reference'
    assert bool(args.keyboard_reference)==args.ime_long_text_actions,'Keyboard reference belongs to the long-field trial'
    needs_capture=args.capture_frame_actions or args.capture_send_actions
    needs_fixture=needs_capture or args.ime_long_text_actions
    assert not args.compositor_loss_actions or (args.gpu_actions and args.serial=='7G12000010905426' and
        not args.capture_frame_actions and not args.visibility_copy_probe),'Compositor loss requires its isolated ordinary Y07 GPU trial'
    assert not args.wake_display or args.serial=='7G12000010905426','Wake diagnostic is measured Y07 only'
    assert bool(args.fixture_directory)==needs_fixture
    assert not args.capture_frame_actions or (args.gpu_actions and not args.visibility_copy_probe and args.serial=='7G12000010905426'), \
        'Capture requires the isolated measured Y07 GPU path'
    assert args.browser_mode=='native' or needs_capture,'Rotated ordinary UI is admitted only for capture'
    from PIL import Image  # Fail before any device mutation if the host lacks the image dependency.
    assert Image.__name__ == 'PIL.Image'
    receipt, metadata = verify_ordinary_archive(args.archive, args.gpu_actions)
    if args.capture_control_center_actions:
        assert metadata.get('gpu_kernel_policy')=='existing-device-only','Control-center trial must not own GPU module operations'
    if args.ime_long_text_actions:
        from native_y07_chinese_keyboard import validate_reference
        validate_reference(args.keyboard_reference.resolve(strict=True))
        assert (args.fixture_directory.resolve(strict=True)/'ime-controls.html').is_file(),'Missing long-field fixture'
    if needs_capture:
        assert metadata.get('capture_policy')=='system-ask'
        assert metadata.get('embedder_inputs',{}).get('pen_browser/pen_web_dialog_state.h')==hashlib.sha256(
            (PROJECT/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest(),'Consent geometry differs from packaged source'
        fixture_name='remote-rtc-seat.html' if args.capture_send_actions else 'capture-frame.html'
        assert (args.fixture_directory.resolve(strict=True)/fixture_name).is_file(),'Missing owned capture fixture'
    if args.capture_send_actions:
        assert receipt.get('mpp_encoder') is True and metadata.get('mpp_encoder_inputs',{}).get('inputs',{}).get('kind')=='native-production-mpp-encoder' and \
            metadata['mpp_encoder_inputs']['inputs'].get('encoder_abi_version')==2, \
            'Real-source send needs the packaged native encoder'
        assert metadata.get('gpu_kernel_policy')=='existing-device-only','Sender trial must not load or unload modules'
        assert args.remote_media_host.is_file(),'Missing explicit host receiver executable'
    if args.visibility_copy_probe:
        from visibility_copy_trial import verify_probe,run_probe,wait_probe_stopped
        assert args.gpu_actions,'Keep this experiment isolated to the measured Y07 GPU package'
        verify_probe(args.visibility_copy_probe)

    def adb(*command, timeout=90):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, command)],
            stdin=subprocess.DEVNULL, text=True, encoding='utf-8', errors='surrogateescape',
            timeout=timeout).replace('\r', '')

    def shell(command, timeout=90):
        return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def stopped(): return not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true')
    def read(path): return shell('cat ' + q(path) + ' 2>/dev/null || true')
    def wait(test, label, seconds=15):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            value = test()
            if value: return value
            time.sleep(.15)
        raise AssertionError(label)

    architecture, hostname = shell('uname -m'), shell('hostname')
    assert architecture == 'aarch64' and hostname.startswith('YoudaoDictionaryPen-')
    assert not shell('pidof pen_browser weston browser-supervisor pen-vis-copy wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    for root in (PKG, PKG.replace('/secondary/','/'), '/userdata/miniapp/data/mini_app/pkg/' + APP):
        assert shell('test -e ' + q(root) + ' -o -L ' + q(root) + ' && echo occupied || echo fresh') == 'fresh', 'Preserve existing test app/data'
    cfg = json.loads(read('/etc/miniapp/resources/cfg.json')); s = cfg['screen']; touch = cfg['device']['tp']
    assert tuple(s[k] for k in ('width', 'height', 'direction', 'tp_direction', 'tp_xoffset', 'tp_yoffset')) == (568,1210,180,180,0,0)
    from capture_trial_profile import capture_trial_profile
    profile=capture_trial_profile('y07')
    modes,_=rotation_profile('y07',s)
    crop=profile.crop
    panel_width,panel_height,panel_rotation=modes[args.browser_mode]
    assert isinstance(touch, str) and touch.startswith('/dev/input/')
    initial_display=display_state(shell,not args.wake_display)
    home=fresh_test_home(json.loads(read('/etc/miniapp/resources/local_packages.json')),APP)
    assert not shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
    assert 9222 not in listening_ports(read('/proc/net/tcp'))
    if needs_fixture:assert 49153 not in listening_ports(read('/proc/net/tcp'))
    miniapp = shell('pidof miniapp'); assert miniapp.isdecimal()
    birth = shell("awk '{print $22}' /proc/" + miniapp + '/stat')
    crash = read_crash_counter(shell); taint = read('/proc/sys/kernel/tainted')

    def verify_host():
        assert shell('pidof miniapp') == miniapp and shell("awk '{print $22}' /proc/" + miniapp + '/stat') == birth, 'MiniApp identity changed'
        assert read_crash_counter(shell) == crash and read('/proc/sys/kernel/tainted') == taint, 'Framework crash/taint changed'
        clients = read('/sys/kernel/debug/dri/0/clients')
        assert re.search(r'^\s+miniapp\s+'+miniapp+r'\s+0\s+y\s+y\s+0\s+0\s*$', clients, re.M), 'MiniApp no longer owns DRM master'

    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    remote = '/userdisk/pen-ordinary-y07-' + str(time.time_ns())
    installed = created = False; owner = keyboard = None
    device_fixture=mic_route=camera_format=receiver=forward_port=None
    capture_token=secrets.token_hex(16) if needs_fixture else ''
    capture_geometry=None
    result = dict(kind='ordinary_y07_gpu_ui' if args.gpu_actions else 'ordinary_y07_cpu_ui',
        owned_test_directory=remote,
        device=dict(serial=args.serial,architecture=architecture,hostname=hostname,screen=s,touch_device=touch),
        archive_sha256=receipt['archive_sha256'], miniapp_pid=miniapp, miniapp_birth=birth,
        crash_counter_before=crash, taint_before=taint, outcome='preparing', restored=False,
        no_cdp_or_browser_capture_endpoint=True, no_fixture_server=not needs_fixture, rounds=[],
        keyboard_scope='owned MiniApp Dismiss/Done with unchanged address; not natural IME terminal or character input')
    result['display_setup']=dict(wake_requested=args.wake_display,before=initial_display)
    if args.ime_long_text_actions:
        result['keyboard_scope']='real textarea long-field increments and owned Done/Dismiss; not natural IME terminal or composition'
        for name in ('ordinary_y07_long_ime.py','ordinary_ime_long_checks.py','ordinary_capture_frame_checks.py',
                'native_y07_chinese_keyboard.py','native_y07_keyboard_layout.py','device_privacy_fixture.py','privacy_http.c','app_log_window.py'):
            result.setdefault('ime_collector_inputs',{})[name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.compositor_loss_actions:
        result['compositor_loss_source_sha256']=hashlib.sha256(Path(__file__).with_name('native_compositor_loss_checks.py').read_bytes()).hexdigest()
        result['keyboard_scope']='not_requested'
    helper_names=('touch','snapshot','fixture')+(('wake',) if args.wake_display else ())+(('proc-fds',) if args.capture_send_actions else ())
    result['collector_inputs'] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('ordinary_y07_ui_trial.py', 'native_primary_snapshot.py', 'ordinary_package_trial.py',
                     'native_rotated_chrome_checks.py', 'native_session_readiness.py','native_app_registry.py',
                     'native_renderer_evidence.py')}
    if args.visibility_copy_probe:
        result['visibility_copy_collector_sha256']=hashlib.sha256(Path(__file__).with_name('visibility_copy_trial.py').read_bytes()).hexdigest()
    if args.capture_frame_actions:
        result.update(kind='ordinary_y07_gpu_capture_frame',no_cdp_client=True,no_drm_capture_client=False,
            primary_framework_snapshots=True,keyboard_scope='not_requested',control_center_requested=args.capture_control_center_actions)
        for name in ('ordinary_capture_frame_checks.py','ordinary_capture_checks.py','capture_trial_profile.py',
                'native_capture_frame_checks.py','native_capture_audio_checks.py','native_capture_camera_checks.py',
                'native_process_sample.py','device_privacy_fixture.py','privacy_http.c','remote_shell.py'):
            result['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.capture_send_actions:
        result.update(kind='ordinary_y07_gpu_capture_send',no_pen_cdp_client=True,no_cdp_client=False,host_cdp_client=True,
            no_drm_capture_client=True,primary_framework_snapshots=True,keyboard_scope='not_requested')
        for name in ('ordinary_capture_send_checks.py','ordinary_capture_frame_checks.py','ordinary_capture_checks.py',
                'native_remote_rtc.py','native_capture_frame_checks.py','native_capture_audio_checks.py',
                'native_capture_camera_checks.py','native_media_resources.py','native_mpp_codec_trial.py',
                'native_process_sample.py','collect_gpu_scope.py','capture_trial_profile.py','native_fd_snapshot.py',
                'device_privacy_fixture.py','privacy_http.c','remote_shell.py','rotation_chrome_fixture.cc'):
            result['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        if args.capture_send_gpu_loss_actions:
            for name in ('ordinary_capture_send_gpu_loss.py','native_capture_gpu_loss.py'):
                result['collector_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            result['capture_send_gpu_loss_requested']=True
        if args.capture_send_soak_seconds:
            result['collector_inputs']['ordinary_capture_send_soak.py']=hashlib.sha256(Path(__file__).with_name('ordinary_capture_send_soak.py').read_bytes()).hexdigest()
            result['capture_send_soak_seconds']=args.capture_send_soak_seconds

    def log(): return read(WORK + '/chromium.log')
    def app_log(offset): return shell('tail -c +' + str(offset + 1) + ' /userdata/applog/YD_PEN_APP.log')
    def physical_tap(x, y, geometry):
        verify_host()
        raw = shell(q(remote + '/touch') + ' ' + q(touch) + ' info; echo INPUT_STATUS:$?')
        lines = raw.splitlines()
        assert lines[-1] == 'INPUT_STATUS:0' and json.loads(lines[0])['active_contacts'] == 0, 'Another contact is active'
        x, y = raw_point(x, y, *geometry, crop)
        assert shell(q(remote + '/touch') + ' ' + q(touch) + f' tap {x} {y}; echo INPUT_STATUS:$?') == 'INPUT_STATUS:0'
        time.sleep(.3)

    def tap(x,y):return physical_tap(x,y,(568,1210,180))
    def tap_panel(x,y):return physical_tap(x,y,(panel_width,panel_height,panel_rotation))
    def panel(point, number, inject=tap):
        offset = len(log()); inject(*point)
        wait(lambda: re.search(r'Pen panel=' + str(number) + r' epoch=', log()[offset:]), 'Panel did not open: ' + str(number))

    def image(name):
        return snapshot(shell, adb, remote + '/snapshot', RUNTIME, remote, args.output / name, verify_host)

    def finish_home(row,session):
        started=time.monotonic();shell('miniapp_cli start '+home+' index')
        wait(stopped,'Ordinary Home did not stop native processes',20)
        row['home_cleanup_seconds']=round(time.monotonic()-started,3)
        exits=[json.loads(x) for x in re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log(),re.M)]
        row['exit_status']=next(x for x in reversed(exits) if x.get('session')==session)
        assert row['exit_status']['reason']=='host_stop' and row['exit_status']['shutdown']=='orderly'
        assert 'storage callbacks completed' in log()

    def compile_helpers():
        sdk = '/srv/Pb-build/sdk/debian12-arm64'
        common = ['--target=aarch64-linux-gnu', '--sysroot=' + sdk, '-fuse-ld=lld-18', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror']
        for name, source, extra in [('touch', 'tools/diagnostics/evdev_touch_injector.c', []),
                ('snapshot', 'tools/diagnostics/pen_primary_snapshot.c', ['-I'+sdk+'/usr/include/libdrm', '-ldrm'])]:
            subprocess.run(['clang-18', *common, str(PROJECT / source), *extra, '-o', str(args.output / name)], check=True, timeout=60)
        if args.wake_display:
            source=PROJECT/'tools/diagnostics/evdev_wake_key.c'
            result['wake_source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
            subprocess.run(['clang-18',*common,str(source),'-o',str(args.output/'wake')],check=True,timeout=60)
        subprocess.run(['clang++-18', '--target=aarch64-buildroot-linux-gnu',
            '--gcc-toolchain=/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1', '--sysroot='+sdk,
            '-fuse-ld=lld-18', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
            '-I'+str(PROJECT/'chromium/embedder'), '-I'+sdk+'/usr/include/glib-2.0',
            '-I'+sdk+'/usr/lib/aarch64-linux-gnu/glib-2.0/include',
            str(PROJECT/'chromium/tests/rotation_chrome_fixture.cc'), str(PROJECT/'chromium/embedder/pen_browser_store.cc'),
            '-lsqlite3', '-lglib-2.0', '-o', str(args.output/'fixture')], check=True, timeout=120)
        if args.capture_send_actions:
            from native_fd_snapshot import build_probe
            _,result['fd_probe']=build_probe(PROJECT,args.output)
        result['helpers'] = {}
        for name in helper_names:
            if name!='proc-fds':
                subprocess.run(['node', str(PROJECT/'scripts/verify_elf_abi.mjs'), str(args.output/name)], check=True, timeout=30)
            result['helpers'][name] = hashlib.sha256((args.output/name).read_bytes()).hexdigest()

    try:
        compile_helpers()
        if args.capture_send_actions:
            from ordinary_lifecycle_trial import record_headroom
            result['startup_headroom']={}
            record_headroom(read('/proc/meminfo'),result['startup_headroom'],192*1024)
        if needs_capture:
            from native_capture_audio_checks import owned_mic_route
            from native_capture_camera_checks import owned_camera_format
            from capture_trial_profile import current_camera_profile
            profile.validate(args.serial,s)
            profile,result['capture_source_format']=current_camera_profile(shell,profile)
            candidate=owned_mic_route(shell,result,profile);candidate.__enter__();mic_route=candidate
            candidate=owned_camera_format(shell,result,profile);candidate.__enter__();camera_format=candidate
        shell('mkdir -m 700 ' + q(remote)); created = True
        if needs_fixture:
            from device_privacy_fixture import DevicePrivacyFixture
            device_fixture=DevicePrivacyFixture(args.serial,adb,shell,args.fixture_directory.resolve(strict=True),remote,
                args.output,('ime-controls.html',) if args.ime_long_text_actions else
                ('remote-rtc-seat.html',) if args.capture_send_actions else ('capture-frame.html',),
                rtc_session=capture_token if args.capture_send_actions else None,deadline_seconds=1800 if args.capture_send_soak_seconds else 600)
            result['device_fixture']=device_fixture.start()
            if args.capture_send_actions:
                from native_remote_rtc import HostCaptureReceiver,HostCaptureRecoveryReceiver,HostCaptureSoakReceiver,FixedRTCSession
                forward_port=adb('forward','tcp:0','tcp:49153').strip()
                assert forward_port.isdecimal() and 1024<=int(forward_port)<=65535,'No owned signaling forward'
                result['signaling_forward']=dict(host_port=int(forward_port),device_port=49153,serial=args.serial)
                receiver_class=HostCaptureSoakReceiver if args.capture_send_soak_seconds else HostCaptureRecoveryReceiver if args.capture_send_gpu_loss_actions else HostCaptureReceiver
                receiver=receiver_class('http://127.0.0.1:'+forward_port,FixedRTCSession(capture_token),args.output,args.remote_media_host)
        adb('push', args.archive, remote + '/test.amr')
        assert shell('sha256sum '+q(remote+'/test.amr')).split()[0]==receipt['archive_sha256'],'AMR transport differs from sealed archive'
        installed = True
        assert '"ret": 0' in shell('miniapp_cli install ' + q(remote+'/test.amr'), timeout=180)
        result['install_response_confirmed'] = True
        for name in helper_names:
            adb('push', args.output/name, remote+'/'+name); shell('chmod 700 ' + q(remote+'/'+name))
        shell('miniapp_cli start ' + APP + ' browser'); time.sleep(1)
        assert stopped(), 'Launcher started browser automatically'
        shell('mkdir -p ' + q(WORK) + '; chmod 700 ' + q(WORK))
        if args.ime_long_text_actions:
            fixture_url='http://127.0.0.1:49153/ime-controls.html?long=1&ordinary=1&session='+capture_token
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/fixture')+' '+q(WORK+'/chromium')+' '+q(fixture_url)+' ime-long; echo SEED_STATUS:$?')
            assert seeded.splitlines()==['IME_LONG_FIXTURE_READY','SEED_STATUS:0'],'Fresh long-field fixture setup failed'
            result['offline_home']=fixture_url
        elif needs_capture:
            fixture_url=('http://127.0.0.1:49153/remote-rtc-seat.html?role=sender&producer=pen&source=capture&session='+capture_token
                if args.capture_send_actions else 'http://127.0.0.1:49153/capture-frame.html?session='+capture_token+'&ordinary=1')
            setup=(('capture-send-y07' if panel_width<panel_height else 'capture-send-y07-rotated') if args.capture_send_actions else
                'capture-frame-y07' if panel_width<panel_height else 'capture-frame-y07-rotated')
            if args.capture_send_gpu_loss_actions:
                fixture_url+='&gpu_loss=1'
                setup='capture-send-y07-gpu-loss' if panel_width<panel_height else 'capture-send-y07-gpu-loss-rotated'
            if args.capture_send_soak_seconds:
                fixture_url+='&soak=900';setup='capture-send-y07-gpu-soak'
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/fixture')+' '+q(WORK+'/chromium')+' '+q(fixture_url)+' '+setup+'; echo SEED_STATUS:$?').splitlines()
            assert len(seeded)==3 and seeded[0]=='CAPTURE_UI_FIXTURE_READY' and seeded[-1]=='SEED_STATUS:0',seeded
            capture_geometry=json.loads(seeded[1]);assert capture_geometry['panel']==[panel_width,panel_height]
            result['offline_home']=fixture_url
            shell('printf "%s\\n" '+q(args.browser_mode)+' > '+q(WORK+'/display-mode')+'; chmod 600 '+q(WORK+'/display-mode'))
        else:
            seeded = shell('LD_LIBRARY_PATH=' + q(RUNTIME+'/lib') + ' ' + q(remote+'/fixture') + ' ' + q(WORK+'/chromium') + ' --ordinary-ui; echo SEED_STATUS:$?')
            assert seeded == 'ORDINARY_UI_FIXTURE_READY\nSEED_STATUS:0', seeded
        if args.wake_display:
            verify_host()
            result['display_setup']['wake']=wake_for_launcher(shell,remote)
            shell('miniapp_cli start '+APP+' browser');time.sleep(1)
            assert stopped(),'Wake setup started a browser without the physical launcher tap'
        result['display_setup']['launcher']=display_state(shell)
        points = chrome_points(panel_width,panel_height,80 if panel_width<panel_height else 44)
        # Match the production geometry, not an inferred fixed screen row.
        buttons = points['buttons']; menu = points['menu']; rows = points['rows']
        previous = ''
        for index in range(1 if needs_fixture else 2):
            owner = None
            row = dict(index=index); result['rounds'].append(row)
            before, capture = image('launcher-before-'+str(index)+'.png')
            point = launcher_button(*before.size, before.getpixel)
            row['launcher'] = dict(point=point, physical_click=True, snapshot=capture)
            started = time.monotonic(); tap(*point)
            def ready():
                nonlocal owner
                session = read(WORK+'/browser-session')
                owner = scoped_identity(read(WORK+'/browser.pid'), RUNTIME, WORK)
                value = presented_identity(session, read(WORK+'/browser-ready'), read(WORK+'/browser.pid'), previous, RUNTIME, WORK)
                if value:
                    assert shell('readlink /proc/'+value['pid']+'/exe') == RUNTIME+'/browser-supervisor'
                    assert shell("awk '{print $22}' /proc/"+value['pid']+'/stat') == value['starttime']
                    return session
            session = wait(ready, 'No actual native first presentation', 35)
            row.update(session=session, owner=owner, ready_seconds=round(time.monotonic()-started,3))
            assert read(WORK+'/gpu-profile') == ('gpu' if args.gpu_actions else 'cpu-off')
            assert not read(WORK+'/capture-endpoint')
            assert 9222 not in listening_ports(read('/proc/net/tcp'))
            if needs_capture:
                assert read(WORK+'/display-mode')==args.browser_mode
                matches=re.findall(r'panel=(\d+)x(\d+) rotation=(\d+) crop=(-?\d+)\.\.(-?\d+),(-?\d+)\.\.(-?\d+)',read(WORK+'/weston.log'))
                assert matches and tuple(map(int,matches[-1]))==(panel_width,panel_height,panel_rotation,*crop)
                row.update(browser_mode=args.browser_mode,panel=[panel_width,panel_height],output_rotation=panel_rotation)
            if args.capture_send_actions:
                from ordinary_capture_send_checks import run_ordinary_capture_send
                from native_fd_snapshot import snapshot_fds
                fd_reader=lambda pid,birth,executable:snapshot_fds(shell,remote+'/proc-fds',pid,birth,executable)
                fault=None
                if args.capture_send_gpu_loss_actions:
                    from ordinary_capture_send_gpu_loss import run_gpu_loss
                    fault=lambda read,peer,browser,record:run_gpu_loss(shell,WORK,RUNTIME,session,owner,read,peer,browser,profile,fd_reader,record)
                soak=None
                if args.capture_send_soak_seconds:
                    from ordinary_capture_send_soak import PostFaultSoak
                    soak=PostFaultSoak(shell,WORK,RUNTIME,profile,remote+'/proc-fds')
                run_ordinary_capture_send(shell,tap_panel,WORK,RUNTIME,session,capture_token,capture_geometry,
                    row,receiver,profile=profile,gpu=True,browser_mode=args.browser_mode,
                    fd_reader=fd_reader,gpu_loss=fault,post_fault_soak=soak)
                finish_home(row,session)
                previous=session
                continue
            if args.capture_frame_actions:
                panel(buttons[4],2,tap_panel);panel(menu[5],3,tap_panel)
                panel(rows[0],4,tap_panel)
                row['driver_scope']=json.loads(subprocess.check_output([sys.executable,
                    str(Path(__file__).with_name('collect_gpu_scope.py')),'--serial',args.serial,'--runtime',RUNTIME,
                    '--scope','scoped'],stdin=subprocess.DEVNULL,text=True,timeout=45))
                row['renderer_evidence']=wait(lambda:observe_renderer(shell,WORK,session,owner,
                    row['driver_scope'],'gpu'),'No actual GPU renderer state')
                row['renderer']=renderer_summary(row['renderer_evidence'])
                tap_panel(*buttons[4])
                from ordinary_capture_frame_checks import run_ordinary_capture_frame
                def system_center(opened):
                    verify_host()
                    if opened:result['control_center_restored']=False
                    before=read_copy_scene(shell,WORK+'/host-scene',session,None)
                    points=((284,5),(284,430)) if opened else ((284,1208),(284,400))
                    numbers=[number for point in points for number in raw_point(*point,*profile.screen,profile.crop)]
                    contact=shell(q(remote+'/touch')+' '+q(touch)+' info; echo INPUT_STATUS:$?').splitlines()
                    assert contact[-1]=='INPUT_STATUS:0' and json.loads(contact[0])['active_contacts']==0,'Another contact is active'
                    command=q(remote+'/touch')+' '+q(touch)+' swipe '+' '.join(map(str,numbers))+' 32 500'
                    assert shell(command+'; echo INPUT_STATUS:$?')=='INPUT_STATUS:0'
                    def transitioned():
                        value=read_copy_scene(shell,WORK+'/host-scene',session,None)
                        return value if value['state']==(0 if opened else 1) and value['observed_us']>before['observed_us'] else None
                    state=wait(transitioned,'No current control-center host-authority transition')
                    _,primary=image('control-center-'+('open' if opened else 'closed')+'.png')
                    verify_host()
                    if not opened:result['control_center_restored']=True
                    return dict(scene=state,primary_framework_snapshot=primary,physical_framework_swipe=True)
                run_ordinary_capture_frame(shell,tap_panel,WORK,RUNTIME,session,capture_token,capture_geometry,row,profile,
                    system_center if args.capture_control_center_actions else None)
                row['browser_mode']=args.browser_mode
                finish_home(row,session)
                previous=session
                continue
            panel(buttons[2], 1)
            visited = []
            for item, destination in ((1,12),(2,13),(3,10),(4,7),(5,3)):
                panel(buttons[4], 2); panel(menu[item], destination); visited.append(destination)
                if item != 5: tap(*buttons[4])
            panel(rows[0], 4); visited.append(4)
            row['visited_panels'] = visited
            row['driver_scope'] = json.loads(subprocess.check_output([sys.executable,
                str(Path(__file__).with_name('collect_gpu_scope.py')), '--serial',args.serial,'--runtime',RUNTIME,
                '--scope','scoped' if args.gpu_actions else 'cpu-vpu-released'], stdin=subprocess.DEVNULL, text=True, timeout=45))
            row['renderer_evidence']=wait(lambda:observe_renderer(shell,WORK,session,owner,
                row['driver_scope'],'gpu' if args.gpu_actions else 'cpu-off'),'No actual renderer status')
            row['renderer']=renderer_summary(row['renderer_evidence'])
            tap(*buttons[4])  # Close all internal panels before address editing.
            if args.ime_long_text_actions:
                from ordinary_y07_long_ime import run_y07_long_ime
                def track_request(value):
                    nonlocal keyboard
                    keyboard=value
                run_y07_long_ime(shell,tap,image,args.output,args.keyboard_reference,WORK,session,
                    capture_token,row,track_request)
                finish_home(row,session)
                previous=session
                continue
            if args.compositor_loss_actions:
                from native_compositor_loss_checks import run_compositor_loss
                offset=int(shell('stat -c %s /userdata/applog/YD_PEN_APP.log'))
                row['compositor_loss']=run_compositor_loss(shell,wait,WORK,RUNTIME,session,owner,row['driver_scope'])
                wait(lambda:'chromium leave frame: 浏览器异常退出（错误码 93）' in app_log(offset),'No error return to ordinary launcher')
                time.sleep(.6)
                after,row['return_snapshot']=image('launcher-after-'+str(index)+'.png')
                new_point=launcher_button(*after.size,after.getpixel)
                def label(frame,center):
                    x,y=map(int,center);return frame.crop((x-54,y-15,x+54,y+15)).tobytes()
                assert label(before,point)==label(after,new_point),'Failure return left the launcher busy'
                for name in ('chromium.log','weston.log'):
                    adb('pull',WORK+'/'+name,args.output/('round-'+str(index)+'-'+name),timeout=30)
                previous=session
                continue
            if args.visibility_copy_probe and not index:
                def scene():
                    return read_copy_scene(shell,WORK+'/host-scene',session)
                before_scene=scene();assert read(WORK+'/input-enabled')=='1'
                experiment=run_probe(shell,adb,args.visibility_copy_probe,remote+'/visibility-copy',args.output/'visibility-copy.log')
                experiment['scene_before']=before_scene;experiment['scene_after']=scene()
                current_scene=experiment['scene_after']
                experiment['same_scene_geometry']=all(before_scene[k]==current_scene[k]
                    for k in ('session','state','width','height','opacity_count','rectangles'))
                experiment['scene_advanced']=current_scene['observed_us']>before_scene['observed_us']
                if not experiment['same_scene_geometry'] or not experiment['scene_advanced']:
                    experiment['outcome']='context_changed'
                assert read(WORK+'/input-enabled')=='1' and read(WORK+'/gpu-profile')=='gpu'
                row['visibility_copy']=experiment
            offset = int(shell('stat -c %s /userdata/applog/YD_PEN_APP.log'))
            learned = read(WORK+'/keyboard/backend.json')
            assert bool(learned) == bool(index), 'Backend learning did not survive re-entry'
            local_opens = log().count('Pen keyboard open backend=local id=')
            tap(284,20)
            wait(lambda:log().count('Pen keyboard open backend=local id=')==local_opens+1,
                 'Physical address tap did not open the local editor')
            # The ordinary package opens its Views keyboard first. The OS
            # mailbox exists only after the user presses the official button.
            from installed_local_keyboard_checks import keyboard_preference
            pref=keyboard_preference(adb,shell,WORK)
            exporter=args.output/'keyboard-geometry'
            if not exporter.exists():
                subprocess.run(['c++','-std=c++17','-O2','-DPEN_REFERENCE_LAYOUT',
                    '-I'+str(PROJECT/'chromium/embedder'),str(PROJECT/'chromium/tests/local_keyboard_geometry_dump.cc'),
                    '-o',str(exporter)],check=True,timeout=60)
            layout=json.loads(subprocess.check_output([str(exporter),'568','1210','1','0','0','0','0',
                str(int(pref['portrait']))],text=True))
            def local_button(bounds):
                x,y,w,h=bounds
                assert w>0 and h>0
                x+=w/2;y+=h/2
                a,b,c,d,e,f=layout['affine']
                tap(a*x+c*y+e,b*x+d*y+f)
            local_button(layout['official'])
            def request():
                raw = read(WORK+'/keyboard/requests/current.json')
                value = json.loads(raw) if raw else None
                return value if value and value.get('session') == session and value.get('kind') == 'address' else None
            keyboard = wait(request, 'No address request')
            assert keyboard.get('text') == 'about:blank', 'Ordinary UI seed unexpectedly navigated elsewhere'
            wait(lambda: read(WORK+'/input-enabled') == '0', 'Keyboard did not block browser input')
            wait(lambda: 'keyboard textarea panel observed id='+keyboard['id'] in app_log(offset), 'No request-specific textarea display evidence')
            assert 'keyboard global request id='+keyboard['id'] not in app_log(offset), 'Two keyboard backends started'
            _, row['keyboard_snapshot'] = image('keyboard-'+str(index)+'.png')
            enables = read(WORK+'/weston.log').count('Pen diagnostic touch gate: enabled reason=clear')
            # An initial Cancel is intentionally not successful backend evidence.
            # Learn from owned Done first, then verify the remembered Cancel path.
            status = 'cancelled' if index else 'confirmed'
            tap(142 if index else 426,24)
            wait(lambda: 'Pen keyboard completion id='+keyboard['id']+' status='+status in log(), 'Owned keyboard action did not complete')
            wait(lambda: read(WORK+'/input-enabled') == '1' and scene_gate_ready(read(WORK+'/weston.log'),enables), 'Keyboard scene did not restore')
            assert not read(WORK+'/keyboard/requests/current.json')
            backend = json.loads(read(WORK+'/keyboard/backend.json'))
            assert backend.get('backend') == 'textarea'
            row['keyboard'] = dict(backend='textarea', request_id=keyboard['id'], owned_action=status,
                natural_ime_terminal=False, unchanged_text=True, request_specific_display=True)
            keyboard = None
            if status=='cancelled':
                cancellations=log().count('status=cancelled reason=local_cancel')
                local_button(layout['finish'][0])
                wait(lambda:log().count('status=cancelled reason=local_cancel')==cancellations+1,
                     'Restored local editor did not cancel')
            panel(buttons[4],2)
            offset = int(shell('stat -c %s /userdata/applog/YD_PEN_APP.log'))
            started = time.monotonic(); tap(*buttons[3])
            wait(stopped, 'Power did not stop native processes', 20)
            row['power_seconds'] = round(time.monotonic()-started,3)
            receipts = [json.loads(x) for x in re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log(),re.M)]
            terminal = next(x for x in reversed(receipts) if x.get('session') == session)
            assert terminal['reason'] == 'user_shutdown' and terminal['code'] == 74
            assert 'storage callbacks completed' in log()
            wait(lambda: 'chromium leave frame: 浏览器已关闭' in app_log(offset), 'No actual return to launcher')
            time.sleep(.6)
            after, capture = image('launcher-after-'+str(index)+'.png')
            row['return_snapshot'] = capture
            new_point = launcher_button(*after.size, after.getpixel)
            def label(image, center):
                x,y = map(int, center); return image.crop((x-54,y-15,x+54,y+15)).tobytes()
            assert label(before,point) == label(after,new_point), 'Launcher button remains in busy label state'
            row['exit'] = terminal; previous = session
        result['outcome'] = 'verified-ordinary-y07-gpu-independent-capture-recovery' if args.capture_send_gpu_loss_actions else 'verified-ordinary-y07-gpu-real-source-send' if args.capture_send_actions else 'verified-ordinary-y07-gpu-long-text' if args.ime_long_text_actions else 'verified-two-ordinary-y07-gpu-compositor-loss-rounds' if args.compositor_loss_actions else 'verified-ordinary-y07-gpu-cross-origin-capture' if args.capture_frame_actions else 'verified-two-ordinary-y07-ui-rounds'
    except BaseException as error:
        result.update(outcome='failed',error=str(error),failure=failure_location(error))
        if getattr(error,'pen_fd_observation',None):result['fd_observation_failure']=error.pen_fd_observation
        raise
    finally:
        primary_error=sys.exc_info()[1]
        try:
            peer_cleanup_ok=True
            if receiver or forward_port:
                from ordinary_capture_send_checks import close_capture_send_peer
                peer_cleanup_ok=close_capture_send_peer(receiver,forward_port,adb,result)
            if keyboard and installed:
                current = read(WORK+'/keyboard/requests/current.json')
                if current and json.loads(current).get('id') == keyboard['id']:
                    try: tap(142,24)
                    except (AssertionError,subprocess.SubprocessError): pass
            shell('miniapp_cli start '+home+' index')
            if owner and shell('readlink /proc/'+owner['pid']+'/exe 2>/dev/null || true') == RUNTIME+'/browser-supervisor' and shell("awk '{print $22}' /proc/"+owner['pid']+'/stat 2>/dev/null || true') == owner['starttime']:
                shell('kill -TERM '+owner['pid'])
            wait(stopped,'Owned processes did not stop',20)
            if device_fixture:device_fixture.close()
            if installed:
                for name in ('chromium.log','weston.log'):
                    subprocess.run(['adb','-s',args.serial,'pull',WORK+'/'+name,str(args.output/name)],
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
                shell('miniapp_cli uninstall '+APP)
            if args.visibility_copy_probe:wait_probe_stopped(shell,remote+'/visibility-copy/probe')
            if created: shell('rm -rf '+q(remote))
            if mic_route:mic_route.__exit__(None,None,None)
            if camera_format:camera_format.__exit__(None,None,None)
            verify_host()
            assert result.get('control_center_restored',True),'System control-center restoration was not confirmed'
            assert not shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
            assert re.search(r'plane\[75\]:[^\n]*\n\s+crtc=\(null\)\n\s+fb=0',read('/sys/kernel/debug/dri/0/state'))
            assert shell('test ! -e '+q(PKG)+' && echo absent') == 'absent'
            assert peer_cleanup_ok,'Owned receiver or signaling forward cleanup failed'
            result['restored'] = not installed or result.get('install_response_confirmed',False)
            assert result['restored'], 'Install reply was not settled'
            result.update(crash_counter_after=read_crash_counter(shell), taint_after=read('/proc/sys/kernel/tainted'))
        except BaseException as error:
            result.update(restored=False,cleanup_error=str(error),cleanup_failure=failure_location(error),
                deferred_cleanup=dict(required=True,serial=args.serial,app_id=APP,package=PKG,
                    test_directory=remote,supervisor=owner))
            # Keep the first failing boundary visible; a later cleanup failure
            # remains separately recorded, never a successful restoration.
            if primary_error is None:raise
        finally:
            (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__': main()
