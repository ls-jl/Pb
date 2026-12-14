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
"""Source-bound independent allocator; native feature matching grants load admission."""
import hashlib
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile

PROJECT=Path(__file__).resolve().parents[1]
PROFILE='native-system-heap-experiment-v1'
MARKER='gpu-system-heap-owner'
MODULE='gpu/modules/5.10.160/pen_system_heap.ko'
LICENSE_ROOT='share/licenses/pen-system-heap'
KERNEL_REVISION='acdf68dc443a7c9a68be769abc6cf4d85617f283'
CONFIG_SHA='be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076'
SOURCE_ROOT='chromium/kernel-experiments/dma-heap/'
SHARED_HEADERS=('pen_heap_limits.h','pen_heap_buffer.h','pen_heap_alloc.h')
SOURCE_NAMES=('Makefile',)+SHARED_HEADERS+('pen_system_heap.c','README.md','UPSTREAM_NOTICE.txt')
SOURCE_ARCHIVE=LICENSE_ROOT+'/SOURCE.tar.gz'
AUDIT_TOOLS=('audit_system_heap.py','inspect_gpu_module.py','inspect_stock_kernel_exports.py')
LICENSES={'COPYING':'fb5a425bd3b3cd6071a3a9aff9909a859e7c1158d54d32e07658398cd67eb6a0',
    'LICENSES/preferred/GPL-2.0':'f6b78c087c3ebdf0f3c13415070dd480a3f35d8fc76f3d02180a407c1c812f79'}


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def require(value,reason):
    if not value:raise ValueError('Native system heap: '+reason)


def pins(project=None):
    project=Path(project or PROJECT)
    body=(project/'chromium/runtime/pen-system-heap-profile.h').read_text()
    def field(name):
        rows=re.findall(r'kSystemHeap'+name+r'\[\]="([^"]*)";',body)
        require(len(rows)==1 and re.fullmatch('[a-f0-9]{64}',rows[0]),'invalid profile '+name)
        return rows[0]
    return dict(compatibility='arm64-5.10.160-cached-dmabuf-v1',sha256=field('Sha'),
                note_sha256=field('Note'),receipt_sha256=field('ReceiptSha'),audit_sha256=field('AuditSha'))


def source_inputs(project=None):
    project=Path(project or PROJECT)
    names={SOURCE_ROOT+n for n in SOURCE_NAMES}|{'chromium/system_heap_inputs.py',
        'chromium/runtime/pen-gpu-owner.cc','chromium/runtime/pen-gpu-owner-state.h',
        'chromium/runtime/pen-system-heap-profile.h','chromium/runtime/pen-mali-profile.h',
        'chromium/runtime/pen-system-heap419-profile.h','chromium/runtime/pen-kernel-419-features.inc',
        'chromium/runtime/pen-gpu-stock-profile.h','chromium/runtime/pen-kernel-admission.h',
        'chromium/runtime/pen-kernel-features.h','chromium/runtime/pen-kernel-sync-features.inc',
        'chromium/scripts/build_system_heap.py'}
    names.update('chromium/scripts/'+name for name in AUDIT_TOOLS)
    return {name:sha(project/name) for name in sorted(names)}


def source_archive(project=None):
    """Deliver preferred sources verbatim, outside the runtime include tree."""
    project=Path(project or PROJECT);output=io.BytesIO()
    with tarfile.open(fileobj=output,mode='w',format=tarfile.USTAR_FORMAT) as archive:
        for name in SOURCE_NAMES:
            data=(project/(SOURCE_ROOT+name)).read_bytes()
            entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o644
            archive.addfile(entry,io.BytesIO(data))
    return gzip.compress(output.getvalue(),mtime=0)


def descriptor(project=None):
    project=Path(project or PROJECT)
    pin=pins(project)
    files={MODULE:pin['sha256'],MARKER:hashlib.sha256(b'native-experiment-v1\n').hexdigest(),
        LICENSE_ROOT+'/BUILD-RECEIPT.json':pin['receipt_sha256'],
        SOURCE_ARCHIVE:hashlib.sha256(source_archive(project)).hexdigest(),
        **{LICENSE_ROOT+'/'+Path(name).name:digest for name,digest in LICENSES.items()}}
    return dict(kind=PROFILE,normal_package_allowed=True,public_release_accepted=False,
        target=dict(kernel='5.10.160',machine='aarch64',page_size=4096,compatibility=pin['compatibility']),
        kernel_revision=KERNEL_REVISION,module_note_sha256=pin['note_sha256'],sources=source_inputs(project),
        host_audit_sha256=pin['audit_sha256'],
        source_files={name:sha(project/(SOURCE_ROOT+name)) for name in SOURCE_NAMES},files=files)


