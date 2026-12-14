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
"""Deterministic, offline, content-addressed notices for both launch variants."""
import hashlib
import json
from pathlib import Path
import re
import stat

from package_inputs import read, relative

PREFIX = 'assets/pb-legal/'
RUNTIME = 'assets/browser-runtime/'
ENGINE = 'share/licenses/chromium-engine/'
MALI_PERMISSION = 'LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
LIMIT = 8 * 1024**2
DOCUMENTS = (
    ('project', 'Pb / 双授权声明及完整许可', 'LICENSE'),
    ('project', 'Pb / 著作权 · Copyright', 'COPYRIGHT'),
    ('project', 'Pb / 许可说明', 'LICENSING.zh-CN.md'),
    ('project', 'Pb / Licensing overview', 'LICENSING.md'),
    ('project', 'GNU AGPL-3.0-only', 'LICENSES/AGPL-3.0-only.txt'),
    ('project', 'AGPL 第 7 条 · Mali 链接例外 / Mali linking exception 1.0', MALI_PERMISSION),
    ('alternative', 'Pb / 独立书面授权 · Written grant', 'LICENSES/LicenseRef-Pb-Alternative.txt'),
    ('third-party', '第三方组件说明 / Third-party components', 'THIRD_PARTY_LICENSES.md'),
    ('third-party', 'Falcon 前端与元素周期表 / Frontend and periodic table', 'licenses/frontend/NOTICE.txt'),
    ('third-party', 'Dropbox json11 / jqbson · MIT', 'licenses/json11/LICENSE'),
    ('third-party', 'QuickJS · MIT', 'licenses/quickjs/LICENSE'),
    ('third-party', 'Noto Sans CJK / Pb icon · OFL', 'assets/licenses/pb-icon/LICENSE'),
    ('third-party', 'Apache License 2.0 / AOSP', 'chromium/input-method/licenses/PenChat-LICENSE'),
    ('vendor', 'Falcon / HaasUI SDK', 'licenses/falcon-sdk/README.md'),
)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def sdk_notices(project):
    # Preserve the exact comment bytes once per distinct upstream notice.
    result = {}
    sdk = Path(project) / 'jsapi/iot-miniapp-sdk'
    for path in sorted(sdk.rglob('*')):
        if path.suffix not in ('.cpp', '.h'):
            continue
        name = path.relative_to(project).as_posix()
        for block in re.findall(rb'/\*.*?\*/', read(project, name), re.S):
            if b'copyright' in block.lower():
                result.setdefault(block, []).append(path.relative_to(sdk).as_posix())
    return b'\n\n'.join(('\n'.join(paths)+'\n').encode() + text for text, paths in result.items()) + b'\n'


