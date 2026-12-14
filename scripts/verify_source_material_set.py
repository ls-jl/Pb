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
from contextlib import contextmanager
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import zipfile
import subprocess
import tarfile
import tempfile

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


RETAINED='tools/diagnostics/drm_fb_dump.c'
SELECTION='project-selection.json'
# Digest of the reviewed path -> SHA256 table, not of the entire evolving ledger.
REVIEW_SHA='7d7b2f55f3f1b8d218eb5d537c0d2bb19fd90121ece6c1a2a92d316ee4d5a236'
# Each snapshot must match its own platform receipt, not just either version.
DRM_VERSIONS={
    '627de23d2d09c02e9b810a5435db71d9f7868e2b9bcbd80248189994d33a721c',
    '7dadc61b3a4bb744d5d995d217cebee7e05de428d7ad6901f5cd4bf88f4dfcca',
}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def exclusions(review,contract,runtime):
    if fingerprint(review)!=REVIEW_SHA:
        raise ValueError('External review changed; audit before exporting')
    if runtime['platform']['build']['inputs'].get(RETAINED) not in DRM_VERSIONS:
        raise ValueError('Missing reviewed platform input: '+RETAINED)
    omitted=review
    hashes=set(omitted.values())
    # Check both keys and values: build records can bind a renamed input by hash.
    def check(obj):
        if isinstance(obj,dict):
            for key,value in obj.items():
                check(key)
                check(value)
        elif isinstance(obj,list):
            for item in obj:check(item)
        elif isinstance(obj,str) and (obj in hashes or obj in omitted or
                ('/' in obj and any(obj.endswith('/'+n) for n in omitted))):
            raise ValueError('Excluded material is required by this build: '+obj)
    check(contract)
    check(runtime)
    return omitted


@contextmanager
def read_tar(archive):
    with tempfile.TemporaryFile() as raw:
        with subprocess.Popen(['zstd','-qdc','-M64MB','--',archive],stdout=subprocess.PIPE) as p:
            with p.stdout:
                for chunk in iter(lambda:p.stdout.read(1024*1024),b''):
                    if raw.tell()+len(chunk)>256*1024**2:raise ValueError('Oversized project archive')
                    raw.write(chunk)
            if p.wait():raise ValueError('Invalid project archive compression')
        raw.seek(0)
        with tarfile.open(fileobj=raw,mode='r:') as tar:
            yield tar


def archive_tree(archive,omitted,revision=None, *, nested=False):
    tree={}
    forbidden=set(omitted.values())
    with read_tar(archive) as tar:
        if revision is not None and tar.pax_headers.get('comment')!=revision:
            raise ValueError('Wrong Git revision inside project archive')
        for row in tar:
            if (not row.name or row.name!=Path(row.name).as_posix() or
                    row.name.startswith('/') or '..' in Path(row.name).parts or
                    not (row.isdir() or row.isfile())):
                raise ValueError('Invalid project archive member')
            if not nested and not (row.name.startswith('project/') or row.isdir() and row.name=='project'):
                raise ValueError('Unexpected project prefix')
            if row.isdir():continue
            name=row.name.removeprefix('project/')
            if name in tree:raise ValueError('Duplicate project file: '+name)
            with tar.extractfile(row) as stream:
                digest=hashlib.file_digest(stream,'sha256').hexdigest()
            if digest in forbidden or any(name==n or name.endswith('/'+n) for n in omitted):
                raise ValueError('Excluded material in project archive: '+name)
            tree[name]=(digest,bool(row.mode & 0o111))
    return tree


def project_inputs(archive, expected, revision=None, *, omitted=None, nested=False):
    tree=archive_tree(archive,omitted or {},revision,nested=nested)
    for name,pin in expected.items():
        if name not in tree or tree[name][0]!=pin:
            raise ValueError('Wrong or missing project input: '+name)
    return tree


