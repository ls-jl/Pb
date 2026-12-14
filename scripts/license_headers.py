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
import copy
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
REVISION = 'f1830823acbe097f256e13c859a83fa00d5bf65e'
LEDGER = ROOT/'docs/licensing/header-revisions.json'
DRM_DUMP = 'tools/diagnostics/drm_fb_dump.c'
# Only this reviewed amendment to the frozen supplemental ledger is allowed.
DRM_SCOPE_SHA = 'eed539ce078ffbe44371fc0304f44559b75941c9cab292d9fc0aa7c91536b5f4'
GENERATED = {INDEX.relative_to(ROOT).as_posix(), LEDGER.relative_to(ROOT).as_posix(),
             'docs/licensing/copyright-scope.json', 'REUSE.toml'}
FROZEN = {'docs/licensing/'+name+'.json' for name in (
    'project-scope', 'historical-prose', 'legacy-review', 'chromium-attribution',
    'contributor-rights', 'native-bsd-review', 'bsd-followup', 'bsd-snapshots',
    'bsd-extensions', 'bsd-closeout', 'capsule-origin-20261214',
    'contributor-disposition-20261214', 'penchat-scope', 'historical-releases')}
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


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=ROOT)


def baseline(name):
    return git('show', REVISION+':'+name)


@lru_cache(maxsize=1)
def original_index():
    return json.loads(baseline(INDEX.relative_to(ROOT).as_posix()))


def live_body(name, row, raw):
    # The old BSD transformations remain exact, including their original bodies.
    if name in scoped_review():
        item = scoped_review()[name]
        old = chromium_notice(item)
        prefix = old + scoped_notice(name, item)
        if not raw.startswith(prefix) or b'SPDX-License-Identifier:' in raw:
            raise ValueError('Changed scoped notice: '+name)
        return sha(old + raw[len(prefix):])
    if name in native_review():
        prefix = header(name).encode()
        if not raw.startswith(prefix) or raw.count(b'SPDX-License-Identifier:') != 1:
            raise ValueError('Changed native notice: '+name)
        return sha(raw[len(prefix):])
    result, body = convert(name, raw, row['group'], contributions=row.get('contributions_only', False))
    if result != raw:
        raise ValueError('Header pending: '+name)
    return body


def independent_scope(name):
    path = Path(name)
    if path.is_absolute() or '..' in path.parts or path.as_posix() != name:
        return None
    if name.startswith('docs/') and path.suffix in ('.md','.rst','.txt'):
        return 'independent-doc'
    if name.startswith(('chromium/tests/','tests/','jsapi/tests/','scripts/test_')):
        return 'independent-test'
    return None


def agpl_only(name, raw):
    # Standalone submissions only. Never infer a grant from a sentence in a test.
    if not independent_scope(name) or not style(name):
        return False
    lines = raw.decode('utf-8').splitlines()
    if lines and lines[0].startswith('#!'):
        lines = lines[1:]
    marker = 'SPDX-License-Identifier: AGPL-3.0-only'
    return bool(lines and lines[0] in ('# '+marker,'// '+marker,'<!-- '+marker+' -->')
                and raw.count(b'SPDX-License-Identifier:') == 1 and EXCEPTION.encode() not in raw)


def revision_plan():
    git('merge-base', '--is-ancestor', REVISION, 'HEAD')
    index = copy.deepcopy(original_index())
    changes = {}
    paths = set(git('diff', '--no-renames', '--name-only', '-z', REVISION, '--').decode().split('\0')) - {''}
    index['excluded'][LEDGER.relative_to(ROOT).as_posix()] = 'provenance'
    for name in sorted(paths - GENERATED):
        path = ROOT/name
        if (name.startswith('scripts/header-review/') or
                not path.is_file() or path.resolve()!=path or path.stat().st_nlink!=1):
            raise ValueError('Frozen, deleted or linked input: '+name)
        raw = path.read_bytes()
        if name in FROZEN and not (name=='docs/licensing/project-scope.json' and
                                   sha(raw)==DRM_SCOPE_SHA and DRM_DUMP in paths):
            raise ValueError('Frozen review record: '+name)
        row = index['files'].get(name)
        old = baseline(name) if row or name in index['excluded'] else None
        if old == raw:
            continue
        changes[name] = dict(before=sha(old) if old is not None else None, after=sha(raw))
        if name == DRM_DUMP:
            item = supplemental_review()['files'][name]
            if (item['decision']!='full' or item['scope']!='original' or
                    sha(old)!=index['held_sha256'].pop(name) or
                    sha(old)!=item['before'] or sha(raw)!=item['after'] or
                    raw!=header(name).encode()+old):
                raise ValueError('Expected only the reviewed DRM tool header')
            del index['excluded'][name]
            index['files'][name] = {key:item[key] for key in ('group','before','body','after')}
            continue
        if old is None:
            if agpl_only(name, raw):
                index['excluded'][name] = 'independent-agpl-only'
            elif name.endswith('.md'):
                index['excluded'][name] = 'documentation'
            elif name == 'docs/licensing/contribution-register.json':
                index['excluded'][name] = 'provenance'
            elif re.fullmatch(r'chromium/licenses/engine-metadata-[\w.-]+\.json',name):
                index['excluded'][name] = 'historical-evidence'
            elif style(name) and raw.startswith(header(name).encode()):
                row = index['files'][name] = dict(group='pb-original')
            else:
                raise ValueError('New path needs explicit header disposition: '+name)
        elif row:
            if check_file(name, row, old) != old:
                raise ValueError('Invalid prior header: '+name)
        elif name in index['held_sha256']:
            if sha(old) != index['held_sha256'][name]:
                raise ValueError('Wrong historical hold: '+name)
            index['held_sha256'][name] = sha(raw)
        if row:
            row.update(before=sha(raw), after=sha(raw), body=live_body(name, row, raw))
        elif name in bsd_closeout()['retained']:
            item = bsd_closeout()['retained'][name]
            if sha(old)!=item['before'] or not raw.startswith(chromium_notice(item)):
                raise ValueError('Changed retained BSD notice: '+name)
    return index, dict(schema_version=1, base=REVISION, files=changes)


