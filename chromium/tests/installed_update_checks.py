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
"""Import-only ordinary installed-launcher update UI check; never installs/starts.

Parent calls run(shell, read, profile, touch, work, remote, renderer, guard=...)
after its ordinary launcher/input smoke and before its owned Home cleanup.
guard must revalidate the actor's foreground PID/start-time/session ownership.
Uses that actor's existing touch binary, native input gate and browser-ready
session gate. No CDP, webpage injection, server changes, screenshots or raw-log
storage. --self-test is host protocol coverage, not installed UI acceptance.
"""
import argparse
import ast
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'
ORIGIN = re.compile(r'(?:^|:)(?:INFO|WARNING):(?:[^:\[\]\s]*/)?pen_window_update\.cc(?::[0-9]+|\([0-9]+\))$')
GEOMETRY = re.compile(r'panel=([0-9]+) stage=(-?[0-9]+) version_known=([01])'
                      r' more=(-?[0-9]+,-?[0-9]+,[0-9]+,[0-9]+,[01])'
                      r' settings=(-?[0-9]+,-?[0-9]+,[0-9]+,[0-9]+,[01])'
                      r' about=(-?[0-9]+,-?[0-9]+,[0-9]+,[0-9]+,[01])'
                      r' check=(-?[0-9]+,-?[0-9]+,[0-9]+,[0-9]+,[01])')


def require(condition, message):
    if not condition:
        raise ValueError(message)


@lru_cache(maxsize=1)
def schema():
    # Only actual public enum declarations are compiled. No SDK/engine linkage.
    header = (EMBEDDER / 'pen_update_controller.h').read_text()
    enum = header[header.index('enum class UpdateStage'):]
    enum = enum[:enum.index('};') + 2]
    code = '#include "pen_ui_model.h"\n#include <cstdio>\nnamespace pen {' + enum + '}\n'
    code += '''int main(){using namespace pen;printf(
      "{\\\"none\\\":%d,\\\"menu\\\":%d,\\\"settings\\\":%d,\\\"about\\\":%d,\\\"update\\\":%d,\\\"current\\\":%d,\\\"checking\\\":%d}",
      int(Panel::kNone),int(Panel::kMenu),int(Panel::kSettings),int(Panel::kAbout),
      int(Panel::kUpdate),int(UpdateStage::kCurrent),int(UpdateStage::kChecking));}'''
    with tempfile.TemporaryDirectory(prefix='installed-update-schema-') as temporary:
        path = Path(temporary) / 'schema.cc'
        binary = path.with_suffix('')
        path.write_text(code)
        subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-I' + str(EMBEDDER),
                        str(path), '-o', str(binary)], check=True, timeout=30)
        return json.loads(subprocess.check_output([str(binary)], text=True, timeout=5))


@lru_cache(maxsize=1)
def touch_helpers():
    # Reuse the actor's actual pure guard/coordinate functions without importing
    # its unrelated image/capture dependencies. Only trusted local source runs.
    functions = {}
    for filename, name in (('installed_launcher_smoke.py', 'validate_touch_info'),
                           ('miniapp_rotation_trial.py', 'raw_point')):
        path = Path(__file__).with_name(filename)
        tree = ast.parse(path.read_text(), filename=str(path))
        matches = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
        require(len(matches) == 1 and not matches[0].decorator_list, 'Ambiguous native touch helper')
        namespace = {}
        exec(compile(ast.Module(body=matches, type_ignores=[]), str(path), 'exec'), namespace)
        functions[name] = namespace[name]
    return functions['validate_touch_info'], functions['raw_point']


def records(raw):
    result, checks = [], 0
    for line in raw.splitlines():
        prefix, separator, message = line.partition('] ')
        if not separator or not ORIGIN.search(prefix.removeprefix('[')):
            continue
        if message == 'Pen update action=check':
            checks += 1
        elif message.startswith('Pen update geometry '):
            match = GEOMETRY.fullmatch(message.removeprefix('Pen update geometry '))
            require(match is not None, 'Native update geometry protocol mismatch')
            values = match.groups()
            result.append(dict(panel=int(values[0]), stage=int(values[1]), version_known=values[2] == '1',
                **{name: tuple(map(int, value.split(','))) for name, value in
                   zip(('more', 'settings', 'about', 'check'), values[3:])}))
    return result[-512:], checks


def target(record, name, panel, width, height):
    require(record['panel'] == panel, 'Native panel changed before physical input')
    x, y, w, h, enabled = record[name]
    require(enabled == 1 and w >= 20 and h >= 24 and x >= 0 and y >= 0 and
            x + w <= width and y + h <= height, 'Native control is absent, clipped or disabled')
    return x + w / 2, y + h / 2