def legal_assets(project, runtime_paths, read_runtime):
    """Derive the whole catalog from the actual runtime and pinned project notices."""
    version = json.loads(read(project, 'package.json'))['version']
    result, entries = {}, []
    total = 0

    def add(section, name, text, release='', identity=None):
        nonlocal total
        if not isinstance(text, bytes) or not 0 < len(text) <= LIMIT or b'\0' in text:
            raise ValueError('Invalid license text: ' + name)
        # Some Debian copyright files are not UTF-8. Their byte-exact copies
        # remain in the runtime; only the UI projection is transcoded.
        try:
            text.decode('utf-8')
        except UnicodeDecodeError:
            text = text.decode('latin-1').encode('utf-8')
        total += len(text)
        if len(text) > LIMIT or total > 32 * 1024**2 or len(entries) >= 2000:
            raise ValueError('License catalog exceeds budget')
        title = ' '.join(name.split())[:140]
        if not title:
            raise ValueError('Empty license title')
        key = hashlib.sha256((section+':'+(identity or name)).encode()).hexdigest()[:24]
        digest = hashlib.sha256(text).hexdigest()
        entries.append(dict(id='notice-'+key, section=section, name=title,
                            version=release, sha256=digest))
        result[PREFIX+'texts/'+digest+'.txt'] = text

    permission = read(project, MALI_PERMISSION)
    if read(project, 'LICENSE').partition(b'----- BEGIN AGPL-3.0-only TEXT -----')[0].count(permission) != 1:
        raise ValueError('Mali linking permission differs from Pb license preamble')
    for section, title, path in DOCUMENTS:
        raw = read(project, path)
        add(section, title, raw, version if section in ('project','alternative') else '')
        if path in ('LICENSE', MALI_PERMISSION, 'LICENSING.md', 'LICENSING.zh-CN.md', 'THIRD_PARTY_LICENSES.md', 'COPYRIGHT'):
            result[PREFIX+path] = raw
    add('vendor', 'SDK / Alibaba · AOSP · Apple · QuickJS · Dropbox', sdk_notices(project))
    add('alternative', '联系作者 / Contact', (
        'https://github.com/ls-jl\n\n联系、申请、捐赠或下载均不代表授权。请勿公开合同或个人信息。\n'
        'A request, donation or download does not grant an alternative license.').encode())
    modules = sorted(p for p in runtime_paths if p.endswith('.ko'))
    source = ('本地构建，未声明对应源码已公开。请按实际安装包 SHA256 核对源码交付索引，不要只按版本号匹配。\n'
              'Local build. Match the download to its exact source index by AMR SHA256. '
              'This page is not a source offer.\n\nhttps://github.com/ls-jl\n')
    if modules:
        source += '\n内核模块 / Modules\n' + '\n'.join(modules) + '\n'
        source += '\n'.join(RUNTIME+p for p in sorted(runtime_paths) if p.endswith('/SOURCE.tar.gz'))
    add('source', '对应源码 / Corresponding source', source.encode(), version)

    if ENGINE+'notice-manifest.json' in runtime_paths:
        engine = json.loads(read_runtime(ENGINE+'notice-manifest.json'))
        from linked_notices import PREFIX as LINKED, verify_review
        verify_review(engine)
        for component in engine['components']:
            for file in component['files']:
                path = ENGINE+'original-notices/'+relative(file)
                if path not in runtime_paths:
                    raise ValueError('Missing engine notice: '+path)
                label = component['name']+' · '+component['license']
                if file.startswith(LINKED):
                    label = component['name']+' · 补充声明 / Notices'
                if len(component['files']) > 1:
                    label += ' / '+file.rsplit('/',1)[-1]
                content = read_runtime(path)
                if file.startswith(LINKED) and hashlib.sha256(content).hexdigest() != engine['license_files'][file]['sha256']:
                    raise ValueError('Changed linked license text: '+file)
                add('third-party', label, content,
                    identity=component.get('directory', '')+':'+component['name']+':'+file)
    for path in sorted(runtime_paths):
        if (not path.startswith(('licenses/', 'share/licenses/')) or path.startswith(ENGINE)
                or path.endswith(('.json', '.patch', '.tar.gz', '.config', '.md', 'helper-source.txt'))):
            continue
        leaf = path.split('licenses/',1)[1]
        section = 'vendor' if leaf.startswith('mali/') else 'third-party'
        add(section, leaf, read_runtime(path), identity=path)
    if len({row['id'] for row in entries}) != len(entries):
        raise ValueError('Duplicate license identity')
    index = encode(dict(schema=1, entries=entries))
    if len(index) > 2 * 1024**2:
        raise ValueError('Oversize license index')
    result[PREFIX+'index.json'] = index
    return result


def stage_legal(project, stage, runtime):
    base = stage / RUNTIME
    paths = {relative(row['path']) for row in runtime['files']}
    for name, data in legal_assets(project, paths, lambda p: read(base, p)).items():
        dest = stage / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        with dest.open('xb') as stream:
            stream.write(data)


def verify_legal(archive, project, runtime):
    paths = {relative(row['path']) for row in runtime['files']}

    def bounded(path):
        item = archive.getinfo(path)
        if stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG) or item.file_size > LIMIT:
            raise ValueError('Invalid license member: '+path)
        return archive.read(item)

    actual = [n for n in archive.namelist() if n.startswith(PREFIX)]
    expected = legal_assets(project, paths, lambda p: bounded(RUNTIME+p))
    if len(actual) != len(expected) or set(actual) != expected.keys():
        raise ValueError('Incomplete or unexpected Pb license inventory')
    for name, data in expected.items():
        if bounded(name) != data:
            raise ValueError('Mismatched license: '+name)
    return hashlib.sha256(expected[PREFIX+'index.json']).hexdigest()
