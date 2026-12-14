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
"""Preserving update + physical launcher smoke for the three measured ARM64 pens.

Unlike fresh-install actors, this explicitly retains an occupied test app and
backs up its data. No user database/profile edits, CDP or renderer capture.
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
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from package_launch import APP_ID, verify_launch_archive
from capture_trial_profile import capture_trial_profile
from miniapp_rotation_trial import raw_point
from native_app_registry import _identifier
from native_renderer_evidence import decode_renderer
from native_renderer_evidence import observe_renderer
from installed_jsapi_binding import verify_installed_jsapi
from native_session_readiness import presented_identity, scoped_identity, terminate_scoped_supervisor
from remote_shell import checked_shell

PROJECT = Path(__file__).resolve().parents[2]
PKG = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + APP_ID
WORK = PKG + '/data/browser/chromium'
SERIAL_PROFILES = {'MEB0400008900794': 'meb', 'MEA2300009007113': 'y02',
                   '7G12000010905426': 'y07'}
PRODUCTION_UPLOAD = 'https://cdn.ls-jl.cn/api/logs'


def launch_log_status(raw):
    match = re.fullmatch(r'([0-9a-f]{8}):([0-6]):([0-6]):([0-9]{1,2}):(active|storage|unconfigured)', raw)
    if match is None:
        return None
    code, produced, queued, acknowledged, state = match.groups()
    produced, queued, acknowledged = map(int, (produced, queued, acknowledged))
    if queued > produced or acknowledged > 63 or acknowledged.bit_count() > queued:
        return None
    return dict(feedback_code=code, produced=produced, queued=queued,
                acknowledged=[i for i in range(6) if acknowledged & (1 << i)], state=state)


def preserving_test_home(registry, installed_manifest=None):
    """Admit one occupied test app and a distinct system Home; never edit either."""
    assert isinstance(registry, dict) and isinstance(registry.get('PackageList'), list), 'Unsupported application registry'
    entries = registry['PackageList']
    assert all(isinstance(entry, dict) for entry in entries), 'Unsupported application registration'
    identifiers = [_identifier(entry.get('id')) for entry in entries]
    assert len(identifiers) == len(set(identifiers)), 'Ambiguous application registrations'
    tests = [entry for entry, identifier in zip(entries, identifiers) if identifier == int(APP_ID)]
    assert len(tests) <= 1, 'Ambiguous test application registration'
    if installed_manifest is not None:
        assert isinstance(installed_manifest, dict) and installed_manifest.get('appid') == APP_ID, 'Unexpected installed application'
        assert installed_manifest.get('Category') != 'HOME' and installed_manifest.get('SystemApp') is not True, 'Refuse a system/Home installed app'
    assert tests or installed_manifest is not None, 'Preserving actor requires an existing test app'
    if tests:
        assert tests[0].get('Category') != 'HOME' and tests[0].get('SystemApp') is not True, 'Refuse a system/Home test registration'
    homes = [entry for entry in entries if entry.get('Category') == 'HOME' and entry.get('SystemApp') is True]
    assert len(homes) == 1, 'Require a unique registered system Home before installation'
    return str(_identifier(homes[0]['id']))


def require_fresh_app(shell, read):
    from native_app_registry import fresh_test_home
    for root in (PKG, PKG.replace('/secondary/', '/'), '/userdata/miniapp/data/mini_app/pkg/' + APP_ID):
        path = shlex.quote(root)
        assert shell(f'if test -e {path} -o -L {path}; then echo occupied; else echo absent; fi') == 'absent', \
            'Fresh install cannot replace an occupied app or orphaned data'
    for name in ('local_packages_thirdparty.json', 'local_packages_secondary_phone.json'):
        assert APP_ID not in read('/etc/miniapp/resources/' + name), 'App ID is present in firmware registration'
    return fresh_test_home(json.loads(read('/etc/miniapp/resources/local_packages.json')), APP_ID)


def launch_configuration(receipt, manifest, keyboard_smoke):
    props = manifest['props']
    assert props['browser_diagnostics'] is False
    assert type(props['browser_diagnostic_timeout_seconds']) is int and props['browser_diagnostic_timeout_seconds'] == 0
    assert props['browser_diagnostic_capture'] is keyboard_smoke
    assert props.get('browser_input_enabled') is True, 'Refuse touch-disabled delivery before device access'
    assert receipt.get('touch_trial') is True, 'Touch receipt must agree with installed configuration'
    assert receipt.get('appid') == manifest.get('appid') == APP_ID
    assert receipt.get('diagnostics') is False and receipt.get('diagnostic_capture') is keyboard_smoke
    assert type(receipt.get('diagnostic_timeout_seconds')) is int and receipt['diagnostic_timeout_seconds'] == 0


def primary_geometry(profile, screen):
    profile.validate(profile.serial, screen)
    offsets = (screen.get('xoffset', 0), screen.get('yoffset', 0))
    assert all(type(value) is int for value in offsets), 'Invalid framework viewport offsets'
    if profile.serial == 'MEB0400008900794':
        assert offsets == (0, 107), 'Unmeasured Orange framework viewport'
        return (480, 960), (0, 107, 960, 373)
    assert offsets == (0, 0), 'Unmeasured framework viewport'
    width, height, rotation = profile.screen
    return ((width, height) if rotation == 180 else (height, width)), (0, 0, width, height)


def primary_panel(image, profile, screen):
    size, box = primary_geometry(profile, screen)
    assert image.size == size and image.mode == 'RGB', 'Unexpected MiniApp primary image'
    rotation = Image.Transpose.ROTATE_180 if profile.screen[2] == 180 else Image.Transpose.ROTATE_270
    # Framework offsets apply AFTER rotating the full transport, not to touch.
    image = image.transpose(rotation)
    assert 0 <= box[0] < box[2] <= image.width and 0 <= box[1] < box[3] <= image.height
    image = image.crop(box)
    assert image.size == profile.screen[:2]
    return image


def validate_touch_info(info, profile):
    assert info['active_contacts'] == 0, 'Concurrent human input'
    maximum = (480, 960) if profile.serial == 'MEB0400008900794' else (profile.crop[1], profile.crop[3])
    assert (info['x_max'], info['y_max']) == maximum, 'Unexpected measured touch range'


def button(image):
    pixels = image.load()
    points = [(x, y) for y in range(image.height) for x in range(image.width)
        if max(abs(a-b) for a, b in zip(pixels[x, y], (121, 214, 107))) <= 3]
    assert len(points) > 2000, 'No launch button in actual MiniApp primary'
    left, right = min(x for x, y in points), max(x for x, y in points)
    top, bottom = min(y for x, y in points), max(y for x, y in points)
    assert 108 <= right-left+1 <= 114 and 32 <= bottom-top+1 <= 38
    return (left+right)/2, (top+bottom)/2


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def browser_geometry(command, environment, profile):
    """Read the admitted live session; never change the user's display mode."""
    arguments = command.split('\0')
    variables = environment.split('\0')
    def one(values, key):
        matches = [value[len(key)+1:] for value in values if value.startswith(key+'=')]
        assert len(matches) == 1, 'Missing/ambiguous live display field'
        return matches[0]
    mode = one(arguments, '--pen-browser-mode')
    assert mode in ('native', 'rotate90', 'rotate180', 'rotate270'), 'Invalid live display mode'
    delta = {'native':0, 'rotate90':90, 'rotate180':180, 'rotate270':270}[mode]
    dimensions = [one(arguments, '--pen-panel-'+name) for name in ('width', 'height')]
    assert all(re.fullmatch('[1-9][0-9]{1,3}', value) for value in dimensions), 'Invalid live panel dimensions'
    width, height = map(int, dimensions)
    expected = profile.screen[:2] if delta in (0,180) else profile.screen[1::-1]
    assert (width,height) == expected, 'Live panel differs from measured layout template'
    assert one(variables, 'CHROMIUM_PANEL_WIDTH') == str(width)
    assert one(variables, 'CHROMIUM_PANEL_HEIGHT') == str(height)
    rotation = one(variables, 'CHROMIUM_TOUCH_ROTATION')
    assert rotation == str((profile.screen[2]+delta)%360), 'Unmeasured live touch direction'
    return dict(mode=mode, width=width, height=height, touch_rotation=int(rotation))


