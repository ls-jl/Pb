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
"""Fail closed on diagnostic dependencies in the production GN graph."""
import argparse
import json
import subprocess
from pathlib import Path


def forbidden(label):
    # Upstream NetworkService's production throttling interceptor links these
    # non-testonly libraries; directory names alone are not a deletion proof.
    if label.split('(', 1)[0] in (
            '//third_party/webrtc/test/network:simulated_network',
            '//third_party/webrtc/api/test/network_emulation:network_queue'):
        return False
    path, _, target = label.partition(':')
    return (path.startswith(('//content/shell', '//content/web_test', '//content/test',
                             '//services/test')) or path.endswith(('/test', '/tests')) or '/test/' in path or
            '/tests/' in path or target.startswith('test_support') or
            target.endswith('_test_support') or 'test_mojo' in target or
            'browsertests_mojom' in target)


def check(labels):
    bad = sorted(label for label in labels if forbidden(label))
    if bad:
        raise ValueError('Diagnostic dependency in pen_browser: ' + ', '.join(bad))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--gn', required=True)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--output', default='out/dictpen-arm64')
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    raw = subprocess.check_output([args.gn, 'desc', args.output,
        '//pen_browser:pen_browser', 'deps', '--all', '--format=json',
        '--root-target=//pen_browser'],
        cwd=args.source, text=True)
    result = json.loads(raw)
    labels = result['//pen_browser:pen_browser']['deps']
    check(labels)
    args.receipt.write_text(json.dumps({'target': '//pen_browser:pen_browser',
        'dependencies': sorted(labels)}, indent=2) + '\n')
    print(f'Production dependency gate passed: {len(labels)} targets')
