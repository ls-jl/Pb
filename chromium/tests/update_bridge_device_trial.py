#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Preserving, explicit Y02/Y07 native self-install trial.

Both new packages must pass their own current-source launch gate before this
actor mutates a device. The original AMR is historical recovery material. No
validation/release receipt is manufactured by this actor. Logs, data, packages
and binaries belong outside the repository. Failed restoration is a failure.
"""
import argparse
import hashlib
import http.server
import json
from pathlib import Path
import re
import secrets
import shlex
import shutil
import struct
import subprocess
import sys
import threading
import time
import zipfile

from PIL import Image
from capture_trial_profile import capture_trial_profile
from installed_launcher_smoke import (button, primary_geometry, primary_panel,
    preserving_test_home, validate_touch_info)
from installed_jsapi_binding import verify_installed_jsapi
from miniapp_rotation_trial import raw_point
from native_session_readiness import scoped_identity, terminate_scoped_supervisor
from native_renderer_evidence import decode_renderer
from remote_shell import checked_shell

APP = '8001237796221269'
PKG = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + APP
WORK = PKG + '/data/browser/chromium'
PROFILES = {'MEA2300009007113': 'y02', '7G12000010905426': 'y07'}
PROJECT = Path(__file__).resolve().parents[2]


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def decline_consent_point(image):
    """Locate the source-defined first-run consent row, never enable uploads."""
    pixels = image.load()
    mask = {(x,y) for y in range(image.height) for x in range(image.width)
        if all(abs(a-b) <= 2 for a,b in zip(pixels[x,y], (143,208,255)))}
    while mask:
        todo = [mask.pop()];component = []
        while todo:
            x,y = todo.pop();component.append((x,y))
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in mask:mask.remove(p);todo.append(p)
        if len(component) < 2000:continue
        left,right = min(x for x,y in component),max(x for x,y in component)
        top,bottom = min(y for x,y in component),max(y for x,y in component)
        if not (103 <= right-left+1 <= 108 and 41 <= bottom-top+1 <= 46):continue
        x,y = right+9+53,(top+bottom)/2
        sample = pixels[right+19,int(y)]
        assert x+53 <= image.width and all(abs(a-b) <= 2 for a,b in zip(sample,(38,50,61)))
        return x,y
    return None


def admit(project, archive):
    # Run each isolated package's producer against that snapshot's own inputs.
    code = ('import json,sys;from pathlib import Path;'
        'sys.path.insert(0,sys.argv[1]);from package_launch import verify_launch_archive;'
        'p=Path(sys.argv[2]);verify_launch_archive(p,json.loads((p.parent/"package-receipt.json").read_text()))')
    command = [sys.executable, '-c', code, str(PROJECT/'chromium'), str(archive)]
    if project.resolve() != PROJECT:
        # Native producer commands bind the canonical project path. A private
        # mount presents that exact path from this preserved source snapshot.
        wrapper = project.parent/'snapshot_exec.py'
        assert wrapper.is_file(), 'Missing isolated snapshot executor'
        command = ['unshare','--user','--map-root-user','--mount','--fork',
            sys.executable,str(wrapper),str(project),*command]
    subprocess.run(command, check=True, timeout=180)
    with zipfile.ZipFile(archive) as source:
        return {name: source.read(name) for name in ('manifest.json',
            'assets/browser-launch-contract.json', 'assets/browser-app.json',
            'libs/libjsapi_browser_12345.so')}


def main():
    collector_source = Path(__file__).read_bytes()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', choices=PROFILES, required=True)
    parser.add_argument('--fixture-address', default='192.168.100.121')
    parser.add_argument('--fixture-port', type=int, default=19382)
    parser.add_argument('--existing-backup', type=Path,
        help='Reuse an already restored trial backup only if its entire tar hash matches the fresh device backup')
    parser.add_argument('--require-ordinary-capability', action='store_true',
        help='Final admission run: require the ordinary target to publish native installation capability')
    scenario = parser.add_mutually_exclusive_group()
    scenario.add_argument('--stop-failure', action='store_true',
        help='Freeze only the identity-bound test browser during real preparation; prove no PM handoff, then Home cleanup')
    scenario.add_argument('--home-after-submit', action='store_true',
        help='Leave after native acceptance; prove no background reopen and reconcile through a new foreground Page')
    for name in ('old', 'target', 'original', 'old-project', 'target-project', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    assert 1024 <= args.fixture_port <= 65535
    old = admit(args.old_project, args.old)
    target = admit(args.target_project, args.target)
    old_manifest, target_manifest = (json.loads(value['manifest.json']) for value in (old, target))
    assert old_manifest['appid'] == target_manifest['appid'] == APP
    assert old_manifest['props']['browser_diagnostics'] is True
    assert old_manifest['props']['browser_update_install_trial'] == target_manifest['version']
    assert target_manifest['props']['browser_diagnostics'] is False
    with zipfile.ZipFile(args.original) as source:
        original_manifest = json.loads(source.read('manifest.json'))
        original_contract = source.read('assets/browser-launch-contract.json')
        original_jsapi = source.read('libs/libjsapi_browser_12345.so')
        original_runtime = json.loads(source.read('assets/browser-runtime/runtime-manifest.json'))
        original_engine = next(row['sha256'] for row in original_runtime['files'] if row['path'] == 'pen_browser')
        original_files = {name:hashlib.sha256(source.read(name)).hexdigest() for name in
            ('index.js','assets/browser-app.json','assets/browser-jsapi-build.json')}
    assert original_manifest['appid'] == APP
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    (args.output/'collector.py').write_bytes(collector_source)
    result = dict(serial=args.serial, outcome='preflight', collector_sha256=hashlib.sha256(collector_source).hexdigest(),
        old_sha256=sha(args.old), target_sha256=sha(args.target), original_sha256=sha(args.original))
    q = shlex.quote

    def adb(*command, timeout=120):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, command)],
            text=True, errors='surrogateescape', stdin=subprocess.DEVNULL, timeout=timeout).replace('\r', '')

    def shell(command, timeout=120):
        return checked_shell(command, lambda wrapped: adb('shell', wrapped, timeout=timeout)).strip()

    def read(path):
        return shell('if test -f '+q(path)+'; then cat '+q(path)+'; fi')

    def wait(test, label, seconds=60):
        until = time.monotonic()+seconds
        while time.monotonic() < until:
            value = test()
            if value:
                return value
            time.sleep(.25)
        raise AssertionError(label)

    def stopped():
        if shell('pidof pen_browser browser-supervisor weston pen-vis-copy || true'):return False
        for pid in shell('pidof pen-update-verify verify || true').split():
            assert pid.isdecimal()
            executable = shell('readlink /proc/'+pid+'/exe 2>/dev/null || true')
            if executable.startswith(PKG+'/'):return False
        return True

    def plane_released():
        state = read('/sys/kernel/debug/dri/0/state')
        plane = re.search(r'^plane\[75\]:[^\n]*\n(.*?)(?=^plane\[|^crtc\[|\Z)',state,re.M|re.S)
        assert plane and 'crtc=(null)' in plane[1] and re.search(r'^\s*fb=0\s*$',plane[1],re.M), 'Owned overlay plane was not released'

    def slot():
        registry = json.loads(read('/userdata/miniapp/data/mini_app/pkg/packages.json'))
        rows = [row for row in registry['packages'] if row.get('appid') == APP]
        assert len(rows) == 1
        path = rows[0]['installPath'].rstrip('/')
        assert path in (PKG+'/a', PKG+'/b')
        return path, rows[0]['version']

    assert shell('uname -m') == 'aarch64' and stopped()
    plane_released()
    original_slot, version = slot()
    assert version == original_manifest['version']
    assert shell('sha256sum '+q(original_slot+'/assets/browser-launch-contract.json')).split()[0] == hashlib.sha256(original_contract).hexdigest()
    cfg = json.loads(read('/etc/miniapp/resources/cfg.json'))
    profile = capture_trial_profile(PROFILES[args.serial]);profile.validate(args.serial, cfg['screen'])
    home = preserving_test_home(json.loads(read('/etc/miniapp/resources/local_packages.json')), original_manifest)
    host = shell('pidof miniapp');assert host.isdecimal()
    birth = read('/proc/'+host+'/stat').rsplit(')', 1)[1].split()[19]
    boot, taint, modules = (read(path) for path in ('/proc/sys/kernel/random/boot_id', '/proc/sys/kernel/tainted', '/proc/modules'))
    power = '/sys/class/backlight/'+('dcs-backlight' if profile.screen[2] == 180 else 'backlight')+'/bl_power'
    initial_power = read(power);assert initial_power in ('0', '4')
    result.update(host_pid=host, host_birth=birth, boot_id=boot, initial_power=initial_power)
    assert int(shell('df -Pk /userdisk').splitlines()[-1].split()[3])*1024 > 1024**3
    remote = ''; saved_data = False; mutated = False; woke = False; runtime = ''; owner = None
    before_hashes = ''
    server = None; reversed_port = False
    token = secrets.token_hex(16); seed = True; reports = []; loads = []
    report_lock = threading.Lock()

    def host_intact():
        assert shell('pidof miniapp') == host and read('/proc/sys/kernel/random/boot_id') == boot
        assert read('/proc/'+host+'/stat').rsplit(')', 1)[1].split()[19] == birth
        assert read('/proc/sys/kernel/tainted') == taint

    def live_engine(expected_runtime):
        text = shell('if test -f '+q(WORK+'/browser-renderer')+'; then od -An -tx1 -v '+q(WORK+'/browser-renderer')+'; fi')
        if not text:return None
        payload = bytes.fromhex(text)
        renderer = decode_renderer(payload)
        assert renderer['session'] == read(WORK+'/browser-session')
        pid = str(renderer['browser_pid']);assert pid.isdecimal()
        assert shell('readlink /proc/'+pid+'/exe') == expected_runtime+'/pen_browser'
        assert read('/proc/'+pid+'/stat').rsplit(')',1)[1].split()[19] == renderer['browser_birth']
        assert read(WORK+'/gpu-profile') == 'gpu', 'This trial must cover the actual GPU cleanup path'
        return renderer

    def install(archive, expected):
        nonlocal runtime, mutated
        adb('push', archive, remote+'/install.amr')
        assert shell('sha256sum '+q(remote+'/install.amr')).split()[0] == sha(archive)
        mutated = True
        reply = shell('miniapp_cli install '+q(remote+'/install.amr'), timeout=180)
        assert re.search(r'"ret"\s*:\s*0\b', reply), 'Installation RPC failed'
        current = wait(lambda: slot() if slot()[1] == expected['version'] else None, 'Installed version did not settle', 30)[0]
        assert json.loads(read(current+'/manifest.json')) == expected
        runtime = current+'/assets/browser-runtime'
        return current

    def snapshot(name):
        width, height = primary_geometry(profile, cfg['screen'])[0]
        shell('rm -f '+q(remote+'/primary.ppm'))
        for attempt in range(10):
            text = shell('LD_LIBRARY_PATH='+q(runtime+'/lib')+' timeout 4 '+q(remote+'/snapshot')+
                f' /dev/dri/card0 54 {width} {height} '+q(remote+'/primary.ppm')+'; printf "\\nSTATUS:%s\\n" "$?"')
            if text.endswith('STATUS:75'):
                time.sleep(.05);continue
            assert text.endswith('STATUS:0')
            adb('pull', remote+'/primary.ppm', args.output/(name+'.ppm'))
            shell('rm -f '+q(remote+'/primary.ppm'))
            with Image.open(args.output/(name+'.ppm')) as image:
                panel = primary_panel(image, profile, cfg['screen'])
            panel.save(args.output/(name+'.png'));(args.output/(name+'.ppm')).unlink()
            return panel
        raise AssertionError('No stable launcher snapshot')

    def launch(name):
        nonlocal owner
        if read(power) == '4':
            reply = json.loads(shell(q(remote+'/wake')+' /dev/input/by-path/rk805-pwrkey '+q(power)))
            assert reply.get('awake') or reply.get('already_awake')
        shell('miniapp_cli start '+APP+' browser')
        time.sleep(.6)
        touch = cfg['device']['tp']
        consent = decline_consent_point(snapshot(name+'-consent'))
        if consent:
            x,y = raw_point(*consent,*profile.screen,profile.crop)
            shell(q(remote+'/touch')+' '+q(touch)+f' tap {x} {y}')
            result['trial_upload_consent'] = 'off, physical first-run choice in isolated test data'
            time.sleep(.3)
        last_consent = time.monotonic()
        def point():
            nonlocal last_consent
            try:
                image = snapshot(name)
                try:return button(image)
                except AssertionError:
                    pending = decline_consent_point(image)
                    if pending and time.monotonic()-last_consent >= 1:
                        validate_touch_info(json.loads(shell(q(remote+'/touch')+' '+q(touch)+' info')),profile)
                        x,y = raw_point(*pending,*profile.screen,profile.crop)
                        shell(q(remote+'/touch')+' '+q(touch)+f' tap {x} {y}')
                        last_consent = time.monotonic()
                    return None
            except AssertionError:return None
        location = wait(point, 'No launch button', 20)
        validate_touch_info(json.loads(shell(q(remote+'/touch')+' '+q(touch)+' info')), profile)
        x, y = raw_point(*location, *profile.screen, profile.crop)
        shell(q(remote+'/touch')+' '+q(touch)+f' tap {x} {y}')
        def ready():
            nonlocal owner
            identity = scoped_identity(read(WORK+'/browser.pid'), runtime, WORK)
            if identity:owner = identity
            session = read(WORK+'/browser-session')
            return session if identity and read(WORK+'/browser-ready') == session else None
        return wait(ready, 'No native presented browser', 65)

    class Fixture(http.server.BaseHTTPRequestHandler):
        def log_message(self, *unused):pass
        def do_GET(self):
            if self.path == '/health':
                self.send_response(200);self.send_header('Content-Length','2');self.end_headers();self.wfile.write(b'OK');return
            if self.path != '/update-bridge':
                self.send_error(404);return
            load = secrets.token_hex(8)
            actual_version = slot()[1]
            with report_lock:loads.append(dict(id=load, time=time.monotonic(), version=actual_version))
            setup = f"localStorage.setItem('update-proof','{token}');document.cookie='update_proof={token}; SameSite=Lax; Max-Age=3600';" if seed else ''
            script = "<h1>Chromium update storage fixture</h1><script>"+setup+f"setInterval(()=>fetch('/report',{{method:'POST',body:JSON.stringify({{load:'{load}',storage:localStorage.getItem('update-proof'),cookie:document.cookie}})}}),500)</script>"
            data = script.encode();self.send_response(200);self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
        def do_POST(self):
            length = int(self.headers.get('Content-Length', '0'))
            if self.path != '/report' or length > 4096:self.send_error(400);return
            value = json.loads(self.rfile.read(length));value['time'] = time.monotonic()
            with report_lock:reports.append(value)
            self.send_response(204);self.end_headers()

    try:
        shell('miniapp_cli start '+home+' index')
        remote = shell('mktemp -d /userdisk/chromium-update-bridge.XXXXXX')
        assert re.fullmatch(r'/userdisk/chromium-update-bridge\.[A-Za-z0-9]+', remote)
        result['backup_directory'] = remote
        # Preserve exact originals, including permissions/mtime/symlinks. Trial
        # pages never open user profiles. Keep a second host backup before trial.
        shell('cp -a '+q(PKG+'/data')+' '+q(remote+'/data-before'))
        shell('tar -C '+q(remote)+' -cpf '+q(remote+'/data-before.tar')+' data-before')
        reused = False
        if args.existing_backup:
            earlier = json.loads((args.existing_backup/'result.json').read_text())
            backup = args.existing_backup/'data-before.tar'
            assert earlier.get('restored') and earlier['original_sha256'] == result['original_sha256']
            expected = sha(backup);assert expected == earlier['data_backup_sha256']
            if shell('sha256sum '+q(remote+'/data-before.tar')).split()[0] == expected:
                import os
                os.link(backup,args.output/'data-before.tar');reused = True
        if not reused:adb('pull', remote+'/data-before.tar', args.output/'data-before.tar')
        result['reused_identical_host_backup'] = reused
        result['data_backup_sha256'] = sha(args.output/'data-before.tar')
        before_hashes = shell('cd '+q(PKG)+'; find data -type f -exec sha256sum {} + | sort')
        (args.output/'data-before.sha256').write_text(before_hashes+'\n')
        result['data_manifest_sha256'] = sha(args.output/'data-before.sha256')
        saved_data = True
        shell('mv '+q(PKG+'/data')+' '+q(remote+'/data-original')+' && mkdir -m 700 '+q(PKG+'/data'))
        sdk = '/srv/Pb-build/sdk/debian12-arm64'
        for name, source, extra in [('touch','evdev_touch_injector.c',[]),
            ('snapshot','pen_primary_snapshot.c',['-I'+sdk+'/usr/include/libdrm','-ldrm']),
            ('wake','evdev_wake_key.c',[])]:
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot='+sdk,'-fuse-ld=lld-18',
                '-O2','-std=c11','-Wall','-Wextra','-Werror',str(PROJECT/'tools/diagnostics'/source),
                *extra,'-o',str(args.output/name)], check=True, timeout=60)
            adb('push', args.output/name, remote+'/'+name);shell('chmod 700 '+q(remote+'/'+name))
        fixture_origin = 'http://'+args.fixture_address+':'+str(args.fixture_port)
        assert old_manifest['props']['browser_test_url'] == fixture_origin+'/update-bridge'
        server = http.server.ThreadingHTTPServer((args.fixture_address, args.fixture_port), Fixture)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        assert shell('wget -T 8 -qO- '+q(fixture_origin+'/health')) == 'OK', 'Device cannot reach the private storage fixture'
        installed_old = install(args.old, old_manifest)
        if initial_power == '4':
            reply = json.loads(shell(q(remote+'/wake')+' /dev/input/by-path/rk805-pwrkey '+q(power)))
            assert reply.get('awake') or reply.get('already_awake')
            woke = True
        # Derive an intentionally CRC-bad input from the source-admitted target.
        # It is a negative verifier fixture, never an installable artifact or a
        # fabricated receipt. The actual browser must reject it before any job.
        corrupt = args.output/'corrupt-candidate.amr'
        shutil.copyfile(args.target,corrupt)
        with zipfile.ZipFile(args.target) as archive:
            entry = archive.getinfo('manifest.json')
        with corrupt.open('r+b') as output:
            output.seek(entry.header_offset);header = output.read(30)
            name,extra = struct.unpack_from('<HH',header,26)
            offset = entry.header_offset+30+name+extra+entry.compress_size//2
            output.seek(offset);value=output.read(1);assert len(value)==1
            output.seek(offset);output.write(bytes([value[0]^0x40]));output.flush()
        shell('umask 077; mkdir -p '+q(WORK+'/updates/trial'))
        adb('push',corrupt,WORK+'/updates/trial/candidate.amr')
        shell('chmod 600 '+q(WORK+'/updates/trial/candidate.amr'))
        result['bad_candidate'] = dict(kind='source-target manifest payload bit flip',offset=offset,sha256=sha(corrupt))
        first = launch('seed-launcher')
        result['seed_renderer'] = wait(lambda:live_engine(runtime), 'No scoped seed renderer')
        capability = read(WORK+'/update-bridge-capability')
        result['capability'] = capability
        assert capability == first+'\nfalcon-v1', 'Native installation capability not admitted: '+capability
        wait(lambda: any(row.get('storage') == token and token in row.get('cookie','') for row in reports), 'Storage seed failed')
        wait(lambda:shell('if test ! -e '+q(WORK+'/updates/trial/candidate.amr')+'; then echo rejected; fi') == 'rejected',
            'The production verifier did not discard the CRC-bad candidate',30)
        assert not read(WORK+'/updates/bridge.active') and slot()[1] == old_manifest['version']
        result['bad_package_denied'] = True
        shell('miniapp_cli start '+home+' index')
        wait(stopped, 'Seed session did not stop', 30);host_intact()
        seed = False
        # This is a real private candidate only; no receipt or catalog input.
        shell('mkdir -p '+q(WORK+'/updates/trial')+'; chmod 700 '+q(WORK+'/updates/trial'))
        adb('push', args.target, WORK+'/updates/trial/candidate.amr')
        shell('chmod 600 '+q(WORK+'/updates/trial/candidate.amr'))
        assert shell('sha256sum '+q(WORK+'/updates/trial/candidate.amr')).split()[0] == sha(args.target)
        update_session = launch('update-launcher')
        result.update(seed_session=first, update_session=update_session, old_supervisor=owner)
        if args.stop_failure:
            renderer = wait(lambda:live_engine(runtime),'No update renderer')
            browser_pid = str(renderer['browser_pid'])
            def verifying():
                for pid in shell('pidof pen-update-verify || true').split():
                    assert pid.isdecimal()
                    command = read('/proc/'+pid+'/cmdline').split('\0')
                    if len(command) >= 4 and command[0] == runtime+'/pen-update-verify' and command[1] == 'prepare':
                        assert re.fullmatch('[0-9a-f-]{36}',command[3]);return pid
                return None
            wait(verifying,'No real preparation verifier for bounded stop failure',120)
            proof = q(renderer['browser_birth'])
            shell('test "$(readlink /proc/'+browser_pid+'/exe)" = '+q(runtime+'/pen_browser')+
                ' && test "$(awk \'{print $22}\' /proc/'+browser_pid+'/stat)" = '+proof+
                ' && kill -STOP '+browser_pid)
            result['frozen_browser'] = renderer
        def operation():
            operation_id = read(WORK+'/updates/bridge.active')
            return operation_id if re.fullmatch('[0-9a-f-]{36}', operation_id) else None
        operation_id = wait(operation, 'No prepared native operation', 150)
        operation_root = WORK+'/updates/operations/'+operation_id
        def record():
            text = read(operation_root+'/install.v1')
            return dict(line.split('=',1) for line in text.splitlines()) if text else {}
        if args.stop_failure:
            until = time.monotonic()+32
            while time.monotonic() < until:
                assert record()['stage'] == 'prepared', 'Unreleased instance was admitted'
                assert slot()[1] == old_manifest['version']
                time.sleep(.5)
            shell('miniapp_cli start '+home+' index');wait(stopped,'Frozen test browser cleanup did not finish',35)
            job = wait(lambda: record() if record().get('stage') == 'cancelled' else None,
                'Home did not durably cancel the unreleased operation',10)
            assert not read(operation_root+'/release.v1') and slot()[1] == old_manifest['version']
            result.update(scenario='stop-failure',operation=operation_id,job=job,no_package_manager_handoff=True,outcome='passed')
            host_intact();return
        if args.home_after_submit:
            wait(lambda: record() if record().get('stage') in ('accepted','submitted','unknown') else None,
                'Native installer never accepted the operation',150)
            shell('miniapp_cli start '+home+' index')
            wait(lambda:record().get('reopen') == '0','Home did not suppress reopen',15)
            wait(lambda:slot()[1] == target_manifest['version'],'Accepted installation did not settle',180)
            time.sleep(3);assert stopped(),'A hidden update reopened in the background'
            result['home_after_submit_no_background_reopen'] = True
            runtime = slot()[0]+'/assets/browser-runtime'
            shell('miniapp_cli start '+APP+' frame');time.sleep(1)
            image = snapshot('foreground-reconcile')
            pixels = image.load();rows = []
            for y in range(image.height):
                if sum(pixels[x,y] == (38,50,61) for x in range(image.width)) > image.width*.7:rows.append(y)
            bands = []
            for y in rows:
                if not bands or y > bands[-1][-1]+1:bands.append([])
                bands[-1].append(y)
            bands = [b for b in bands if len(b)>=24]
            assert len(bands) == 2,'No source-defined foreground reconcile/cancel controls'
            x,y = raw_point(50,sum(bands[0])/len(bands[0]),*profile.screen,profile.crop)
            shell(q(remote+'/touch')+' '+q(cfg['device']['tp'])+f' tap {x} {y}')
            wait(lambda:record().get('stage') == 'installed','Foreground reconciliation failed',45)
            time.sleep(1)
            launch('explicit-new-launcher')
        seen = []
        def complete():
            job = record();stage = job.get('stage')
            if not seen or seen[-1] != stage:seen.append(stage)
            if stage in ('failed','cancelled'):raise AssertionError('Update ended '+stage)
            return job if stage == 'complete' else None
        job = wait(complete, 'Native installation/reopen did not complete', 240)
        result.update(operation=operation_id, stages_observed=seen, job=job)
        current, version = slot();assert version == target_manifest['version']
        assert read(current+'/assets/browser-launch-contract.json') == target['assets/browser-launch-contract.json'].decode().strip()
        libraries = shell('find '+q(current+'/libs')+' -maxdepth 1 -name '+q('libjsapi_browser_*.so')).splitlines()
        assert len(libraries) == 1
        adb('pull', libraries[0], args.output/'target-installed-jsapi.so')
        result['installed_jsapi'] = verify_installed_jsapi(target['libs/libjsapi_browser_12345.so'],
            (args.output/'target-installed-jsapi.so').read_bytes(), Path(libraries[0]).name, current+'/libs')
        assert shell('test ! -e /proc/'+job['supervisor']+' && echo gone') == 'gone'
        release = dict(line.split('=',1) for line in read(operation_root+'/release.v1').splitlines())
        assert all(release[name] == '1' for name in ('browser','weston','gpu','planes','modules','capture','ipc'))
        assert all(release[name] == job[name] for name in ('operation','session','generation','supervisor','birth'))
        runtime = current+'/assets/browser-runtime'
        new_owner = scoped_identity(read(WORK+'/browser.pid'), runtime, WORK);assert new_owner
        owner = new_owner
        assert read(WORK+'/browser-session') != update_session
        assert read(WORK+'/browser-ready') == read(WORK+'/browser-session')
        if args.require_ordinary_capability:
            assert read(WORK+'/update-bridge-capability') == read(WORK+'/browser-session')+'\nfalcon-v1'
            result['ordinary_install_capability'] = True
        result['new_renderer'] = wait(lambda:live_engine(runtime), 'No scoped new renderer')
        assert shell('sha256sum '+q(runtime+'/pen_browser')).split()[0] == job['engine']
        assert libraries[0] in read('/proc/'+host+'/maps'), 'New Page did not map the installed JSAPI'
        # A fresh report load after old supervisor release cannot be produced by
        # the dead old renderer. The server no longer writes either storage key.
        target_loads = {row['id'] for row in loads if row['version'] == target_manifest['version']}
        wait(lambda: any(row['load'] in target_loads and row.get('storage') == token and
            token in row.get('cookie','') for row in reports), 'New engine did not retain cookies/localStorage')
        result.update(release=release, new_supervisor=new_owner, restored_storage=True)
        host_intact();result['outcome'] = 'passed'
    except BaseException as error:
        result.update(outcome='failed', error=type(error).__name__+': '+str(error))
        raise
    finally:
        cleanup = []
        try:
            if remote:
                shell('miniapp_cli start '+home+' index')
                if not stopped() and owner:
                    terminate_scoped_supervisor(shell, owner, runtime, WORK)
                wait(stopped, 'Owned resources did not stop for restoration', 35)
                plane_released()
                if mutated:
                    install(args.original, original_manifest)
                    restored_slot = slot()[0]
                    assert shell('sha256sum '+q(restored_slot+'/assets/browser-launch-contract.json')).split()[0] == hashlib.sha256(original_contract).hexdigest()
                    assert shell('sha256sum '+q(restored_slot+'/assets/browser-runtime/pen_browser')).split()[0] == original_engine
                    for name,expected in original_files.items():
                        assert shell('sha256sum '+q(restored_slot+'/'+name)).split()[0] == expected
                    libraries = shell('find '+q(restored_slot+'/libs')+' -maxdepth 1 -name '+q('libjsapi_browser_*.so')).splitlines()
                    assert len(libraries) == 1
                    adb('pull',libraries[0],args.output/'restored-jsapi.so')
                    result['restored_jsapi'] = verify_installed_jsapi(original_jsapi,
                        (args.output/'restored-jsapi.so').read_bytes(),Path(libraries[0]).name,restored_slot+'/libs')
                    result['original_build_restored'] = True
                if saved_data:
                    shell('test -d '+q(remote+'/data-original')+' && mv '+q(PKG+'/data')+' '+q(remote+'/trial-data')+' && mv '+q(remote+'/data-original')+' '+q(PKG+'/data'))
                    adb('pull', remote+'/trial-data', args.output/'trial-data')
                    assert shell('cd '+q(PKG)+'; find data -type f -exec sha256sum {} + | sort') == before_hashes
                    result['data_restored'] = True
                host_intact()
                assert read('/proc/modules') == modules, 'Module state differs after cleanup'
                if read(power) != initial_power:
                    command = q(remote+'/wake')+' /dev/input/by-path/rk805-pwrkey '+q(power)
                    if initial_power == '4':command += ' --sleep'
                    reply = json.loads(shell(command))
                    state = 'asleep' if initial_power == '4' else 'awake'
                    assert reply.get(state) or reply.get('already_'+state)
                assert read(power) == initial_power
                result['restored'] = True
                # Retain backups/evidence outside the app on failures; do not
                # remove an unconfirmed recovery copy to claim clean success.
                shell('rm -rf '+q(remote))
        except BaseException as error:
            cleanup.append(type(error).__name__+': '+str(error));result['outcome'] = 'failed'
        if reversed_port:
            try:adb('reverse','--remove','tcp:19382')
            except BaseException as error:cleanup.append(type(error).__name__)
        if server:server.shutdown();server.server_close()
        if cleanup:result['cleanup_errors'] = cleanup
        result['reports'] = reports;result['loads'] = loads
        (args.output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        if cleanup:raise RuntimeError('Device restoration failed; see private result.json')
    assert result['outcome'] == 'passed' and result.get('restored')


if __name__ == '__main__':main()
