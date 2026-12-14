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
"""Verify offline source pins and, optionally, the actual Falcon output."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tarfile
import zipfile

from audit_frontend_periodic import ROOT, checked, digest, periodic, require

LOCK = ROOT / 'licenses/frontend/source-lock.json'


def registry(pins, directory):
    checked(ROOT / 'package-lock.json', pins['lock_sha256'])
    checked(ROOT / 'licenses/frontend/NOTICE.txt', pins['notice_sha256'])
    notice = (ROOT / 'licenses/frontend/NOTICE.txt').read_text()
    compiler = pins['npm']['vue-template-es2015-compiler']
    for credit in (compiler['gitHead'], compiler['buble_gitlink'],
                   'Copyright (c) 2016 Rich Harris and contributors',
                   pins['npm']['aiot-vue-cli']['gitHead']):
        require(credit in notice, 'missing frontend origin: ' + credit)
    packages = json.loads((ROOT / 'package-lock.json').read_bytes())['packages']
    for name, item in pins['npm'].items():
        key = 'node_modules/' + name
        for field in ('version', 'resolved', 'integrity'):
            require(packages[key][field] == item[field], key + ':' + field)
        for path, expected in item['sha256'].items():
            checked(ROOT / key / path, expected)
            if name == 'aiot-vue-cli' and path.endswith('/LICENSE'):
                credits = [line for line in (ROOT / key / path).read_text().splitlines()
                           if line.startswith('Copyright ')]
                require(credits and all(path + ': ' + line in notice for line in credits),
                        'missing component attribution: ' + path)
        if directory is None:
            continue
        # No cache discovery, extraction, install scripts, or registry requests.
        raw = (directory / item['resolved'].rsplit('/', 1)[1]).read_bytes()
        sri = 'sha512-' + base64.b64encode(hashlib.sha512(raw).digest()).decode()
        require(sri == item['integrity'], name + ' tarball integrity')
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tar:
            for path, expected in item['sha256'].items():
                member = tar.getmember('package/' + path)
                require(member.isfile() and digest(tar.extractfile(member).read()) == expected, name + '/' + path)
            meta = json.load(tar.extractfile('package/package.json'))
            require(meta['name'] == name and all(meta.get(k) == item.get(k) for k in
                    ('license', 'author', 'version')), name + ' package declarations')


def verify_bundle(stage, pins, images, archive=None):
    report = json.loads((stage / 'frontend-bundle.json').read_bytes())
    require(report['schema'] == 1 and report['source_lock_sha256'] == digest(LOCK.read_bytes())
            and report['notice_sha256'] == pins['notice_sha256'], 'stale bundle audit')
    require(report['version'] == json.loads((ROOT / 'package.json').read_bytes())['version'], 'version')
    require(report['npmModules'] == [] and report['injected'] ==
            [name for name, p in pins['npm'].items() if p['role'] == 'injected'], 'unexpected npm contributor')
    chunks = report['chunks']
    require(report['bundler'] == 'rollup' and report['nativeBridge'] == ['browser'] and
            report['firmware'] == ['$am', 'global', 'pm'], 'external providers')
    imports = {i for c in chunks.values() for i in c['imports'] + c['dynamicImports']}
    require(imports - chunks.keys() == set(report['firmware'] + report['nativeBridge']), 'external imports')
    require({'app.js', 'index.js', 'browser.js', 'frame.js'} <= chunks.keys(), 'missing entry')
    require(all(re.fullmatch(r'[\w-]+\.js', k) for k in chunks), 'chunk path')
    require(all(re.fullmatch('images/[0-9a-f]{32}[.]png', k) for k in report['images']), 'image path')
    require(len(report['images']) == len(images) and
            {v['id']: v['sha256'] for v in report['images'].values()} == images, 'incomplete image graph')
    files = {name: row['sha256'] for name, row in (chunks | report['images']).items()}

    def frontend(name):
        return name.startswith('images/') or name.lower().endswith(
            ('.js', '.mjs', '.cjs', '.qbc', '.htm', '.html', '.svg', '.otf', '.ttf', '.woff', '.woff2'))

    output = stage / '.falcon_'
    actual = set()
    for parent, dirs, names in os.walk(output):
        if Path(parent) == output / 'assets' and 'browser-runtime' in dirs:
            dirs.remove('browser-runtime')
        actual.update((Path(parent) / n).relative_to(output).as_posix() for n in names)
    require({p for p in actual if frontend(p)} == files.keys(), 'unexpected or missing staged output')
    for name, expected in files.items():
        checked(output / name, expected)
    for name, chunk in chunks.items():
        code = (output / name).read_text()
        require(chunk['modules'], name)
        for row in chunk['modules']:
            path = row['id'].partition('?')[0]
            require(path == 'package.json' or (path.startswith('src/') and
                    not {'..', 'node_modules'}.intersection(Path(path).parts)), 'module origin')
            checked(stage / path, row['sha256'])
            if path not in ('src/app.json', 'package.json'):
                checked(ROOT / path, row['sha256'])
        helpers = report['helpers'].get(name, {})
        views = sum(row['id'].endswith('.vue') and row['renderedLength'] > 0 for row in chunk['modules'])
        require(views == helpers.get('componentBindings', 0) == helpers.get('renderPrologues', 0)
                == code.count('var _vm=this;var _h=_vm.$createElement;var _c=_vm._self._c||_h;'), name)
        if name == 'app.js':
            require(helpers.get('appLoader') == 1 and '$falcon.__loadModuleDefault =' in code, name)
    for name, row in report['images'].items():
        require(row['chunk'] in chunks and row['renderedLength'] > 0, name)
        checked(stage / row['id'], row['sha256'])
    if archive is not None:
        with zipfile.ZipFile(archive) as package:
            names = [n for n in package.namelist() if not n.endswith('/') and
                     not n.startswith('assets/browser-runtime/') and frontend(n)]
            require(len(names) == len(files) and set(names) == files.keys(), 'unexpected or missing Falcon output')
            for name, expected in files.items():
                with package.open(name) as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == expected, name)
            notice = pins['notice_sha256']
            require(digest(package.read(f'assets/pb-legal/texts/{notice}.txt')) == notice, 'missing frontend notice')
    print(f"Verified {len(chunks)} Falcon JS chunks, {len(images)} images and generated helper evidence")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--stage', type=Path, help='Lightweight aiot-cli build directory')
    output.add_argument('--archive', type=Path, help='Actual archive beside frontend-bundle.json')
    parser.add_argument('--registry-dir', type=Path, help='Exact local npm tarballs named as in the lock')
    parser.add_argument('--ciaaw-dir', type=Path, help='Both original HTML responses named as in the dataset')
    parser.add_argument('--font', type=Path, help='Original Noto Sans CJK SC Regular OTF')
    args = parser.parse_args()
    for value in vars(args).values():
        if value is not None and not value.is_absolute():
            parser.error('Use explicit absolute paths')
    pins = json.loads(LOCK.read_bytes())
    registry(pins, args.registry_dir)
    images = periodic(pins, args.ciaaw_dir, args.font)
    print('Verified installed source pins, 118 records, icon, 308 PNGs and two SVGs')
    print('Original inputs checked:', ', '.join(k for k in ('registry_dir', 'ciaaw_dir', 'font')
                                              if getattr(args, k)) or 'none (local pins only)')
    if args.stage or args.archive:
        verify_bundle(args.stage or args.archive.parent, pins, images, args.archive)


if __name__ == '__main__':
    main()
