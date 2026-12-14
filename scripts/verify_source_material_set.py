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
"""Verify the collected material set; not patent, copyright or release approval."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import zipfile
import subprocess
import tarfile

PREFIX='assets/browser-runtime/'
PROJECT_ELFS={
 'libs/libjsapi_browser_12345.so',
 *[PREFIX+n for n in ('browser-supervisor','libEGL.so','libGLESv2.so','pen-orientation-sensor',
 'pen-update-verify','pen_state','libexec/browser-spawn','libexec/pen-gpu-owner',
 'libexec/pen-gpu-probe','libexec/pen-launch-diag','modules/pen-backend.so','modules/pen-shell.so',
 'gpu/mali/lib/libEGL.so.1','gpu/mali/lib/libGLESv2.so.2','gpu/mali/lib/libgbm.so.1',
 'gpu/mali/lib/libpen-mali-gbm-compat.so')]}
MALI=PREFIX+'gpu/mali/lib/libmali.so.1'
MALI_SHA='02d42b4a49007d8b99865653105783034df9adbd502ccef035038a0c3756c027'


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def member(root,name):
    p=root/name
    if Path(name).is_absolute() or '..' in Path(name).parts or p.resolve()!=p or not p.is_file():
        raise ValueError('Unsafe material path: '+name)
    if not stat.S_ISREG(p.stat().st_mode):raise ValueError('Non-regular material')
    return p


def inventory(root):
    rows={}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():raise ValueError('Linked source material')
        if p.is_file() and p not in (root/'material-set.json',root/'verification.json'):
            name=p.relative_to(root).as_posix()
            member(root,name)
            rows[name]=dict(bytes=p.stat().st_size,sha256=sha(p))
    return rows


def project_inputs(archive, expected):
    seen=set()
    process=subprocess.Popen(['zstd','-qdc','--',archive],stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=process.stdout,mode='r|') as tar:
            for row in tar:
                if not row.isfile():continue
                name=row.name.removeprefix('project/')
                if name in expected:
                    if name in seen or hashlib.file_digest(tar.extractfile(row),'sha256').hexdigest()!=expected[name]:
                        raise ValueError('Wrong project input: '+name)
                    seen.add(name)
        if process.wait()!=0 or seen!=expected.keys():raise ValueError('Incomplete project source')
    finally:
        process.stdout.close()
        if process.poll() is None:process.terminate();process.wait()


def verify(root,amr,expected):
    from verify_browser_source_closure import check
    root=root.resolve(strict=True)
    index=member(root,'material-set.json')
    if sha(index)!=expected:raise ValueError('Wrong material index')
    data=json.loads(index.read_bytes())
    if data['schema']!='pb-source-material-set-v1' or sha(amr)!=data['amr_sha256']:
        raise ValueError('Wrong AMR or schema')
    if inventory(root)!=data['files']:raise ValueError('Missing, extra or changed material')
    deb=json.loads(member(root,'debian/manifest.json').read_bytes())
    linked=json.loads(member(root,'linked/manifest.json').read_bytes())
    modules=json.loads(member(root,'modules/source-index.json').read_bytes())
    for source in (deb,linked,modules):
        if source['amr_sha256']!=data['amr_sha256']:raise ValueError('Cross-package material')
    if len(deb['packages'])!=40 or any(p['errors'] for p in deb['packages']):
        raise ValueError('Incomplete Debian source packages')
    for path,pin in linked['files'].items():
        if sha(member(root,'linked/'+path))!=pin:raise ValueError('Native source mismatch')
    libraries={PREFIX+'lib/'+n:r['sha256'] for n,r in deb['libraries'].items()}
    libraries.update({PREFIX+n:r['sha256'] for n,r in linked['libraries'].items()})
    ko={r['path']:r['sha256'] for r in modules['modules'].values()}
    with zipfile.ZipFile(amr) as z:
        contract=json.loads(z.read('assets/browser-launch-contract.json'))
        runtime=json.loads(z.read(PREFIX+'runtime-manifest.json'))
        if hashlib.sha256(z.read(PREFIX+'runtime-manifest.json')).hexdigest()!=contract['runtime_manifest_sha256']:
            raise ValueError('Unbound runtime')
        found=set()
        coverage={}
        for info in z.infolist():
            if info.is_dir():continue
            with z.open(info) as stream:
                if stream.read(4)!=b'\x7fELF':continue
            found.add(info.filename)
            with z.open(info) as stream:pin=hashlib.file_digest(stream,'sha256').hexdigest()
            name=info.filename
            if name in libraries:
                if pin!=libraries[name]:raise ValueError('Library mismatch: '+name)
                role='matched-library-source'
            elif name in ko:
                if pin!=ko[name]:raise ValueError('KO mismatch')
                role='matched-module-source'
            elif name==MALI:
                if pin!=MALI_SHA:raise ValueError('Unreviewed proprietary driver')
                role='proprietary-driver-original-license-no-source-grant'
            elif name==PREFIX+'pen_browser':role='browser-snapshot-and-relink-kit'
            elif name in PROJECT_ELFS:role='project-build-source'
            else:raise ValueError('Unmapped ELF: '+name)
            coverage[name]=dict(sha256=pin,role=role)
        if set(libraries)|set(ko)|PROJECT_ELFS|{MALI,PREFIX+'pen_browser'}!=found:
            raise ValueError('ELF inventory is not exact')
    project_inputs(root/'project-e4ee671b.tar.zst',contract['source_inputs'])
    closure=check(amr,root/'chromium-source.json',root/'generated-source.json',root/'relink/object-map.json')
    replay=json.loads(member(root,'relink/replay-new-package.json').read_bytes())
    target=coverage[PREFIX+'pen_browser']['sha256']
    if (replay['original']['new_amr_sha256']!=data['amr_sha256'] or
        replay['original']['actual_sha256']!=target or not replay['original']['matches_new_browser'] or
        replay['modified']['new_amr_sha256']!=data['amr_sha256'] or
        replay['modified']['actual_sha256']==target or replay['modified']['matches_new_browser']):
        raise ValueError('Replay does not demonstrate original and modified replacement')
    return dict(amr_sha256=data['amr_sha256'],material_inventory_verified=True,
                runtime_elf_source_roles=len(coverage),debian_source_packages=40,
                compilation_coverage=closure,original_relink_matches=True,modified_relink_changes_binary=True,
                technical_material_status='collected-and-verified-for-recorded-scope',
                proprietary_driver_source_excluded=True,full_engine_cold_rebuild=False,
                legal_rights_confirmed=False,public_release_approved=False,elfs=coverage)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--amr',type=Path,required=True)
    p.add_argument('--expected-index-sha256',required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.root,a.amr,a.expected_index_sha256),indent=2))