def package_inputs(amr):
    with zipfile.ZipFile(amr) as z:
        contract=json.loads(z.read('assets/browser-launch-contract.json'))
        raw=z.read(PREFIX+'runtime-manifest.json')
        if hashlib.sha256(raw).hexdigest()!=contract['runtime_manifest_sha256']:
            raise ValueError('Unbound runtime')
        return contract,json.loads(raw)


def selected_inputs(contract,runtime):
    inputs=contract['source_inputs']
    platform=runtime['platform']['build']['inputs']
    if not inputs or any(inputs[n]!=platform[n] for n in inputs.keys() & platform.keys()):
        raise ValueError('Invalid or conflicting launch and platform inputs')
    return {**inputs,**platform}


def reviewed_files(repo):
    ledger=json.loads((repo/'docs/licensing/project-scope.json').read_bytes())
    return {n:r['before'] for n,r in ledger['files'].items() if r['scope']=='external'}


def export_project(root,amr,revision):
    """Publish only a verified project snapshot, never edit the source checkout."""
    if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Expected full project Git revision')
    repo=Path(__file__).resolve().parents[1]
    review=reviewed_files(repo)
    contract,runtime=package_inputs(amr)
    omitted=exclusions(review,contract,runtime)
    name='project-'+revision[:8]+'.tar.zst'
    root.mkdir(parents=True,exist_ok=True)
    if any((root/n).exists() for n in (SELECTION,name,'material-set.json','verification.json')):
        raise ValueError('Use a fresh material directory')
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        target=Path(tmp)/name
        # Only literal negative pathspecs. Check the result against every Git
        # blob, including files outside the AMR launch contract and exec bits.
        with target.open('xb') as output, subprocess.Popen(
                ['git','-C',repo,'archive','--format=tar','--prefix=project/',revision,'--',
                 *[':(exclude,literal)'+n for n in omitted]],stdout=subprocess.PIPE) as git:
            with git.stdout:
                subprocess.run(['zstd','-q','-T2','-c'],stdin=git.stdout,stdout=output,check=True)
            if git.wait():raise ValueError('Git archive failed')
        tree=project_inputs(target,selected_inputs(contract,runtime),revision,omitted=omitted)
        listing=subprocess.check_output(['git','-C',repo,'ls-tree','-rz',revision])
        expected={}
        with subprocess.Popen(['git','-C',repo,'cat-file','--batch'],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as git:
            with git.stdin,git.stdout:
                for entry in listing.rstrip(b'\0').split(b'\0'):
                    meta,path=entry.split(b'\t',1)
                    mode,kind,oid=meta.split()
                    if kind!=b'blob' or mode not in (b'100644',b'100755'):
                        raise ValueError('Unsupported source mode: '+str(entry))
                    git.stdin.write(oid+b'\n');git.stdin.flush()
                    obj,kind,size=git.stdout.readline().split()
                    if obj!=oid or kind!=b'blob':raise ValueError('Invalid Git object')
                    digest=hashlib.sha256(git.stdout.read(int(size))).hexdigest()
                    if git.stdout.read(1)!=b'\n':raise ValueError('Truncated Git object')
                    expected[path.decode()]=(digest,mode==b'100755')
        if git.returncode:raise ValueError('Git source read failed')
        for n,pin in omitted.items():
            if n not in expected or expected.pop(n)[0]!=pin:
                raise ValueError('Unreviewed change to excluded file: '+n)
        if tree!=expected:raise ValueError('Git export omitted, modified or added files')
        policy=dict(project_revision=revision,amr_sha256=sha(amr),omitted=omitted,
                    retained={RETAINED:tree[RETAINED][0]},files=len(tree),tree_sha256=fingerprint(tree))
        sidecar=Path(tmp)/SELECTION
        sidecar.write_text(json.dumps(policy,sort_keys=True,indent=2)+'\n')
        os.link(target,root/name)
        os.link(sidecar,root/SELECTION)
    return policy


def verify_selection(root,archive,contract,runtime,revision,amr_sha):
    policy=json.loads(member(root,SELECTION).read_bytes())
    omitted=exclusions(policy['omitted'],contract,runtime)
    if (policy['retained']!={RETAINED:runtime['platform']['build']['inputs'][RETAINED]} or
            policy['amr_sha256']!=amr_sha or policy['project_revision']!=revision):
        raise ValueError('Wrong project selection')
    tree=project_inputs(archive,selected_inputs(contract,runtime),revision,omitted=omitted)
    if fingerprint(tree)!=policy['tree_sha256'] or len(tree)!=policy['files']:
        raise ValueError('Filtered Git inventory mismatch')
    return omitted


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


V1='pb-source-material-set-v1'
V2='pb-source-material-set-v2'


def seal(root,amr):
    root=root.resolve(strict=True)
    if (root/'material-set.json').exists() or (root/'verification.json').exists():
        raise ValueError('Do not replace an existing delivery')
    policy=json.loads(member(root,SELECTION).read_bytes())
    _,runtime=package_inputs(amr)
    data=dict(schema=V2,project_revision=policy['project_revision'],amr_sha256=sha(amr),
              chromium_revision=runtime['source']['revision'],files=inventory(root),
              rights_confirmed=False,public_release_approved=False)
    verify_materials(root,amr,data)
    index=root/'material-set.json'
    with index.open('x') as out:json.dump(data,out,sort_keys=True,indent=2);out.write('\n')
    return dict(index_sha256=sha(index),schema=V2)


def verify(root,amr,expected):
    root=root.resolve(strict=True)
    index=member(root,'material-set.json')
    if sha(index)!=expected:raise ValueError('Wrong material index')
    data=json.loads(index.read_bytes())
    return verify_materials(root,amr,data)


def verify_materials(root,amr,data):
    from verify_browser_source_closure import check
    if data['schema'] not in (V1,V2) or sha(amr)!=data['amr_sha256']:
        raise ValueError('Wrong AMR or schema')
    if (SELECTION in data['files'])!=(data['schema']==V2):
        raise ValueError('Wrong selection schema')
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
    archive=member(root,project_archive(data))
    if data['schema']==V2:
        omitted=verify_selection(root,archive,contract,runtime,data['project_revision'],data['amr_sha256'])
        for name,row in data['files'].items():
            if row['sha256'] in omitted.values() or any(name==n or name.endswith('/'+n) for n in omitted):
                raise ValueError('Loose excluded material: '+name)
        app=modules.get('app_source')
        if app:
            nested=member(root,'modules/'+app['file'])
            if sha(nested)!=app['sha256']:raise ValueError('Wrong module app source')
            project_inputs(nested,contract['source_inputs'],omitted=omitted,nested=True)
    else:
        project_inputs(archive,contract['source_inputs'],data['project_revision'])
    closure=check(amr,root/'chromium-source.json',root/'generated-source.json',root/'relink/object-map.json')
    replay=json.loads(member(root,'relink/replay-new-package.json').read_bytes())
    target=coverage[PREFIX+'pen_browser']['sha256']
    verify_replays(replay,data['amr_sha256'],target)
    return dict(amr_sha256=data['amr_sha256'],material_inventory_verified=True,
                filtered_project=data['schema']==V2,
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
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--expected-index-sha256')
    mode.add_argument('--export-project',metavar='FULL_COMMIT',help='Export the reviewed project subset for this AMR')
    mode.add_argument('--seal',action='store_true',help='Verify and index a new complete filtered material directory')
    a=p.parse_args()
    if a.export_project is not None:
        result=export_project(a.root,a.amr,a.export_project)
    elif a.seal:
        result=seal(a.root,a.amr)
    else:
        result=verify(a.root,a.amr,a.expected_index_sha256)
    print(json.dumps(result,indent=2))
