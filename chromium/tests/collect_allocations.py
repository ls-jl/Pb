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
"""Collect bounded allocator dumps, not a memory-expensive heap snapshot."""
import argparse
import base64
import json
import time
from pathlib import Path

from cdp_client import Client, get_json

parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--url', default='https://www.douyin.com/jingxuan')
args = parser.parse_args()
assert args.url.startswith('https://')
endpoint = 'http://127.0.0.1:19222'
browser = Client(get_json(endpoint + '/json/version')['webSocketDebuggerUrl'])
page = Client(next(t for t in get_json(endpoint + '/json/list')
                   if t['type'] == 'page')['webSocketDebuggerUrl'])
page.capture_resources = True
result = {'url': args.url, 'dumps': []}
tracing = False
try:
    page.call('Network.enable', {'maxTotalBufferSize': 10 * 1024 * 1024,
                                'maxResourceBufferSize': 1024 * 1024,
                                'maxPostDataSize': 0})
    page.call('Performance.enable')
    page.call('Emulation.setDeviceMetricsOverride', {'width': 1280, 'height': 355,
        'deviceScaleFactor': 1, 'mobile': False, 'scale': 0.75,
        'screenWidth': 960, 'screenHeight': 266})
    browser.call('Tracing.start', {'categories': '-*,disabled-by-default-memory-infra',
                                  'transferMode': 'ReturnAsStream'})
    tracing = True
    page.call('Page.navigate', {'url': args.url})
    for _ in range(2):
        time.sleep(10)
        result['dumps'].append(browser.call('Tracing.requestMemoryDump',
            {'levelOfDetail': 'detailed', 'deterministic': False}))
    result['roles'] = browser.call('SystemInfo.getProcessInfo')
    try:
        result['metrics'] = page.call('Performance.getMetrics')
        result['heap'] = page.call('Runtime.getHeapUsage')
    except Exception as error:
        result['page_error'] = str(error)
    browser.call('Tracing.end')
    tracing = False
    deadline = time.monotonic() + 15
    complete = next((event for event in browser.events
                     if event.get('method') == 'Tracing.tracingComplete'), None)
    handle = complete['params']['stream'] if complete else None
    while not handle and time.monotonic() < deadline:
        message = json.loads(browser.socket.recv())
        if message.get('method') == 'Tracing.tracingComplete':
            handle = message['params']['stream']
            break
    assert handle, 'Missing tracing completion stream'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with args.output.with_suffix('.trace.json').open('wb') as stream:
        while True:
            block = browser.call('IO.read', {'handle': handle, 'size': 65536})
            data = base64.b64decode(block['data']) if block.get('base64Encoded') else block['data'].encode()
            count += len(data)
            assert count <= 32 * 1024 * 1024, 'Diagnostic trace exceeds 32MiB cap'
            stream.write(data)
            if block.get('eof'):
                break
    browser.call('IO.close', {'handle': handle})
    result['trace_bytes'] = count
finally:
    if tracing:
        try:
            browser.call('Tracing.end')
        except Exception:
            pass
    result['resources'] = page.resources
    page.close()
    browser.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
print(json.dumps({k: v for k, v in result.items() if k != 'resources'}, indent=2))