def permission_address_point(raw, width, height):
    origin=re.compile(r'(?:^|:)(?:INFO|WARNING):(?:[^:\[\]\s]*/)?pen_window\.cc(?::[0-9]+|\([0-9]+\))$')
    pattern=re.compile(r'Pen permission toolbar count=[0-9]+ panel=0 address=([0-9]+),([0-9]+),([0-9]+),([0-9]+) button=[0-9]+,[0-9]+,[0-9]+,[0-9]+')
    selected=None
    for line in raw.splitlines():
        prefix,separator,message=line.partition('] ')
        if not separator or not origin.search(prefix.removeprefix('[')):continue
        match=pattern.fullmatch(message)
        if match:selected=tuple(map(int,match.groups()))
    assert selected, 'No source-qualified live address geometry'
    x,y,w,h=selected
    assert x>=0 and y>=0 and w>=40 and h>=24 and x+w<=width and y+h<=height, 'Invalid live address bounds'
    return toolbar_touch_point(x,y,w,h,width,height)


def permission_button_point(raw,width,height):
    origin=re.compile(r'(?:^|:)(?:INFO|WARNING):(?:[^:\[\]\s]*/)?pen_window\.cc(?::[0-9]+|\([0-9]+\))$')
    pattern=re.compile(r'Pen permission toolbar count=[0-9]+ panel=0 address=[0-9]+,[0-9]+,[0-9]+,[0-9]+ button=([0-9]+),([0-9]+),([0-9]+),([0-9]+)')
    selected=None
    for line in raw.splitlines():
        prefix,separator,message=line.partition('] ')
        if not separator or not origin.search(prefix.removeprefix('[')):continue
        match=pattern.fullmatch(message)
        if match:selected=tuple(map(int,match.groups()))
    assert selected, 'No source-qualified permission button geometry'
    x,y,w,h=selected
    assert x>=0 and y>=0 and w>=20 and h>=24 and x+w<=width and y+h<=height
    return toolbar_touch_point(x,y,w,h,width,height)


