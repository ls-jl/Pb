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
"""Supplement GN's shipped-only notices with the reviewed native link surface."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'pb-linked/'
REVIEW = ROOT/'licenses/chromium-linked/review.json'
FF = 'obj/third_party/ffmpeg/libffmpeg_internal.a'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def vendor_source(path):
    return path.startswith(('../../third_party/', '../../v8/third_party/'))


def graph_ids(rows):
    # Component-level digests locate changes without shipping the full object map.
    groups = defaultdict(dict)
    for target, row in rows.items():
        parts = target.split('/')
        key = '/'.join(parts[:3] if target.startswith('obj/third_party/') else parts[:2])
        source = row.get('source', '')
        groups[key][target] = [row['rule'], source, row.get('direct', False),
                               row.get('members'), row['source_sha256'] if vendor_source(source) else None]
    return {k: identity(v) for k, v in sorted(groups.items())}


def check_archive(tool, out, name, deps):
    members = subprocess.check_output([tool, 't', out/name], text=True).splitlines()
    actual = [Path(os.path.normpath(x)).relative_to(out).as_posix() for x in members]
    if actual != deps:
        raise ValueError('Archive membership differs from reviewed graph: '+name)


def linked_graph(out):
    from scripts.map_link_inputs import edges
    tool = out.parents[1]/'third_party/llvm-build/Release+Asserts/bin/llvm-ar'
    link = (out/'obj/pen_browser/pen_browser.ninja').read_text().splitlines()
    build, = [s.partition(' |')[0].split()[3:] for s in link if s.startswith('build ./pen_browser: link ')]
    rust, = [s.split()[2:] for s in link if s.startswith('  rlibs = ')]
    targets = set(build + rust)
    if FF not in targets or len(targets) != len(build) + len(rust):
        raise ValueError('Unexpected pen_browser link input list')
    graph = edges(out, targets, generators=False)
    rows, members = {}, set()
    for name in targets:
        if not name.endswith('.a'):
            continue
        rule, deps, _ = graph[name]
        if rule != 'alink' or not all(d.endswith('.o') for d in deps):
            raise ValueError('Unexpected static archive: '+name)
        check_archive(tool, out, name, deps)
        if name != FF:
            rows[name] = dict(rule=rule, members=deps)
        members.update(deps)
    graph.update(edges(out, members - targets, generators=False))
    for name in (targets | members) - rows.keys() - {FF}:
        rule, deps, _ = graph[name]
        if not deps or not name.endswith(('.o', '.rlib')) or not (out/name).is_file():
            raise ValueError('Unclassified link input: '+name)
        rows[name] = dict(rule=rule, source=deps[0], direct=name in targets and name.endswith('.o'))
        if vendor_source(deps[0]):
            rows[name]['source_sha256'] = sha((out/deps[0]).read_bytes())
        if name.endswith('.rlib'):
            rows[name]['members'] = subprocess.check_output([tool, 't', out/name], text=True).splitlines()
    return graph_ids(rows)


def notice_texts(src, review):
    groups = defaultdict(lambda: defaultdict(list))
    for item in review['inputs']:
        name, group = item['path'], item['group']
        root = REVIEW.parent if name.startswith('external/') else src
        path = (root/name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('External notice path: '+name)
        data = path.read_bytes()
        if sha(data) != item['sha256']:
            raise ValueError('Changed notice source: '+name)
        if 'header_bytes' in item:
            if not 0 < item['header_bytes'] <= len(data):
                raise ValueError('Invalid attribution boundary: '+name)
            data = data[:item['header_bytes']]
        if not data.strip() or b'\0' in data:
            raise ValueError('Invalid notice input: '+name)
        data.decode('utf-8')
        groups[group][data].append(name)
    return {group: b'\n\n'.join(('\n'.join(names)+'\n\n').encode()+data
                                for data, names in items.items()) + b'\n'
            for group, items in groups.items()}


def catalog(review):
    return [dict(name=entry['name'], directory=PREFIX+key, license=entry['license'],
                 url=entry['url'], files=[PREFIX+key+'.txt'])
            for key, entry in sorted(review['notices'].items())]


def validate(report, review):
    expected = catalog(review)
    split = len(report['components']) - len(expected)
    if (report['source_revision'] != review['chromium'] or split <= 0 or
            report['components'][split:] != expected or
            identity(report['components'][:split]) != review['gn_components'] or
            report.get('linked_review') != identity(review)):
        raise ValueError('Unreviewed linked component list or missing supplemental attribution')
    pins = {name: item['sha256'] for name, item in report['license_files'].items()}
    for key, entry in review['notices'].items():
        if pins.pop(PREFIX+key+'.txt', None) != entry['sha256']:
            raise ValueError('Missing or changed linked notice: '+key)
    if identity(pins) != review['gn_files']:
        raise ValueError('Changed GN notice set; review the linked inputs again')


def verify_review(report):
    # Historical GN inventories for other Chromium revisions have no link map.
    review = json.loads(REVIEW.read_bytes())
    if report['source_revision'] == review['chromium'] or 'linked_review' in report:
        validate(report, review)


def supplement(source, stage, report):
    review = json.loads(REVIEW.read_bytes())
    actual = linked_graph(source/'out/dictpen-arm64')
    if actual != review['groups']:
        changed = sorted(k for k in actual.keys() | review['groups'].keys()
                         if actual.get(k) != review['groups'].get(k))
        raise ValueError('Review changed link inputs before shipping: '+', '.join(changed))
    texts = notice_texts(source, review)
    if texts.keys() != review['notices'].keys():
        raise ValueError('Missing or unexpected supplemental notice')
    report['linked_review'] = identity(review)
    report['components'] = report['components'] + catalog(review)
    report['license_files'] = dict(report['license_files'])
    folder = stage/'original-notices'/PREFIX
    folder.mkdir()
    with (stage/'THIRD_PARTY_LICENSES.txt').open('ab') as summary:
        for key, text in sorted(texts.items()):
            name = PREFIX+key+'.txt'
            (folder/(key+'.txt')).write_bytes(text)
            report['license_files'][name] = dict(sha256=sha(text), bytes=len(text), resolved=name)
            summary.write(b'\n\n'+review['notices'][key]['name'].encode()+b'\n\n'+text)
    validate(report, review)
    report['producer_inputs']['licenses/chromium-linked/review.json'] = sha(REVIEW.read_bytes())
    for name in ('chromium/linked_notices.py', 'chromium/scripts/map_link_inputs.py'):
        report['producer_inputs'][name] = sha((ROOT/name).read_bytes())
