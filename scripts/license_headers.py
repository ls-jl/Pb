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
"""Apply Pb notices only to reviewed inputs. Never infer a grant from a directory."""
import argparse
import collections
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = 'ddcb54e4a0d16efe886e5460f95aad4f564ec902'
INDEX = ROOT/'docs/licensing/header-review.json'
DUAL = 'AGPL-3.0-only OR LicenseRef-Pb-Alternative'
SPDX = 'SPDX-License-Identifier: ' + DUAL
AUTHOR = 'Copyright (c) 2026 ls-jl.'
EXCEPTION = 'LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
LANG = {
    '//': {'.c','.h','.cpp','.cc','.js','.mjs','.cjs','.inc','.rs','.mojom'},
    '#': {'.py','.sh','.gn','.gni','.cmake','.bash'},
    'html': {'.md','.html','.vue'},
    'block': {'.css','.less'},
}
ELIGIBLE = {'pb-original','pb-relocated','pb-penchat-owner','documentation',
            'pb-tests-unreviewed','pb-tools-unreviewed','pb-candidate-unreviewed','pb-research-unreviewed'}


@lru_cache(maxsize=1)
def supplemental_review():
    return json.loads((ROOT/'docs/licensing/project-scope.json').read_bytes())


@lru_cache(maxsize=1)
def reviewed():
    return json.loads(INDEX.read_bytes())['files']


def sha(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=1)
def bsd_followup():
    return json.loads((ROOT/'docs/licensing/bsd-followup.json').read_bytes())


@lru_cache(maxsize=1)
def snapshot_review():
    return json.loads((ROOT/'docs/licensing/bsd-snapshots.json').read_bytes())


@lru_cache(maxsize=1)
def extension_review():
    return json.loads((ROOT/'docs/licensing/bsd-extensions.json').read_bytes())


@lru_cache(maxsize=1)
def bsd_closeout():
    return json.loads((ROOT/'docs/licensing/bsd-closeout.json').read_bytes())


@lru_cache(maxsize=1)
def scoped_review():
    reviewed = {}
    for batch in (snapshot_review(), extension_review(), bsd_closeout()):
        if reviewed.keys() & batch['mixed'].keys():
            raise ValueError('Duplicate scoped review')
        reviewed.update(batch['mixed'])
    return reviewed


@lru_cache(maxsize=1)
def native_review():
    first = json.loads((ROOT/'docs/licensing/native-bsd-review.json').read_bytes())['files']
    later = bsd_followup()['files']
    reviewed = {}
    for batch in (first, later, snapshot_review()['files'], extension_review()['files'],
                  bsd_closeout()['files']):
        if reviewed.keys() & batch.keys() or scoped_review().keys() & batch.keys():
            raise ValueError('Duplicate native review')
        reviewed.update(batch)
    return reviewed


def chromium_notice(row):
    if row.get('header') == 'H1':
        return (b'# Copyright 2026 The Chromium Authors\n'
                b'# Use of this source code is governed by a BSD-style license that can be\n'
                b'# found in the LICENSE file.\n')
    if row.get('header') == 'H11':
        return b'// Copyright 2026 The Chromium Authors. BSD-style license in ../embedder/LICENSE.\n'
    return b'// Copyright 2026 The Chromium Authors\n' + {
        'H3': b'// Use of this source code is governed by a BSD-style license in LICENSE.\n',
        'H4': (b'// Use of this source code is governed by a BSD-style license that can be\n'
               b'// found in the LICENSE file.\n'),
    }[row.get('header', 'H3')]


def native_header_change(name, raw):
    row = native_review()[name]
    old = chromium_notice(row)
    new = header(name).encode()
    if sha(raw) == row['before'] and raw.startswith(old):
        body = raw[len(old):]
    elif sha(raw) == row['after'] and raw.startswith(new):
        body = raw[len(new):]
    else:
        raise ValueError('Unreviewed BSD input: '+name)
    if sha(body) != row['body'] or sha(old+body) != row['before'] or sha(new+body) != row['after']:
        raise ValueError('Unexpected native implementation change: '+name)
    return new+body, sha(body)