def verify_assembly(args):
    if args.native_system_heap is None:return
    require(args.variant=='gpu-private' and args.engine=='pen_browser' and
        args.platform=='cooperative' and all((args.stock_gpu_link,args.stock_gpu_helper,args.stock_gpu_source)) and
        not args.diagnostic_gpu_owner and not args.browser_pm_diagnostic,
        'requires cooperative g29 development with native stock ownership')


def regular(path):
    path=Path(path).absolute();info=path.lstat()
    require(path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode),'linked/nonregular input '+str(path))
    return path


def verify_host_audit(build, record, pin, *, legacy):
    # Host-only evidence, not a replacement for the owner's live feature checks.
    path = regular(build/'kernel-abi.json')
    require(sha(path) == record['kernel_abi_audit_sha256'] == pin['audit_sha256'],
            'unreviewed host audit')
    audit = json.loads(path.read_bytes())
    module = audit['module']
    require(audit['kind'] == 'pen-heap-independent-host-audit-v1' and
            module['sha256'] == pin['sha256'] and
            module['build_note_sha256'] == record['module_note_sha256'] == pin['note_sha256'] and
            audit['export_inspection_sha256'] == record['export_inspection_sha256'] and
            audit['anchor_count'] >= 16 and audit['imports_verified'] == len(module['imports']) > 0 and
            not module['exports'] and audit['hardware_tested'] is False and
            audit['module_loading_performed'] is False and audit['loading_allowed'] is False and
            audit['public_release_accepted'] is False, 'inconsistent host audit')
    require(audit['tools'] == {n: sha(PROJECT/'chromium/scripts'/n) for n in AUDIT_TOOLS},
            'stale host audit tools')
    if legacy:
        require(len(audit['legacy_abi']['matched_resident_layouts']) == 12 and
                len(audit['legacy_abi']['callback_hashes']) == 17, 'missing legacy ABI evidence')
    else:
        require(not audit['changed_sections'] and audit['baseline_module_sha256'] == module['sha256'],
                '5.10 reproduction changed')


def candidate(build):
    build=Path(build).absolute();receipt=regular(build/'receipt.json');pin=pins()
    require(sha(receipt)==pin['receipt_sha256'],'unreviewed compile receipt')
    record=json.loads(receipt.read_bytes());module=regular(build/'module/pen_system_heap.ko')
    require(record['kind']=='pen-cached-system-heap-compile-only' and record['outcome']=='compiled-not-load-approved' and
        record['normal_package_allowed'] is False and record['loading_allowed'] is False and
        record['binary_sha256']==sha(module)==pin['sha256'] and not record['missing_exports'] and
        record['kernel_revision']==KERNEL_REVISION and record['original_config_sha256']==CONFIG_SHA and
        record['generated_config_sha256']==CONFIG_SHA,'compile cohort changed')
    require(record['sources']=={SOURCE_ROOT+name:sha(PROJECT/(SOURCE_ROOT+name)) for name in SOURCE_NAMES},'stale module sources')
    require(record.get('builder_sha256')==sha(PROJECT/'chromium/scripts/build_system_heap.py'),'stale allocator builder')
    verify_host_audit(build, record, pin, legacy=False)
    from elftools.elf.elffile import ELFFile
    with module.open('rb') as stream:
        elf=ELFFile(stream);note=elf.get_section_by_name('.note.gnu.build-id');info=elf.get_section_by_name('.modinfo')
        require(elf['e_machine']=='EM_AARCH64' and elf['e_type']=='ET_REL' and note and info and
            hashlib.sha256(note.data()).hexdigest()==pin['note_sha256'] and
            b'license=GPL v2' in info.data().split(b'\0') and
            b'vermagic=5.10.160 SMP mod_unload aarch64' in info.data().split(b'\0'),'module metadata changed')
    command=record['commands'][0];require(command[:2]==['make','-C'],'unknown kernel command')
    kernel=Path(command[2]).absolute();require(kernel.resolve(strict=True)==kernel,'linked kernel source')
    require(subprocess.check_output(['git','-C',str(kernel),'rev-parse','HEAD'],text=True).strip()==KERNEL_REVISION,'kernel revision changed')
    for name,digest in LICENSES.items():require(sha(regular(kernel/name))==digest,'upstream license changed')
    return dict(build=str(build),kernel=str(kernel),descriptor=descriptor())


