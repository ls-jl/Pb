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
"""Ten CLI frame/Home cycles in one ordinary installation, not UI/IME acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import zipfile

from miniapp_rotation_trial import rotation_profile
from native_host_resources import sample_host, summarize_host_samples
from native_process_sample import sample_processes, stat_identity
from native_session_readiness import presented_identity, scoped_identity
from native_app_registry import fresh_test_home
from ordinary_package_trial import verify_ordinary_launch_archive as verify_ordinary_archive, listening_ports
from remote_shell import checked_shell
from retained_gpu_trial import RetainedGpuTrial
from app_log_window import AppLogWindow

PROJECT = Path(__file__).resolve().parents[2]
APP = '8001237796221269'
PKG = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + APP
WORK = PKG + '/data/browser/chromium'
RUNTIME = PKG + '/a/assets/browser-runtime'
QUERIES = {
    'tabs': 'SELECT logical_id,position,url,active FROM tabs WHERE profile_id=1 ORDER BY position',
    'navigation': 'SELECT t.logical_id,n.kind,n.position,n.url FROM tab_navigation n JOIN tabs t ON n.tab_id=t.id WHERE t.profile_id=1 ORDER BY t.position,n.kind,n.position',
    'profiles': 'SELECT id,name,is_default FROM profiles ORDER BY id',
    'settings': "SELECT profile_id,key,value FROM profile_settings WHERE profile_id=1 AND key IN ('home_url','restore_tabs','language') ORDER BY key",
    'bookmarks': 'SELECT profile_id,url,title FROM bookmarks ORDER BY id',
    'visits': 'SELECT profile_id,url,title FROM visits ORDER BY id',
}

def parse_start_reply(raw):
    assert isinstance(raw,str),'Missing framework start reply'
    body=raw.strip()
    if body.startswith('start:\n'):body=body[len('start:\n'):]
    def unique(pairs):
        result={}
        for key,value in pairs:
            assert key not in result,'Duplicate framework reply key'
            result[key]=value
        return result
    value=json.loads(body,object_pairs_hook=unique)
    assert isinstance(value,dict) and type(value.get('ret')) is int,'Invalid framework start result'
    return value

def available_memory_kib(raw):
    rows = re.findall(r'^MemAvailable:\s+([0-9]+) kB$', raw, re.M)
    assert len(rows) == 1, 'Missing/ambiguous system headroom is not zero memory'
    return int(rows[0])


def record_headroom(raw, observation, minimum):
    value = available_memory_kib(raw)
    observation['samples'] = observation.get('samples', 0) + 1
    observation['min_available_kib'] = min(value, observation.get('min_available_kib', value))
    assert value >= minimum, f'Protective stop: MemAvailable={value}KiB below {minimum}KiB'
    return value


def validate_seed(rows):
    expected = [{'logical_id': i, 'position': i - 1, 'url': 'about:blank#lifecycle-' + str(i),
                 'active': int(i == 4)} for i in range(1, 9)]
    assert rows['tabs'] == expected, 'Eight seeded logical tabs or active tab changed'
    assert rows['navigation'] == [{'logical_id': i, 'kind': kind, 'position': position,
        'url': 'about:blank#' + ('back' if kind == 0 else 'forward') + '-' + str(i) + '-' + str(position)}
        for i in range(1, 9) for kind in (0, 1) for position in (0, 1)], 'Navigation stacks changed'
    assert rows['profiles'] == [{'id': 1, 'name': 'DEFAULT', 'is_default': 1},
                                {'id': 2, 'name': 'Lifecycle spare', 'is_default': 0}]
    assert rows['settings'] == [{'profile_id': 1, 'key': key, 'value': value} for key, value in
        (('home_url', 'about:blank'), ('language', 'zh-CN'), ('restore_tabs', '1'))]
    assert rows['bookmarks'] == [{'profile_id': 1, 'url': 'https://lifecycle.invalid/bookmark', 'title': 'Lifecycle bookmark'}]
    assert rows['visits'] == [{'profile_id': 1, 'url': 'https://lifecycle.invalid/history', 'title': 'Lifecycle history'}]


def summarize(rounds, snapshots):
    assert len(rounds) == 10 and [r['index'] for r in rounds] == list(range(10))
    assert len({r['session'] for r in rounds}) == 10, 'Sessions were reused'
    assert all(r['status']['session'] == r['session'] and r['status']['reason'] == 'host_stop'
               and r['status']['shutdown'] == 'orderly' for r in rounds), 'Not ten orderly Home exits'
    summary = summarize_host_samples(snapshots)
    # Predetermined two-cycle cache warm-up, not selected after seeing data.
    warm = snapshots[2:]
    memory = lambda s: s['host_memory_kb']['Pss'] + s['host_memory_kb']['SwapPss']
    assert max(s['fd_count'] for s in warm) - warm[0]['fd_count'] <= 8, 'Host FD growth exceeds eight'
    assert max(memory(s) for s in warm) - memory(warm[0]) <= 32 * 1024, 'Host PSS+SwapPss grows over 32MiB after warm-up'
    summary.update(host_pss_swap_growth_kib=max(memory(s) for s in warm) - memory(warm[0]),
                   host_fd_growth=max(s['fd_count'] for s in warm) - warm[0]['fd_count'])
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--device-profile', choices=('x7-landscape', 'y07', 'y02'), required=True)
    parser.add_argument('--renderer-evidence',action='store_true',
        help='Require source-bound browser feature evidence actually returned through MiniApp JSAPI, without CDP')
    parser.add_argument('--native-proc-observation',action='store_true',
        help='Explicit source-built identity-bracketed maps/resources observers; no peer pause or fallback')
    parser.add_argument('--wake-display',action='store_true',
        help='Measured Y07 only: conditional verified short power-key wake before stopped-session starts')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--gpu', action='store_true', help='Actual GPU required; fallback is not accepted')
    mode.add_argument('--gpu-unavailable', action='store_true',
                      help='Separate GPU-package auto fallback trial; requires an absent Mali node')
    parser.add_argument('--retained-gpu-ownership', type=Path,
                        help='Explicit same-boot Orange module receipt; never load or unload modules')
    args = parser.parse_args()
    assert not args.native_proc_observation or args.renderer_evidence, \
        'Native process observation requires renderer/session evidence'
    assert args.device_profile!='y02' or args.serial=='MEA2300009007113', \
        'This measured profile requires the recorded Y02 serial'
    assert not args.wake_display or (args.device_profile=='y07' and args.serial=='7G12000010905426'), \
        'Wake is an explicit measured-Y07 action, never a guessed other-SKU key'
    assert not args.retained_gpu_ownership or (args.gpu and args.device_profile == 'x7-landscape' and
        args.serial == 'MEB0400008900794'), 'Retained modules require the measured Orange GPU trial'
    receipt, metadata = verify_ordinary_archive(args.archive, args.gpu or args.gpu_unavailable)
    if args.renderer_evidence:
        assert 'pen_browser/pen_window_renderer.cc' in metadata.get('embedder_inputs',{})
        assert receipt['source_inputs']['src/utils/browser-lifecycle.js']==hashlib.sha256(
            (PROJECT/'src/utils/browser-lifecycle.js').read_bytes()).hexdigest()
    if args.gpu or args.gpu_unavailable:
        assert metadata.get('gpu_kernel_policy') == 'existing-device-only', 'GPU lifecycle must not own module operations'
        with zipfile.ZipFile(args.archive) as package:
            assert not any(name.endswith('.ko') for name in package.namelist()), 'GPU lifecycle must not package a KO'
    expected_profile = 'cpu-unavailable' if args.gpu_unavailable else 'gpu' if args.gpu else 'cpu-off'
    q = shlex.quote

    def adb(*parts, timeout=90):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, parts)],
            stdin=subprocess.DEVNULL, text=True, timeout=timeout).replace('\r', '')

    def shell(command, timeout=90):
        return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def stopped(): return not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true')
    def read(name): return shell('cat ' + q(WORK + '/' + name) + ' 2>/dev/null || true')
    def ports():
        v6 = shell('if [ -e /proc/net/tcp6 ]; then cat /proc/net/tcp6; else echo ABSENT; fi')
        return listening_ports(shell('cat /proc/net/tcp')) | (set() if v6 == 'ABSENT' else listening_ports(v6))

    assert shell('uname -m') == 'aarch64' and shell('hostname').startswith('YoudaoDictionaryPen-')
    if args.gpu_unavailable:
        assert shell('test -e /dev/mali0 -o -L /dev/mali0 && echo present || echo absent') == 'absent', \
            'Missing-node fallback requires no Mali node; do not replace a GPU trial'
    assert not shell('pidof pen_browser weston browser-supervisor pen-vis-copy wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    for root in ('/userdisk/secondary/miniapp/data/mini_app/pkg/', '/userdisk/miniapp/data/mini_app/pkg/', '/userdata/miniapp/data/mini_app/pkg/'):
        assert shell('test -e ' + q(root + APP) + ' -o -L ' + q(root + APP) + ' && echo occupied || echo free') == 'free', 'Preserve occupied test app/data'
    cfg = json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    rotation_profile(args.device_profile, cfg['screen'])
    if args.device_profile=='y02':
        assert cfg.get('device',{}).get('tp')=='/dev/input/by-path/sitronix_ts_spi', \
            'Y02 lifecycle requires its measured configured touch device'
    from ordinary_y07_ui_trial import display_state
    initial_display=display_state(shell,False,args.device_profile)
    assert args.wake_display or (initial_display['power']==0 and initial_display['actual_brightness']>0), \
        'Asleep display is not an awake Home trial; only measured Y07 supports --wake-display'
    registry = json.loads(shell('cat /etc/miniapp/resources/local_packages.json'))
    home = fresh_test_home(registry,APP)
    assert 9222 not in ports(), 'Existing debug listener is not owned'
    module_guard = RetainedGpuTrial(shell, args.serial, args.retained_gpu_ownership,
                                   metadata.get('gpu_kernel_policy'))
    miniapp = shell('pidof miniapp'); assert miniapp.isdecimal()
    birth = stat_identity(shell('cat /proc/' + miniapp + '/stat'))['birth']
    taint_before = shell('cat /proc/sys/kernel/tainted')
    assert taint_before.isdecimal(), 'Unknown initial kernel taint'
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    remote = '/userdisk/pen-ordinary-lifecycle-' + str(time.time_ns())
    installed = created = False
    owner = None
    scope_arguments=[]
    resource_probe=None
    native_probes={}
    evidence = {'kind': 'ordinary_native_lifecycle', 'device_profile': args.device_profile,
        'expected_profile': expected_profile, 'missing_node_fallback_trial': args.gpu_unavailable,
        'kernel_taint_before': taint_before,
        'archive_sha256': receipt['archive_sha256'], 'jsapi_sha256': receipt['jsapi_sha256'],
        'engine_sha256': metadata['unstripped_content_sha256'], 'miniapp_pid': miniapp, 'miniapp_birth': birth,
        'rounds': [], 'host_resources': [], 'outcome': 'preflight', 'restored': False,
        'headroom_observations': [],
        'no_cdp_capture_touch_injection_or_fixture_server': True,
        'launch_method': 'CLI frame; not launcher-button acceptance'}
    evidence['browser_renderer_evidence_required']=args.renderer_evidence
    evidence['display_setup']=dict(wake_requested=args.wake_display,before=initial_display,checks=[])
    evidence['module_guard'] = module_guard.receipt
    evidence['probe_inputs'] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('ordinary_lifecycle_trial.py', 'ordinary_package_trial.py', 'native_host_resources.py',
                     'native_process_sample.py', 'native_session_readiness.py', 'collect_gpu_scope.py',
                     'native_app_registry.py', 'retained_gpu_trial.py')}
    if args.renderer_evidence:
        evidence['probe_inputs']['native_renderer_evidence.py']=hashlib.sha256(
            Path(__file__).with_name('native_renderer_evidence.py').read_bytes()).hexdigest()
        evidence['probe_inputs']['app_log_window.py']=hashlib.sha256(
            Path(__file__).with_name('app_log_window.py').read_bytes()).hexdigest()
    evidence['probe_inputs']['ordinary_y07_ui_trial.py']=hashlib.sha256(
        Path(__file__).with_name('ordinary_y07_ui_trial.py').read_bytes()).hexdigest()
    evidence['probe_inputs']['miniapp_rotation_trial.py']=hashlib.sha256(
        Path(__file__).with_name('miniapp_rotation_trial.py').read_bytes()).hexdigest()
    evidence['display_configuration']=dict(screen=cfg['screen'],touch_device=cfg.get('device',{}).get('tp'))

    def audit():
        database = WORK + '/chromium/browser.sqlite3'
        rows = {name: json.loads(shell('sqlite3 -readonly -json ' + q(database) + ' ' + q(sql)) or '[]')
                for name, sql in QUERIES.items()}
        validate_seed(rows)
        assert json.loads(shell('sqlite3 -readonly -json ' + q(database) + ' ' + q('PRAGMA quick_check'))) == [{'quick_check': 'ok'}]
        assert shell('stat -c %a ' + q(database)) == '600'
        return rows

    def verify_owner(value):
        return value and shell('readlink /proc/' + value['pid'] + '/exe 2>/dev/null || true') == RUNTIME + '/browser-supervisor' and \
            shell("awk '{print $22}' /proc/" + value['pid'] + '/stat 2>/dev/null || true') == value['starttime']

    try:
        evidence['host_resources'].append(sample_host(shell, miniapp, birth, PKG))
        helper = args.output / 'lifecycle-fixture'
        sdk = Path('/srv/Pb-build/sdk/debian12-arm64')
        source = PROJECT / 'chromium/tests/rotation_chrome_fixture.cc'
        subprocess.run(['clang++-18', '--target=aarch64-buildroot-linux-gnu',
            '--gcc-toolchain=/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1', '--sysroot=' + str(sdk),
            '-fuse-ld=lld-18', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
            '-I' + str(PROJECT / 'chromium/embedder'), '-I' + str(sdk / 'usr/include/glib-2.0'),
            '-I' + str(sdk / 'usr/lib/aarch64-linux-gnu/glib-2.0/include'), str(source),
            str(PROJECT / 'chromium/embedder/pen_browser_store.cc'), '-lsqlite3', '-lglib-2.0', '-o', str(helper)], check=True, timeout=120)
        subprocess.run(['node', str(PROJECT / 'scripts/verify_elf_abi.mjs'), str(helper)], check=True, timeout=30)
        evidence['fixture_inputs'] = {'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'store_sha256': hashlib.sha256((PROJECT / 'chromium/embedder/pen_browser_store.cc').read_bytes()).hexdigest(),
            'helper_sha256': hashlib.sha256(helper.read_bytes()).hexdigest()}
        if args.native_proc_observation:
            from native_map_snapshot import build_probe as build_maps
            from native_resource_snapshot import build_probe as build_resources
            maps,maps_receipt=build_maps(PROJECT,args.output)
            resources,resources_receipt=build_resources(PROJECT,args.output)
            native_probes={'proc-maps':(maps,maps_receipt),'proc-resources':(resources,resources_receipt)}
            evidence['native_process_observers']={name:record for name,(_,record) in native_probes.items()}
            scope_arguments=['--map-probe',remote+'/proc-maps','--map-probe-sha256',maps_receipt['binary_sha256']]
            resource_probe=remote+'/proc-resources'
        shell('mkdir -m 700 ' + q(remote)); created = True
        for name,(binary,record) in native_probes.items():
            adb('push',binary,remote+'/'+name);shell('chmod 700 '+q(remote+'/'+name))
            assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==record['binary_sha256'], \
                'Installed process observer differs from its build'
        if args.wake_display:
            wake=args.output/'wake';source=PROJECT/'tools/diagnostics/evdev_wake_key.c'
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(wake)],check=True,timeout=30)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(wake)],check=True,timeout=30)
            adb('push',wake,remote+'/wake');shell('chmod 700 '+q(remote+'/wake'))
            evidence['wake_helper']=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                binary_sha256=hashlib.sha256(wake.read_bytes()).hexdigest())
            assert shell('sha256sum '+q(remote+'/wake')).split()[0]==evidence['wake_helper']['binary_sha256']
            from ordinary_y07_ui_trial import wake_for_launcher
            evidence['display_setup']['initial_wake']=wake_for_launcher(shell,remote)
        adb('push', args.archive, remote + '/test.amr')
        installed = True  # Own cleanup even if the framework reply times out.
        assert '"ret": 0' in shell('miniapp_cli install ' + q(remote + '/test.amr'), timeout=180)
        evidence['install_response_confirmed'] = True
        adb('push', helper, remote + '/fixture'); shell('chmod 700 ' + q(remote + '/fixture'))
        shell('miniapp_cli start ' + APP + ' browser'); assert stopped(), 'Launcher auto-started browser'
        shell('mkdir -p ' + q(WORK) + '; chmod 700 ' + q(WORK))
        seeded = shell('LD_LIBRARY_PATH=' + q(RUNTIME + '/lib') + ' ' + q(remote + '/fixture') + ' ' + q(WORK + '/chromium') + ' --lifecycle; echo SEED_STATUS:$?')
        assert seeded == 'LIFECYCLE_FIXTURE_READY\nSEED_STATUS:0', seeded
        evidence['seed'] = audit()
        previous = ''
        for index in range(10):
            assert stopped()
            if args.wake_display:evidence['display_setup']['checks'].append(dict(index=index,wake=wake_for_launcher(shell,remote)))
            else:evidence['display_setup']['checks'].append(dict(index=index,display=display_state(shell,True,args.device_profile)))
            pressure = {'index':index}
            evidence['headroom_observations'].append(pressure)
            record_headroom(shell('cat /proc/meminfo'), pressure, 192 * 1024)
            renderer_window=AppLogWindow(shell) if args.renderer_evidence else None
            owner = None; started = time.monotonic()
            shell('miniapp_cli start ' + APP + ' frame')
            deadline = time.monotonic() + 30; session = ''
            while time.monotonic() < deadline:
                record_headroom(shell('cat /proc/meminfo'), pressure, 80 * 1024)
                session = read('browser-session')
                candidate = scoped_identity(read('browser.pid'), RUNTIME, WORK)
                if verify_owner(candidate): owner = candidate
                ready = presented_identity(session, read('browser-ready'), read('browser.pid'), previous, RUNTIME, WORK)
                if ready and verify_owner(ready): owner = ready; break
                time.sleep(.1)
            else: raise AssertionError('No fresh presented native session')
            ready_seconds = time.monotonic() - started
            actual_profile = read('gpu-profile')
            assert actual_profile == expected_profile, 'Actual GPU profile differs; fallback is not GPU acceptance'
            assert shell('test ! -e ' + q(WORK + '/capture-endpoint') + ' && echo absent') == 'absent'
            assert 9222 not in ports(), 'Ordinary browser opened a debugger'
            time.sleep(2)
            record_headroom(shell('cat /proc/meminfo'), pressure, 80 * 1024)
            processes = sample_processes(shell, RUNTIME, native_probe=resource_probe)
            assert processes['pss_kb'] + processes['swap_pss_kb'] <= 640 * 1024, 'Owned test exceeds 640MiB protective limit'
            for pid in processes['processes']:
                command = shell("tr '\\000' ' ' < /proc/" + pid + '/cmdline')
                assert not any(flag in command for flag in ('--remote-debugging', '--pen-diagnostics', '--pen-diagnostic-timeout'))
            scope_observation=args.output/('scope-observation-'+str(index)+'.json')
            evidence.setdefault('scope_observations',[]).append(scope_observation.name)
            scope = json.loads(subprocess.check_output([sys.executable, str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial', args.serial, '--runtime', RUNTIME, '--scope', 'scoped' if args.gpu else 'cpu',
                '--observation-file',str(scope_observation)]+scope_arguments,
                stdin=subprocess.DEVNULL, text=True, timeout=45))
            renderer=None
            if args.renderer_evidence:
                from native_renderer_evidence import decode_renderer,validate_renderer
                target=args.output/('renderer-'+str(index)+'.bin')
                deadline=time.monotonic()+8
                while time.monotonic()<deadline:
                    adb('pull',WORK+'/browser-renderer',target)
                    value=decode_renderer(target.read_bytes())
                    host_log=renderer_window.read()
                    try:
                        renderer=validate_renderer(value,session,owner,scope,expected_profile,host_log)
                        break
                    except AssertionError:
                        if time.monotonic()+.2>=deadline:raise
                        time.sleep(.2)
                assert renderer,'No actual browser renderer evidence'
                renderer['wire_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
                renderer['app_log_window']=dict(renderer_window.record)
            evidence['inflight_round']={'index':index,'session':session,'owner':owner,
                'actual_profile':actual_profile,'ready_seconds':ready_seconds,'resources':processes,
                'driver_scope':scope,'renderer_evidence':renderer}
            evidence['display_setup']['checks'].append(dict(index=index,before_home=display_state(shell,True,args.device_profile)))
            began = time.monotonic(); home_reply=shell('miniapp_cli start ' + home + ' index')
            evidence.setdefault('home_requests',[]).append(dict(index=index,response=home_reply))
            assert parse_start_reply(home_reply)['ret']==0,'Framework rejected Home request'
            deadline = time.monotonic() + 15
            while not stopped() and time.monotonic() < deadline: time.sleep(.1)
            assert stopped(), 'Home did not stop owned browser processes'
            log = read('chromium.log')
            rows = re.findall(r'^Pen exit receipt: (\{[^\n]+\})$', log, re.M)
            status = next((json.loads(row) for row in reversed(rows) if json.loads(row).get('session') == session), None)
            if status is None: status = json.loads(read('browser-exit.json'))
            assert status['session'] == session and status['reason'] == 'host_stop' and status['shutdown'] == 'orderly', status
            assert 'storage callbacks completed' in log and 'orderly host shutdown' in log
            assert 'Pen session loaded profile=1 tabs=8' in log
            evidence['rounds'].append({'index': index, 'session': session, 'owner': owner,
                'actual_profile': actual_profile,'renderer_evidence':renderer,
                'ready_seconds': ready_seconds, 'home_seconds': time.monotonic() - began,
                'status': status, 'resources': processes, 'driver_scope': scope, 'data': audit()})
            evidence.pop('inflight_round',None)
            evidence['host_resources'].append(sample_host(shell, miniapp, birth, PKG))
            (args.output / ('round-' + str(index) + '.log')).write_text(log)
            previous = session; owner = None
        final_session = read('browser-session')
        for delay in (10, 20):
            until = time.monotonic() + delay
            while time.monotonic() < until:
                assert stopped() and read('browser-session') == final_session, 'An old task restarted a stopped session'
                time.sleep(.25)
            evidence['host_resources'].append(sample_host(shell, miniapp, birth, PKG))
        evidence['summary'] = summarize(evidence['rounds'], evidence['host_resources'])
        evidence['outcome'] = 'verified-ten-ordinary-native-lifecycle-' + (
            'cpu-unavailable' if args.gpu_unavailable else 'gpu' if args.gpu else 'cpu')
    except BaseException as error:
        evidence.update(outcome='failed', error=str(error)); raise
    finally:
        try:
            if installed:
                shell('miniapp_cli start ' + home + ' index')
                candidate = owner or scoped_identity(read('browser.pid'), RUNTIME, WORK)
                if verify_owner(candidate): shell('kill -TERM ' + candidate['pid'])
                until = time.monotonic() + 15
                while not stopped() and time.monotonic() < until: time.sleep(.1)
                for name in ('chromium.log', 'weston.log'):
                    subprocess.run(['adb', '-s', args.serial, 'pull', WORK + '/' + name, str(args.output / name)],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                if stopped(): shell('miniapp_cli uninstall ' + APP)
            if created and stopped(): shell('rm -rf ' + q(remote))
            absent = all(shell('test ! -e ' + q(r + APP) + ' -a ! -L ' + q(r + APP) + ' && echo absent') == 'absent'
                for r in ('/userdisk/secondary/miniapp/data/mini_app/pkg/', '/userdata/miniapp/data/mini_app/pkg/'))
            evidence['test_app_absent'] = absent
            evidence['restored'] = (not installed or evidence.get('install_response_confirmed', False)) and absent and stopped() and \
                shell('pidof miniapp') == miniapp and stat_identity(shell('cat /proc/' + miniapp + '/stat'))['birth'] == birth
            evidence['modules'] = shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
            evidence['taint'] = shell('cat /proc/sys/kernel/tainted')
            assert evidence['taint'] == taint_before, 'Kernel taint changed during no-module-operation lifecycle trial'
            evidence['module_guard'] = module_guard.verify_after()
            evidence['module_guard_verified'] = True
            assert evidence['restored'], 'Cleanup incomplete or install outcome unconfirmed'
        except BaseException as error:
            evidence.update(restored=False, cleanup_error=str(error)); raise
        finally:
            (args.output / 'receipt.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps({'outcome': evidence['outcome'], 'summary': evidence.get('summary'),
        'receipt': str(args.output / 'receipt.json'), 'restored': evidence['restored']}, indent=2))


if __name__ == '__main__': main()
