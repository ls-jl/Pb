#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded Y07 public-component test; no browser or global keyboard API."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import time
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--injector', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--framework-probe', action='store_true', help='Observe verified native window/IME state; not production arbitration')
    args = parser.parse_args()
    app = '8001237796221269'
    receipt = json.loads((args.archive.parent / 'package-receipt.json').read_text())
    assert receipt['kind'] == 'isolated_textarea_probe' and receipt['mode'] == 'textarea'
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest() == receipt['archive_sha256']
    with zipfile.ZipFile(args.archive) as archive:
        native = [name for name in archive.namelist() if name.endswith('.so')]
        assert native == (['libs/libjsapi_framework_probe_12345.so'] if args.framework_probe else [])
        assert not any('runtime/' in name for name in archive.namelist())
        if args.framework_probe:
            assert hashlib.sha256(archive.read(native[0])).hexdigest() == receipt['framework_probe_sha256']
        else:
            assert not receipt.get('framework_probe_sha256')
    q = shlex.quote

    def adb(*parts):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, parts)],
            stdin=subprocess.DEVNULL, text=True, timeout=60).replace('\r', '').strip()

    def shell(command):
        return adb('shell', command)

    assert shell('uname -m') == 'aarch64'
    assert shell('hostname').startswith('YoudaoDictionaryPen-')
    if args.framework_probe:
        assert shell('sha256sum /usr/lib/libfalcon.so').split()[0] == '5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26', 'Unverified native UI ABI'
    cfg = json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    screen = cfg['screen']
    assert tuple(screen[key] for key in ('width', 'height', 'direction', 'tp_direction',
        'tp_xoffset', 'tp_yoffset')) == (568, 1210, 180, 180, 0, 0), 'Unverified keyboard geometry'
    touch = cfg['device']['tp']
    assert touch == '/dev/input/by-path/hyn_ts'
    roots = ['/userdisk/secondary/miniapp/data/mini_app/pkg/', '/userdata/miniapp/data/mini_app/pkg/']
    for root in roots:
        assert shell(f'test -e {q(root + app)} -o -L {q(root + app)} && echo occupied || echo free') == 'free'
    assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    pid = shell('pidof miniapp')
    assert pid.isdecimal()
    birth = shell(f"awk '{{print $22}}' /proc/{pid}/stat")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    remote = '/userdisk/pen-textarea-' + str(time.time_ns())
    installed = created = False
    result = dict(kind='public_textarea_y07_trial', tag=receipt['tag'],
        archive_sha256=receipt['archive_sha256'], miniapp_pid=pid, miniapp_birth=birth,
        outcome='started', restored=False, steps=[])

    def rows(prefix='TEXTAREA_COMPONENT_PROBE '):
        values = []
        for line in shell('grep -F ' + q(prefix) + ' /userdata/applog/YD_PEN_APP.log | tail -n 150').splitlines():
            try:
                value = json.loads(line.split(prefix, 1)[1])
                if prefix == 'FRAMEWORK_UI_PROBE ':
                    from framework_state_observation_checks import decode_observation
                    value = decode_observation(value)
                elif prefix == 'FRAMEWORK_VIEW_PROBE ':
                    value['tag'] = value['t']
            except (ValueError, IndexError, KeyError, AssertionError):
                continue
            if value.get('tag') == receipt['tag']:
                values.append(value)
        return values

    def wait(predicate, label, seconds=5):
        limit = time.monotonic() + seconds
        while time.monotonic() < limit:
            value = predicate()
            if value:
                return value
            time.sleep(.15)
        raise AssertionError(label)

    def capture(name):
        assert '"ret": 0' in shell(f'miniapp_cli capture {q(remote + "/" + name + ".png")}')
        adb('pull', remote + '/' + name + '.png', args.output / (name + '.png'))

    def inject(mode, *numbers):
        command = f'{q(remote + "/injector")} {q(touch if mode != "home" else "/dev/input/event4")} {mode}'
        command += ''.join(' ' + str(number) for number in numbers)
        assert shell(command + '; echo INPUT_STATUS:$?').endswith('INPUT_STATUS:0')

    def tap(x, y):
        info = json.loads(shell(f'{q(remote + "/injector")} {q(touch)} info'))
        assert info['active_contacts'] == 0, 'Physical contact overlaps automated test'
        inject('tap', round(568 - x * 568 / 567), round(1210 - y * 1210 / 1209))
        time.sleep(.8)

    try:
        assert shell(f'mkdir -m 700 {q(remote)} && echo CREATED') == 'CREATED'
        created = True
        adb('push', args.injector, remote + '/injector')
        shell(f'chmod 755 {q(remote + "/injector")}')
        info = json.loads(shell(f'{q(remote + "/injector")} {q(touch)} info'))
        assert (info['x_min'], info['x_max'], info['y_min'], info['y_max'],
            info['slots'], info['active_contacts']) == (0, 568, 0, 1210, 5, 0)
        result['touch'] = info
        adb('push', args.archive, remote + '/probe.amr')
        installed = True
        assert '"ret": 0' in shell(f'miniapp_cli install {q(remote + "/probe.amr")}')
        inject('home')
        time.sleep(1)
        assert '"ret": 0' in shell(f'miniapp_cli start {app} index')
        wait(lambda: any(row['phase'] == 'mounted' for row in rows()), 'No mounted probe')
        time.sleep(1)
        capture('before')
        if args.framework_probe:
            wait(lambda: any(row.get('state', {}).get('ready') for row in rows('FRAMEWORK_UI_PROBE ')),
                'No verified native UI snapshot')
            start = (284, 2)
            end = (284, 650)
            points = tuple(number for point in (start, end) for number in (
                round(568 - point[0] * 568 / 567), round(1210 - point[1] * 1210 / 1209)))
            inject('swipe', *points, 20, 600)
            time.sleep(1)
            capture('control-center')
            result['control_center_observations'] = rows('FRAMEWORK_UI_PROBE ')
            inject('home')
            time.sleep(.8)
            assert '"ret": 0' in shell(f'miniapp_cli start {app} index')
            time.sleep(1)
        tap(144, 208)
        wait(lambda: any(row['phase'] == 'focus_called' for row in rows()), 'No component focus')
        time.sleep(2)
        capture('keyboard')
        tap(27, 778)
        tap(280, 1050)
        inserted = wait(lambda: next((row for row in rows() if row['phase'] == 'input' and
            (row.get('units'), row.get('fixture')) in ((6, 'middle_q'), (10, 'middle_quiet'))), None),
            'No real committed incremental input at the UTF-16 caret')
        final_units, final_fixture = (5, 'base') if inserted['fixture'] == 'middle_q' else (9, 'middle_quie')
        result['inserted_fixture'] = inserted['fixture']
        result['steps'].append('incremental_input')
        tap(530, 962)
        wait(lambda: any(row['phase'] == 'input' and row.get('units') == final_units and
            row.get('fixture') == final_fixture for row in rows()),
            'No real backspace input')
        result['steps'].append('backspace')
        capture('edited')
        tap(500, 1055)
        def confirmed():
            return any(row['phase'] == 'confirm' and row.get('units') == final_units and
                row.get('fixture') == final_fixture for row in rows())
        try:
            wait(confirmed, 'No natural confirm with final complete text')
        except AssertionError:
            capture('natural-terminal-missing')
            tap(184, 296)
            result['documented_commit_control'] = bool(wait(confirmed,
                'Neither natural nor documented component confirmation reached the listener'))
            # The positive control is diagnostic, never natural-IME acceptance.
            raise
        result['steps'].append('confirmed')
        capture('confirmed')
        result['outcome'] = 'component_incremental_and_confirmed'
    except BaseException as error:
        result.update(outcome='failed', error=str(error))
        if created:
            try:
                capture('failure')
            except Exception as capture_error:
                result['capture_error'] = str(capture_error)
        raise
    finally:
        result['events'] = rows()
        if args.framework_probe:
            result['framework_states'] = rows('FRAMEWORK_UI_PROBE ')
            result['framework_view_geometry'] = rows('FRAMEWORK_VIEW_PROBE ')
            try:
                from framework_state_observation_checks import assess_observations
                result['framework_observation'] = assess_observations(result['framework_states'], int(pid))
                if result['framework_view_geometry']:
                    from framework_state_observation_checks import assess_view_geometry
                    result['framework_geometry_observation'] = assess_view_geometry(
                        result['framework_view_geometry'], result['framework_states'])
            except Exception as error:
                result['framework_observation_error'] = str(error)
        try:
            if installed:
                inject('home')
                time.sleep(.5)
                assert '"ret": 0' in shell('miniapp_cli start 8080222437664451 index')
                assert '"ret": 0' in shell('miniapp_cli uninstall ' + app)
                for root in roots:
                    assert shell(f'test -e {q(root + app)} -o -L {q(root + app)} && echo occupied || echo free') == 'free'
            if created:
                shell('rm -rf ' + q(remote))
            result['restored'] = shell('pidof miniapp') == pid and shell(f"awk '{{print $22}}' /proc/{pid}/stat") == birth
            assert result['restored']
            assert not shell('pidof pen_browser weston browser-supervisor || true')
        finally:
            (args.output / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