def stage(root,inputs):
    require(candidate(inputs['build'])==inputs,'build inputs changed before staging')
    root=Path(root);meta=inputs['descriptor'];build=Path(inputs['build']);kernel=Path(inputs['kernel'])
    payload={MODULE:build/'module/pen_system_heap.ko',LICENSE_ROOT+'/BUILD-RECEIPT.json':build/'receipt.json',
        **{LICENSE_ROOT+'/'+Path(name).name:kernel/name for name in LICENSES}}
    require(not (root/MARKER).exists() and not (root/MARKER).is_symlink(),'existing owner marker')
    require(not (root/SOURCE_ARCHIVE).exists() and not (root/SOURCE_ARCHIVE).is_symlink(),'existing source archive')
    for name,source in payload.items():
        output=root/name;require(not output.exists() and not output.is_symlink(),'existing staging payload '+name)
        output.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,output);output.chmod(0o644)
    (root/SOURCE_ARCHIVE).write_bytes(source_archive());(root/SOURCE_ARCHIVE).chmod(0o644)
    (root/MARKER).write_text('native-experiment-v1\n');(root/MARKER).chmod(0o644)
    for name,digest in meta['files'].items():require(sha(root/name)==digest,'staged file changed '+name)


def verify_manifest(manifest,project=None):
    marked=manifest.get('gpu_system_heap_owner')
    launcher=manifest.get('launcher_inputs',{})
    rows=manifest.get('files',[])
    if marked is None:
        require(launcher.get('gpu_system_heap_owner') is None and not any(
            row.get('path') in (MODULE,MARKER) or row.get('path','').startswith(LICENSE_ROOT+'/') for row in rows),
            'unmarked allocator metadata')
        return False
    require(marked==descriptor(project),'stale/unreviewed allocator descriptor')
    from mali_inputs import PROFILE as MALI_PROFILE, PROJECT as MALI_PROJECT
    pin=json.loads((Path(project or MALI_PROJECT)/'licenses/mali/source.json').read_bytes())
    report=manifest.get('mali_redistribution')
    driver_source=report.get('source') if isinstance(report,dict) else None
    development=(manifest.get('mali_driver_profile')==MALI_PROFILE and
        launcher.get('mali_driver_profile')==MALI_PROFILE and
        driver_source==pin and pin.get('profile')==MALI_PROFILE and
        manifest.get('mali_driver_experiment') is None)
    legacy=(manifest.get('mali_driver_experiment')=='g29p1-gles-browser-experiment-v1' and
        manifest.get('mali_driver_profile') is None and launcher.get('mali_driver_profile') is None)
    require((development or legacy) and
        manifest.get('distribution_variant')=='gpu-private' and manifest.get('engine')=='pen_browser' and
        manifest.get('gpu_kernel_policy')=='stock-owned-development-v1' and manifest.get('gpu_owner_protocol')=='native-v1' and
        manifest.get('platform',{}).get('available')=='cooperative' and
        manifest.get('launcher')=='native_supervisor' and manifest.get('release_accepted') is False and
        not any(manifest.get(key) for key in ('diagnostic_gpu_owner','browser_pm_diagnostic','generated_code_cache_trial')),
        'allocator outside isolated g29 stock ownership')
    require(launcher.get('gpu_system_heap_owner')==marked,'launcher allocator mismatch')
    for section in ('helper_inputs','launcher_inputs'):
        require(all(manifest.get(section,{}).get(name)==digest for name,digest in marked['sources'].items()),
            'incomplete allocator source binding in '+section)
    require({r.get('path') for r in rows if r.get('path','').startswith(LICENSE_ROOT+'/')}==
        {name for name in marked['files'] if name.startswith(LICENSE_ROOT+'/')},'unexpected allocator source payload')
    for name,digest in marked['files'].items():
        matches=[r for r in manifest.get('files',[]) if r.get('path')==name]
        require(len(matches)==1 and matches[0].get('sha256')==digest and type(matches[0].get('bytes')) is int and
            matches[0]['bytes']>0,'missing allocator payload '+name)
    return True


def verify_runtime(root,manifest):
    root=Path(root)
    present=verify_manifest(manifest)
    from legacy_heap_inputs import verify_runtime as verify_legacy
    legacy_modules=verify_legacy(root,manifest)
    if not present:
        require(not any((root/name).exists() or (root/name).is_symlink() for name in (MARKER,MODULE,LICENSE_ROOT)),
            'unmarked allocator payload')
        return legacy_modules
    for name,digest in manifest['gpu_system_heap_owner']['files'].items():
        path=regular(root/name);info=path.stat()
        rows=[r for r in manifest['files'] if r.get('path')==name]
        require(not info.st_mode&0o022 and sha(path)==digest and rows[0]['bytes']==info.st_size,
            'unsafe/changed allocator payload '+name)
    require(not any(p.is_symlink() for p in (root/LICENSE_ROOT).rglob('*')),'linked allocator source entry')
    require({p.relative_to(root).as_posix() for p in (root/LICENSE_ROOT).rglob('*') if not p.is_dir()}==
        {name for name in manifest['gpu_system_heap_owner']['files'] if name.startswith(LICENSE_ROOT+'/')},
        'unexpected allocator source file')
    return {MODULE}|legacy_modules
