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
"""Verify scoped Pb contributions without requiring an old checkout for daily checks."""
import argparse
import collections
import io
import json
from pathlib import Path
import subprocess

import license_headers as headers

ROOT = headers.ROOT
BASE = '6b6372c77792e84ed6053c8df193f5fe580f156e'
LEGACY = 'f6d34dd2a753fc40a74e61ed753ddbc6ebc49f1e'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_legacy(repo, rows):
    def git(*args):
        return subprocess.check_output(['git', '--no-optional-locks', '-C', repo, *args], text=True)
    tree = {line.split('\t',1)[1]:line.split()[2]
            for line in git('ls-tree','-r',LEGACY).splitlines()}
    require(rows['legacy_license_blob']==tree['LICENSE'], 'Unexpected legacy license')
    history=collections.defaultdict(list)
    for line in git('log','--format=:%H','--name-only','--no-renames',LEGACY).splitlines():
        if line.startswith(':'):
            revision=line[1:]
        elif line in rows['files']:
            history[line].append(revision)
    for path, item in rows['files'].items():
        require(item.get('legacy_blob')==tree.get(path), 'Different legacy blob: '+path)
        if path in tree:
            require(item['introduced']==history[path][-1] and item['revisions']==len(history[path]),
                    'Different introduction or history: '+path)


def baseline_files(names):
    queries=''.join(BASE+':'+name+'\n' for name in names).encode()
    stream=io.BytesIO(subprocess.check_output(['git','cat-file','--batch'],input=queries,cwd=ROOT))
    for name in names:
        oid,kind,size=stream.readline().split()
        require(kind==b'blob','Not a baseline file: '+name)
        data=stream.read(int(size))
        require(stream.read(1)==b'\n','Truncated baseline: '+name)
        yield name,oid.decode(),data


def verify(repo=None):
    headers.revisions()
    subprocess.check_call(['git','merge-base','--is-ancestor',BASE,headers.REVISION],cwd=ROOT)
    previous=headers.original_index()['files']
    review=json.loads((ROOT/'docs/licensing/legacy-review.json').read_bytes())
    mapped=json.loads((ROOT/'docs/licensing/historical-prose.json').read_bytes())
    require(review['base']==BASE and review['legacy_revision']==LEGACY, 'Wrong baseline')
    old=json.loads(subprocess.check_output(['git','show',BASE+':docs/licensing/header-review.json'],cwd=ROOT))
    require(set(review['files'])==set(old['held_sha256']), 'Different deferred population')
    require(mapped['expression']==headers.DUAL and mapped['scope']=='original-prose-only',
            'Historical mapping may not grant whole documents')
    selected={}
    for name,oid,original in baseline_files(review['files']):
        item=review['files'][name]
        require(item['before']==old['held_sha256'][name], 'Wrong initial pin: '+name)
        require(headers.sha(original)==item['before'], 'Baseline bytes differ: '+name)
        if 'legacy_blob' in item:
            require(item['identical']==(oid==item['legacy_blob']), 'Legacy match differs: '+name)
        action=item['decision']
        require(action in ('hold','map','full','part'), 'Unexpected scope')
        path=ROOT/name
        require(path.resolve()==path, 'Linked review path')
        current=path.read_bytes()
        raw=headers.historical(name,current)
        if name in previous:
            require(headers.check_file(name,headers.reviewed()[name],current)==current,
                    'Live header pending: '+name)
        if action=='hold':
            later=headers.supplemental_review()['files'][name]
            require(later['before']==item['before'], 'Changed original: '+name)
            if later['decision'] in ('full','part'):
                if name not in previous:
                    require(name==headers.DRM_DUMP and raw==original and
                            current==headers.header(name).encode()+original and
                            headers.check_file(name,headers.reviewed()[name],current)==current,
                            'Invalid post-baseline header: '+name)
                    continue
                row=previous[name]
                require(headers.check_file(name,row,original)==raw and headers.check_file(name,row,raw)==raw,
                        'Supplemental review changed body: '+name)
                continue
        if action in ('hold','map'):
            require(headers.sha(raw)==item['before'] and name not in headers.reviewed(), 'Frozen file changed: '+name)
            if action=='map':
                require(name.endswith('.md') and item['group']=='documentation', 'Not historical prose')
                selected[name]=item['before']
        else:
            row=previous[name]
            require(row['group']==item['group'] and row.get('contributions_only',False)==(action=='part')
                    and all(row[k]==item[k] for k in ('before','body','after')), 'Scope mismatch: '+name)
            require(headers.check_file(name,row,raw)==raw, 'Header pending: '+name)
            require(headers.check_file(name,row,original)==raw, 'Unexpected body edit: '+name)
    require(mapped['files']==selected, 'Missing or extra historical mapping')
    if repo:
        check_legacy(repo,review)
    return collections.Counter(item['decision'] for item in review['files'].values())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-repo',type=Path,help='Optional independent check against the old Git objects')
    print(dict(verify(parser.parse_args().legacy_repo)))
