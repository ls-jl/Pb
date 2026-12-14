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
"""Check reviewed compilation-unit coverage; generated availability is not provenance."""
import argparse
import hashlib
import json
import posixpath
from pathlib import Path
import zipfile

MAP_SHA='ce80fef4693b580b47e69eb547c7ff1547880fea6249dcf7d3f92e7b8c954b74'


def resolve(files,name):
    seen=set()
    while name in files and 'link' in files[name]:
        if name in seen:raise ValueError('Source alias cycle')
        seen.add(name)
        name=posixpath.normpath(posixpath.join(posixpath.dirname(name),files[name]['link']))
        if name.startswith('../') or name.startswith('/'):raise ValueError('Escaping alias')
    return files.get(name)


def check(amr, source, generated, object_map):
    raw=object_map.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MAP_SHA:raise ValueError('Unreviewed object map')
    mapping=json.loads(raw)
    files=json.loads(source.read_bytes())
    gen=json.loads(generated.read_bytes())
    with zipfile.ZipFile(amr) as z:
        manifest=json.loads(z.read('assets/browser-runtime/runtime-manifest.json'))
        if manifest['source']['revision']!=mapping['chromium'] or files['root_revision']!=mapping['chromium']:
            raise ValueError('Wrong source revision')
        expected='00961aa3430b8b9a6af99f12243de3ba590b952a560f161e511803117cd83059'
        if hashlib.file_digest(z.open('assets/browser-runtime/pen_browser'),'sha256').hexdigest()!=expected:
            raise ValueError('New binary cannot reuse the reviewed object map')
    compiled=generated_count=0
    missing=[];different=[]
    for row in mapping['rows'].values():
        name=row.get('source')
        if not name:continue
        if name.startswith('../../'):
            name=name[len('../../'):]
            item=resolve(files['files'],name)
            if item is None:missing.append(name)
            elif item.get('sha256')!=row['source_sha256']:different.append(name)
            compiled+=1
        elif name.startswith('gen/'):
            if resolve(gen['files'],name[4:]) is None:missing.append(name)
            generated_count+=1
        else:raise ValueError('Unclassified compilation input')
    if missing or different:
        raise ValueError(json.dumps(dict(missing=sorted(set(missing)),different=sorted(set(different)))))
    return dict(compilation_units=compiled,generated_units=generated_count,
                object_map_entries=len(mapping['rows']),source_hashes_verified=True,
                generated_sources_available=True,generated_historical_hashes_verified=False,
                full_rebuild_performed=False,legal_clearance=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('amr','source','generated','object-map'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(check(a.amr,a.source,a.generated,a.object_map),indent=2))
