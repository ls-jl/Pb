#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded render-only hole trial; never pauses MiniApp or replaces WPE."""
import argparse
import base64
import hashlib
import http.server
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import sqlite3
import threading
import time
from remote_shell import checked_shell

PROJECT = Path(__file__).resolve().parents[2]
PROBE_APP = '8001779591038451'
ENGINE_HASH = '3e433c302e829a0684cb322f2824370a772df0e7f4ad889aef279d7c261d9499'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', required=True)
    parser.add_argument('--baseline', required=True)
    parser.add_argument('--hole-amr', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--gpu', choices=('off', 'required'), default='off')
    parser.add_argument('--cdp-port', type=int)
    parser.add_argument('--duration', type=int, default=35)
    parser.add_argument('--system-menu-key', action='store_true')
    parser.add_argument('--control-center-swipe', action='store_true')
    parser.add_argument('--touch-bringup', action='store_true', help='Explicit file-gated seat trial, not foreground acceptance')
    parser.add_argument('--visibility-bringup', action='store_true', help='Verify automatic upper-plane occlusion during control-center display')
    parser.add_argument('--focus-bringup', action='store_true', help='Verify trusted touch can focus the native IME web target')
    parser.add_argument('--keyboard-host-bringup', action='store_true', help='Mock consumer verifies MiniApp keyboard backend only, not Chromium writeback')
    parser.add_argument('--keyboard-host-only', action='store_true', help='Do not inject browser gestures during the host backend check')
    parser.add_argument('--native-keyboard-bringup', action='store_true', help='Actual keyboard key/confirm followed by native Chromium writeback')
    parser.add_argument('--runtime-manifest', type=Path, help='Verified new private Pen runtime; baseline remains immutable')
    parser.add_argument('--native-iframe-bringup', action='store_true', help='Cross-site OOPIF instead of primary-frame IME')
    parser.add_argument('--native-protocol-bringup', action='store_true', help='Test-driven Chinese/empty/final mailbox states, not physical IME typing')
    parser.add_argument('--fixture-host', help='Explicit local IPv4 fixture server when firmware lacks adb reverse')
    parser.add_argument('--tabs-bringup', action='store_true', help='Native toolbar create/close/scroll tabs and persistent SQLite session')
    parser.add_argument('--menus-bringup', action='store_true', help='Real settings, native theme and normal power shutdown')
    parser.add_argument('--fixture', type=Path, default=PROJECT / 'chromium/tests/fixtures/compare-scroll.html')
    parser.add_argument('--return-app', default='8080222437664451')
    args = parser.parse_args()
    if args.cdp_port:
        from cdp_client import Client, get_json  # Check host dependency before device changes.
    if args.touch_bringup:
        assert args.cdp_port and not args.system_menu_key
        assert not args.control_center_swipe or args.visibility_bringup
        fixture = 'native-ime.html' if args.native_keyboard_bringup else 'input-seat.html'
        assert args.fixture.resolve() == PROJECT / 'chromium/tests/fixtures' / fixture
        assert args.duration >= 40, 'Allow time for every cancellation/recovery checkpoint'
    if args.visibility_bringup: assert args.touch_bringup and args.control_center_swipe
    if args.focus_bringup: assert args.touch_bringup and args.duration >= 45
    if args.keyboard_host_bringup: assert args.touch_bringup and (args.focus_bringup or args.keyboard_host_only) and args.duration in (90,150)
    if args.keyboard_host_only: assert args.keyboard_host_bringup and args.gpu == 'off' and not args.control_center_swipe
    if args.native_keyboard_bringup:
        assert args.touch_bringup and args.duration == 90 and not args.keyboard_host_bringup
        assert not args.focus_bringup and not args.control_center_swipe and args.runtime_manifest
    if args.native_iframe_bringup or args.native_protocol_bringup: assert args.native_keyboard_bringup
    if args.fixture_host:
        assert args.native_iframe_bringup
        ipaddress.IPv4Address(args.fixture_host)
    if args.tabs_bringup:
        assert args.touch_bringup and args.runtime_manifest and args.duration >= 45
        assert not args.native_keyboard_bringup and not args.keyboard_host_bringup and not args.control_center_swipe
    if args.menus_bringup:
        assert args.touch_bringup and args.runtime_manifest and args.duration >= 60
        assert not args.native_keyboard_bringup and not args.tabs_bringup and not args.control_center_swipe
    assert 15 <= args.duration <= (150 if args.keyboard_host_bringup else 90)
    assert re.fullmatch(r'[0-9]{16}', args.return_app)
    if not re.fullmatch(r'/userdisk/pen-browser-[a-f0-9]+-[a-f0-9]+', args.baseline):
        raise ValueError('Unexpected baseline directory')
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    engine_hash = ENGINE_HASH
    if args.runtime_manifest:
        manifest = json.loads(args.runtime_manifest.read_text())
        assert manifest['engine'] == 'pen_browser' and manifest['kind'] == 'private_experimental_runtime'
        subprocess.run([sys.executable, str(PROJECT / 'chromium/verify_runtime.py'),
                        str(args.runtime_manifest.parent)], check=True, timeout=60)
        engine_hash = next(row['sha256'] for row in manifest['files'] if row['path'] == 'pen_browser')
    adb = ['adb', '-s', args.serial]

    def command(*parts, timeout=30):
        return subprocess.check_output([*adb, *map(str, parts)], text=True, timeout=timeout, stdin=subprocess.DEVNULL).replace('\r', '')

    def shell(script):
        return checked_shell(script,lambda wrapped:command('shell',wrapped))

    q = shlex.quote
    assert 'aarch64' in shell('uname -m') and 'YoudaoDictionaryPen' in shell('hostname')
    assert not shell('pidof pen_browser content_shell weston wpe-drm-minimal WPEWebProcess WPENetworkProcess || true').strip()
    miniapp = shell('pidof miniapp').strip()
    assert miniapp.isdecimal()
    identity = shell(f"awk '{{print $22}}' /proc/{miniapp}/stat").strip()
    assert shell(f'cat /proc/{miniapp}/comm').strip() == 'miniapp'
    assert shell(f"awk '{{print $3}}' /proc/{miniapp}/stat").strip() not in ('T', 't')
    cfg = json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    screen = cfg['screen']
    # First-SKU bring-up: do not infer other hardware geometry from this fixture.
    assert (screen['width'], screen['height'], screen['direction']) == (960, 266, 270)
    assert engine_hash in shell(f'sha256sum {q(args.baseline)}/pen_browser')
    installed = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + PROBE_APP
    assert shell(f'if [ -e {q(installed)} ]; then echo occupied; else echo free; fi').strip() == 'free', 'Probe appId occupied'
    backend = Path('/srv/Pb-build/Pb/platform-stage/pen-backend.so')
    tag = digest(backend)[:12] + '-' + str(int(time.time()))
    remote = '/userdisk/pen-cooperative-' + tag
    work = remote + '/var'
    amr = remote + '/hole.amr'
    receipt = {'kind': 'diagnostic_touch_trial' if args.touch_bringup else 'render_only_cooperative_trial', 'gpu': args.gpu, 'remote': remote,
        'engine_sha256': engine_hash, 'backend_sha256': digest(backend),
        'hole_amr_sha256': digest(args.hole_amr),
        'miniapp_pid': int(miniapp), 'miniapp_birth': identity,
        'physical_hole_verified': False, 'input_accepted': False, 'restored': False,
        'outcome': 'preflight'}
    pid = birth = None
    installed_by_us = False
    forwarded = False
    registered_session = False
    reversed_port = None
    fixture_server = None
    fixture_thread = None
    keyboard_id = 'host-' + tag
    native_request_sample = None

    def stop():
        if pid and birth:
            shell(f"if [ \"$(awk '{{print $22}}' /proc/{pid}/stat 2>/dev/null)\" = {q(birth)} ]; then kill -TERM {pid}; fi")

    try:
        if args.native_iframe_bringup:
            class FixtureHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    name = {'/': 'native-ime-parent.html', '/frame': 'native-ime-frame.html'}.get(self.path)
                    if not name:
                        self.send_error(404)
                        return
                    data = (PROJECT / 'chromium/tests/fixtures' / name).read_text().replace('PORT', str(fixture_server.server_port)).encode()
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html; charset=utf-8')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                def log_message(self, *_): pass
            fixture_server = http.server.ThreadingHTTPServer((args.fixture_host or '127.0.0.1', 0), FixtureHandler)
            fixture_thread = threading.Thread(target=fixture_server.serve_forever, daemon=True)
            fixture_thread.start()
            port = fixture_server.server_port
            if not args.fixture_host:
                assert f'tcp:{port}' not in command('reverse', '--list')
                command('reverse', '--no-rebind', f'tcp:{port}', f'tcp:{port}')
                reversed_port = port
        shell(f'test ! -e {q(remote)} && mkdir -m 700 {q(remote)} && mkdir {q(remote + "/modules")} {q(remote + "/runtime")} && mkdir -m 700 {q(work)}')
        for name in ('pen_browser', 'pen_browser.pak', 'libEGL.so', 'libGLESv2.so', 'icudtl.dat',
                     'snapshot_blob.bin', 'weston', 'lib', 'gpu', 'libexec', 'fonts', 'etc', 'share',
                     'fonts.conf', 'decoder.conf'):
            flag = '' if name == 'pen_browser' else '-s '
            # A hardlink preserves /proc/self/exe's new path for GPU wrapper
            # admission without copying or modifying the immutable engine.
            shell(f'ln {flag}{q(args.baseline + "/" + name)} {q(remote + "/" + name)}')
        if args.runtime_manifest:
            if any(row['path']=='pen_state' for row in manifest['files']): shell(f'ln -s {q(args.baseline + "/pen_state")} {q(remote + "/pen_state")}')
        for name in ('gl-renderer.so',):
            shell(f'ln -s {q(args.baseline + "/modules/" + name)} {q(remote + "/modules/" + name)}')
        for name in ('gpu-runtime.sh', 'gpu-launcher.sh', 'keep-screen.sh', 'watch-session.sh'):
            shell(f'ln -s {q(args.baseline + "/runtime/" + name)} {q(remote + "/runtime/" + name)}')
        for local, destination in ((backend, 'modules/pen-backend.so'),
                                  (backend.parent / 'pen-shell.so', 'modules/pen-shell.so'),
                                  (backend.parent / 'pen-drm-capture', 'pen-drm-capture'),
                                  (backend.parent / 'drm-fb-dump', 'drm-fb-dump'),
                                  (PROJECT / 'chromium/runtime/run.sh', 'run.sh'),
                                  (PROJECT / 'chromium/runtime/cooperative-output.sh', 'runtime/cooperative-output.sh'),
                                  (args.fixture, 'fixture.html'),
                                  (args.hole_amr, 'hole.amr')):
            command('push', local, remote + '/' + destination)
        if args.touch_bringup:
            injector = args.output / 'touch-injector'
            subprocess.run(['clang-18', '--target=aarch64-linux-gnu',
                '--sysroot=/srv/Pb-build/sdk/debian12-arm64', '-fuse-ld=lld-18',
                '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror',
                str(PROJECT / 'tools/diagnostics/evdev_touch_injector.c'), '-o', str(injector)], check=True)
            command('push', injector, remote + '/touch-injector')
            shell(f'chmod 755 {q(remote + "/touch-injector")}')
        assert digest(backend) in shell(f'sha256sum {q(remote + "/modules/pen-backend.so")}')
        assert digest(args.hole_amr) in shell(f'sha256sum {q(amr)}')
        shell(f'chmod 755 {q(remote + "/pen-drm-capture")}')
        shell(f'chmod 755 {q(remote + "/drm-fb-dump")}')
        (args.output / 'drm-before.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        shell(f'miniapp_cli install {q(amr)}')
        installed_by_us = True
        if args.touch_bringup:
            shell(f'test ! -e /run/pen-chromium-hole-session && (set -C; umask 077; printf %s {q(work)} >/run/pen-chromium-hole-session)')
            registered_session = True
            shell(f'printf 1 >{q(work + "/input-enabled")} && chmod 600 {q(work + "/input-enabled")}')
        shell(f'miniapp_cli start {PROBE_APP} index')
        time.sleep(2)
        capture = '/tmp/pen-hole-' + tag + '.png'
        shell(f'miniapp_cli capture {q(capture)}')
        command('pull', capture, args.output / 'hole-primary.png')
        shell(f'rm -f {q(capture)}')
        png_tool = args.output / 'png-inspect'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
            str(PROJECT / 'chromium/tests/png_inspect.c'), '-lpng', '-o', str(png_tool)], check=True)
        receipt['primary_pixels'] = json.loads(subprocess.check_output(
            [str(png_tool), str(args.output / 'hole-primary.png')], text=True))
        assert receipt['primary_pixels']['transparent_pixels'] > 0, 'Hole not visible: stop before starting Weston'
        primary = shell('cat /sys/kernel/debug/dri/0/state')
        primary_fb = re.search(r'plane\[54\]:.*?\n\s*fb=(\d+)', primary, re.S).group(1)
        shell(f'LD_LIBRARY_PATH={q(remote + "/lib")} {q(remote + "/drm-fb-dump")} /dev/dri/card0 {primary_fb} {q(work + "/native-markers.ppm")}')
        check = shell('cat /sys/kernel/debug/dri/0/state')
        assert re.search(r'plane\[54\]:.*?\n\s*fb=(\d+)', check, re.S).group(1) == primary_fb, 'Static native marker FB changed during snapshot'
        command('pull', work + '/native-markers.ppm', args.output / 'native-markers.ppm')
        env = {
            'CHROMIUM_DIAGNOSTIC_NO_SANDBOX': '1', 'CHROMIUM_OUTPUT_MODE': 'cooperative',
            'CHROMIUM_PLATFORM_BRINGUP': '1', 'CHROMIUM_PAUSE_MINIAPP': '0',
            'CHROMIUM_PEN_GPU_LIBRARY_SCOPE': 'scoped', 'CHROMIUM_GPU_MODE': args.gpu,
            'CHROMIUM_MPP_MODE': 'off', 'CHROMIUM_PEN_MEMORY_POLICY': 'baseline',
            'CHROMIUM_TEST_TIMEOUT': str(args.duration + 10), 'CHROMIUM_VAR_DIR': work,
            'CHROMIUM_PANEL_WIDTH': str(screen['width']), 'CHROMIUM_PANEL_HEIGHT': str(screen['height']),
            'CHROMIUM_PANEL_ROTATION': str(screen['direction']),
            'CHROMIUM_SCANOUT_X': str(screen['yoffset']), 'CHROMIUM_SCANOUT_Y': str(screen['xoffset']),
            'CHROMIUM_DRM_DEVICE': '/dev/dri/card0', 'CHROMIUM_PEN_DIAGNOSTICS': '1',
            'CHROMIUM_CAPTURE_SOCKET': work + '/capture.sock',
        }
        if args.touch_bringup:
            assert cfg['device']['tp'] == '/dev/input/by-path/hyn_ts'
            assert screen['tp_direction'] == 270 and screen['tp_xoffset'] == 113
            env.update({'CHROMIUM_INPUT_BRINGUP':'1', 'CHROMIUM_TOUCH_DEVICE':cfg['device']['tp'],
                'CHROMIUM_TOUCH_ROTATION':str(screen['tp_direction']),
                'CHROMIUM_TOUCH_MIN_X':'113', 'CHROMIUM_TOUCH_MAX_X':'378',
                'CHROMIUM_TOUCH_MIN_Y':'0', 'CHROMIUM_TOUCH_MAX_Y':'960'})
            shell(f'printf 1 >{q(work + "/input-enabled")} && chmod 600 {q(work + "/input-enabled")}')
        if args.native_iframe_bringup: env['CHROMIUM_TEST_HOST_ADDRESS'] = args.fixture_host or '127.0.0.1'
        if args.tabs_bringup: env['CHROMIUM_TEST_HOME_URL'] = 'file://' + remote + '/fixture.html'
        test_url = f'http://pen-a.test:{fixture_server.server_port}/' if args.native_iframe_bringup else 'file://' + remote + '/fixture.html'
        launch = 'nohup env ' + ' '.join(f'{key}={q(value)}' for key, value in env.items())
        launch += f' setsid sh {q(remote + "/run.sh")} {q(test_url)} </dev/null >{q(work + "/trial.log")} 2>&1 & '
        launch += f'pid=$!; echo "$pid"; awk \'{{print $22}}\' /proc/$pid/stat; sleep 0.2'
        parts = shell(launch).splitlines()
        pid, birth = parts[-2:]
        assert pid.isdecimal() and birth.isdecimal()
        receipt['supervisor_pid'] = int(pid)
        receipt['supervisor_birth'] = birth
        if args.cdp_port:
            assert 1024 <= args.cdp_port <= 65535
            assert f'tcp:{args.cdp_port}' not in command('forward', '--list')
            command('forward', '--no-rebind', f'tcp:{args.cdp_port}', 'tcp:9222')
            forwarded = True
        started = time.monotonic()
        receipt['outcome'] = 'running'
        samples = []
        while time.monotonic() - started < args.duration:
            time.sleep(1)
            stat = shell(f"awk '{{print $3,$22}}' /proc/{pid}/stat 2>/dev/null || true").strip()
            if not stat or stat.startswith('Z ') or stat.split()[-1] != birth:
                if args.menus_bringup and len(samples)>=22:
                    status=json.loads(shell(f'cat {q(work + "/browser-exit.json")}'))
                    assert status['reason']=='user_shutdown' and status['code']==74
                    receipt['browser_exit']=status
                    receipt['outcome']='native_menu_settings_shutdown_verified'
                else: receipt['outcome'] = 'early_exit'
                break
            assert shell(f"awk '{{print $3,$22}}' /proc/{miniapp}/stat").strip().split()[-1] == identity
            assert shell(f"awk '{{print $3}}' /proc/{miniapp}/stat").strip() not in ('T', 't')
            available = int(shell("awk '/^MemAvailable:/{print $2}' /proc/meminfo").strip())
            if args.keyboard_host_only: shell(f'printf 0 >{q(work + "/input-enabled")}')
            samples.append({'elapsed': round(time.monotonic() - started, 2), 'available_kb': available})
            if available < 64 * 1024:
                receipt['guard'] = 'memavailable_below_64MiB'
                receipt['outcome'] = 'protected_stop'
                break
            if args.touch_bringup:
                def inject(arguments):
                    shell(q(remote + '/touch-injector') + ' ' + q(cfg['device']['tp']) + ' ' + arguments)
                scripted_browser_touch = not args.keyboard_host_only and not args.native_keyboard_bringup and not args.tabs_bringup and not args.menus_bringup
                if args.menus_bringup:
                    actions={3:'tap 135 40',5:'tap 308 107',7:'tap 276 480',9:'tap 276 40',11:'tap 276 40',
                             13:'tap 173 944',14:'tap 221 480',16:'tap 221 480',17:'tap 276 928',
                             19:'tap 173 944',20:'tap 135 40',21:'tap 135 40',22:'tap 135 120'}
                    if len(samples) in actions: inject(actions[len(samples)])
                    if len(samples) in (4,6,8,15,18):
                        png=work+'/menus-'+str(len(samples))+'.png'
                        raw=shell(f'LD_LIBRARY_PATH={q(remote + "/lib")} {q(remote + "/pen-drm-capture")} {q(work + "/capture.sock")} /dev/dri/card0 {q(png)}')
                        receipt.setdefault('menu_captures',[]).append(json.loads(raw))
                        command('pull',png,args.output/('menus-'+str(len(samples))+'.png'))
                    if len(samples) in (10,12):
                        page=next(target for target in get_json(f'http://127.0.0.1:{args.cdp_port}/json/list') if target.get('type')=='page')
                        client=Client(page['webSocketDebuggerUrl'])
                        try:
                            actual=client.call('Runtime.evaluate',{'expression':'typeof window.inputResult','returnByValue':True})['result']['value']
                            assert actual==('undefined' if len(samples)==10 else 'object'), 'JS setting did not affect reload'
                            receipt.setdefault('javascript_checks',[]).append({'enabled':len(samples)==12,'actual':actual})
                        finally: client.close()
                if args.tabs_bringup:
                    if len(samples) in (3,5,7,9,11,13,15,17): inject('tap 135 200')
                    if len(samples) in (4,6,8,10,12,14,16): inject('tap 135 120')
                    if len(samples) in (18,22):
                        png = work + '/tabs-' + str(len(samples)) + '.png'
                        raw = shell(f'LD_LIBRARY_PATH={q(remote + "/lib")} {q(remote + "/pen-drm-capture")} {q(work + "/capture.sock")} /dev/dri/card0 {q(png)}')
                        receipt.setdefault('tabs_captures', []).append(json.loads(raw))
                        command('pull', png, args.output / ('tabs-' + str(len(samples)) + '.png'))
                    if len(samples) == 19: inject('tap 342 36')
                    if len(samples) == 20: inject('swipe 340 120 240 120 12 300')
                    if len(samples) == 21: inject('swipe 240 120 340 120 12 300')
                    if len(samples) == 24: inject('tap 257 760')
                    if len(samples) == 26:
                        targets = get_json(f'http://127.0.0.1:{args.cdp_port}/json/list')
                        assert len([target for target in targets if target.get('type') == 'page']) == 1, 'Inactive tabs retained live WebContents'
                        page = next(target for target in targets if target.get('type') == 'page')
                        client = Client(page['webSocketDebuggerUrl'])
                        try:
                            clicks = client.call('Runtime.evaluate', {'expression':'window.inputResult.clicks','returnByValue':True})['result']['value']
                            assert clicks == 0, 'Menu dismissal passed a click through to webpage'
                        finally:
                            client.close()
                        receipt['single_webcontents_verified'] = True
                        receipt['outcome'] = 'native_tabs_ui_trial_completed'
                        break
                if args.native_keyboard_bringup:
                    if len(samples) == 4: inject('tap 257 510')
                    if native_request_sample is None and len(samples) >= 5:
                        raw = shell(f'cat {q(work + "/keyboard/requests/current.json")} 2>/dev/null || true').strip()
                        if raw:
                            request = json.loads(raw)
                            assert request['kind'] == 'web_input' and request['maxlength'] == -1
                            assert request['text'] == '123456' and request.get('session')
                            native_request_sample = len(samples)
                            receipt['native_request'] = {key:request[key] for key in ('id','session','kind','maxlength')}
                    if native_request_sample is not None:
                        age = len(samples) - native_request_sample
                        if args.native_protocol_bringup and age in (2,4,6):
                            # Native editor tests deliberately bypass backend input
                            # delivery, but never write DOM values via CDP/JS.
                            text = {2:'中文测试',4:'',6:'中文确认'}[age]
                            suffix = 'ok' if age == 6 else 'update'
                            payload = json.dumps({'sequence':age,'text':text}, ensure_ascii=False)
                            path = work + '/keyboard/responses/' + receipt['native_request']['id'] + '.' + suffix
                            shell(f'umask 077; printf %s {q(payload)} >{q(path + ".test")} && mv {q(path + ".test")} {q(path)}')
                            time.sleep(.3)
                            page = next(target for target in get_json(f'http://127.0.0.1:{args.cdp_port}/json/list') if target.get('type') == 'page')
                            client = Client(page['webSocketDebuggerUrl'])
                            try:
                                expression = 'window.imeResult' if args.native_iframe_bringup else '({value:document.querySelector("#textInput").value,...window.imeResult})'
                                observed = client.call('Runtime.evaluate', {'expression':expression,'returnByValue':True})['result']['value']
                                assert observed['value'] == text and observed['trusted'], 'Native update or empty deletion failed'
                                receipt.setdefault('native_protocol_states', []).append({'sequence':age,'units':len(text),'verified':True})
                            finally:
                                client.close()
                        if age == 4 and not args.native_protocol_bringup:
                            capture = '/tmp/pen-keyboard-' + tag + '.png'
                            shell(f'miniapp_cli capture {q(capture)}')
                            command('pull', capture, args.output / 'native-keyboard.png')
                            shell(f'rm -f {q(capture)}')
                            pixels = json.loads(subprocess.check_output(
                                [str(png_tool), str(args.output / 'native-keyboard.png')], text=True))
                            assert pixels['non_black_pixels'] > 100000, 'Expected real HaasUI keyboard before typing'
                            inject('tap 225 912')  # Q key on this explicitly checked first SKU.
                        if age == 6 and not args.native_protocol_bringup: inject('tap 339 64')  # Native confirm, not a fabricated response.
                        if age >= 9:
                            page = next(target for target in get_json(f'http://127.0.0.1:{args.cdp_port}/json/list')
                                        if target.get('type') == 'page')
                            client = Client(page['webSocketDebuggerUrl'])
                            try:
                                expression = 'window.imeResult' if args.native_iframe_bringup else '({value:document.querySelector("#textInput").value,...window.imeResult})'
                                actual = client.call('Runtime.evaluate', {'expression':expression,
                                    'returnByValue':True})['result']['value']
                                if args.native_iframe_bringup:
                                    targets = client.call('Target.getTargets')['targetInfos']
                                    assert any(target['type'] == 'iframe' and 'pen-b.test' in target['url'] for target in targets), 'Expected isolated cross-site frame'
                            finally:
                                client.close()
                            expected = '中文确认' if args.native_protocol_bringup else '123456q'
                            if actual['value'] == expected:
                                assert actual['input'] >= 1 and actual['trusted']
                                receipt['native_ime'] = {'verified':True, 'trusted':True, 'units':len(expected),
                                    'actual_backend':'protocol_test' if args.native_protocol_bringup else 'global',
                                    'oopif_verified':args.native_iframe_bringup,
                                    'fixture':'native-ime'}
                                receipt['outcome'] = 'native_keyboard_writeback_verified'
                                time.sleep(.8)
                                break
                if len(samples) in (10, 18, 20) and scripted_browser_touch:
                    if len(samples) == 20:
                        shell(f'printf 1 >{q(work + "/input-enabled")}')
                        time.sleep(.1)
                    inject('tap 257 760')
                if len(samples) == 12 and scripted_browser_touch:
                    if not args.visibility_bringup: inject('swipe 293 359 173 359 16 400')
                if len(samples) == 14 and scripted_browser_touch:
                    # Empty gutter in this SKU's control center, not a toggle/media button.
                    inject('tap 363 535' if args.visibility_bringup else 'pair 210 560 250 410')
                if len(samples) == 16 and scripted_browser_touch:
                    if not args.visibility_bringup:
                        shell(f'printf 0 >{q(work + "/input-enabled")}')
                        time.sleep(.1)
                if len(samples) == 22 and scripted_browser_touch:
                    holding = subprocess.Popen([*adb, 'shell', q(remote + '/touch-injector') + ' ' +
                        q(cfg['device']['tp']) + ' hold 257 760 1000'], stdin=subprocess.DEVNULL)
                    try:
                        time.sleep(.25)
                        shell(f'printf 0 >{q(work + "/input-enabled")}')
                        assert holding.wait(timeout=5) == 0
                    finally:
                        if holding.poll() is None:
                            holding.wait(timeout=6)
                if len(samples) == 26 and scripted_browser_touch:
                    shell(f'printf 1 >{q(work + "/input-enabled")}')
                    time.sleep(.1)
                    inject('tap 257 760')
                if len(samples) == 28 and args.focus_bringup and not args.keyboard_host_only: inject('tap 257 510')
                if len(samples) == (3 if args.keyboard_host_only else 30) and args.keyboard_host_bringup:
                    directory = work + '/keyboard'
                    shell(f'mkdir -m 700 -p {q(directory + "/requests")} {q(directory + "/responses")} {q(directory + "/status")}')
                    request = json.dumps({'id':keyboard_id, 'kind':'web_input', 'text':'123456',
                        'inputType':'Number', 'maxlength':-1, 'placeholder':'Keyboard bridge fixture'})
                    shell(f'umask 077; printf %s {q(request)} >{q(directory + "/requests/current.json.tmp")} && mv {q(directory + "/requests/current.json.tmp")} {q(directory + "/requests/current.json")}')
                    receipt['keyboard_host_request'] = True
                if len(samples) == (6 if args.keyboard_host_only else 33) and args.keyboard_host_bringup:
                    capture = '/tmp/pen-keyboard-' + tag + '.png'
                    shell(f'miniapp_cli capture {q(capture)}')
                    command('pull', capture, args.output / 'keyboard-host.png')
                    shell(f'rm -f {q(capture)}')
                if args.keyboard_host_bringup and len(samples) >= (8 if args.keyboard_host_only else 35) and 'keyboard_host_response' not in receipt:
                    for suffix, status in (('ok','confirmed'), ('cancel','cancelled')):
                        path = work + '/keyboard/responses/' + keyboard_id + '.' + suffix
                        raw = shell(f'if [ -f {q(path)} ]; then cat {q(path)}; fi').strip()
                        if not raw: continue
                        response = json.loads(raw)
                        receipt['keyboard_host_response'] = {'status':status, 'sequence':response.get('sequence'),
                            'text_length':len(response.get('text','')), 'expected_text':response.get('text') == '123456'}
                        completion = json.dumps({'id':keyboard_id, 'status':status})
                        terminal = work + '/keyboard/status/' + keyboard_id + '.json'
                        shell(f'umask 077; printf %s {q(completion)} >{q(terminal + ".tmp")} && mv {q(terminal + ".tmp")} {q(terminal)} && rm -f {q(work + "/keyboard/requests/current.json")}')
                        break
                    if 'keyboard_host_response' in receipt:
                        assert receipt['keyboard_host_response']['status'] == 'confirmed', 'Keyboard host cancelled'
                        assert receipt['keyboard_host_response']['expected_text'], 'Keyboard host lost terminal text'
                        if not args.keyboard_host_only:
                            assert [state['sample'] for state in receipt['touch_samples']] == [11,15,19,21,24,27,29]
                        receipt['keyboard_host_only_accepted'] = True
                        receipt['outcome'] = 'diagnostic_keyboard_host_trial_completed'
                        time.sleep(.8)
                        break
                if scripted_browser_touch and (len(samples) in (11, 15, 19, 21, 24, 27) or (len(samples) == 29 and args.focus_bringup)):
                    from cdp_client import Client, get_json
                    page = next(target for target in get_json(f'http://127.0.0.1:{args.cdp_port}/json/list')
                                if target.get('type') == 'page')
                    client = Client(page['webSocketDebuggerUrl'])
                    try:
                        state = client.call('Runtime.evaluate', {'expression':'({...inputResult,scrollY})', 'returnByValue':True})
                        state = state['result']['value']
                        receipt.setdefault('touch_samples', []).append({'sample':len(samples), **state})
                        if len(samples) == 11: assert state['clicks'] == 1 and state['trusted']
                        if len(samples) == 15:
                            if args.visibility_bringup:
                                assert state['down'] == receipt['touch_samples'][0]['down'], 'Control-center input reached webpage'
                            else:
                                assert state['maxTouches'] == 2 and state['move'] > 0 and state['scrollY'] > 0
                        if len(samples) == 19:
                            expected = receipt['touch_samples'][-2]['down'] + int(args.visibility_bringup)
                            assert state['down'] == expected, 'Visibility/gate transition produced an unexpected touch'
                        if len(samples) == 21:
                            assert state['down'] == receipt['touch_samples'][-2]['down'] + 1, 'Touch did not recover'
                        if len(samples) == 24: assert state['cancel'] >= 1, 'Held contact was not cancelled'
                        if len(samples) == 27:
                            assert state['down'] == receipt['touch_samples'][-2]['down'] + 1, 'Touch stuck after cancel'
                        if len(samples) == 29: assert state['focusedField'], 'Native input target did not receive focus'
                    finally:
                        client.close()
            if len(samples) == 8:
                (args.output / 'drm-running.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
                receipt['scanout_capture'] = json.loads(shell(
                    f'LD_LIBRARY_PATH={q(remote + "/lib")} {q(remote + "/pen-drm-capture")} '
                    f'{q(work + "/capture.sock")} /dev/dri/card0 {q(work + "/scanout.png")}'))
                command('pull', work + '/scanout.png', args.output / 'scanout.png')
                receipt['scanout_pixels'] = json.loads(subprocess.check_output(
                    [str(png_tool), str(args.output / 'scanout.png')], text=True))
                if forwarded:
                    from cdp_client import Client, get_json
                    targets = get_json(f'http://127.0.0.1:{args.cdp_port}/json/list')
                    page = next(target for target in targets if target.get('type') == 'page')
                    client = Client(page['webSocketDebuggerUrl'])
                    try:
                        frame = client.call('Page.captureScreenshot', {'format': 'png'})
                        (args.output / 'web-content.png').write_bytes(base64.b64decode(frame['data']))
                        receipt['page_geometry'] = client.call('Runtime.evaluate', {
                            'expression': '({width:innerWidth,height:innerHeight,dpr:devicePixelRatio})', 'returnByValue': True})
                    finally:
                        client.close()
            if len(samples) == 23 and forwarded and not args.menus_bringup:
                from cdp_client import Client, get_json
                page = next(target for target in get_json(f'http://127.0.0.1:{args.cdp_port}/json/list')
                            if target.get('type') == 'page')
                client = Client(page['webSocketDebuggerUrl'])
                try:
                    receipt['page_benchmark'] = client.call('Runtime.evaluate', {
                        'expression': 'window.benchmarkResult || null', 'returnByValue': True})
                finally:
                    client.close()
            if len(samples) in (12, 15) and args.system_menu_key:
                try:
                    shell('send_event menu press')
                    time.sleep(.12)
                finally:
                    shell('send_event menu release')
                time.sleep(.6)
                capture = '/tmp/pen-menu-' + tag + '.png'
                shell(f'miniapp_cli capture {q(capture)}')
                command('pull', capture, args.output / f'system-menu-{len(samples)}.png')
                shell(f'rm -f {q(capture)}')
                receipt.setdefault('system_menu_key_probes', []).append(len(samples))
            if len(samples) in (12, 15) and args.control_center_swipe:
                assert screen.get('tp_direction') == 270 and screen.get('tp_xoffset') == 113
                # This first-SKU gesture uses the configured touch crop. It is
                # a framework diagnostic, not a second browser input mapping.
                points = [114, 144, 184, 224, 264, 304]
                # Native panel closes from its bottom handle, not the middle.
                if len(samples) == 15: points = [376,350,304,254,204,154,114]
                try:
                    shell(f'send_event touch press {points[0]} 480')
                    for point in points[1:]:
                        time.sleep(.06)
                        shell(f'send_event touch slip {point} 480')
                finally:
                    shell('send_event touch release')
                time.sleep(.5)
                capture = '/tmp/pen-center-' + tag + '.png'
                shell(f'miniapp_cli capture {q(capture)}')
                command('pull', capture, args.output / f'control-center-{len(samples)}.png')
                shell(f'rm -f {q(capture)}')
                receipt.setdefault('control_center_swipe_probes', []).append(len(samples))
            if len(samples) == 17 and not args.visibility_bringup and (args.system_menu_key or args.control_center_swipe):
                shell(f'miniapp_cli start {PROBE_APP} index')
        receipt['samples'] = samples
        if receipt['outcome'] == 'running':
            if args.native_keyboard_bringup:
                raise RuntimeError('Native keyboard did not write back confirmed text within trial')
            if args.touch_bringup:
                if not args.keyboard_host_only and not args.tabs_bringup and not args.menus_bringup:
                    checkpoints = [11,15,19,21,24,27] + ([29] if args.focus_bringup else [])
                    assert [state['sample'] for state in receipt.get('touch_samples', [])] == checkpoints, 'Input trial did not reach every checkpoint'
                receipt['outcome'] = 'diagnostic_touch_trial_completed'
                if args.keyboard_host_bringup:
                    assert receipt.get('keyboard_host_response', {}).get('status') == 'confirmed', 'Keyboard host did not confirm'
                    assert receipt['keyboard_host_response']['expected_text'], 'Keyboard host lost terminal text'
                    receipt['keyboard_host_only_accepted'] = True
            else:
                receipt['outcome'] = 'render_trial_completed'
    except Exception as error:
        receipt['outcome'] = 'failed'
        receipt['error_type'] = type(error).__name__
        raise
    finally:
        try:
            stop()
            for _ in range(100):
                running = shell('pidof pen_browser weston || true').strip()
                if not running: break
                time.sleep(.1)
            assert not shell('pidof pen_browser weston || true').strip(), 'Trial child still running'
            # Child absence is not supervisor completion: GPU unload follows it.
            for _ in range(200):
                state = shell(f"awk '{{print $3,$22}}' /proc/{pid}/stat 2>/dev/null || true").strip() if pid else ''
                if not state or state.startswith('Z ') or state.split()[-1] != birth: break
                time.sleep(.1)
            else:
                raise RuntimeError('Owned supervisor still cleaning up; do not start another trial')
            # Restore before optional evidence/DB assertions can fail.
            shell(f'miniapp_cli start {args.return_app} index')
            if installed_by_us: shell(f'miniapp_cli uninstall {PROBE_APP}')
            (args.output / 'drm-after.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
            receipt['restored'] = shell(f"awk '{{print $3,$22}}' /proc/{miniapp}/stat").strip().split()[-1] == identity
            for name in ('trial.log', 'weston.log', 'stop-reason'):
                if shell(f'test -f {q(work + "/" + name)} && echo present || true').strip():
                    command('pull', work + '/' + name, args.output / name)
            if (args.tabs_bringup and receipt['outcome'] == 'native_tabs_ui_trial_completed') or (args.menus_bringup and receipt['outcome']=='native_menu_settings_shutdown_verified'):
                database = args.output / 'browser.sqlite3'
                command('pull', work + '/chromium/browser.sqlite3', database)
                for suffix in ('-wal','-shm'):
                    path = work + '/chromium/browser.sqlite3' + suffix
                    if shell(f'test -f {q(path)} && echo present || true').strip(): command('pull', path, str(database) + suffix)
                with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as store:
                    if args.tabs_bringup:
                        rows = store.execute('SELECT logical_id,active,url FROM tabs ORDER BY position').fetchall()
                        assert len(rows) == 7 and sum(row[1] for row in rows) == 1, 'Native tab operations failed to persist'
                        assert [row[0] for row in rows] == list(range(1,8)) and rows[-1][1], 'Active tab did not close to its neighbor'
                        receipt['tabs_database_verified'] = {'count':len(rows),'active_id':next(row[0] for row in rows if row[1]),
                            'logical_ids':[row[0] for row in rows]}
                    else:
                        assert store.execute("SELECT value FROM profile_settings WHERE key='javascript_enabled'").fetchone()[0]=='1'
                        theme=store.execute("SELECT value FROM meta WHERE key='ui_theme'").fetchone()
                        assert theme and theme[0]=='dark', 'Theme action did not save dark preference'
                        receipt['settings_database_verified']=True
            (args.output / 'lifecycle-audit.txt').write_text(shell(
                'grep "pen platform lifecycle\\|pen hole probe" /userdata/applog/YD_PEN_APP.log | tail -25'))
            receipt['restored'] = shell(f"awk '{{print $3,$22}}' /proc/{miniapp}/stat").strip().split()[-1] == identity
            receipt['remaining_modules'] = shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true").strip()
        except Exception as error:
            receipt['outcome']='failed'
            receipt['cleanup_error_type']=type(error).__name__
            raise
        finally:
            if reversed_port:
                command('reverse', '--remove', f'tcp:{reversed_port}')
            if fixture_server:
                fixture_server.shutdown()
                fixture_server.server_close()
                fixture_thread.join(timeout=3)
            if forwarded:
                command('forward', '--remove', f'tcp:{args.cdp_port}')
            if registered_session:
                shell(f'if [ "$(cat /run/pen-chromium-hole-session 2>/dev/null)" = {q(work)} ]; then rm -f /run/pen-chromium-hole-session; fi')
            (args.output / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
