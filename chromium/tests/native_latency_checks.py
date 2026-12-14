# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Physical evdev to DOM event timing; neither RAF nor dispatch proves scanout."""
import math
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def distribution(values):
    assert values and all(isinstance(value, (int, float)) and math.isfinite(value)
                          and 0 <= value < 5000 for value in values), 'Invalid event clock or stalled input'
    ordered = sorted(values)
    return {name: ordered[min(len(ordered)-1, math.floor(len(ordered)*fraction))]
            for name, fraction in (('p50_ms', .5), ('p95_ms', .95), ('p99_ms', .99), ('max_ms', 1))}


def summarize_input(value, expected_contacts, expected_points=None):
    assert value and value['version'] == 1 and value['overflow'] == 0 and value['active'] == 0
    rows = value['rows']
    counts = {kind: sum(row['type'] == kind for row in rows)
              for kind in ('pointerdown', 'pointermove', 'pointerup', 'pointercancel')}
    assert counts['pointerdown'] == counts['pointerup'] == expected_contacts, counts
    assert counts['pointermove'] >= 24 and counts['pointercancel'] == 0, counts
    active = set()
    for row in rows:
        assert (row['width'], row['height']) == (960, 222), 'Content geometry changed during timing'
        assert all(isinstance(row[key], (int, float)) and math.isfinite(row[key])
                   for key in ('timestamp', 'received', 'raf', 'x', 'y'))
        assert row['timestamp'] > 0 and row['received'] >= row['timestamp'] - 1
        assert row['raf'] >= row['received'], 'RAF callback predates dispatch'
        if row['type'] == 'pointerdown':
            assert row['id'] not in active, 'Duplicate DOWN'
            active.add(row['id'])
        else:
            assert row['id'] in active, 'Missing DOWN or duplicate UP'
            if row['type'] == 'pointerup':
                active.remove(row['id'])
    assert not active
    if expected_points is not None:
        endpoints = [(row['x'], row['y']) for row in rows if row['type'] in ('pointerdown', 'pointerup')]
        assert len(endpoints) == len(expected_points)
        assert all(abs(actual[0]-expected[0]) <= 3 and abs(actual[1]-expected[1]) <= 3
                   for actual, expected in zip(endpoints, expected_points)), 'Injected gesture geometry disagrees with DOM'
    coalesced_delays = []
    for row in rows:
        for timestamp in row['coalesced']:
            assert isinstance(timestamp, (int, float)) and math.isfinite(timestamp) and timestamp > 0
            assert timestamp <= row['received']+1, 'Coalesced event clock is ahead of dispatch'
            coalesced_delays.append(max(0, row['received']-timestamp))
    return {'counts': counts,
            'dispatch_by_type': {kind: distribution([max(0, row['received']-row['timestamp'])
                                                     for row in rows if row['type'] == kind])
                                 for kind in ('pointerdown', 'pointermove', 'pointerup')},
            'dispatch_to_raf': distribution([row['raf']-row['received'] for row in rows]),
            'coalesced_samples': len(coalesced_delays),
            'coalesced_to_dispatch': distribution(coalesced_delays) if coalesced_delays else None,
            'limits': ['DOM event timestamp to listener, not injector-command duration or photodiode latency.',
                       'RAF callback is not compositor submission, KMS completion or physical scanout.',
                       'Non-scrolling touch-action:none surface; no heavy-page or game latency claim.']}


def run_latency_checks(endpoint, inject, evidence, round_number, accelerated=False, runtime='', serial=''):
    from cdp_client import Client, get_json
    from miniapp_rotation_trial import raw_point
    target = next(item for item in get_json(endpoint+'/json/list') if item['type'] == 'page')
    client = Client(target['webSocketDebuggerUrl'])
    trial = {'round': round_number, 'result': None,
             'collector_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    evidence.setdefault('latency_checks', []).append(trial)
    try:
        browser = Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try: gpu = browser.call('SystemInfo.getInfo')['gpu']
        finally: browser.close()
        compositor = gpu['featureStatus']['gpu_compositing']
        assert compositor == ('enabled' if accelerated else 'disabled_software'), 'Unexpected compositor mode'
        trial['renderer'] = {'compositing': compositor,
                             'gl_renderer': gpu.get('auxAttributes', {}).get('glRenderer', '')}
        if accelerated:
            assert 'Mali' in trial['renderer']['gl_renderer'], 'Expected actual Mali renderer'
            trial['mali_scope'] = json.loads(subprocess.check_output([sys.executable,
                str(Path(__file__).with_name('collect_gpu_scope.py')), '--serial', serial,
                '--runtime', runtime, '--scope', 'scoped'], stdin=subprocess.DEVNULL, text=True, timeout=45))
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            ready = client.call('Runtime.evaluate', {'expression':
                '({ready:!!window.touchTiming,width:innerWidth,height:innerHeight})', 'returnByValue': True})['result'].get('value')
            if ready and ready.get('ready'):
                break
            time.sleep(.1)
        assert ready == {'ready': True, 'width': 960, 'height': 222}, ready
        if round_number == 0:
            # Use the actual native setting; do not disable gestures or edit a
            # live SQLite database to hold the benchmark viewport still.
            for x, y in ((920,22),(853,195),(480,108),(920,164),(920,22)):
                x, y = raw_point(x,y,960,266,270,(113,378,0,960))
                inject(f'tap {x} {y}')
        trial['toolbar_auto_hide_disabled_via_native_ui'] = True
        expected_points = []
        for index in range(12):
            expected_points.extend([(300+index*24, 96)]*2)
            x, y = raw_point(300+index*24, 140, 960, 266, 270, (113,378,0,960))
            inject(f'tap {x} {y}')
        for index in range(6):
            points = ((420,210),(520,90)) if index % 2 == 0 else ((520,90),(420,210))
            expected_points.extend((x,y-44) for x,y in points)
            start, end = [raw_point(x,y,960,266,270,(113,378,0,960)) for x,y in points]
            inject(f'swipe {start[0]} {start[1]} {end[0]} {end[1]} 30 600')
        time.sleep(.2)
        trial['events'] = client.call('Runtime.evaluate', {'expression': 'window.touchTiming',
            'returnByValue': True})['result'].get('value')
        trial['result'] = summarize_input(trial['events'], 18, expected_points)
    finally:
        client.close()