def validate_revision():
    index, ledger = revision_plan()
    if json.loads(LEDGER.read_bytes()) != ledger:
        raise ValueError('Changed paths or bytes differ from header revision')
    if json.loads(INDEX.read_bytes()) != index:
        raise ValueError('Live header pins differ from reviewed revision')
    return ledger['files']


@lru_cache(maxsize=1)
def revisions():
    return validate_revision()


def historical(name, raw):
    change = revisions().get(name)
    if not change:
        return raw
    old = baseline(name)
    if change != dict(before=sha(old), after=sha(raw)):
        raise ValueError('Unreviewed revision: '+name)
    return old


def live_hash(name, previous):
    change = revisions().get(name)
    if not change:
        return previous
    if change['before'] != previous:
        raise ValueError('Wrong previous review hash: '+name)
    return change['after']


def check_file(name, row, raw):
    if sha(raw) not in (row['before'],row['after']):
        raise ValueError('Unreviewed content: '+name)
    if row != original_index()['files'].get(name):
        if (row != reviewed().get(name) or sha(raw) != revisions().get(name,{}).get('after')
                or live_body(name,row,raw)!=row['body']):
            raise ValueError('Invalid revised header: '+name)
        return raw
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
            source = record if name==DRM_DUMP else original_index()
            row = source['files'].get(name,{})
            if (row.get('before') != item['before'] or row.get('after') != item['after']
                    or row.get('contributions_only',False) != (action == 'part')):
                errors.append('Incorrect supplemental header: '+name)
        elif action in ('map','preserve','sidecar'):
            path = ROOT/name
            if (name not in record['excluded'] or not path.is_file() or path.resolve()!=path
                    or sha(path.read_bytes()) != live_hash(name,item['before'])):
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
    mode.add_argument('--preview-revision',action='store_true')
    mode.add_argument('--record-revision',metavar='REVIEWED_SHA256')
    for action in ('audit','check','write'):mode.add_argument('--'+action,action='store_true')
    args=parser.parse_args()
    if args.preview_revision or args.record_revision is not None:
        index,ledger=revision_plan()
        encoded=json.dumps(ledger,sort_keys=True,indent=1)+'\n'
        pin=sha(encoded.encode())
        if args.preview_revision:
            print(encoded,end='')
            print('Revision SHA256:',pin)
            return 0
        if pin!=args.record_revision:
            raise ValueError('Review the current file scope and hashes before recording')
        unseen=set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))-{
            '',LEDGER.relative_to(ROOT).as_posix()}
        if unseen:
            raise ValueError('Review and stage intended new files first: '+str(sorted(unseen)[:3]))
        for path in (LEDGER,INDEX):
            if path.resolve()!=path or (path.exists() and (not path.is_file() or path.stat().st_nlink!=1)):
                raise ValueError('Unsafe revision output: '+str(path))
        LEDGER.write_text(encoded,encoding='utf-8')
        INDEX.write_text(json.dumps(index,sort_keys=True,indent=1)+'\n',encoding='utf-8')
        validate_revision()
        return 0
    record=json.loads(INDEX.read_bytes())
    revisions()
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
        if live_hash(name,pin)!=record['held_sha256'].get(name) or not name.endswith('.md'):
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
