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
"""Bounded hole/touch checks on the verified 568x1210 SKU.

This does not reuse the first SKU's crop, keyboard positions or acceptance.
Only the explicit Profile subtrial accepts rotated persisted-mode setup.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import uuid
from urllib.parse import parse_qs, urlparse
import zipfile

from cdp_client import Client, get_json
from miniapp_rotation_trial import COLORS, acquire_capture, raw_point, scanout_point, read_crash_counter, verify_capture_tool, verify_launch_archive
from native_media_checks import start_fixture_server
from native_session_readiness import presented_identity, scoped_identity
from native_app_registry import fresh_test_home
from native_primary_snapshot import snapshot
from native_y07_keyboard_layout import keyboard_layout_matches, KEYBOARD_REGIONS
from remote_shell import checked_shell


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--injector', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--capture-tool',type=Path,help='Capture ELF bound to this AMR platform manifest')
    parser.add_argument('--renderer-evidence',action='store_true',help='Require actual MiniApp renderer observations for all three GPU restart generations')
    parser.add_argument('--wake-display',action='store_true',help='Measured Y07 GPU restart trial only: conditional verified short power-key wake')
    parser.add_argument('--gpu-actions', action='store_true',
        help='Require actual Mali composition, progressing WebGL, scoped mappings and retained scanout pixels')
    parser.add_argument('--keyboard-presence-peer', action='store_true',
        help='Explicit MiniApp/JSAPI capability peer; not web focus, touch admission or natural terminal acceptance')
    parser.add_argument('--keyboard-presence-stale', action='store_true',
        help='Temporarily replace only the owned peer request ID before native observation')
    parser.add_argument('--host-scene-checks', action='store_true',
        help='Check live protected-area authority, leading-edge control center and toolbar gesture')
    parser.add_argument('--host-scene-edge-origins', action='store_true',
        help='Also probe held top-edge origins outside the initial 7px development margin')
    parser.add_argument('--edge-address-tap', action='store_true',
        help='Physically tap the native address editor after edge checks; Home cancels and closes the session')
    parser.add_argument('--textarea-actions', action='store_true',
        help='Real Y07 incremental native editing and owned Done/Dismiss; separate from control-center stress')
    parser.add_argument('--textarea-home-app', action='store_true',
        help='After owned textarea cases, enter the registered system HOME while its real editor is active; not hardware-key acceptance')
    parser.add_argument('--textarea-stale-responses', action='store_true',
        help='After a real edit, inject owned old-ID/foreign-session/duplicate-sequence faults; never valid text')
    parser.add_argument('--textarea-iframe', action='store_true',
        help='Run the real textarea cases in a loopback cross-site OOPIF; require unchanged parent input')
    parser.add_argument('--textarea-chinese', action='store_true',
        help='Physical pinyin/candidate commit in the plain-text field; no claim of inline composition metadata')
    parser.add_argument('--textarea-layout-only', action='store_true',
        help='Observe the requested Chinese keyboard layout, then dismiss unchanged before any character keys')
    parser.add_argument('--textarea-toggle-probe', action='store_true',
        help='Capture one public language-button toggle and restore the measured original keyboard pixels')
    parser.add_argument('--textarea-language-reference', type=Path,
        help='Verified English/Chinese keyboard captures for the bounded physical Chinese input trial')
    parser.add_argument('--profile-actions', action='store_true',
        help='Two fresh Y07 native Profile/privacy rounds, including real Chinese name and orderly Home')
    parser.add_argument('--profile-management-actions',action='store_true',
        help='Separate native-direction Profile rounds: physical names/rename, eight-user limit and Home persistence; not privacy acceptance')
    parser.add_argument('--profile-direct-word-actions',action='store_true',help='Separate direct qa + owned Done experiment, without Space/candidate commit')
    parser.add_argument('--profile-system-confirm-actions',action='store_true',help='Direct-word probe using only the real system Confirm key, at most twice')
    parser.add_argument('--profile-first-party-cookie-actions', action='store_true',
        help='Explicit Profile subtrial: actual first-party HTTP Cookie and server Set-Cookie policy/isolation')
    parser.add_argument('--profile-display-mode', choices=('native','rotate90','rotate180','rotate270'),
        help='Profile-only stopped persisted-mode setup before the first launch; not native-menu selection')
    parser.add_argument('--profile-reentry-mode', choices=('native','rotate90','rotate180','rotate270'),
        help='Profile-only stopped persisted-mode setup after Home, preserving the same owned database/site data')
    parser.add_argument('--profile-language-reference', type=Path,
        help='Verified Y07 public English/Chinese keyboard captures for Profile-name input')
    parser.add_argument('--settings-actions', action='store_true',
        help='Real native settings, HTTP headers, JavaScript/autoplay/popups and CPU-off legacy preference reentry')
    parser.add_argument('--async-panel-actions', action='store_true',
        help='Explicit settings subtrial: delay owned DB writes while opening a new native editor')
    parser.add_argument('--gpu-restart-actions', action='store_true',
        help='Physical GPU off/on toggles, exact73 generation receipts and three-tab/site-state preservation')
    parser.add_argument('--gpu-loss-actions',action='store_true',help='One GPU-service crash with real WebGL context recovery, retained pixels and unchanged Browser')
    parser.add_argument('--gpu-loss-media',choices=('h264',),help='Explicit simultaneous official-MPP playback/recovery trial')
    parser.add_argument('--gpu-loss-media-fixture',type=Path,help='Fresh generated bounded H264 media/oracle directory')
    parser.add_argument('--gpu-loss-rtc-host-tools',type=Path,help='Independent native RTP sender; explicit isolated Y07 GPU-loss diagnostic')
    parser.add_argument('--gpu-loss-rtc-fixture',type=Path,help='Fresh H264 packets/oracle and RTC receiver fixture')
    args = parser.parse_args()
    assert not args.renderer_evidence or args.gpu_restart_actions,'Renderer generation evidence requires the isolated GPU restart trial'
    assert not args.wake_display or ((args.gpu_restart_actions or args.gpu_loss_actions) and args.serial=='7G12000010905426'), \
        'Wake diagnostic requires the measured Y07 GPU restart trial'
    assert not args.gpu_loss_actions or (args.gpu_actions and args.serial=='7G12000010905426' and not any((
        args.gpu_restart_actions,args.settings_actions,args.profile_actions,args.profile_language_reference,
        args.keyboard_presence_peer,args.keyboard_presence_stale,args.host_scene_checks,args.edge_address_tap,
        args.textarea_actions,args.renderer_evidence))),'GPU loss requires the isolated measured Y07 GPU trial'
    assert bool(args.gpu_loss_media)==bool(args.gpu_loss_media_fixture) and (not args.gpu_loss_media or args.gpu_loss_actions), \
        'MPP fault playback requires its explicit GPU loss mode and generated fixture'
    assert bool(args.gpu_loss_rtc_host_tools)==bool(args.gpu_loss_rtc_fixture) and (not args.gpu_loss_rtc_host_tools or
        (args.gpu_loss_actions and not args.gpu_loss_media)), 'RTC fault requires isolated GPU loss, native host tools and its bounded fixture'
    media_fixture=None
    if args.gpu_loss_media:
        from native_gpu_media_recovery import verify_fixture
        media_fixture=verify_fixture(args.gpu_loss_media_fixture)
    rtc_fixture=None
    if args.gpu_loss_rtc_host_tools:
        from native_gpu_rtc_recovery import verify_rtc_fixture
        from host_rtc_tools import verify_host_tools
        rtc_fixture=verify_rtc_fixture(args.gpu_loss_rtc_fixture)
        verify_host_tools(args.gpu_loss_rtc_host_tools)
    assert not (args.profile_display_mode or args.profile_reentry_mode) or args.profile_actions, \
        'Profile display setup requires the isolated Profile/privacy trial'
    assert not args.async_panel_actions or (args.settings_actions and args.gpu_actions), \
        'Async panel checks require the isolated GPU settings trial'
    from PIL import Image  # Validate the diagnostic host before installing anything.
    assert Image.__name__ == 'PIL.Image'
    assert not args.keyboard_presence_stale or args.keyboard_presence_peer
    assert not args.host_scene_checks or not args.keyboard_presence_peer
    assert not args.host_scene_edge_origins or args.host_scene_checks
    assert not (args.edge_address_tap and args.host_scene_edge_origins), 'Run origin sweep and keyboard/Home in separate bounded sessions'
    assert not args.textarea_actions or not any((args.keyboard_presence_peer,args.host_scene_checks,args.edge_address_tap))
    assert not args.textarea_home_app or args.textarea_actions
    assert not args.textarea_stale_responses or (args.textarea_actions and not args.textarea_chinese)
    assert not args.textarea_iframe or (args.textarea_actions and not args.textarea_home_app)
    assert not args.textarea_chinese or (args.textarea_actions and not args.textarea_iframe and not args.textarea_home_app)
    assert not args.textarea_layout_only or args.textarea_chinese
    assert not args.textarea_toggle_probe or args.textarea_layout_only
    assert not args.textarea_language_reference or (args.textarea_chinese and not args.textarea_layout_only)
    assert not (args.textarea_chinese and not args.textarea_layout_only) or args.textarea_language_reference
    assert not args.gpu_actions or not any((args.keyboard_presence_peer,
        args.edge_address_tap)), 'Keep GPU platform actions separate from keyboard capability peers'
    assert not args.profile_actions or (args.profile_language_reference and not any((
        args.keyboard_presence_peer,args.host_scene_checks,args.edge_address_tap,args.textarea_actions,
        args.textarea_home_app,args.textarea_stale_responses,args.textarea_iframe,args.textarea_chinese,
        args.textarea_layout_only,args.textarea_toggle_probe,args.textarea_language_reference)))
    assert not args.profile_language_reference or args.profile_actions
    assert not args.profile_first_party_cookie_actions or args.profile_actions
    assert not args.profile_management_actions or (args.profile_actions and args.gpu_actions and
        not args.profile_first_party_cookie_actions and args.profile_display_mode in (None,'native') and
        args.profile_reentry_mode is None),'Profile management requires its own native-direction GPU Profile trial'
    assert not args.profile_direct_word_actions or args.profile_management_actions,'Direct word requires the isolated management harness'
    assert not args.profile_system_confirm_actions or args.profile_direct_word_actions,'System Confirm requires the isolated direct-word probe'
    assert not args.settings_actions or (args.gpu_actions and not any((
        args.gpu_restart_actions,args.profile_actions,args.profile_language_reference,args.keyboard_presence_peer,args.keyboard_presence_stale,
        args.host_scene_checks,args.edge_address_tap,args.textarea_actions,args.textarea_language_reference))), \
        'Settings is a separate fresh GPU-to-explicit-CPU reentry trial'
    assert not args.gpu_restart_actions or (args.gpu_actions and not any((
        args.settings_actions,args.profile_actions,args.profile_language_reference,args.keyboard_presence_peer,
        args.keyboard_presence_stale,args.host_scene_checks,args.edge_address_tap,args.textarea_actions))), \
        'GPU restart is an independent native settings/data trial'
    if args.profile_actions:
        from native_y07_profile_keyboard import validate_reference
        validate_reference(args.profile_language_reference)
    app = '8001237796221269'
    pkg = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + app
    work, runtime = pkg + '/data/browser/chromium', pkg + '/a/assets/browser-runtime'
    receipt = json.loads((args.archive.parent / 'package-receipt.json').read_text())
    verify_launch_archive(args.archive,receipt)
    assert receipt.get('keyboard_confirm_flush','baseline')=='baseline' or args.profile_direct_word_actions, \
        'Experimental public blur is only admitted in the direct-word probe'
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest() == receipt['archive_sha256']
    capture_tool=args.capture_tool or Path('/srv/Pb-build/Pb/platform-stage/pen-drm-capture')
    capture_evidence=verify_capture_tool(args.archive,receipt,capture_tool) if args.capture_tool else None
    assert receipt['gpu_mode'] == ('auto' if args.gpu_actions else 'off')
    assert receipt['distribution_variant'] == ('gpu-private' if args.gpu_actions else 'cpu-clean')
    assert not args.gpu_actions or receipt.get('mpp_backend') == 'direct', 'Do not package the disputed decoder'
    assert receipt['touch_trial'] and receipt['diagnostics'] and receipt['diagnostic_capture']
    assert receipt['keyboard_backend'] == 'auto'
    assert receipt['diagnostic_timeout_seconds'] == (600 if args.profile_actions or args.settings_actions or args.gpu_restart_actions or args.gpu_loss_actions else 120)
    url = urlparse(receipt['test_url'])
    loopback_scene=args.host_scene_checks and (url.scheme,url.hostname,url.port)==('http','127.0.0.1',49153)
    device_fixture_required=args.textarea_actions or args.profile_actions or args.settings_actions or args.gpu_restart_actions or args.gpu_loss_actions or loopback_scene
    assert url.path == ('/gpu-recovery.html' if args.gpu_loss_actions else '/data-seat.html' if args.profile_actions or args.gpu_restart_actions else '/settings-seat.html' if args.settings_actions else '/rotation-seat.html')
    expected_query={'ime':['1'],'latin':['1']} if args.textarea_actions else {}
    if args.gpu_actions and not args.textarea_actions:expected_query={'gpu':['1']}
    if args.textarea_chinese:expected_query={'ime':['1'],'empty':['1'],'limit':['32']}
    if args.textarea_iframe:
        expected_query['iframe']=['1']
    if args.profile_actions:
        expected_query={'marker':['base'],'extended':['1']}
        if args.gpu_actions:expected_query['gpu']=['1']
        if args.profile_first_party_cookie_actions:expected_query['networkCookies']=['1']
    if args.settings_actions:expected_query={}
    if args.gpu_restart_actions:expected_query={'marker':['base'],'gpu':['1']}
    if args.gpu_loss_actions:
        expected_query={'media':[args.gpu_loss_media]} if args.gpu_loss_media else {}
        if rtc_fixture:
            values=parse_qs(url.query,keep_blank_values=True)
            assert set(values)=={'rtc'} and len(values['rtc'])==1 and re.fullmatch('[0-9a-f]{32}',values['rtc'][0])
            expected_query=values
    if args.textarea_actions or args.profile_actions or args.settings_actions or args.gpu_restart_actions or args.gpu_loss_actions:
        assert (url.scheme,url.hostname,url.port)==('http','127.0.0.1',49153)
    assert parse_qs(url.query,keep_blank_values=True) == expected_query
    with zipfile.ZipFile(args.archive) as archive:
        manifest = archive.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(manifest).hexdigest() == receipt['runtime_manifest_sha256']
        assert json.loads(manifest)['distribution_variant']==receipt['distribution_variant']
        assert hashlib.sha256(archive.read('libs/libjsapi_browser_12345.so')).hexdigest()==receipt['jsapi_sha256']
        assert not any('wpe-runtime' in name or 'libv4l-rkmpp' in name or name.endswith('/run.sh')
            for name in archive.namelist())
        if not args.gpu_actions:
            assert not any('/gpu/mali/' in name or name.endswith('.ko') for name in archive.namelist())
    q = shlex.quote

    def adb(*parts, timeout=90):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, parts)],
            stdin=subprocess.DEVNULL, text=True, timeout=timeout).replace('\r', '')

    def shell(command, timeout=90):
        return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()

    def absent():
        return not shell('pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')

    architecture,hostname=shell('uname -m'),shell('hostname')
    assert architecture == 'aarch64' and hostname.startswith('YoudaoDictionaryPen-')
    assert absent()
    roots = ['/userdisk/secondary/miniapp/data/mini_app/pkg/', '/userdisk/miniapp/data/mini_app/pkg/', '/userdata/miniapp/data/mini_app/pkg/']
    for root in roots:
        assert shell(f'test -e {q(root + app)} -o -L {q(root + app)} && echo occupied || echo free') == 'free'
    cfg = json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    registry=json.loads(shell('cat /etc/miniapp/resources/local_packages.json'))
    home=fresh_test_home(registry,app)
    assert tuple(cfg['screen'][key] for key in ('width', 'height', 'direction', 'tp_direction',
        'tp_xoffset', 'tp_yoffset')) == (568, 1210, 180, 180, 0, 0)
    touch = cfg['device']['tp']
    assert touch == '/dev/input/by-path/hyn_ts'
    assert 'tcp:19381' not in adb('forward', '--list')
    pid = shell('pidof miniapp')
    assert pid.isdecimal()
    birth = shell(f"awk '{{print $22}}' /proc/{pid}/stat")
    crash_before = read_crash_counter(shell)
    taint_before = shell('cat /proc/sys/kernel/tainted')
    original_modules = shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
    if capture_evidence is None:capture_evidence=verify_capture_tool(args.archive,receipt,capture_tool)
    if args.gpu_restart_actions or args.gpu_loss_actions:
        from ordinary_y07_ui_trial import display_state,wake_for_launcher
        initial_display=display_state(shell,not args.wake_display)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    remote = '/userdisk/pen-second-sku-' + str(time.time_ns())
    server = thread = None
    device_fixture = None
    installed = created = forwarded = False
    result = dict(kind='second_sku_native_gpu_platform' if args.gpu_actions else 'second_sku_native_cpu_platform',
        outcome='started', restored=False,
        device=dict(serial=args.serial,architecture=architecture,hostname=hostname,
                    screen=cfg['screen'],touch_device=touch),
        archive_sha256=receipt['archive_sha256'], miniapp_pid=pid, miniapp_birth=birth)
    result['capture_tool']=capture_evidence
    if args.gpu_restart_actions or args.gpu_loss_actions:result['display_setup']=dict(wake_requested=args.wake_display,before=initial_display)
    if args.profile_display_mode or args.profile_reentry_mode:
        result['kind']='second_sku_profile_display_gpu' if args.gpu_actions else 'second_sku_profile_display_cpu'
    result['probe_inputs'] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('second_sku_platform_trial.py', 'host_scene_checks.py', 'miniapp_rotation_trial.py',
                     'native_primary_snapshot.py', 'native_y07_keyboard_layout.py','native_app_registry.py')}
    if args.textarea_stale_responses:
        result['probe_inputs']['native_ime_stale_checks.py']=hashlib.sha256(
            Path(__file__).with_name('native_ime_stale_checks.py').read_bytes()).hexdigest()
    if args.textarea_home_app:
        result['probe_inputs']['native_y07_ime_home_checks.py']=hashlib.sha256(
            Path(__file__).with_name('native_y07_ime_home_checks.py').read_bytes()).hexdigest()
    if args.gpu_actions:
        result['probe_inputs']['collect_gpu_scope.py']=hashlib.sha256(
            Path(__file__).with_name('collect_gpu_scope.py').read_bytes()).hexdigest()
    if device_fixture_required:
        for name in ('device_privacy_fixture.py','privacy_http.c'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.profile_actions:
        for name in ('native_profile_checks.py','native_profile_geometry.py','native_profile_display.py','native_y07_profile_keyboard.py','native_y07_chinese_keyboard.py',
                     'native_privacy_storage_checks.py','native_session_readiness.py','device_privacy_fixture.py','native_y07_ime_home_checks.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.profile_management_actions:
        name='native_profile_management_checks.py'
        result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.settings_actions:
        for name in ('native_settings_checks.py','native_settings_controls.py','native_web_settings_checks.py',
                     'native_profile_geometry.py','native_y07_ime_home_checks.py','native_session_readiness.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.async_panel_actions:
        for name in ('native_async_panel_checks.py','native_profile_transition_checks.py','profile_transition_fixture.cc'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.gpu_restart_actions:
        for name in ('native_gpu_restart_checks.py','native_settings_controls.py','native_profile_geometry.py',
                     'native_process_sample.py','native_session_readiness.py','native_y07_ime_home_checks.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('ordinary_y07_ui_trial.py','native_renderer_evidence.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if args.gpu_loss_actions:
        for name in ('native_gpu_loss_checks.py','native_settings_controls.py','native_profile_geometry.py',
            'native_process_sample.py','native_renderer_evidence.py','native_y07_ime_home_checks.py','ordinary_y07_ui_trial.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    if media_fixture:
        for name in ('native_gpu_media_recovery.py','generate_gpu_media_fixture.py','native_media_checks.py','native_media_resources.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        result['gpu_media_fixture']=dict(directory=str(args.gpu_loss_media_fixture.resolve()),
            manifest_sha256=hashlib.sha256((args.gpu_loss_media_fixture/'gpu-media-fixture.json').read_bytes()).hexdigest())
    if rtc_fixture:
        for name in ('native_gpu_rtc_recovery.py','native_hevc_rtc.py','gst_hevc_sender.py','generate_gpu_rtc_packets.py',
            'generate_gpu_media_fixture.py','native_gpu_media_recovery.py','host_rtc_tools.py','native_media_checks.py','native_media_resources.py'):
            result['probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        result['gpu_rtc_fixture']=dict(directory=str(args.gpu_loss_rtc_fixture.resolve()),
            packets_sha256=hashlib.sha256((args.gpu_loss_rtc_fixture/'gpu-rtc-packets.json').read_bytes()).hexdigest(),
            manifest_sha256=hashlib.sha256((args.gpu_loss_rtc_fixture/'gpu-media-fixture.json').read_bytes()).hexdigest())
    fixture_files=(('gpu-recovery.html','gpu-recovery-rtc.js') if rtc_fixture else ('gpu-recovery.html','gpu-recovery-h264.mp4') if media_fixture else ('gpu-recovery.html',) if args.gpu_loss_actions else ('settings-seat.html',) if args.settings_actions else
        ('data-seat.html','privacy-frame.html','privacy-sw.js') if args.profile_actions else
        ('data-seat.html',) if args.gpu_restart_actions else ('rotation-seat.html','rotation-webgl.js'))
    fixture_root=args.gpu_loss_rtc_fixture or args.gpu_loss_media_fixture or Path(__file__).with_name('fixtures')
    result['fixture_inputs'] = {name: hashlib.sha256((fixture_root / name).read_bytes()).hexdigest()
        for name in fixture_files}
    result['injector_sha256'] = hashlib.sha256(args.injector.read_bytes()).hexdigest()

    def host_unchanged():
        return shell(f"awk '$3 != \"Z\" {{print $1, $22}}' /proc/{pid}/stat 2>/dev/null") == f'{pid} {birth}'

    def wait(predicate, label, seconds=15):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if not host_unchanged():
                raise RuntimeError('MiniApp host identity changed; stopping this trial')
            value = predicate()
            if value:
                return value
            time.sleep(.15)
        raise AssertionError(label)

    def capture_upper(name):
        def verify_host():
            assert host_unchanged(), 'MiniApp identity changed around primary inspection'
            assert read_crash_counter(shell) == crash_before
            assert shell('cat /proc/sys/kernel/tainted') == taint_before
            clients = shell('cat /sys/kernel/debug/dri/0/clients')
            import re
            assert re.search(r'^\s+miniapp\s+'+pid+r'\s+0\s+y\s+y\s+0\s+0\s*$',clients,re.M)
        _, observed = snapshot(shell,adb,remote+'/primary-snapshot',runtime,remote,args.output/name,verify_host)
        result.setdefault('primary_snapshots',{})[name] = observed

    def page():
        pages = [item for item in get_json('http://127.0.0.1:19381/json/list') if item['type'] == 'page']
        assert len(pages) == 1
        client = Client(pages[0]['webSocketDebuggerUrl'])
        try:
            return client.call('Runtime.evaluate', {'expression':
                '({width:innerWidth,height:innerHeight,url:location.href,result:window.rotationResult,'
                'gpu:window.rotationGPU,'
                'ime:window.rotatedImeProbe?.(),'
                'imeParent:window.rotatedImeParentProbe?.(),'
                'targets:[...document.querySelectorAll("button")].map(b=>({id:b.id,rect:b.getBoundingClientRect().toJSON()}))})',
                'returnByValue': True})['result'].get('value')
        finally:
            client.close()

    def identity():
        return scoped_identity(shell('cat ' + q(work + '/browser.pid') + ' 2>/dev/null || true'), runtime, work)

    def inject(kind, *points):
        assert shell('cat ' + q(work + '/input-enabled')) == '1', 'Host has not admitted browser input'
        info = json.loads(shell(f'{q(remote + "/injector")} {q(touch)} info'))
        assert info['active_contacts'] == 0
        numbers = [number for point in points for number in raw_point(*point, 568, 1210, 180, (0, 568, 0, 1210))]
        command = f'{q(remote + "/injector")} {q(touch)} {kind} ' + ' '.join(map(str, numbers))
        assert shell(command + '; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')
        time.sleep(.5)

    def capture(name='scanout'):
        endpoint = shell('cat ' + q(work + '/capture-endpoint'))
        assert endpoint.startswith('/run/pen-browser-' + result['session'] + '-') and endpoint.endswith('/capture.sock')
        destination=remote+'/scanout-'+uuid.uuid4().hex+'.png'
        response = acquire_capture(lambda: shell('LD_LIBRARY_PATH=' + q(runtime + '/lib') + ' ' +
            q(remote + '/capture') + ' ' + q(endpoint) + ' /dev/dri/card0 ' + q(destination) +
            ' 2>&1; printf "CAPTURE_STATUS:%s\\n" "$?"'))
        assert response['released'] and (response['width'], response['height']) == (568, 1210)
        result['capture'] = response
        adb('pull', destination, args.output / (name+'.png'))
        shell('rm -f '+q(destination))
        if args.profile_actions:result.setdefault('profile_captures',{})[name]=response

    def host_scene(label):
        from host_scene_checks import decode_host_scene
        destination = args.output / ('host-scene-' + label + '.bin')
        adb('pull', work + '/host-scene', destination)
        return decode_host_scene(destination.read_bytes(), result['session'])

    def swipe(x0, y0, x1, y1, steps=20, duration=600):
        info = json.loads(shell(q(remote + '/injector') + ' ' + q(touch) + ' info'))
        assert info['active_contacts'] == 0
        points = [number for point in ((x0,y0),(x1,y1)) for number in
            raw_point(*point, 568, 1210, 180, (0,568,0,1210))]
        command = q(remote + '/injector') + ' ' + q(touch) + ' swipe ' + ' '.join(map(str, points)) + f' {steps} {duration}'
        assert shell(command + '; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')

    def check_edge_origins(toggle_toolbar):
        result['held_edge_origins'] = []
        released = host_scene('page-back-policy')
        assert released['state'] == 1 and len(released['reserved']) == 3, 'Native Page left-back flag has not released its strip'
        baseline = page()['result']
        swipe(2, 600, 300, 600, steps=2, duration=1200)
        time.sleep(.8)
        assert page()['result']['events'] > baseline['events'], 'Owned Page left-edge drag did not reach Chromium'
        assert host_scene('page-back-after')['state'] == 1
        result['page_left_back_released'] = True
        for origin in (2, 6, 8, 16, 20, 21, 22, 30, 47, 64, 96):
            assert page()['height'] == 1210, 'Origin probe requires page content behind the top edge'
            baseline = page()['result']
            # Two steps put the first MOVE 600ms after DOWN, rather than hiding
            # a leaked DOWN behind the recognizer's normal 160ms pair window.
            swipe(100, origin, 100, 650, steps=2, duration=1200)
            time.sleep(.8)
            scene = host_scene('origin-' + str(origin))
            current = page()['result']
            item = dict(origin_px=origin, initial_hold_ms=600, scene=scene,
                before_events=baseline['events'], after_events=current['events'],
                native_blocked=scene['state'] == 0, page_height_after=page()['height'])
            result['held_edge_origins'].append(item)
            if item['native_blocked']:
                capture_upper('origin-' + str(origin) + '.png')
                assert current['events'] == baseline['events'], 'Held system-edge gesture leaked webpage input'
                swipe(284, 1208, 284, 400)
                wait(lambda: host_scene('origin-returned')['state'] == 1, 'Origin probe did not restore the host scene')
                assert page()['result']['events'] == baseline['events'], 'Closing a probed control center leaked webpage input'
            else:
                assert current['events'] > baseline['events'], 'Non-system drag did not reach Chromium'
            # Ordinary downward drags may correctly auto-reveal the toolbar.
            # Restore the physical hidden state instead of mistaking toolbar
            # hits in later probes for missing webpage touch events.
            height = page()['height']
            if height == 1130:
                toggle_toolbar(1210)
                item['auto_toolbar_revealed'] = True
            else:
                assert height == 1210
            time.sleep(.4)

    def check_host_scene():
        supervisor = result['owner']['pid']
        weston = shell('pidof weston')
        assert weston.isdecimal() and shell('readlink /proc/' + weston + '/exe') == runtime + '/weston'
        for process in (supervisor, weston):
            evidence = shell("tr '\\0' '\\n' < /proc/" + process +
                "/environ | grep -E '^CHROMIUM_(HOST_SCENE_REQUIRED|SESSION_ID)='")
            assert 'CHROMIUM_HOST_SCENE_REQUIRED=1' in evidence
            assert 'CHROMIUM_SESSION_ID=' + result['session'] in evidence
        before = host_scene('before-control')
        assert before['state'] == 1 and before['opacity_count'] == 1 and 1 <= len(before['reserved']) <= 5
        def toggle_toolbar(expected):
            before=page()
            for _ in range(3):
                inject('pair', (200,550), (370,680))
            wait(lambda: page()['height'] == expected, 'Triple-pair toolbar did not toggle exactly once')
            after=page()
            assert after['result']['clicks']==before['result']['clicks'],'Successful toolbar gesture clicked webpage'
            result.setdefault('toolbar_gestures',[]).append(dict(before_height=before['height'],after_height=after['height'],
                pairs=3,no_web_clicks=True,forced_callback_order=False))
        # Test the activation edge with page content behind it, not an empty
        # toolbar background that could hide a leaked native DOWN from JS.
        toggle_toolbar(1210)
        time.sleep(.3)
        if args.host_scene_edge_origins:
            check_edge_origins(toggle_toolbar)
        assert page()['height'] == 1210
        counts = page()['result']
        inject('tap', (200, 2))
        wait(lambda: page()['result']['events'] > counts['events'], 'Stationary system-edge tap did not reach the visible page')
        if args.host_scene_edge_origins:
            toggle_toolbar(1130)
            result['host_scene_edge_sweep'] = dict(stationary_edge_tap_forwarded=True,
                edge_test_with_toolbar_hidden=True, native_back_flag_verified=True)
            return
        counts = page()['result']
        swipe(284, 2, 284, 650)
        def blocked():
            scene = host_scene('control')
            return scene if scene['state'] == 0 and scene['observed_us'] > before['observed_us'] else None
        covered = wait(blocked, 'Control center did not revoke native scene permission')
        capture_upper('control-center.png')
        assert page()['result']['events'] == counts['events'], 'Opening control center leaked page events'
        swipe(284, 1208, 284, 400)
        def recovered():
            scene = host_scene('returned')
            return scene if scene['state'] == 1 and scene['observed_us'] > covered['observed_us'] else None
        returned = wait(recovered, 'Closing control center did not restore owned scene')
        assert page()['result']['events'] == counts['events'], 'Closing control center leaked page events'
        time.sleep(.5)
        assert page()['height'] == 1210, 'Control center changed the hidden toolbar state'
        inject('tap', (44, 38))
        assert page()['result']['clicks'][-1] == 'tl', 'Post-control-center touch did not recover'
        toggle_toolbar(1130)
        result['host_scene_arbitration'] = dict(before=before, control=covered, returned=returned,
            leading_edge_suppressed=True, control_center_no_page_events=True,
            input_recovered=True, toolbar_hide_show=True, edge_test_with_toolbar_hidden=True,
            stationary_edge_tap_forwarded=True)

    def keyboard_presence_peer():
        request_id = str(uuid.uuid4())
        keyboard = work + '/keyboard'
        current = keyboard + '/requests/current.json'
        assert shell('test ! -e ' + q(current) + ' && echo EMPTY') == 'EMPTY'
        payload = dict(id=request_id, session=result['session'], kind='web_input', text='',
            maxlength=32, inputType='EnUSPreferred')
        source = args.output / 'peer-request.json'
        source.write_text(json.dumps(payload) + '\n')
        adb('push', source, remote + '/request.json')
        assert shell('mkdir -p ' + q(keyboard + '/requests') + ' ' + q(keyboard + '/status') +
            '; chmod 700 ' + q(keyboard + '/requests') + ' ' + q(keyboard + '/status') +
            '; cp ' + q(remote + '/request.json') + ' ' + q(current + '.peer') +
            '; chmod 600 ' + q(current + '.peer') + '; ln ' + q(current + '.peer') + ' ' + q(current) +
            ' && rm ' + q(current + '.peer') + ' && echo PUBLISHED') == 'PUBLISHED'

        def log():
            return shell('grep -F ' + q(request_id) + ' /userdata/applog/YD_PEN_APP.log | tail -n 30')

        if args.keyboard_presence_stale:
            wait(lambda: 'keyboard textarea request id=' + request_id in log(), 'No owned textarea opening')
            stale = dict(payload, id=str(uuid.uuid4()))
            replacement = args.output / 'peer-foreign-id.json'
            replacement.write_text(json.dumps(stale) + '\n')
            adb('push', replacement, remote + '/foreign-id.json')
            assert shell('cp ' + q(remote + '/foreign-id.json') + ' ' + q(current + '.peer') +
                '; chmod 600 ' + q(current + '.peer') + '; mv ' + q(current + '.peer') + ' ' + q(current) +
                ' && echo REPLACED') == 'REPLACED'
            wait(lambda: 'status=uncertain:' in log(), 'Foreign current-request ID was not rejected')
            assert 'keyboard textarea panel observed id=' + request_id not in log()
            assert 'keyboard global request id=' + request_id not in log()
            assert shell('cp ' + q(remote + '/request.json') + ' ' + q(current + '.peer') +
                '; chmod 600 ' + q(current + '.peer') + '; mv ' + q(current + '.peer') + ' ' + q(current) +
                ' && echo RESTORED') == 'RESTORED'

        wait(lambda: 'keyboard textarea panel observed id=' + request_id in log(),
            'Production bridge did not observe its still-visible textarea keyboard', 12)
        time.sleep(3)
        lines = log()
        assert 'keyboard global request id=' + request_id not in lines, 'Second IME entry opened'
        assert json.loads(shell('cat ' + q(current)))['id'] == request_id
        assert shell('cat ' + q(work + '/input-enabled')) == '0'
        capture_upper('keyboard.png')
        for x, y in ((27, 778), (280, 1050)):
            info = json.loads(shell(q(remote + '/injector') + ' ' + q(touch) + ' info'))
            assert info['active_contacts'] == 0
            raw = raw_point(x, y, 568, 1210, 180, (0, 568, 0, 1210))
            command = q(remote + '/injector') + ' ' + q(touch) + ' tap ' + ' '.join(map(str, raw))
            assert shell(command + '; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')
            time.sleep(.8)
        def update():
            raw = shell('cat ' + q(keyboard + '/responses/' + request_id + '.update') + ' 2>/dev/null || true')
            if not raw:
                return None
            value = json.loads(raw)
            assert value['session'] == result['session'] and value['sequence'] > 0
            return value if value['text'] in ('q', 'quiet', 'q ', 'quiet ') else None
        value = wait(update, 'Real textarea input did not reach production JSAPI update')
        lines = log()
        assert 'keyboard global request id=' + request_id not in lines
        assert 'keyboard backend ready backend=textarea evidence=input id=' + request_id in lines
        result['keyboard_presence_peer'] = dict(request_id=request_id, waited_before_input_seconds=3,
            sequence=value['sequence'], synthetic_input=True, text_units=len(value['text']),
            no_global_entry=True, production_bridge_and_jsapi=True,
            foreign_request_id_rejected=args.keyboard_presence_stale,
            web_focus_accepted=False, input_arbitration_accepted=False, natural_terminal_accepted=False)
        source = args.output / 'peer-completion.json'
        source.write_text(json.dumps(dict(id=request_id, session=result['session'], status='cancelled',
            detail='fixture_cleanup')) + '\n')
        adb('push', source, remote + '/completion.json')
        target = keyboard + '/status/' + request_id + '.json'
        assert shell('cp ' + q(remote + '/completion.json') + ' ' + q(target + '.peer') +
            '; chmod 600 ' + q(target + '.peer') + '; rm ' + q(current) +
            '; mv ' + q(target + '.peer') + ' ' + q(target) + ' && echo COMPLETED') == 'COMPLETED'
        wait(lambda: shell('test ! -e ' + q(target) + ' && echo ACKED') == 'ACKED',
            'Completion was not acknowledged')
        (args.output / 'peer-miniapp.log').write_text(log())

    def registered_home_exit():
        closed = time.monotonic()
        assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
        wait(absent, 'Registered Home did not stop the owned session', 20)
        return time.monotonic()-closed

    def check_address_tap():
        assert page()['height'] == 1130
        started = time.monotonic()
        inject('tap', (284,20))
        current = work + '/keyboard/requests/current.json'
        def request():
            raw = shell('cat ' + q(current) + ' 2>/dev/null || true')
            if not raw: return None
            value = json.loads(raw)
            assert value['session'] == result['session']
            return value if value['kind'] == 'address' else None
        value = wait(request, 'Physical address tap did not create a native input request')
        latency = time.monotonic() - started
        wait(lambda: 'keyboard textarea panel observed id=' + value['id'] in shell(
            'grep -F ' + q(value['id']) + ' /userdata/applog/YD_PEN_APP.log | tail -n 30'),
            'Address request did not show the single textarea keyboard', 10)
        assert shell('cat ' + q(work + '/input-enabled')) == '0'
        capture_upper('address-keyboard.png')
        lines = shell('grep -F ' + q(value['id']) + ' /userdata/applog/YD_PEN_APP.log | tail -n 40')
        assert 'keyboard global request id=' + value['id'] not in lines
        elapsed=registered_home_exit()
        result['edge_address_tap'] = dict(kind=value['kind'], request_id=value['id'],
            observed_request_seconds=latency, textarea_observed=True,
            home_exit_seconds=elapsed, home_source='registered_home_app', physical_key_accepted=False,
            final_text_accepted=False)

    def check_textarea_actions():
        active_request=None
        if args.textarea_iframe:
            wait(lambda:page().get('ime',{}),'No cross-site child fixture state')
            browser=Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl'])
            try:targets=browser.call('Target.getTargets')['targetInfos']
            finally:browser.close()
            children=[target for target in targets if target['type']=='iframe' and
                target['url']=='http://localhost:49153/rotation-seat.html?ime=1&latin=1&child=1']
            assert len(children)==1,'Require a real OOPIF, not only different-origin markup'
            assert page()['ime'].get('isolatedChild') is True
            result['oopif_target']={key:children[0][key] for key in ('targetId','type','url')}

        def parent_unchanged():
            if args.textarea_iframe:
                parent=page()['imeParent']
                assert parent['value']=='parent' and parent['inputs']==0,'Child keyboard edited the parent field'

        def keyboard_tap(x,y):
            assert shell('cat '+q(work+'/input-enabled'))=='0','System editor must own input'
            current=json.loads(shell('cat '+q(work+'/keyboard/requests/current.json')))
            assert active_request and current['id']==active_request['id'] and current['session']==result['session'], \
                'Do not send a keyboard tap after its focused request has ended'
            info=json.loads(shell(q(remote+'/injector')+' '+q(touch)+' info'))
            assert info['active_contacts']==0
            raw=raw_point(x,y,568,1210,180,(0,568,0,1210))
            command=q(remote+'/injector')+' '+q(touch)+' tap '+' '.join(map(str,raw))
            assert shell(command+'; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')
            time.sleep(.4)

        def log(request):
            return shell('grep -F '+q(request['id'])+' '+q(work+'/chromium.log')+' | tail -n 12')

        def open_editor(previous=''):
            nonlocal active_request
            before=page()['ime']
            rect=before['rect']
            inject('tap',(rect['x']+rect['width']/2,rect['y']+rect['height']/2+80))
            def request():
                raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true')
                if not raw:return None
                value=json.loads(raw)
                assert value['session']==result['session'] and value['kind']=='web_input'
                assert value['inputType']==('ZhCNPreferred' if args.textarea_chinese else 'EnUSPreferred')
                return value if value['id']!=previous else None
            value=wait(request,'Real field tap did not create a current native request')
            assert value['text']==before['value'],'Native request did not read the physically focused field'
            native_selection=[value.get('selectionStart'),value.get('selectionEnd')]
            assert value.get('selectionUnit')=='utf16' and native_selection==page()['ime']['selection'], \
                'Native selection metadata does not match the focused renderer field'
            assert native_selection[0]==native_selection[1], 'This trial covers collapsed caret transfer, not range editing'
            wait(lambda:'keyboard textarea panel observed id='+value['id'] in shell(
                'grep -F '+q(value['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 30'),
                'Single textarea panel not observed',10)
            assert shell('cat '+q(work+'/input-enabled'))=='0'
            active_request=value
            parent_unchanged()
            return value

        def completed(request,status):
            wait(lambda:'status='+status in log(request),'Native terminal not acknowledged')
            wait(lambda:shell('test ! -e '+q(work+'/keyboard/requests/current.json')+' && echo EMPTY')=='EMPTY',
                'Native request not removed')
            wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1','System input did not return to browser')
            state=page()['ime']
            assert state['trusted'] and state['inputs']>0
            bridge_log=shell('grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 40')
            assert 'keyboard global request id='+request['id'] not in bridge_log
            parent_unchanged()
            return state

        first=open_editor()
        capture_upper('owned-keyboard.png')
        if args.textarea_layout_only:
            if args.textarea_toggle_probe:
                keyboard_tap(67,1150)
                capture_upper('language-toggle.png')
                keyboard_tap(67,1150)
                capture_upper('language-restored.png')
                from PIL import Image
                before=Image.open(args.output/'owned-keyboard.png').convert('RGB')
                after=Image.open(args.output/'language-restored.png').convert('RGB')
                assert keyboard_layout_matches(before,after),'Public language toggle did not restore its original control layout'
                result['language_toggle_probe']=dict(original_key_pixels_restored=True,character_input_accepted=False)
            keyboard_tap(142,24)
            wait(lambda:'status=cancelled' in log(first),'Layout observation did not dismiss its own editor')
            wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1','Layout observation did not return input')
            assert page()['ime']['value']=='' and page()['ime']['inputs']==0
            result['owned_textarea']=dict(backend='textarea',layout_observed_only=True,
                requested_type=first['inputType'],input_accepted=False,request_id=first['id'],unchanged=True)
            return
        if args.textarea_chinese:
            from PIL import Image
            reference=args.textarea_language_reference

            def same_keys(actual,expected):
                observed=Image.open(args.output/actual).convert('RGB')
                measured=Image.open(reference/expected).convert('RGB')
                return keyboard_layout_matches(observed,measured)

            reference_receipt=json.loads((reference/'receipt.json').read_text())
            assert reference_receipt.get('restored') is True and \
                reference_receipt.get('language_toggle_probe',{}).get('original_key_pixels_restored') is True
            result['language_reference']={name:hashlib.sha256((reference/name).read_bytes()).hexdigest()
                for name in ('receipt.json','owned-keyboard.png','language-toggle.png')}
            result['keyboard_layout_regions']=KEYBOARD_REGIONS
            assert same_keys('owned-keyboard.png','owned-keyboard.png'),'Initial keyboard differs from the measured English layout'
            result['language_restored']=False
            try:
                keyboard_tap(67,1150)
                capture_upper('chinese-keyboard.png')
                assert same_keys('chinese-keyboard.png','language-toggle.png'),'Do not type into an unverified keyboard layout'
                for point in ((109,962),(312,868),(485,778),(397,962),(256,868),(280,1050)):
                    keyboard_tap(*point)
                word=wait(lambda:(state:=page()['ime']) and any('\u4e00'<=char<='\u9fff' for char in state['value']) and state,
                    'Pinyin candidate did not commit a Chinese character to the webpage')
                assert word['trusted'] and word['inputs']>0
            finally:
                capture_upper('keyboard-before-restore.png')
                if not same_keys('keyboard-before-restore.png','owned-keyboard.png'):
                    assert same_keys('keyboard-before-restore.png','language-toggle.png'), \
                        'Unknown keyboard layout: do not blindly toggle a different language'
                    keyboard_tap(67,1150)
                capture_upper('english-restored.png')
                result['language_restored']=same_keys('english-restored.png','owned-keyboard.png')
                assert result['language_restored'],'Public language button did not restore the original keyboard'
            keyboard_tap(426,24)
            committed=completed(first,'confirmed')
            assert committed['value']==word['value']
            second=open_editor(first['id'])
            for _ in range(16):
                if page()['ime']['value']=='':break
                keyboard_tap(530,962)
            wait(lambda:page()['ime']['value']=='','Chinese backspace did not reach empty')
            keyboard_tap(426,24)
            assert completed(second,'confirmed')['value']==''
            result['owned_textarea']=dict(backend='textarea',real_native_focus=True,
                chinese_committed=True,committed_codepoints=[f'U+{ord(char):04X}' for char in committed['value']],
                delete_to_empty=True,owned_done=True,trusted=True,confirmed_ids=[first['id'],second['id']],
                iframe_accepted=False,composition_accepted=False,natural_keyboard_confirm_accepted=False)
            return
        keyboard_tap(27,778);keyboard_tap(280,1050)
        changed=wait(lambda:(state:=page()['ime']) and state['value']!='abc' and state['inputs']>0 and state,
            'Physical input did not reach native webpage field')
        assert len(changed['value'])<=4 and changed['trusted']
        keyboard_tap(500,1055)
        time.sleep(.8)
        pending_raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true')
        natural_confirm=not pending_raw
        if pending_raw:
            pending=json.loads(pending_raw)
            assert pending['id']==first['id'], 'Another editor replaced the request after natural Confirm'
            keyboard_tap(426,24)
        committed=completed(first,'confirmed')
        assert committed['value']==changed['value']
        if not natural_confirm:
            assert 'keyboard owned confirm id='+first['id'] in shell(
                'grep -F '+q(first['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 40')
        second=open_editor(first['id'])
        if args.textarea_stale_responses:
            from native_ime_stale_checks import check_stale_responses
            before=page()['ime']
            keyboard_tap(530,962)
            wait(lambda:(state:=page()['ime']) and state['value']!=before['value'] and
                 state['inputs']>before['inputs'], 'No real second-request edit before stale responses')
            result['stale_responses']=check_stale_responses(shell,adb,page,lambda:log(second),wait,
                second,first,work,remote,args.output)
        for _ in range(12):
            if page()['ime']['value']=='':break
            keyboard_tap(530,962)
        wait(lambda:page()['ime']['value']=='','Backspace did not synchronize deletion to empty')
        keyboard_tap(426,24)
        emptied=completed(second,'confirmed')
        assert emptied['value']==''
        third=open_editor(second['id'])
        keyboard_tap(27,778);keyboard_tap(280,1050)
        preview=wait(lambda:(state:=page()['ime']) and state['value'] and state['inputs']>emptied['inputs'] and state,
            'Next real editor did not deliver incremental input')
        keyboard_tap(142,24)
        dismissed=completed(third,'cancelled')
        assert dismissed['value']==preview['value'],'Dismiss preserves already-applied native edits'
        result['owned_textarea']=dict(backend='textarea',real_native_focus=True,incremental=True,
            delete_to_empty=True,owned_done=True,owned_dismiss=True,dismiss_keeps_preview=True,
            trusted=True,confirmed_ids=[first['id'],second['id']],cancelled_id=third['id'],
            iframe_accepted=args.textarea_iframe,parent_unchanged=args.textarea_iframe,
            composition_accepted=False,natural_keyboard_confirm_accepted=natural_confirm)
        if args.textarea_home_app:
            from native_y07_ime_home_checks import orderly_home_receipt
            fourth=open_editor(third['id'])
            closed=time.monotonic()
            assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
            wait(absent,'Registered Home transition did not stop the owned session without TERM fallback',20)
            elapsed=time.monotonic()-closed
            terminal=orderly_home_receipt(shell('cat '+q(work+'/chromium.log')),result['session'])
            capture_upper('active-editor-home.png')
            from PIL import Image
            home_image=Image.open(args.output/'active-editor-home.png').convert('RGB')
            keyboard_image=Image.open(args.output/'owned-keyboard.png').convert('RGB')
            assert not keyboard_layout_matches(home_image,keyboard_image), 'Known keyboard controls remain over Home'
            time.sleep(16)
            assert absent() and shell('cat '+q(work+'/browser-session'))==result['session'], 'Delayed work restarted a departed session'
            capture_upper('active-editor-home-after-grace.png')
            result['owned_textarea']['active_editor_home']=dict(request_id=fourth['id'],
                native_exit_seconds=elapsed,source='registered_home_app',physical_key_accepted=False,
                exit_receipt=terminal,known_keyboard_controls_absent=True,passive_wait_seconds=16,
                late_restart=False,system_window_lifetime_accepted=False)

    def raw_inject(command):
        assert host_unchanged() and read_crash_counter(shell)==crash_before
        info=json.loads(shell(q(remote+'/injector')+' '+q(touch)+' info'))
        assert info['active_contacts']==0, 'Another physical contact is active'
        assert shell(q(remote+'/injector')+' '+q(touch)+' '+command+'; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')
        time.sleep(.3)

    def browser_inject(command):
        assert shell('cat '+q(work+'/input-enabled'))=='1', 'Browser must own native UI input'
        raw_inject(command)

    def guarded_panel_tap(command):
        parts=command.split()
        assert len(parts)==3 and parts[0]=='tap' and all(value.isdecimal() for value in parts[1:])
        # A zero-displacement guarded swipe is the same60ms physical contact
        # as tap(), but admission/contact checks happen on-device, not via
        # four extra ADB round trips. It never writes or overrides the gate.
        action=' '.join(q(value) for value in (remote+'/injector',touch,'swipe-guarded',
            work+'/input-enabled',work+'/browser-session',result['session'],
            parts[1],parts[2],parts[1],parts[2],'2','60'))
        observed=json.loads(shell(action))
        assert observed['guarded_swipe_status']==0 and observed['clock']=='CLOCK_MONOTONIC'
        assert 0<observed['window_ns'][0]<observed['window_ns'][1]
        result.setdefault('async_panel_taps',[]).append(observed)

    def check_settings_rounds():
        from native_settings_checks import run_settings_checks,audit_settings
        from native_profile_geometry import ProfileGeometry
        from native_y07_ime_home_checks import orderly_home_receipt
        geometry=ProfileGeometry(568,1210,180,(0,568,0,1210))
        for round_number in range(2):
            if round_number:
                previous=result['session']
                assert absent() and '"ret": 0' in shell('miniapp_cli start '+app+' frame')
                result.update(wait(ready,'No settings reentry presentation',40))
                assert result['session']!=previous
            expected_gpu='cpu-off' if round_number else 'gpu'
            assert shell('cat '+q(work+'/gpu-profile'))==expected_gpu
            if not round_number:
                browser=Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl'])
                try:information=browser.call('SystemInfo.getInfo')['gpu']
                finally:browser.close()
                assert information['featureStatus']['gpu_compositing']=='enabled'
                scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                    '--serial',args.serial,'--runtime',runtime,'--scope','scoped'],text=True,timeout=45))
                result['settings_gpu']={'information':information,'scope':scope}
                if args.async_panel_actions:
                    from native_async_panel_checks import run_async_panel_checks
                    run_async_panel_checks(Path(__file__).resolve().parents[2],args.serial,args.output,
                        remote,runtime,work,result['session'],shell,adb,
                        guarded_panel_tap,raw_inject,wait,capture_upper,result)
            run_settings_checks('http://127.0.0.1:19381',round_number,shell,browser_inject,
                work,result,capture,web=True,geometry=geometry)
            session=result['session'];started=time.monotonic()
            assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
            wait(absent,'Settings Home did not release native children',20)
            terminal=orderly_home_receipt(shell('cat '+q(work+'/chromium.log')),session)
            audit=audit_settings(work,shell,legacy=bool(round_number))
            result.setdefault('settings_rounds',[]).append(dict(session=session,gpu_profile=expected_gpu,
                exit_receipt=terminal,home_seconds=round(time.monotonic()-started,3),audit=audit))
        result['outcome']='native_settings_gpu_then_cpu_reentry_passed'

    def check_profile_rounds():
        from native_profile_checks import run_profile_checks, audit_profile_files
        from native_profile_display import profile_geometry,seed_stopped_display
        from native_y07_profile_keyboard import enter_profile_name
        from native_y07_ime_home_checks import orderly_home_receipt
        mode=args.profile_display_mode or 'native'
        geometry=profile_geometry(mode)
        # The public system keyboard stays in framework coordinates even when
        # the browser output and its own hit testing rotate independently.
        system_geometry=profile_geometry('native')

        def system_tap(x,y):
            raw_inject('tap '+' '.join(map(str,system_geometry.raw(x,y))))

        def observed():
            try:
                pages=[item for item in get_json('http://127.0.0.1:19381/json/list') if item['type']=='page']
                if len(pages)!=1:return None
                client=Client(pages[0]['webSocketDebuggerUrl'])
                try:
                    return client.call('Runtime.evaluate',{'expression':
                        '({data:window.dataProbe?.(),width:innerWidth,height:innerHeight,gpu:window.gpuResult})',
                        'returnByValue':True})['result'].get('value')
                finally:client.close()
            except (OSError,RuntimeError,StopIteration):return None

        for round_number in range(2):
            if round_number:
                previous=result['session']
                assert absent()
                if args.profile_reentry_mode:
                    setup=seed_stopped_display(shell,adb,args.output,work,args.profile_reentry_mode,'reentry',mode)
                    result.setdefault('profile_display_setup',[]).append(setup)
                    mode=args.profile_reentry_mode
                    geometry=profile_geometry(mode)
                assert '"ret": 0' in shell('miniapp_cli start '+app+' frame')
                result.update(wait(ready,'No fresh Profile reentry presentation',40))
                assert result['session']!=previous, 'Home reentry reused the old host session'
            value=wait(lambda:(value:=observed()) and value.get('data',{}).get('ready') and value,
                       'Profile fixture did not become ready')
            assert (value['width'],value['height'],value['data']['url'])== \
                (geometry.width,geometry.height-geometry.toolbar,receipt['test_url'])
            assert shell('cat '+q(work+'/gpu-profile'))==('gpu' if args.gpu_actions else 'cpu-off')
            expected=f'panel={geometry.width}x{geometry.height} rotation={geometry.rotation} crop=0..568,0..1210'
            assert expected in shell('cat '+q(work+'/weston.log'))
            assert shell('cat '+q(work+'/display-mode'))==mode
            if args.gpu_actions:
                before=value['gpu']
                assert before and before['verified'] and 'Mali' in before['renderer']
                wait(lambda:(state:=observed()) and state.get('gpu',{}).get('frames',0)>before['frames']+10,
                     'GPU fixture did not continuously render')
                browser=Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl'])
                try:information=browser.call('SystemInfo.getInfo')['gpu']
                finally:browser.close()
                assert information['featureStatus']['gpu_compositing']=='enabled'
                scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                    '--serial',args.serial,'--runtime',runtime,'--scope','scoped'],stdin=subprocess.DEVNULL,text=True,timeout=45))
                result.setdefault('profile_gpu',[]).append(dict(information=information,scope=scope))

            def name_entry(request):
                return enter_profile_name(request,result['session'],work,shell,wait,system_tap,capture_upper,
                    args.output,args.profile_language_reference,result)

            if args.profile_management_actions:
                from native_profile_management_checks import run_management_checks
                run_management_checks(round_number,shell,work,result['session'],
                    lambda x,y:browser_inject('tap '+' '.join(map(str,geometry.raw(x,y)))),
                    system_tap,capture,capture_upper,args.output,args.profile_language_reference,result,
                    direct_word=args.profile_direct_word_actions,system_confirm=args.profile_system_confirm_actions)
            else:
                run_profile_checks('http://127.0.0.1:19381',round_number,receipt['test_url'],shell,browser_inject,
                    work,result['owner'],result['session'],result,capture,privacy=True,extended=True,
                    geometry=geometry,enter_name=name_entry,first_party=args.profile_first_party_cookie_actions)
            capture('profile-round-'+str(round_number))
            session=result['session'];started=time.monotonic()
            assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
            wait(absent,'Profile Home did not release native children',20)
            terminal=orderly_home_receipt(shell('cat '+q(work+'/chromium.log')),session)
            if args.profile_management_actions:
                from native_profile_management_checks import audit_management
                audit=audit_management(work,shell,direct_word=args.profile_direct_word_actions)
            else:audit=audit_profile_files(work,shell,first_party=args.profile_first_party_cookie_actions)
            result.setdefault('profile_rounds',[]).append(dict(session=session,
                exit_receipt=terminal,home_seconds=round(time.monotonic()-started,3),audit=audit,
                display_mode=mode,panel=[geometry.width,geometry.height],output_rotation=geometry.rotation,
                system_keyboard_rotation=system_geometry.rotation))
        rotated=any(value and value!='native' for value in (args.profile_display_mode,args.profile_reentry_mode))
        result['outcome']=('rotated_' if rotated else 'native_')+('gpu' if args.gpu_actions else 'cpu')+ \
            ('_direct_word_probe_passed' if args.profile_direct_word_actions else
             '_profile_management_passed' if args.profile_management_actions else '_profile_privacy_passed')

    def check_gpu_restarts():
        from native_gpu_restart_checks import run_gpu_restart_checks,generation_records
        from native_y07_ime_home_checks import orderly_home_receipt
        def scope(mode):
            return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',args.serial,'--runtime',runtime,'--scope',mode],text=True,timeout=45))
        def renderer_observer(identity,profile,mapping):
            from native_renderer_evidence import decode_renderer,validate_renderer,validate_renderer_source
            path=work+'/browser-renderer'
            def observed():
                assert shell('stat -c %a:%u:%s '+q(path))=='600:0:96'
                payload=bytes.fromhex(shell('od -An -tx1 -v '+q(path)))
                record=decode_renderer(payload)
                log=shell('tail -n 1000 /userdata/applog/YD_PEN_APP.log')
                # Only the periodic MiniApp observer may be pending; malformed
                # records and wrong process identities must fail immediately.
                validate_renderer_source(record,identity['session'],identity['owner'],mapping,profile)
                event='browser renderer observed session='+record['session']+' status='+record['status']+ \
                    ' generation='+str(record['generation'])+' epoch='+str(record['presentation_epoch'])+' sequence='+record['sequence']
                if event not in log:return None
                return validate_renderer(record,identity['session'],identity['owner'],mapping,profile,log),payload
            value,payload=wait(observed,'No actual JSAPI renderer observation for generation '+str(identity['generation']),5)
            target=args.output/('renderer-generation-'+str(identity['generation'])+'.bin')
            with target.open('xb') as stream:stream.write(payload)
            target.chmod(0o600)
            if profile=='gpu':
                from native_gpu_restart_checks import validate_webgl_scanout
                name='renderer-generation-'+str(identity['generation'])+'-webgl'
                capture(name)
                value['retained_webgl']=validate_webgl_scanout(Image.open(args.output/(name+'.png')).convert('RGB'))
            return value
        run_gpu_restart_checks('http://127.0.0.1:19381',receipt['test_url'],shell,browser_inject,
            work,runtime,result['owner'],result['session'],result,capture,scope,
            renderer_observer if args.renderer_evidence else None)
        result['display_setup']['before_home']=display_state(shell)
        assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
        wait(absent,'GPU restart Home did not release native children',20)
        log=shell('cat '+q(work+'/chromium.log'))
        result['gpu_restart_home']=orderly_home_receipt(log,result['session'])
        records=generation_records(log,result['session'])
        assert len(records)==3 and records[-1]['generation']==3 and records[-1]['result']==143 and records[-1]['released']
        result['gpu_restart_generations']=records
        result['outcome']='native_gpu_off_on_state_preserved'

    def check_gpu_loss():
        from native_gpu_loss_checks import run_gpu_loss_checks
        from native_y07_ime_home_checks import orderly_home_receipt
        def scope(mode):
            return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',args.serial,'--runtime',runtime,'--scope',mode],text=True,timeout=45))
        probe=None
        if media_fixture:
            from native_gpu_media_recovery import GpuMediaRecovery
            probe=GpuMediaRecovery('http://127.0.0.1:19381',shell,work,runtime,scope,capture,args.output,media_fixture,result)
        if rtc_fixture:
            from native_gpu_rtc_recovery import GpuRtcRecovery
            probe=GpuRtcRecovery('http://127.0.0.1:19381',shell,work,runtime,scope,capture,args.output,rtc_fixture,
                args.gpu_loss_rtc_fixture,args.gpu_loss_rtc_host_tools,expected_query['rtc'][0],result)
        try:
            run_gpu_loss_checks('http://127.0.0.1:19381',receipt['test_url'],shell,browser_inject,
                work,runtime,result['owner'],result['session'],result,capture,scope,args.serial,
                remote+'/renderer-watch',remote,args.output,adb,media_probe=probe)
        except BaseException:
            if probe:
                try:probe.close()
                except Exception as error:result['gpu_media_cleanup_error']=str(error)
            raise
        else:
            if probe:probe.close()
        result['display_setup']['before_home']=display_state(shell)
        assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
        wait(absent,'GPU loss recovery Home did not release children',20)
        log=shell('cat '+q(work+'/chromium.log'))
        result['gpu_loss_home']=orderly_home_receipt(log,result['session'])
        assert 'retrying CPU once' not in log
        result['outcome']='native_gpu_process_loss_recovered'

    try:
        primary_source=Path(__file__).resolve().parents[2]/'tools/diagnostics/pen_primary_snapshot.c'
        primary_binary=args.output/'primary-snapshot'
        primary_hash=hashlib.sha256(primary_source.read_bytes()).hexdigest()
        subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
            '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
            '-I/srv/Pb-build/sdk/debian12-arm64/usr/include/libdrm',str(primary_source),'-ldrm',
            '-o',str(primary_binary)],check=True,timeout=60)
        assert hashlib.sha256(primary_source.read_bytes()).hexdigest()==primary_hash
        subprocess.run(['node',str(Path(__file__).resolve().parents[2]/'scripts/verify_elf_abi.mjs'),str(primary_binary)],check=True,timeout=30)
        result['primary_helper'] = dict(source_sha256=primary_hash,binary_sha256=hashlib.sha256(primary_binary.read_bytes()).hexdigest())
        fixture = fixture_root
        if not device_fixture_required:
            server, thread = start_fixture_server(fixture, receipt['test_url'], ('rotation-seat.html', 'rotation-webgl.js'))
        assert shell(f'mkdir -m 700 {q(remote)} && echo CREATED') == 'CREATED'
        created = True
        if args.gpu_loss_actions:
            project=Path(__file__).resolve().parents[2]
            source=project/'tools/diagnostics/pen_renderer_watch.c';binary=args.output/'renderer-watch'
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror','-I'+str(project/'chromium/shared'),
                str(source),'-o',str(binary)],check=True,timeout=60)
            subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
            digest=hashlib.sha256(binary.read_bytes()).hexdigest()
            adb('push',binary,remote+'/renderer-watch');shell('chmod 700 '+q(remote+'/renderer-watch'))
            assert shell('sha256sum '+q(remote+'/renderer-watch')).split()[0]==digest
            result['renderer_observer_tool']=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                wire_sha256=hashlib.sha256((project/'chromium/shared/pen-renderer-state.h').read_bytes()).hexdigest(),binary_sha256=digest)
        if args.wake_display:
            source=Path(__file__).resolve().parents[2]/'tools/diagnostics/evdev_wake_key.c'
            binary=args.output/'wake'
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)],check=True,timeout=60)
            subprocess.run(['node',str(Path(__file__).resolve().parents[2]/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
            digest=hashlib.sha256(binary.read_bytes()).hexdigest()
            adb('push',binary,remote+'/wake');shell('chmod 700 '+q(remote+'/wake'))
            assert shell('sha256sum '+q(remote+'/wake')).split()[0]==digest
            result['display_setup']['helper']=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),binary_sha256=digest)
        if device_fixture_required:
            from device_privacy_fixture import DevicePrivacyFixture
            device_fixture=DevicePrivacyFixture(args.serial,adb,shell,fixture,remote,args.output,
                fixture_files)
            result['device_fixture']=device_fixture.start()
        adb('push', args.archive, remote + '/test.amr')
        installed = True
        assert '"ret": 0' in shell('miniapp_cli install ' + q(remote + '/test.amr'),timeout=180)
        result['install_response_confirmed']=True
        for source, name in ((args.injector, 'injector'),
            (primary_binary, 'primary-snapshot'),
            (capture_tool, 'capture')):
            adb('push', source, remote + '/' + name)
            shell('chmod 755 ' + q(remote + '/' + name))
        assert shell('sha256sum '+q(remote+'/capture')).split()[0]==capture_evidence['sha256']
        if args.wake_display:result['display_setup']['wake']=wake_for_launcher(shell,remote)
        if args.gpu_restart_actions or args.gpu_loss_actions:result['display_setup']['before_start']=display_state(shell)
        info = json.loads(shell(f'{q(remote + "/injector")} {q(touch)} info'))
        assert (info['x_min'], info['x_max'], info['y_min'], info['y_max'], info['slots'], info['active_contacts']) == (0, 568, 0, 1210, 5, 0)
        result['touch'] = info
        # Use the public launcher for setup; a hardware Home short press can
        # open the camera on this firmware. Exercise it only in its own test.
        assert '"ret": 0' in shell('miniapp_cli start '+home+' index')
        time.sleep(.5)
        adb('forward', 'tcp:19381', 'tcp:9222')
        forwarded = True
        if args.profile_display_mode:
            from native_profile_display import seed_stopped_display
            setup=seed_stopped_display(shell,adb,args.output,work,args.profile_display_mode,'start')
            result.setdefault('profile_display_setup',[]).append(setup)
        assert '"ret": 0' in shell('miniapp_cli start ' + app + ' frame')

        def ready():
            session = shell('cat ' + q(work + '/browser-session') + ' 2>/dev/null || true')
            marker = shell('cat ' + q(work + '/browser-ready') + ' 2>/dev/null || true')
            owner = presented_identity(session, marker, shell('cat ' + q(work + '/browser.pid') + ' 2>/dev/null || true'), '', runtime, work)
            if not owner:
                return None
            assert shell(f'readlink /proc/{owner["pid"]}/exe') == runtime + '/browser-supervisor'
            return dict(session=session, owner=owner)

        result.update(wait(ready, 'No native first presentation', 40))
        if args.gpu_loss_actions:
            check_gpu_loss()
            return
        if args.gpu_restart_actions:
            check_gpu_restarts()
            return
        if args.settings_actions:
            check_settings_rounds()
            return
        if args.profile_actions:
            check_profile_rounds()
            return
        assert shell('cat ' + q(work + '/gpu-profile')) == ('gpu' if args.gpu_actions else 'cpu-off'), \
            'A GPU startup fallback is not GPU acceptance'
        value = wait(lambda: (value := page()) and value.get('result') and value, 'No local fixture')
        assert (value['width'], value['height'], value['url']) == (568, 1130, receipt['test_url'])
        weston = shell('cat ' + q(work + '/weston.log'))
        assert 'panel=568x1210 rotation=180 crop=0..568,0..1210' in weston
        capture()
        capture_upper('upper.png')
        (args.output / 'drm-state.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        if args.gpu_actions and args.textarea_actions:
            browser=Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl'])
            try: information=browser.call('SystemInfo.getInfo')['gpu']
            finally: browser.close()
            assert information['featureStatus']['gpu_compositing']=='enabled'
            scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',args.serial,'--runtime',runtime,'--scope','scoped'],stdin=subprocess.DEVNULL,text=True,timeout=45))
            result['ime_gpu'] = dict(information=information,scope=scope,webgl_accepted=False)
        if args.keyboard_presence_peer:
            keyboard_presence_peer()
            result['outcome'] = 'native_keyboard_presence_peer_passed'
            return
        wait(lambda: 'Pen diagnostic touch gate: enabled reason=clear' in
            shell('cat ' + q(work + '/weston.log')), 'Upper plane has not admitted browser input', 5)
        if args.textarea_iframe:
            check_textarea_actions()
            result['outcome']='native_gpu_oopif_textarea_passed' if args.gpu_actions else 'native_cpu_oopif_textarea_passed'
            return
        for target in value['targets']:
            rect = target['rect']
            inject('tap', (rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2 + 80))
        value = page()
        assert value['result']['trusted'] and value['result']['clicks'][-4:] == list(COLORS), value
        result['trusted_corner_clicks'] = value['result']
        inject('pair', (200, 550), (370, 680))
        time.sleep(1.2)
        value = page()
        assert value['result']['touches'] == 2 and value['result']['trusted']
        result['multitouch'] = value['result']
        if args.textarea_actions:
            check_textarea_actions()
            prefix='native_gpu' if args.gpu_actions else 'native_cpu'
            result['outcome']='native_textarea_layout_observed' if args.textarea_layout_only else \
                prefix+'_owned_chinese_passed' if args.textarea_chinese else prefix+'_owned_textarea_passed'
            return
        if args.gpu_actions:
            before=page()['gpu']
            assert before and before['verified'] and 'Mali' in before['renderer'] and not before['error'],before
            time.sleep(1)
            after=page()['gpu']
            assert after['verified'] and not after['error'] and after['frames']>before['frames']+10,(before,after)
            browser=Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl'])
            try:information=browser.call('SystemInfo.getInfo')['gpu']
            finally:browser.close()
            assert information['featureStatus']['gpu_compositing']=='enabled',information
            scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',args.serial,'--runtime',runtime,'--scope','scoped',
                '--observation-file',str(args.output/'native-scope-observation.json')],
                stdin=subprocess.DEVNULL,text=True,timeout=45))
            result['gpu_evidence']=dict(before=before,after=after,information=information,scope=scope)
        if args.host_scene_checks:
            check_host_scene()
            value = page()
        from PIL import Image
        image = Image.open(args.output / 'scanout.png').convert('RGB')
        if args.gpu_actions:
            point=scanout_point(284,round(value['height']/2+56+8+80),568,1210,180)
            pixel=image.getpixel(point)
            assert abs(pixel[0]-255)<=3 and pixel[2]<=3 and min(abs(pixel[1]),abs(pixel[1]-128))<=3, \
                ('WebGL shader color absent from retained scanout',point,pixel)
            result['gpu_evidence']['scanout_pixel']=dict(point=point,rgb=pixel)
        for target in value['targets']:
            rect = target['rect']
            pixel = image.getpixel(scanout_point(round(rect['x'] + 6), round(rect['y'] + 86), 568, 1210, 180))
            assert max(abs(a - b) for a, b in zip(pixel, COLORS[target['id']])) <= 3, (target['id'], pixel)
        if args.edge_address_tap:
            check_address_tap()
        result['outcome'] = 'native_gpu_hole_touch_webgl_scope_passed' if args.gpu_actions else 'native_cpu_hole_touch_pixels_passed'
    except BaseException as error:
        result.update(outcome='failed', error=str(error))
        if installed and host_unchanged():
            try:
                capture_upper('failure-upper.png')
            except Exception as capture_error:
                result['capture_error'] = str(capture_error)
        raise
    finally:
        try:
            if installed:
                for name in ('chromium.log', 'weston.log'):
                    subprocess.run(['adb', '-s', args.serial, 'pull', work + '/' + name, str(args.output / name)],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                shell('miniapp_cli start '+home+' index')
                owner = identity()
                if owner and shell(f"awk '{{print $22}}' /proc/{owner['pid']}/stat 2>/dev/null || true") == owner['starttime']:
                    shell('kill -TERM ' + owner['pid'])
                wait(absent, 'Owned processes did not exit', 20)
                assert '"ret": 0' in shell('miniapp_cli uninstall ' + app)
            for root in roots:
                assert shell(f'test -e {q(root + app)} -o -L {q(root + app)} && echo occupied || echo free') == 'free'
            (args.output / 'drm-after.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
            result['restored'] = shell('pidof miniapp') == pid and shell(f"awk '{{print $22}}' /proc/{pid}/stat") == birth
            result['crash_counter_before']=crash_before
            result['crash_counter_after']=read_crash_counter(shell)
            result['taint_after']=shell('cat /proc/sys/kernel/tainted')
            result['restored'] = result['restored'] and result['crash_counter_after']==crash_before and result['taint_after']==taint_before and (not installed or result.get('install_response_confirmed',False))
            assert result['restored'], 'MiniApp host identity changed during this failed trial'
            assert shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true") == original_modules
        finally:
            try:
                if device_fixture:
                    result['loopback_fixture_stopped']=False
                    device_fixture.close()
                    result['loopback_fixture_stopped']=True
                if created and absent():
                    shell('rm -rf ' + q(remote))
            finally:
                if device_fixture and not result.get('loopback_fixture_stopped'):result['restored']=False
                if forwarded:
                    adb('forward', '--remove', 'tcp:19381')
                if server:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=3)
                (args.output / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