def style(name):
    path = Path(name)
    if path.name in ('Makefile','CMakeLists.txt'):
        return '#'
    return next((kind for kind, suffixes in LANG.items() if path.suffix in suffixes), None)


def header(name, mixed=False, credit=AUTHOR):
    kind = style(name)
    if kind is None:
        raise ValueError('Cannot comment: '+name)
    lines = [credit, SPDX, 'See LICENSE and '+EXCEPTION+'.', '',
             '以下双授权仅适用于 ls-jl 的 Pb 原创贡献。' if mixed else '本文件是 Pb 项目的一部分。',
             '可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），',
             '或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。', '',
             'Only original Pb contributions by ls-jl are covered below.' if mixed else 'This file is part of Pb.',
             'Choose GNU AGPL version 3 only, or separate written authorization',
             'from the applicable rightsholder(s), limited to the rights expressly granted.',
             '', '第三方材料仍适用其原有许可。',
             'Third-party materials remain under their respective licenses.']
    if kind == 'html':
        return '<!--\n'+'\n'.join(lines)+'\n-->\n'
    if kind == 'block':
        return '/*\n'+'\n'.join(lines)+'\n*/\n'
    return ''.join(kind+(' '+s if s else '')+'\n' for s in lines)


def contribution_header(name):
    # A file-wide SPDX expression would incorrectly cover embedded upstream material.
    lines = [
        'Pb-specific modifications only: Copyright (c) 2026 ls-jl.',
        '仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），',
        '或取得相关权利人的单独书面授权，仅限明确授予的范围。',
        '框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。',
        'Only these contributions: '+DUAL+'.',
        'Separate written authorization is limited to expressly granted rights.',
        'Framework templates, third-party material and test inputs retain their own terms.',
        'See LICENSE and '+EXCEPTION+'.',
    ]
    record = supplemental_review()
    item = record['files'].get(name)
    if item and item['decision'] == 'part':
        scope = record['scopes'][item['scope']]
        lines[1:1] = [scope['zh'],scope['en']]
    if style(name)=='html':
        return '<!--\n'+'\n'.join(lines)+'\n-->\n'
    if style(name) not in ('#','//'):
        raise ValueError('Unsupported contribution header: '+name)
    return ''.join(style(name)+' '+line+'\n' for line in lines)


def scoped_notice(name, row):
    scope = ', '.join(row['symbols'])
    return ('// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。\n'
            '// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:\n'
            '// ' + scope + '\n' + contribution_header(name)).encode()


def snapshot_change(name, raw):
    row = scoped_review()[name]
    original = chromium_notice(row)
    combined = original + scoped_notice(name, row)
    if raw.startswith(combined):
        raw = original + raw[len(combined):]
    if not raw.startswith(original) or sha(raw) != row['before']:
        raise ValueError('Unreviewed mixed input: '+name)
    result = combined + raw[len(original):]
    if sha(result) != row['after']:
        raise ValueError('Unexpected scoped attribution: '+name)
    return result, sha(raw)


def split_prefix(name, text):
    prefix = ''
    if text.startswith('\ufeff'):
        prefix, text = text[:1], text[1:]
    if text.startswith('#!'):
        line, sep, text = text.partition('\n')
        if not sep:raise ValueError('Missing shebang terminator: '+name)
        prefix += line+sep
    if name.endswith('.py'):
        match = re.match(r'(?:#[^\n]*\n)?#[^\n]*?coding[:=][ \t]*([-\w.]+)[^\n]*\n',text)
        if match:
            if match[1].lower() not in ('utf-8','utf8'):raise ValueError('Encoding: '+name)
            prefix += match[0]; text=text[match.end():]
    if style(name)=='html':
        for pattern in (r'<\?xml[^>]*\?>[ \t]*\n?', r'<!doctype[^>]*>[ \t]*\n?',
                        r'---\n.*?\n---\n'):
            match=re.match(pattern,text,re.S|re.I)
            if match:
                prefix+=match[0];text=text[match.end():]
    return prefix,text


