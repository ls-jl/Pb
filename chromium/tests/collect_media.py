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
"""Collect bounded CDP media evidence from an explicitly forwarded local port."""
import argparse
import base64
import json
import time
from pathlib import Path

from cdp_client import Client, get_json

parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=19222)
parser.add_argument('--url', required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--seconds', type=int, default=20, choices=range(5, 61))
args = parser.parse_args()
endpoint = f'http://127.0.0.1:{args.port}'


browser = Client(get_json(endpoint + '/json/version')['webSocketDebuggerUrl'])
page = None
result = {'url': args.url, 'samples': [], 'media_events': []}
try:
    target = next(item for item in get_json(endpoint + '/json/list') if item['type'] == 'page')
    page = Client(target['webSocketDebuggerUrl'])
    page.call('Media.enable')
    page.call('Page.enable')
    page.call('Page.navigate', {'url': args.url})
    end = time.monotonic() + args.seconds
    while time.monotonic() < end:
        time.sleep(1)
        sample = page.call('Runtime.evaluate', {
            'expression': 'window.mediaResult ? window.mediaResult() : null',
            'returnByValue': True})
        result['samples'].append(sample.get('result', {}).get('value'))
    result['gpu'] = browser.call('SystemInfo.getInfo').get('gpu')
    screenshot = page.call('Page.captureScreenshot', {'format': 'png'})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.with_suffix('.png').write_bytes(base64.b64decode(screenshot['data']))
finally:
    if page:
        result['media_events'] = page.events
        page.close()
    browser.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))

progress = [sample for sample in result['samples'] if sample and sample['frames'] > 30]
properties = {}
for event in result['media_events']:
    for prop in event.get('params', {}).get('properties', []):
        properties[prop['name']] = prop['value']
print(json.dumps({'frame_progress': bool(progress), 'properties': properties,
                  'evidence': str(args.output)}, indent=2))
if not progress:
    raise SystemExit('No sustained video frame progress; decoder strings alone are not acceptance')