def toolbar_touch_point(x,y,w,h,width,height):
    top=max(8,min(width,height)//25)
    assert y+h>top, 'Entire toolbar control overlaps the reserved system strip'
    center=y+h/2
    return x+w/2,center if center>=top else (top+y+h)/2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--installed', action='store_true', help='Verify an already installed exact artifact; do not reinstall')
    parser.add_argument('--fresh', action='store_true', help='Explicit fresh install only when the exact app ID and its data are absent')
    parser.add_argument('--gpu-smoke', action='store_true', help='Require presented hardware GPU evidence and process-specific Mali mappings')
    parser.add_argument('--keyboard-smoke', action='store_true', help='Explicit capture-enabled keyboard trial; install ordinary package afterward')
    parser.add_argument('--update-smoke', action='store_true', help='After ordinary touch smoke, physically open Settings/About and check for no available update')
    parser.add_argument('--tabs-smoke', action='store_true', help='Ordinary package: create more than eight logical tabs, then restore original tabs through native UI')
    parser.add_argument('--permission-smoke', action='store_true', help='Ordinary package: open site permission management from the actual toolbar, without changing any permission')
    parser.add_argument('--official-keyboard-smoke', action='store_true', help='Also await physically operated official cancel/confirm; requires --keyboard-smoke')
    parser.add_argument('--production-log-smoke', action='store_true',
        help='Invited beta only: observe real production HTTPS acknowledgements without modifying consent, network or request data')
    parser.add_argument('--production-log-retry', metavar='FEEDBACK_CODE',
        help='With --production-log-smoke --installed: reopen only the launcher and observe normal retry of an existing queue')
    args = parser.parse_args()
    if args.fresh and args.installed:
        parser.error('--fresh cannot verify an existing installation')
    if args.official_keyboard_smoke and not args.keyboard_smoke:
        parser.error('--official-keyboard-smoke requires --keyboard-smoke')
    if args.update_smoke and args.keyboard_smoke:
        parser.error('--update-smoke requires an ordinary package without --keyboard-smoke')
    if args.tabs_smoke and args.keyboard_smoke:
        parser.error('--tabs-smoke requires an ordinary package without --keyboard-smoke')
    if args.permission_smoke and (args.keyboard_smoke or args.tabs_smoke or args.update_smoke):
        parser.error('--permission-smoke requires a standalone ordinary UI trial')
    if args.production_log_smoke and (args.keyboard_smoke or args.tabs_smoke or args.update_smoke or
                                      args.permission_smoke):
        parser.error('--production-log-smoke must not exercise other browser UI or contact the update service')
    if args.production_log_retry is not None and not (
            args.production_log_smoke and args.installed and re.fullmatch(r'[0-9a-f]{8}', args.production_log_retry)):
        parser.error('--production-log-retry requires --production-log-smoke --installed and an eight-digit feedback code')
    assert args.serial in SERIAL_PROFILES, 'Unmeasured launcher pen'
    profile = capture_trial_profile(SERIAL_PROFILES[args.serial])
    if args.keyboard_smoke and profile.screen[:2] not in ((936,280),(960,266)):
        parser.error('This legacy address-preview trial needs a native landscape split keyboard; use a controlled webpage for docked editing')
    receipt = json.loads((args.archive.parent / 'package-receipt.json').read_text())
    contract = verify_launch_archive(args.archive, receipt)  # Before any device access.
    assert 'src/pages/index/index.vue' in contract['source_inputs']
    with zipfile.ZipFile(args.archive) as archive:
        index = archive.read('index.js')
        jsapi_bytes = archive.read('libs/libjsapi_browser_12345.so')
        assert b"engine: this.pageOptions().engine === undefined ? 'chromium' : this.pageOptions().engine" in index
        manifest = json.loads(archive.read('manifest.json'))
        runtime_bytes = archive.read('assets/browser-runtime/runtime-manifest.json')
        runtime_manifest = json.loads(runtime_bytes)
        expanded_size = sum(entry.file_size for entry in archive.infolist())
        engine_sha256 = next(item['sha256'] for item in runtime_manifest['files'] if item['path'] == 'pen_browser')
        if args.production_log_smoke:
            config_bytes = archive.read('assets/browser-log-upload.json')
            config = json.loads(config_bytes)
            assert config['endpoint'] == PRODUCTION_UPLOAD and config['startup_policy'] == 'beta-auto-v1'
            credential_sha = hashlib.sha256(config_bytes).hexdigest()
            log_worker_sha = next(row['sha256'] for row in runtime_manifest['files']
                                  if row['path'] == 'libexec/pen-launch-diag')
            assert receipt.get('log_upload_configured') is True
            assert receipt.get('startup_diagnostics_policy') == 'beta-auto'
    launch_configuration(receipt, manifest, args.keyboard_smoke)
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    result = dict(serial=args.serial, archive_sha256=digest(args.archive), outcome='preflight',
        collector_sha256=digest(Path(__file__)),
        scope='actual physical index button, native presentation and orderly Home; not full browser regression')
    q = shlex.quote

    def adb(*command, timeout=120):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, command)],
            stdin=subprocess.DEVNULL, text=True, errors='surrogateescape', timeout=timeout).replace('\r', '')

    def shell(command, timeout=120):
        return checked_shell(command, lambda wrapped: adb('shell', wrapped, timeout=timeout)).strip()

    def read(path):
        return shell('if [ -f ' + q(path) + ' ]; then cat ' + q(path) + '; fi')

    def stopped():
        return not shell('pidof pen_browser browser-supervisor weston pen-vis-copy || true')

    def diagnostic_worker():
        return shell('pidof pen-launch-diag || true')

    def wait(test, label, seconds=30):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            value = test()
            if value:
                return value
            time.sleep(.2)
        raise AssertionError(label)

    assert shell('uname -m') == 'aarch64'
    assert stopped() and not shell('pidof wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    if args.production_log_smoke:
        assert not diagnostic_worker(), 'An existing log worker owns the current session'
        assert read(WORK + '/diagnostics/launch-consent') != 'off', 'Existing user opt-out was preserved'
        result['scope'] = 'Normal beta launcher and browser, direct production HTTPS, no test endpoint or consent override'
    free = int(shell('df -Pk /userdisk').splitlines()[-1].split()[3])*1024
    backup_size = 0 if args.fresh else int(shell('du -sk ' + q(PKG+'/data')).split()[0])*1024
    needed = backup_size + 128*1024**2 + (0 if args.installed else expanded_size + args.archive.stat().st_size)
    assert free > needed, 'Insufficient installation/backup space; existing application untouched'
    cfg = json.loads(read('/etc/miniapp/resources/cfg.json'))
    profile.validate(args.serial, cfg['screen'])
    primary_size, _ = primary_geometry(profile, cfg['screen'])
    touch = cfg['device']['tp']
    assert touch.startswith('/dev/input/by-path/')
    # local_packages.json can contain preset apps only; the occupied slot is
    # independent evidence for a user-installed app, not permission for a fresh install.
    if args.fresh:
        home = require_fresh_app(shell, read)
        result['fresh_app_verified'] = True
    else:
        old_manifests = shell('find ' + q(PKG) + ' -maxdepth 2 -name manifest.json').splitlines()
        assert len(old_manifests) == 1
        home = preserving_test_home(json.loads(read('/etc/miniapp/resources/local_packages.json')),
                                    json.loads(read(old_manifests[0])))
    miniapp = shell('pidof miniapp')
    assert miniapp.isdecimal()
    birth = shell("awk '{print $22}' /proc/" + miniapp + '/stat')
    boot = read('/proc/sys/kernel/random/boot_id')
    taint = read('/proc/sys/kernel/tainted')
    modules = read('/proc/modules')
    result.update(miniapp_pid=miniapp, miniapp_birth=birth, boot=boot, taint_before=taint)
    power = '/sys/class/backlight/' + ('dcs-backlight' if profile.screen[2] == 180 else 'backlight') + '/bl_power'
    initial_power = read(power)
    assert initial_power in ('0', '4')
    result['initial_display_power'] = initial_power
    remote = shell('mktemp -d /userdisk/chromium-launch-smoke.XXXXXX')
    assert re.fullmatch(r'/userdisk/chromium-launch-smoke\.[A-Za-z0-9]+', remote)
    result['backup_directory'] = remote
    runtime = ''
    owned = None
    launched = False
    woke = False
    diagnostic_opened = False
    retry_archive = None

    def verify_host():
        assert read('/proc/sys/kernel/random/boot_id') == boot
        assert shell('pidof miniapp') == miniapp
        assert shell("awk '{print $22}' /proc/" + miniapp + '/stat') == birth
        assert read('/proc/sys/kernel/tainted') == taint

    def snapshot(name):
        width, height = primary_size
        for attempt in range(10):
            verify_host()
            output = remote + '/primary.ppm'
            raw = shell('LD_LIBRARY_PATH=' + q(runtime + '/lib') + ' timeout 4 ' + q(remote + '/snapshot') +
                f' /dev/dri/card0 54 {width} {height} ' + q(output) + '; printf "\\nPRIMARY_STATUS:%s\\n" "$?"')
            if raw.endswith('PRIMARY_STATUS:75'):
                time.sleep(.037 + attempt * .013)
                continue
            assert raw.endswith('PRIMARY_STATUS:0'), raw
            meta = json.loads(raw.splitlines()[0])
            assert meta['primary_snapshot'] and meta['stable_samples'] == 2 and meta['read_sync']
            ppm = args.output / (name + '.ppm')
            adb('pull', output, ppm)
            with Image.open(ppm) as source:
                image = primary_panel(source, profile, cfg['screen'])
            image.save(args.output / (name + '.png'))
            ppm.unlink()
            shell('rm -f ' + q(output))
            return image, meta
        raise AssertionError('No stable MiniApp primary snapshot')

    try:
        sdk = '/srv/Pb-build/sdk/debian12-arm64'
        common = ['clang-18', '--target=aarch64-linux-gnu', '--sysroot=' + sdk,
            '-fuse-ld=lld-18', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror']
        for name, source, extra in (
            ('touch', 'evdev_touch_injector.c', []),
            ('snapshot', 'pen_primary_snapshot.c', ['-I' + sdk + '/usr/include/libdrm', '-ldrm']),
            ('wake', 'evdev_wake_key.c', [])):
            subprocess.run([*common, str(PROJECT / 'tools/diagnostics' / source), *extra,
                '-o', str(args.output / name)], check=True, timeout=60)
            adb('push', args.output / name, remote + '/' + name)
            shell('chmod 700 ' + q(remote + '/' + name))
        if not args.fresh:
            shell('cp -a ' + q(PKG + '/data') + ' ' + q(remote + '/data-before'))
            before_hashes = shell('cd ' + q(PKG) + '; find data -type f -exec sha256sum {} + | sort')
            (args.output / 'data-before.sha256').write_text(before_hashes + '\n')
        if not args.installed:
            adb('push', args.archive, remote + '/new.amr')
            assert shell('sha256sum ' + q(remote + '/new.amr')).split()[0] == receipt['archive_sha256']
            if args.fresh:
                assert require_fresh_app(shell, read) == home and stopped(), 'Fresh installation preflight changed'
            raw = shell('miniapp_cli install ' + q(remote + '/new.amr'), timeout=180)
            assert re.search(r'"ret"\s*:\s*0\b', raw), raw
            result['install_reply'] = raw
        else:
            result['reused_installed_artifact'] = True
        def installed_paths():
            paths = shell('find ' + q(PKG) + ' -maxdepth 2 -name manifest.json').splitlines()
            return paths if len(paths) == 1 else None

        # Firmware can acknowledge installation before retiring the old slot.
        paths = wait(installed_paths, 'Installed a/b slots did not settle', 20)
        assert json.loads(read(paths[0])) == manifest, 'Installed manifest differs from admitted archive'
        slot = str(Path(paths[0]).parent)
        runtime = slot + '/assets/browser-runtime'
        assert json.loads(read(slot + '/assets/browser-launch-contract.json')) == contract
        assert shell('sha256sum ' + q(slot + '/index.js')).split()[0] == hashlib.sha256(index).hexdigest()
        assert shell('sha256sum ' + q(runtime + '/runtime-manifest.json')).split()[0] == hashlib.sha256(runtime_bytes).hexdigest()
        libraries = shell('find ' + q(slot + '/libs') + ' -maxdepth 1 -type f -name ' + q('libjsapi_browser_12345*.so')).splitlines()
        assert len(libraries) == 1 and re.fullmatch(r'libjsapi_browser_12345(?:_[0-9]+)?\.so', Path(libraries[0]).name)
        installed_jsapi = args.output / 'installed-jsapi.so'
        adb('pull', libraries[0], installed_jsapi)
        if digest(installed_jsapi) != contract['jsapi_sha256']:
            result['installed_jsapi'] = verify_installed_jsapi(jsapi_bytes, installed_jsapi.read_bytes(),
                Path(libraries[0]).name, slot + '/libs')
        else:
            result['installed_jsapi'] = dict(kind='byte-identical', sha256=contract['jsapi_sha256'])
        assert shell('sha256sum ' + q(runtime + '/pen_browser')).split()[0] == engine_sha256
        if args.production_log_smoke:
            assert shell('sha256sum ' + q(runtime + '/libexec/pen-launch-diag')).split()[0] == log_worker_sha
            assert shell('sha256sum ' + q(slot + '/assets/browser-log-upload.json')).split()[0] == credential_sha
        if not args.fresh:
            after_hashes = shell('cd ' + q(PKG) + '; find data -type f -exec sha256sum {} + | sort')
            assert before_hashes == after_hashes, 'Install changed existing data'
            result['prelaunch_data_unchanged'] = True
            if not args.installed:
                result['install_data_unchanged'] = True
        keyboard_preference = None
        if args.keyboard_smoke:
            from installed_local_keyboard_checks import keyboard_preference as read_keyboard_preference
            keyboard_preference = read_keyboard_preference(adb, shell, WORK)
        result['installed_slot'] = slot
        if args.production_log_retry:
            diagnostics = WORK + '/diagnostics'
            origins = shell('find ' + q(diagnostics) + ' -maxdepth 1 -type f').splitlines()
            queued = [path for path in origins if re.fullmatch(r'launch-[0-9a-f]{32}|.{36}\.json\.gz',
                                                              Path(path).name)]
            assert len(queued) == 1, 'Queue occupancy could cause eviction instead of delivery'
            retry_archive = queued[0]
            assert re.fullmatch('launch-' + args.production_log_retry + r'[0-9a-f]{24}', Path(retry_archive).name)
            rows = shell('sqlite3 -readonly ' + q(retry_archive) + ' ' +
                         q('select seq,created,attempts,retry from segments order by seq')).splitlines()
            samples = [tuple(map(int, row.split('|'))) for row in rows]
            now = int(shell('date +%s'))
            assert samples and all(0 <= seq <= 5 and 0 <= now-created < 3600 and attempts > 0
                                   and 0 < retry <= now for seq, created, attempts, retry in samples)
            result['retry'] = dict(feedback_code=args.production_log_retry, pending=[row[0] for row in samples])
        if initial_power == '4':
            reply = json.loads(shell(q(remote + '/wake') + ' /dev/input/by-path/rk805-pwrkey ' + q(power)))
            assert reply == dict(already_awake=False, key_events=2, released=True, awake=True)
            woke = True
        preceding_log_status = read(WORK + '/diagnostics/launch-status') if args.production_log_smoke else ''
        diagnostic_opened = args.production_log_smoke
        raw = shell('miniapp_cli start ' + APP_ID + ' browser')
        assert re.search(r'"ret"\s*:\s*0\b', raw), raw
        time.sleep(.8)
        assert stopped(), 'Index must not start Chromium automatically'
        def launcher_ready(name):
            assert stopped(), 'Index must not start Chromium automatically'
            result['launcher_ready_attempts'] = result.get('launcher_ready_attempts', 0) + 1
            image, capture = snapshot(name)
            try:
                point = button(image)
            except AssertionError:
                return None
            return image, capture, point
        image, capture, point = wait(lambda:launcher_ready('launcher-before'),
            'No visible launch button after framework transition', 15)
        result['launcher_snapshot'] = capture
        result['launcher_point'] = point
        result['touch_info'] = json.loads(shell(q(remote + '/touch') + ' ' + q(touch) + ' info'))
        validate_touch_info(result['touch_info'], profile)
        if args.production_log_smoke:
            previous_status = launch_log_status(preceding_log_status)
            previous_code = previous_status['feedback_code'] if previous_status else None
            log_observations = result['log_upload'] = dict(
                endpoint=PRODUCTION_UPLOAD, required_segments=list(range(4)), observations=[])
            verified_log_code = None

            def observe_log():
                nonlocal verified_log_code
                verify_host()
                current = launch_log_status(read(WORK + '/diagnostics/launch-status'))
                if current is None or current['feedback_code'] == previous_code:
                    return None
                workers = diagnostic_worker().split()
                assert len(workers) <= 1 and all(pid.isdecimal() for pid in workers), 'Diagnostic process not unique'
                owner = shell('readlink /proc/' + workers[0] + '/exe || true') if workers else ''
                if owner:
                    assert owner == runtime + '/libexec/pen-launch-diag'
                    if verified_log_code is None:
                        verified_log_code = current['feedback_code']
                else:
                    # The owned worker normally exits after persisting the last ACK.
                    # A partial snapshot read before that exit is not the final receipt.
                    current = launch_log_status(read(WORK + '/diagnostics/launch-status'))
                if current is None or verified_log_code is None:
                    return None
                assert current['feedback_code'] == verified_log_code, 'Diagnostic feedback owner changed'
                if not log_observations['observations'] or current != log_observations['observations'][-1]:
                    log_observations['observations'].append(current)
                    print('Production diagnostics:', json.dumps(current), flush=True)
                return current

            # GPU-priority beta reports are produced only after the user starts
            # the browser. An existing queue may still drain from the launcher.
            log_observations['before_browser'] = 'current-session starts on physical launch'
            if retry_archive:
                wait(lambda: shell('if test ! -e ' + q(retry_archive) +
                                   '; then printf acknowledged; fi') == 'acknowledged',
                     'Pending production segment did not drain on normal launcher reopen', 55)
                assert stopped(), 'Launcher-only retry started the browser'
                result['retry']['acknowledged'] = list(result['retry']['pending'])
                raw = shell('miniapp_cli start ' + home + ' index')
                assert re.search(r'"ret"\s*:\s*0\b', raw), raw
                result['diagnostic_worker_stopped'] = wait(
                    lambda: not diagnostic_worker(), 'Home did not stop the diagnostic worker', 20)
                diagnostic_opened = False
                verify_host()
                result['outcome'] = 'passed'
                return
        previous = read(WORK + '/browser-session')
        log_before = len(read('/userdata/applog/YD_PEN_APP.log'))
        x, y = raw_point(*point, *profile.screen, profile.crop)
        started = time.monotonic()
        launched = True
        shell(q(remote + '/touch') + ' ' + q(touch) + f' tap {x} {y}')

        def ready():
            nonlocal owned
            session = read(WORK + '/browser-session')
            payload = read(WORK + '/browser.pid')
            value = scoped_identity(payload, runtime, WORK)
            if value:
                owned = value
            value = presented_identity(session, read(WORK + '/browser-ready'), payload, previous, runtime, WORK)
            if value:
                assert shell('readlink /proc/' + value['pid'] + '/exe') == runtime + '/browser-supervisor'
                assert shell("awk '{print $22}' /proc/" + value['pid'] + '/stat') == value['starttime']
                return session

        result['session'] = wait(ready, 'Actual launcher did not reach native presentation', 65)
        result['first_presentation_seconds'] = round(time.monotonic() - started, 3)
        result['owner'] = owned
        verify_host()
        drm = read('/sys/kernel/debug/dri/0/state')
        (args.output / 'presented-drm-state.txt').write_text(drm)
        plane = re.search(r'^plane\[75\]:[^\n]*\n(.*?)(?=^plane\[|^crtc\[|\Z)', drm, re.M | re.S)
        assert plane and 'crtc=video_port0' in plane[1]
        result['overlay_fb'] = int(re.search(r'^\s*fb=(\d+)\s*$', plane[1], re.M)[1])
        assert result['overlay_fb'] > 0
        result['gpu_profile'] = read(WORK + '/gpu-profile')
        result['renderer'] = decode_renderer(bytes.fromhex(shell('od -An -tx1 -v ' + q(WORK + '/browser-renderer'))))
        assert result['renderer']['session'] == result['session']
        if args.gpu_smoke:
            assert result['gpu_profile'] == 'gpu', 'GPU probe did not select hardware'
            scope = json.loads(subprocess.check_output([sys.executable,
                str(Path(__file__).with_name('collect_gpu_scope.py')), '--serial', args.serial,
                '--runtime', runtime, '--scope', 'scoped'], text=True, timeout=45))
            result['driver_scope'] = scope
            result['gpu_evidence'] = wait(lambda:observe_renderer(shell, WORK, result['session'],
                owned, scope, 'gpu'), 'No presented Mali renderer evidence')
        browser_pid = result['renderer']['browser_pid']
        assert str(browser_pid).isdecimal()
        assert shell('readlink /proc/' + str(browser_pid) + '/exe') == runtime + '/pen_browser'
        assert shell("awk '{print $22}' /proc/" + str(browser_pid) + '/stat') == result['renderer']['browser_birth']
        geometry = browser_geometry(read('/proc/' + str(browser_pid) + '/cmdline'),
            read('/proc/' + owned['pid'] + '/environ'), profile)
        result['live_geometry'] = geometry
        if args.keyboard_smoke or args.tabs_smoke or args.update_smoke:
            assert geometry['mode'] == 'native', 'Specialized fixture requires native mode; preserve the saved direction'
        if not args.keyboard_smoke and not args.production_log_smoke:
            # Presentation alone missed a touch-disabled ordinary package.
            # Exercise the real configured seat -> Wayland -> Views path too.
            wait(lambda:read(WORK + '/input-enabled').strip() == '1', 'Foreground input remained blocked')
            assert 'Pen configured touch: device=' + touch in read(WORK + '/weston.log')
            before = read(WORK + '/chromium.log').count('Pen keyboard open backend=local id=')
            assert json.loads(shell(q(remote + '/touch') + ' ' + q(touch) + ' info'))['active_contacts'] == 0
            browser_screen = (geometry['width'],geometry['height'],geometry['touch_rotation'])
            point=permission_address_point(read(WORK + '/chromium.log'),*browser_screen[:2])
            result['ordinary_address_point']=point
            x, y = raw_point(*point, *browser_screen, profile.crop)
            shell(q(remote + '/touch') + ' ' + q(touch) + f' tap {x} {y}')
            wait(lambda:read(WORK + '/chromium.log').count('Pen keyboard open backend=local id=') == before + 1,
                 'Physical address tap did not open the native keyboard')
            from installed_local_keyboard_checks import keyboard_preference as read_keyboard_preference
            preference = read_keyboard_preference(adb, shell, WORK)
            exporter = args.output / 'keyboard-geometry'
            subprocess.run(['c++', '-std=c++17', '-O2', '-DPEN_REFERENCE_LAYOUT',
                '-I' + str(PROJECT/'chromium/embedder'),
                str(PROJECT/'chromium/tests/local_keyboard_geometry_dump.cc'), '-o', str(exporter)],
                check=True, timeout=60)
            g = json.loads(subprocess.check_output([str(exporter), *map(str,
                (*browser_screen[:2], 1, 0, 0, 0, 0, int(preference['portrait'])))]))
            x, y, width, height = g['finish'][0]
            x, y = x + width/2, y + height/2
            a, b, c, d, e, f = g['affine']
            x, y = raw_point(a*x+c*y+e, b*x+d*y+f, *browser_screen, profile.crop)
            completions = read(WORK + '/chromium.log').count('status=cancelled reason=local_cancel')
            shell(q(remote + '/touch') + ' ' + q(touch) + f' tap {x} {y}')
            wait(lambda:read(WORK + '/chromium.log').count('status=cancelled reason=local_cancel') == completions + 1,
                 'Physical keyboard Cancel did not reach the native editor')
            result['ordinary_touch'] = dict(configured_seat=touch, native_address_opened=True,
                native_cancelled=True, diagnostic_capture=False)
            if args.permission_smoke:
                assert json.loads(shell(q(remote + '/touch') + ' ' + q(touch) + ' info'))['active_contacts']==0
                point=permission_button_point(read(WORK+'/chromium.log'),*browser_screen[:2])
                x,y=raw_point(*point,*browser_screen,profile.crop)
                offset=len(read(WORK+'/chromium.log'))
                shell(q(remote+'/touch')+' '+q(touch)+f' tap {x} {y}')
                # The panel enum comes from the exact current source, not an
                # assumed row number or the page's own console output.
                enum_source=args.output/'permissions-panel.cc';enum_binary=args.output/'permissions-panel'
                enum_source.write_text('#include "pen_ui_model.h"\n#include <cstdio>\nint main(){printf("%d",int(pen::Panel::kPermissions));}\n')
                subprocess.run(['c++','-std=c++17','-I'+str(PROJECT/'chromium/embedder'),str(enum_source),'-o',str(enum_binary)],check=True,timeout=30)
                pane=int(subprocess.check_output([str(enum_binary)],text=True,timeout=5))
                prefix=re.compile(r'(?:^|:)(?:INFO|WARNING):(?:[^:\[\]\s]*/)?pen_window_menus\.cc(?::[0-9]+|\([0-9]+\))$')
                def visible_permission_panel():
                    for line in read(WORK+'/chromium.log')[offset:].splitlines():
                        header,separator,message=line.partition('] ')
                        if separator and prefix.search(header.removeprefix('[')) and message.startswith(f'Pen header panel={pane} ') and message.endswith(' visible=1'):return True
                    return False
                wait(visible_permission_panel,'Toolbar did not open native site permissions')
                result['permission_toolbar']=dict(opened=True,panel=pane,no_permission_changed=True,
                    scope='Physical native toolbar/menu navigation only; no camera/mic request or capture')
        if args.tabs_smoke:
            from installed_tab_checks import run as check_tabs
            result['tabs'] = check_tabs(adb, shell, read, profile, touch,
                runtime, WORK, remote, result['renderer'], args.output)
        if args.update_smoke:
            from installed_update_checks import run as check_update
            expected_browser = str(result['renderer']['browser_pid'])
            assert expected_browser.isdecimal() and int(expected_browser) > 1
            browser_birth = shell("awk '{print $22}' /proc/" + expected_browser + '/stat')
            assert browser_birth.isdecimal()

            def update_guard():
                verify_host()
                assert read(WORK + '/browser-session') == result['session'], 'Update UI session changed'
                assert scoped_identity(read(WORK + '/browser.pid'), runtime, WORK) == owned, 'Update UI supervisor owner changed'
                assert shell('readlink /proc/' + owned['pid'] + '/exe') == runtime + '/browser-supervisor', 'Update UI supervisor executable changed'
                assert shell("awk '{print $22}' /proc/" + owned['pid'] + '/stat') == owned['starttime'], 'Update UI supervisor PID reused'
                assert shell('readlink /proc/' + expected_browser + '/exe') == runtime + '/pen_browser', 'Update UI browser executable changed'
                assert shell("awk '{print $22}' /proc/" + expected_browser + '/stat') == browser_birth, 'Update UI browser PID reused'
                current = decode_renderer(bytes.fromhex(shell('od -An -tx1 -v ' + q(WORK + '/browser-renderer'))))
                assert current['session'] == result['session'] and str(current['browser_pid']) == expected_browser, 'Update UI renderer owner changed'
                return True

            result['update'] = check_update(shell, read, profile, touch, WORK, remote,
                                            result['renderer'], guard=update_guard)
        if args.keyboard_smoke:
            from installed_local_keyboard_checks import run as check_keyboard
            result['keyboard'] = check_keyboard(adb, shell, read, profile, touch,
                runtime, WORK, remote, args.output, result['renderer'], keyboard_preference,
                address_point=permission_address_point(read(WORK+'/chromium.log'),
                    geometry['width'],geometry['height']),
                primary_snapshot=snapshot, official=args.official_keyboard_smoke)
        if args.production_log_smoke:
            def all_reports_received():
                observation = observe_log()
                if (observation and observation['produced'] == 4 and observation['queued'] == 4 and
                        observation['acknowledged'] == log_observations['required_segments']):
                    return observation
                return None

            log_observations['server_confirmed'] = wait(
                all_reports_received, 'Production server did not acknowledge every startup segment', 175)
        app_log = read('/userdata/applog/YD_PEN_APP.log')[log_before:]
        assert '不支持的浏览器引擎' not in app_log
        raw = shell('miniapp_cli start ' + home + ' index')
        assert re.search(r'"ret"\s*:\s*0\b', raw), raw
        wait(stopped, 'Home did not stop browser processes', 30)
        launched = False
        result['exit'] = json.loads(read(WORK + '/browser-exit.json'))
        assert result['exit']['reason'] == 'host_stop' and result['exit']['shutdown'] == 'orderly', result['exit']
        assert read('/proc/modules') == modules, 'Owned modules were not returned'
        drm = read('/sys/kernel/debug/dri/0/state')
        plane = re.search(r'^plane\[75\]:[^\n]*\n(.*?)(?=^plane\[|^crtc\[|\Z)', drm, re.M | re.S)
        assert plane and 'crtc=(null)' in plane[1] and re.search(r'^\s*fb=0\s*$', plane[1], re.M)
        if args.production_log_smoke:
            result['diagnostic_worker_stopped'] = wait(
                lambda: not diagnostic_worker(), 'Home did not stop the diagnostic worker', 20)
            diagnostic_opened = False
        else:
            shell('miniapp_cli start ' + APP_ID + ' browser')
            time.sleep(.6)
            wait(lambda:launcher_ready('launcher-after'), 'No launcher after orderly Home return', 15)
        verify_host()
        result['outcome'] = 'passed'
    except Exception as error:
        trace = error.__traceback__
        while trace.tb_next:
            trace = trace.tb_next
        result.update(outcome='failed', error=str(error),
            failure=dict(type=type(error).__name__, line=trace.tb_lineno))
        raise
    finally:
        if launched or diagnostic_opened:
            try:
                shell('miniapp_cli start ' + home + ' index')
                wait(stopped, 'Home cleanup incomplete', 30)
                if args.production_log_smoke:
                    result['diagnostic_worker_stopped'] = wait(
                        lambda: not diagnostic_worker(), 'Home did not stop the diagnostic worker', 20)
            except Exception as cleanup_error:
                result['cleanup_error'] = str(cleanup_error)
                if owned:
                    terminate_scoped_supervisor(shell, owned, runtime, WORK)
                    wait(stopped, 'Scoped supervisor cleanup incomplete', 30)
        if woke and stopped():
            try:
                result['display_restore'] = json.loads(shell(q(remote + '/wake') +
                    ' /dev/input/by-path/rk805-pwrkey ' + q(power) + ' --sleep'))
            except Exception as error:
                result['display_restore_error'] = str(error)
        result['final_stopped'] = stopped()
        if args.keyboard_smoke and result['final_stopped'] and result.get('session'):
            endpoint = read(WORK + '/capture-endpoint')
            if re.fullmatch('/run/pen-browser-' + re.escape(result['session']) +
                    r'-[1-9][0-9]*/capture\.sock', endpoint):
                assert shell('test ! -S ' + q(endpoint) + ' && echo gone') == 'gone'
                shell('rm -f ' + q(WORK + '/capture-endpoint'))
                result['owned_capture_marker_removed'] = True
        shell('rm -f ' + ' '.join(q(remote + '/' + name) for name in ('new.amr', 'touch', 'snapshot', 'wake', 'primary.ppm')))
        (args.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