def convert(name, raw, group, *, contributions=False):
    if name in scoped_review():
        if group != 'pb-original' or not contributions:
            raise ValueError('Only scoped Pb changes were reviewed: '+name)
        return snapshot_change(name, raw)
    if name in native_review():
        if group != 'pb-original' or contributions:
            raise ValueError('Invalid native scope: '+name)
        return native_header_change(name,raw)
    if group not in ELIGIBLE or b'\0' in raw:raise ValueError('Ineligible: '+name)
    if name.startswith('extensions/') or any(part in ('..','vendor','third_party','iot-miniapp-sdk') for part in Path(name).parts):
        raise ValueError('Excluded dependency: '+name)
    newline = '\r\n' if b'\r\n' in raw else '\n'
    if newline=='\r\n' and b'\n' in raw.replace(b'\r\n',b''):raise ValueError('Mixed newlines: '+name)
    prefix, text = split_prefix(name,raw.decode('utf-8').replace(newline,'\n'))
    mixed=group=='pb-penchat-owner'
    credit = AUTHOR
    if mixed and text.startswith(('// Copyright 2026 ls-jl and PenChat contributors\n',
                                  '# Copyright 2026 ls-jl and PenChat contributors\n')):
        credit='Copyright 2026 ls-jl and PenChat contributors'
    block=contribution_header(name) if contributions else header(name,mixed,credit)
    if text.startswith(block):
        body=text[len(block):]
    else:
        body=text
        if name=='chromium/runtime/gpu-launcher.sh':
            body=body.removeprefix('# AGPL section 7, Covered Pb Code only: '+EXCEPTION+'\n')
        if group in ('pb-original','pb-penchat-owner','pb-relocated'):
            # Only the known Pb marker is replaced. Keep the interior of multi-line C comments.
            if body.startswith(('// '+credit+'\n','# '+credit+'\n')):
                body=body.split('\n',1)[1]
            pattern=r'(?m)^(?://|#|/\*) (?:Copyright \(c\) 2026 ls-jl\. )?'+re.escape(SPDX)+r'(?: \*/)?\n'
            match=re.search(pattern,body[:300])
            if match:
                rest='/*\n' if match[0].startswith('/*') and '*/' not in match[0] else ''
                body=body[:match.start()]+rest+body[match.end():]
            elif group!='pb-relocated':
                raise ValueError('Expected existing Pb notice: '+name)
            for marker in ('// See LICENSE and '+EXCEPTION+'.\n',
                           '/* AGPL section 7, Covered Pb Code only: '+EXCEPTION+' */\n',
                           '// AGPL section 7, Covered Pb Code only: '+EXCEPTION+'\n'):
                body=body.removeprefix(marker)
        elif re.search(r'(?im)^\s*(?://|#|/\*|<!--|\*)\s*(?:SPDX-License-Identifier:|Copyright\b|Licensed under\b)',body[:1024]):
            raise ValueError('Separate review for existing credits: '+name)
    legacy='/*\n * AGPL section 7, Covered Pb Code only: '+EXCEPTION+'\n'
    if body.startswith(legacy):
        body='/*\n'+body[len(legacy):]
    if re.search(r'(?m)^(?://|#|/\*|\*)\s*SPDX-License-Identifier:',body[:1024]):
        raise ValueError('Duplicate/other license: '+name)
    encode=lambda s:s.replace('\n',newline).encode('utf-8')
    return encode(prefix+block+body),sha(encode(prefix+body))


def check_file(name, row, raw):
    if sha(raw) not in (row['before'],row['after']):
        raise ValueError('Unreviewed content: '+name)
    new,body=convert(name,raw,row['group'],contributions=row.get('contributions_only',False))
    if body!=row['body'] or sha(new)!=row['after']:
        raise ValueError('Body or header mismatch: '+name)
    return new


