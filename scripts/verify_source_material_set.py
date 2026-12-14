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
import re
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
MALI_SOURCE_SHA='c0ee1d431d5d114d606a2e7bb175c73f20b72091f4060cf5e2a0a595fd8cbef2'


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


def project_archive(index):
    revision=index['project_revision']
    if not isinstance(revision,str) or not re.fullmatch('[a-f0-9]{40}',revision):
        raise ValueError('Expected full project Git revision')
    name='project-'+revision[:8]+'.tar.zst'
    if [p for p in index['files'] if p.startswith('project-') and p.endswith('.tar.zst')]!=[name]:
        raise ValueError('Missing or ambiguous project snapshot')
    return name


def project_inputs(archive, expected, revision=None):
    seen=set()
    process=subprocess.Popen(['zstd','-qdc','--',archive],stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=process.stdout,mode='r|') as tar:
            if revision is not None and tar.pax_headers.get('comment')!=revision:
                raise ValueError('Wrong Git revision inside project archive')
            for row in tar:
                if not row.name.startswith('project/') and not (row.isdir() and row.name=='project'):
                    raise ValueError('Unexpected project prefix')
                if '..' in Path(row.name).parts or not (row.isdir() or row.isfile()):
                    raise ValueError('Invalid project archive member')
                if row.isdir():continue
                name=row.name.removeprefix('project/')
                if name in expected:
                    if name in seen or hashlib.file_digest(tar.extractfile(row),'sha256').hexdigest()!=expected[name]:
                        raise ValueError('Wrong project input: '+name)
                    seen.add(name)
        if process.wait()!=0 or seen!=expected.keys():raise ValueError('Incomplete project source')
    finally:
        process.stdout.close()
        if process.poll() is None:process.terminate();process.wait()


def verify_gpu_notices(z,runtime,inputs):
    """Check the recorded g29 profile; this does not grant distribution rights."""
    names=z.namelist()
    if len(set(names))!=len(names) or any('libv4l-rkmpp.so' in Path(n).name.lower() for n in names):
        raise ValueError('Duplicate member or disputed media plugin')
    mali=runtime['mali_redistribution']
    if (json.loads(z.read('manifest.json'))['props'].get('browser_distribution_target')!='mali-only' or
            runtime['distribution_variant']!='gpu-private' or
            runtime['runtime_features']['packaged_mali'] is not True or
            runtime['runtime_features']['experimental_mpp_plugin'] is not False or
            runtime['mpp_backend']!='direct' or mali['grant']!='conditional-redistribution' or
            mali['kernel_modules_covered'] is not False or mali['whole_runtime_release_accepted'] is not False):
        raise ValueError('Unexpected Mali or MPP distribution scope')
    root=PREFIX+'share/licenses/mali/'
    raw=z.read(root+'source.json')
    source=json.loads(raw)
    if (hashlib.sha256(raw).hexdigest()!=MALI_SOURCE_SHA or inputs['licenses/mali/source.json']!=MALI_SOURCE_SHA or
            source!=mali['source'] or source['sha256']!=MALI_SHA or
            source['profile']!='g29p1-gles-dev-v1' or
            set(source['notices'])!={'END_USER_LICENCE_AGREEMENT.txt','upstream-copyright'}):
        raise ValueError('Wrong Mali provenance')
    legal='assets/pb-legal/'
    entries={e['sha256'] for e in json.loads(z.read(legal+'index.json'))['entries']}
    def bound(path,pin):
        data=z.read(path)
        if not data.strip() or pin not in entries or hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError('Unbound legal notice: '+path)
        return data
    for name,pin in source['notices'].items():
        if pin!=inputs['licenses/mali/'+name]:raise ValueError('Mali notice input mismatch')
        bound(root+name,pin)
    exception='LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
    if bound(legal+exception,inputs[exception]).strip() not in bound(legal+'LICENSE',inputs['LICENSE']):
        raise ValueError('Missing Mali exception in project terms')
    frontend=inputs['licenses/frontend/NOTICE.txt']
    bound(legal+'texts/'+frontend+'.txt',frontend)


def verify_replays(replay,amr_hash,target):
    for key,modified in [('original',False),('modified',True)]:
        row=replay[key]
        run=row['replay']
        digest=row['actual_sha256']
        matches=not modified
        if (row['new_amr_sha256']!=amr_hash or not re.fullmatch('[0-9a-f]{64}',digest) or
                not re.fullmatch('[0-9a-f]{64}',row['kit_origin_amr']) or
                row['kit_origin_amr']!=replay['original']['kit_origin_amr'] or
                run['amr_sha256']!=row['kit_origin_amr'] or run['pen_browser_sha256']!=digest or
                run['objects']!=283 or run['modified_source_allowed'] is not modified or
                run['matches_original'] is not matches or
                row['matches_new_browser'] is not matches or (digest==target)!=matches):
            raise ValueError('Inconsistent relink evidence: '+key)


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
        if runtime['source']['revision']!=data['chromium_revision']:
            raise ValueError('Wrong Chromium revision')
        verify_gpu_notices(z,runtime,contract['source_inputs'])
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
    project_inputs(member(root,project_archive(data)),contract['source_inputs'],data['project_revision'])
    closure=check(amr,root/'chromium-source.json',root/'generated-source.json',root/'relink/object-map.json')
    replay=json.loads(member(root,'relink/replay-new-package.json').read_bytes())
    target=coverage[PREFIX+'pen_browser']['sha256']
    verify_replays(replay,data['amr_sha256'],target)
    return dict(amr_sha256=data['amr_sha256'],material_inventory_verified=True,
                project_revision=data['project_revision'],mali_notices_verified=True,
                distribution_target='licensed-mali-products-only',arm_authorization_verified=False,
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
