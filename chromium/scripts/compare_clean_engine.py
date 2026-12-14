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
"""Compare a completed, fresh ARM64 build with the private link inventory."""
import argparse
from collections import Counter
import json
from pathlib import Path
from map_link_inputs import digest


def read(path):
    return json.loads(path.read_bytes())


def compare(index, binding, out, logs):
    receipt = read(logs/'engine-build.json')
    if (not receipt['primary_relinked'] or receipt['previous_receipt_sha256'] is not None or
            receipt['engine'] != 'pen_browser' or index['amr'] != binding['amr_sha256'] or
            index['kit_sha256'] != binding['native']['kit_manifest'] or index['unresolved']):
        raise ValueError('Mixed inputs or reused engine')
    for step in ('gn', 'ninja'):
        status = logs/(step+'.json')
        stage = read(status)
        if (stage['state'] != 'completed' or stage['exit_code'] != 0 or
                stage['cwd'] != receipt['source'] or digest(status) != receipt['stage_status'][step]):
            raise ValueError('Invalid stage: '+step)
    if read(logs/'source-inputs.json')['revision'] != index['chromium']:
        raise ValueError('Different upstream revision')
    inputs = index['rows']
    actual = {}
    with (out/'.ninja_log').open() as log:
        if not next(log).startswith('# ninja log v'):
            raise ValueError('Unrecognized Ninja log')
        for line in log:
            _, _, stamp, target, _ = line.rstrip('\n').split('\t')
            if target in inputs or target == 'pen_browser':
                actual[target] = int(stamp)
    missing, changed, stale = [], {}, []
    expected = {name: info['sha256'] for name, info in inputs.items()}
    expected['pen_browser'] = binding['ffmpeg']['unstripped_sha256']
    for target, pin in expected.items():
        path = out/target
        if not path.is_relative_to(out) or path.resolve() != path:
            raise ValueError('Unexpected path: '+target)
        if target not in actual or not path.is_file():
            missing.append(target)
            continue
        if not receipt['started_ns'] <= actual[target] <= receipt['completed_ns']:
            stale.append(target)
        sha = digest(path)
        if sha != pin:
            changed[target] = dict(expected=pin, actual=sha)
    generated = {}
    for name in sorted({item['generated'] for item in inputs.values() if 'generated' in item}):
        path = out/name
        if not name.startswith('gen/') or path.resolve() != path:
            raise ValueError('Unexpected generated source: '+name)
        if not path.is_file():
            missing.append(name)
        else:
            generated[name] = digest(path)
    return dict(amr=index['amr'], chromium=index['chromium'], targets=len(inputs),
                generated_sources=generated,
                rules=dict(Counter(row['rule'] for row in inputs.values())),
                missing=missing, changed=changed, stale=stale,
                passed=not (missing or changed or stale),
                engine_sha256=digest(out/'pen_browser'), receipt=receipt)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('index', 'binding', 'out', 'logs', 'report'):
        p.add_argument('--'+key, type=Path, required=True)
    a = p.parse_args()
    result = compare(read(a.index), read(a.binding), a.out.resolve(), a.logs)
    with a.report.open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print({key: len(result[key]) for key in ('missing','stale','changed')})
    raise SystemExit(0 if result['passed'] else 1)