def review_errors(record):
    errors=[]
    supplemental = supplemental_review()
    decisions = supplemental['files']
    holds = set()
    for table in sorted((ROOT/'scripts/header-review').glob('*.json')):
        for name,reason in json.loads(table.read_bytes()).items():
            if name in decisions and reason.startswith('hold: '):
                holds.add(name)
                item = decisions[name]
                if item.get('hold_sha256') != sha(reason.encode()):
                    errors.append('Changed historical decision: '+name)
                continue
            if reason.startswith('approve: '):
                if name not in record['files']:
                    errors.append('Approval missing from inventory: '+name)
            elif not reason.startswith('hold: ') or record['excluded'].get(name)!=reason:
                errors.append('Review decision differs: '+name)
    for name,item in decisions.items():
        action = item['decision']
        if item['scope'] not in supplemental['scopes'] or (name in holds) != ('hold_sha256' in item):
            errors.append('Missing scope or historical decision: '+name)
        if action in ('full','part'):
            row = record['files'].get(name,{})
            if (row.get('before') != item['before'] or row.get('after') != item['after']
                    or row.get('contributions_only',False) != (action == 'part')):
                errors.append('Incorrect supplemental header: '+name)
        elif action in ('map','preserve','sidecar'):
            path = ROOT/name
            if (name not in record['excluded'] or not path.is_file() or path.resolve()!=path
                    or sha(path.read_bytes()) != item['before']):
                errors.append('Changed mapped or retained input: '+name)
        else:
            errors.append('Invalid supplemental action: '+name)
    sidecar=ROOT/'scripts/generate_periodic_chart.py.license'
    expected=header('generator.py').replace('# ', '').replace('#\n','\n')
    if sidecar.is_symlink() or sidecar.read_text()!=expected:
        errors.append('Wrong periodic generator sidecar')
    return errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    for action in ('audit','check','write'):mode.add_argument('--'+action,action='store_true')
    args=parser.parse_args()
    record=json.loads(INDEX.read_bytes())
    if record['base']!=BASE or record['files'].keys() & record['excluded'].keys():
        raise ValueError('Invalid header review scope')
    paths=set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))-{''}
    pending=[];errors=review_errors(record)
    for name,row in record['files'].items():
        p=ROOT/name
        if name not in paths or p.resolve()!=p or not p.is_file() or p.stat().st_nlink!=1:
            errors.append('Missing, linked or untracked: '+name);continue
        raw=p.read_bytes()
        try:new=check_file(name,row,raw)
        except ValueError as exc:errors.append(str(exc));continue
        if new!=raw:pending.append((p,raw,new))
    unknown=sorted(paths-set(record['files'])-set(record['excluded']))
    for name,reason in record['excluded'].items():
        if reason.startswith('hold:'):
            path=ROOT/name
            if name not in paths or path.resolve()!=path or not path.is_file() or sha(path.read_bytes())!=record['held_sha256'][name]:
                errors.append('Changed pending input needs review: '+name)
    if args.write and not errors and not unknown:
        for p,raw,new in pending:
            if p.read_bytes()!=raw:raise ValueError('Changed during review: '+str(p))
            p.write_bytes(new)
    mapped=json.loads((ROOT/'docs/licensing/historical-prose.json').read_bytes())['files']
    for name,pin in mapped.items():
        if pin!=record['held_sha256'].get(name) or not name.endswith('.md'):
            errors.append('Unbound historical prose mapping: '+name)
    print(json.dumps(dict(approved=len(record['files']),excluded=len(record['excluded']),
          contributions_only=sum(bool(r.get('contributions_only')) for r in record['files'].values()),
          historical_prose_mapped=len(mapped),
          supplemental=collections.Counter(v['decision'] for v in supplemental_review()['files'].values()),
          remaining_deferred=len(record['held_sha256'].keys()-mapped.keys()-supplemental_review()['files'].keys()),
          pending=[str(p.relative_to(ROOT)) for p,_,_ in pending] if args.audit or args.check else len(pending),unreviewed=unknown,
          errors=errors,groups=dict(collections.Counter(r['group'] for r in record['files'].values())),
          exclusions=record['excluded'] if args.audit else None),ensure_ascii=False,indent=2))
    return int(bool(errors or unknown or (args.check and pending)))


if __name__=='__main__':
    sys.exit(main())
