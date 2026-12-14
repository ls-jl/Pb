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
"""Read-only site/Media/memory probe; never dispatches input or calls play()."""
import argparse
import base64
import json
import shlex
import subprocess
import time
from pathlib import Path

from cdp_client import Client, get_json

parser = argparse.ArgumentParser()
parser.add_argument('--serial', required=True)
parser.add_argument('--runtime', required=True)
parser.add_argument('--url', required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--seconds', type=int, default=40, choices=range(10, 76))
parser.add_argument('--port', type=int, default=19222)
parser.add_argument('--heap-stats', action='store_true')
parser.add_argument('--gc-once', action='store_true')
parser.add_argument('--network-buffer-mb', type=int, default=0, choices=range(0, 11))
args = parser.parse_args()
assert not args.gc_once or args.heap_stats, '--gc-once requires --heap-stats'
assert args.runtime.startswith('/userdisk/') and '..' not in Path(args.runtime).parts
assert args.url.startswith('https://')
endpoint = f'http://127.0.0.1:{args.port}'
browser = Client(get_json(endpoint + '/json/version')['webSocketDebuggerUrl'])
page = None
result = {'url': args.url, 'no_input_dispatched': True, 'samples': []}
result['diagnostic_forced_gc'] = args.gc_once
result['network_buffer_mb'] = args.network_buffer_mb
expression = '''({url:location.origin+location.pathname,title:document.title,
ready:document.readyState,width:innerWidth,height:innerHeight,ua:navigator.userAgent,
text:document.body ? document.body.innerText.slice(0,800) : '',
videos:[...document.querySelectorAll('video')].map(v=>({paused:v.paused,time:v.currentTime,
ready:v.readyState,width:v.videoWidth,height:v.videoHeight,
error:v.error?{code:v.error.code,message:v.error.message}:null,
total:v.getVideoPlaybackQuality().totalVideoFrames,
dropped:v.getVideoPlaybackQuality().droppedVideoFrames}))})'''


def sample():
    root = shlex.quote(args.runtime)
    command = f'''for p in $(pidof content_shell weston); do
case "$(readlink /proc/$p/exe)" in {root}/content_shell|{root}/weston)
echo PID=$p
cat /proc/$p/stat
grep -E '^(Rss|Pss|Swap|SwapPss):' /proc/$p/smaps_rollup
;; esac
done
grep -E '^(MemAvailable|SwapFree):' /proc/meminfo'''
    raw = subprocess.check_output(['adb', '-s', args.serial, 'shell', command],
                                  text=True, timeout=15).replace('\r', '')
    pid = None
    processes = {}
    memory = {}
    for line in raw.splitlines():
        if line.startswith('PID='):
            pid = int(line[4:])
            processes[pid] = {}
        elif pid is not None and line.startswith(str(pid) + ' ('):
            fields = line[line.rfind(')') + 2:].split()
            processes[pid].update(state=fields[0], ticks=int(fields[11]) + int(fields[12]),
                                  started=fields[19])
        elif ':' in line:
            key, value = line.split(':', 1)
            value = int(value.strip().split()[0])
            if key in ('MemAvailable', 'SwapFree'):
                memory[key] = value
            elif pid is not None:
                processes[pid][key] = value
    active = {p: v for p, v in processes.items() if 'Pss' in v and v.get('state') != 'Z'}
    return {'at': time.monotonic(), 'processes': active, 'system_kb': memory,
            'pss_kb': sum(p['Pss'] for p in active.values()),
            'swap_pss_kb': sum(p.get('SwapPss', 0) for p in active.values())}


def heap_stats():
    metrics = page.call('Performance.getMetrics')['metrics']
    return {'metrics': {m['name']: m['value'] for m in metrics},
            'heap': page.call('Runtime.getHeapUsage'),
            'dom': page.call('Memory.getDOMCounters')}


try:
    target = next(item for item in get_json(endpoint + '/json/list') if item['type'] == 'page')
    page = Client(target['webSocketDebuggerUrl'])
    page.call('Media.enable')
    page.call('Page.enable')
    if args.network_buffer_mb:
        page.call('Network.enable', {'maxTotalBufferSize': args.network_buffer_mb * 1024 * 1024,
                                    'maxResourceBufferSize': 1024 * 1024,
                                    'maxPostDataSize': 0})
    if args.heap_stats:
        page.call('Performance.enable')
    page.call('Emulation.setDeviceMetricsOverride', {'width': 1280, 'height': 355,
        'deviceScaleFactor': 1, 'mobile': False, 'scale': 0.75,
        'screenWidth': 960, 'screenHeight': 266})
    result['navigation'] = page.call('Page.navigate', {'url': args.url})
    start = time.monotonic()
    while time.monotonic() - start <= args.seconds:
        current = sample()
        current['seconds'] = time.monotonic() - start
        try:
            if args.heap_stats:
                current['stats'] = heap_stats()
                current['roles'] = browser.call('SystemInfo.getProcessInfo')['processInfo']
            else:
                current['page'] = page.call('Runtime.evaluate', {
                    'expression': expression, 'returnByValue': True}).get('result', {}).get('value')
        except Exception as error:
            current['page_error'] = str(error)
        result['samples'].append(current)
        if (current.get('page') or {}).get('text') and not result.get('early_screenshot'):
            try:
                shot = page.call('Page.captureScreenshot', {'format': 'png'})
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.with_suffix('.png').write_bytes(base64.b64decode(shot['data']))
                result['early_screenshot'] = True
            except Exception as error:
                result.setdefault('probe_errors', []).append('early screenshot: ' + str(error))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        if not current['processes'] or current['system_kb'].get('MemAvailable', 0) < 80 * 1024:
            result['stopped_reason'] = 'process_exit_or_low_memory'
            break
        time.sleep(5)
    if args.gc_once:
        try:
            gc_started = time.monotonic()
            page.call('HeapProfiler.collectGarbage')
            result['forced_gc_ms'] = (time.monotonic() - gc_started) * 1000
            time.sleep(2)
            result['after_gc'] = {'memory': sample(), 'stats': heap_stats()}
        except Exception as error:
            result['gc_error'] = str(error)
    try:
        result['gpu'] = browser.call('SystemInfo.getInfo').get('gpu')
        shot = page.call('Page.captureScreenshot', {'format': 'png'})
        args.output.with_suffix('.final.png').write_bytes(base64.b64decode(shot['data']))
    except Exception as error:
        result.setdefault('probe_errors', []).append('final capture: ' + str(error))
finally:
    if page:
        result['media_events'] = page.events
        page.close()
    browser.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps({'samples': len(result['samples']),
                  'peak_pss_mib': max((s['pss_kb'] for s in result['samples']), default=0) / 1024,
                  'last': result['samples'][-1] if result['samples'] else None},
                 ensure_ascii=False, indent=2))