def run(shell, read, profile, touch, work, remote, renderer, *, guard, timeout=45):
    validate_touch_info, raw_point = touch_helpers()
    require(callable(guard) and 1 <= timeout <= 60, 'Explicit foreground guard and bounded timeout required')
    require(re.fullmatch('[a-f0-9]{32}', renderer.get('session', '')), 'Presented owner session required')
    require(touch.startswith('/dev/input/by-path/'), 'Use the actor-validated physical touch seat')
    width, height = profile.screen[:2]
    wanted = schema()
    q = shlex.quote
    tool = q(remote + '/touch') + ' ' + q(touch)
    trace = []
    transport_shell, transport_read = shell, read

    def shell(command):
        try:
            return transport_shell(command)
        except Exception:
            raise ValueError('Owned update UI transport failed') from None

    def read(path):
        try:
            return transport_read(path)
        except Exception:
            raise ValueError('Owned update UI evidence read failed') from None

    def ownership():
        try:
            admitted = guard()
        except Exception:
            raise ValueError('Foreground update UI ownership guard failed') from None
        require(admitted is not False, 'Foreground ownership guard refused')
        require(read(work + '/browser-ready').strip() == renderer['session'], 'Presented browser session changed')
        require(read(work + '/input-enabled').strip() == '1', 'Native input ownership is not admitted')
        validate_touch_info(json.loads(shell(tool + ' info')), profile)

    def current():
        rows, count = records(read(work + '/chromium.log'))
        require(rows, 'No native update geometry; require the rebuilt UI artifact')
        return rows[-1], count

    def wait_panel(name):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            ownership()
            row, _ = current()
            if row['panel'] == wanted[name]:
                return row
            time.sleep(.12)
        raise TimeoutError('Native update navigation did not reach ' + name)

    def gesture(start, end, duration):
        ownership()
        x1, y1 = raw_point(*start, *profile.screen, profile.crop)
        x2, y2 = raw_point(*end, *profile.screen, profile.crop)
        # The injector revalidates both gates during every move and releases
        # the synthetic contact even if ownership is revoked mid-gesture.
        command = tool + ' swipe-guarded ' + q(work + '/input-enabled') + ' ' + \
            q(work + '/browser-ready') + ' ' + q(renderer['session']) + \
            f' {x1} {y1} {x2} {y2} 16 {duration}'
        reply = json.loads(shell(command))
        require(reply.get('guarded_swipe_status') == 0, 'Session-guarded native touch failed')
        ownership()

    def tap(name, panel):
        row, _ = current()
        point = target(row, name, wanted[panel], width, height)
        gesture(point, point, 64)
        trace.append(dict(control=name, panel=row['panel'], rect=list(row[name][:4])))

    def reveal(name, panel):
        for attempt in range(5):
            row = wait_panel(panel)
            try:
                target(row, name, wanted[panel], width, height)
                return
            except ValueError:
                require(attempt < 4, 'Native update entry remained unreachable after bounded scrolling')
            toolbar = 80 if width < height else 44
            top = toolbar + 32 + 28
            bottom = height - 28
            require(bottom > top + 24, 'Native viewport too short for guarded scrolling')
            gesture((width / 2, bottom), (width / 2, max(top, bottom - 120)), 480)
            # Native contents-scrolled logs include kinetic scrolling. Require
            # an unchanged safe geometry interval before any subsequent tap.
            previous, settled = None, time.monotonic()
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                ownership()
                now, _ = current()
                if now != previous:
                    previous, settled = now, time.monotonic()
                elif time.monotonic() - settled >= .4:
                    break
                time.sleep(.08)
            else:
                raise TimeoutError('Native update scrolling did not settle')

    ownership()
    row, _ = current()
    require(row['panel'] == wanted['none'], 'Begin with the actor-owned browser and no open native panel')
    tap('more', 'none')
    wait_panel('menu')
    tap('settings', 'menu')
    reveal('about', 'settings')
    tap('about', 'settings')
    reveal('check', 'about')
    row, before = current()
    require(row['version_known'], 'Application version is not available in About')
    tap('check', 'about')
    wait_panel('update')
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ownership()
        row, count = current()
        require(row['panel'] == wanted['update'], 'Update panel left during the explicit check')
        if count > before and row['stage'] == wanted['current']:
            require(row['version_known'], 'Current state lacked an application version')
            break
        time.sleep(.15)
    else:
        raise TimeoutError('Explicit native check did not report no available update')
    tap('more', 'update')
    wait_panel('none')
    return dict(kind='installed_update_ui_navigation', status='passed', native_clicks=trace,
        reached_current=True, manual_check_observed=True, raw_logs_stored=False,
        scope='Actual native touch and geometry/state logs; not screenshot, download or install acceptance',
        helper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def self_test():
    values = schema()
    payload = 'panel=0 stage=0 version_known=1 more=2,4,76,36,1 settings=0,0,0,0,0 about=0,0,0,0,0 check=0,0,0,0,0'
    raw = '[1:WARNING:pen_window_update.cc:42] Pen update geometry ' + payload
    rows, count = records(raw + '\n[1:WARNING:pen_window_update.cc(43)] Pen update action=check')
    require(len(rows) == 1 and count == 1, 'Native logger format rejected')
    require(records(raw.replace(':WARNING:', ':INFO:'))[0] == rows, 'Native INFO compatibility lost')
    require(records('[1:INFO:CONSOLE:42] Pen update geometry ' + payload) == ([], 0), 'Console spoof accepted')
    require(records('[1:INFO:CONSOLE:42] [1:INFO:pen_window_update.cc:42] Pen update geometry ' + payload)
            == ([], 0), 'Nested console logger spoof accepted')
    require(records('[1:WARNING:CONSOLE:42] [1:WARNING:pen_window_update.cc:42] Pen update geometry ' + payload)
            == ([], 0), 'Nested WARNING console logger spoof accepted')
    require(target(rows[0], 'more', values['none'], 936, 280) == (40, 22), 'Wrong native control center')
    for name in ('settings', 'about', 'check'):
        try:
            target(rows[0], name, values['none'], 936, 280)
        except ValueError:
            pass
        else:
            raise AssertionError('Absent native control accepted')
    return dict(kind='installed_update_host_protocol', status='passed', installed_ui_accepted=False,
                scope='actual enum extraction with synthetic logger/geometry inputs; no device access')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true', required=True)
    parser.parse_args()
    print(json.dumps(self_test(), indent=2))
