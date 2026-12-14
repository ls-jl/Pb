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
"""Bind the separately qualified 4.19 allocator to normal native ownership."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import stat
import tarfile

from system_heap_inputs import SHARED_HEADERS, verify_host_audit

PROJECT = Path(__file__).resolve().parents[1]
PROFILE = 'native-system-heap-legacy419-v1'
MODULE = 'gpu/modules/4.19.161/pen_system_heap419.ko'
MARKER = 'gpu-system-heap-legacy419'
MARKER_BYTES = b'legacy419-owner-v1\n'
LICENSE_ROOT = 'share/licenses/pen-system-heap419'
SOURCE_ROOT = 'chromium/kernel-experiments/dma-heap/'
COMPILED_NAMES = ('legacy419/Makefile', 'legacy419/pen_system_heap419.c',
                  'legacy419/pen_dma_heap_uapi.h') + SHARED_HEADERS
SOURCE_NAMES = COMPILED_NAMES + ('legacy419/source-abi.patch', 'legacy419/README.md',
                                'UPSTREAM_NOTICE.txt')
CONFIG_SHA = 'f415544e98f4710e1f47a76dfc20b97febbf1eec8e0abb3585dad4c2e54e194a'
KERNEL = dict(repository='https://github.com/rockchip-linux/kernel',
              revision='076b562457a3a81131ae780ad8b8bf95c568af4c',
              snapshot_sha256='2c145b92f4ffa3050f0801c4534757d4e680dac0955c29ccc94d381b57a31e51',
              configuration='reference-config-checked-against-live-ABI-not-original-firmware-config')
LICENSES = {
    'COPYING': 'ee5808b032a67f587d3541099d46de34f5bec8cd5976114ba07f1299ee6001ff',
    'GPL-2.0': 'f6b78c087c3ebdf0f3c13415070dd480a3f35d8fc76f3d02180a407c1c812f79',
    'Linux-syscall-note': '8e378ab93586eb55135d3bc119cce787f7324f48394777d00c34fa3d0be3303f',
}

def require(value, reason):
    if not value:
        raise ValueError('Legacy system heap: ' + reason)

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def regular(path):
    path = Path(path).absolute()
    require(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode),
            'linked/nonregular input ' + str(path))
    return path

def pins(project=None):
    body = (Path(project or PROJECT) / 'chromium/runtime/pen-system-heap419-profile.h').read_text()
    result = {}
    for name, field in (('Sha', 'sha256'), ('Note', 'note_sha256'), ('ReceiptSha', 'receipt_sha256'),
                        ('AuditSha', 'audit_sha256')):
        values = re.findall(r'kSystemHeap419' + name + r'\[\]="([a-f0-9]{64})";', body)
        require(len(values) == 1, 'missing/ambiguous pin ' + name)
        result[field] = values[0]
    return result

def source_inputs(project=None):
    project = Path(project or PROJECT)
    from system_heap_inputs import source_inputs as base_sources
    names = {SOURCE_ROOT + name for name in SOURCE_NAMES} | {'chromium/legacy_heap_inputs.py'}
    names.add('chromium/scripts/build_legacy_heap.py')
    return {**base_sources(project), **{name: sha(project / name) for name in sorted(names)}}

def source_archive(project=None):
    project = Path(project or PROJECT)
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name in SOURCE_NAMES:
            data = (project / (SOURCE_ROOT + name)).read_bytes()
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(data), 0o644
            archive.addfile(entry, io.BytesIO(data))
    return gzip.compress(output.getvalue(), mtime=0)

def kernel_reference():
    return (json.dumps(KERNEL, indent=2, sort_keys=True) + '\n').encode()

def descriptor(project=None):
    project = Path(project or PROJECT)
    pin = pins(project)
    files = {MODULE: pin['sha256'], MARKER: hashlib.sha256(MARKER_BYTES).hexdigest(),
             LICENSE_ROOT + '/BUILD-RECEIPT.json': pin['receipt_sha256'],
             LICENSE_ROOT + '/reference.config': CONFIG_SHA,
             LICENSE_ROOT + '/KERNEL-SOURCE.json': hashlib.sha256(kernel_reference()).hexdigest(),
             LICENSE_ROOT + '/SOURCE.tar.gz': hashlib.sha256(source_archive(project)).hexdigest(),
             **{LICENSE_ROOT + '/' + name: digest for name, digest in LICENSES.items()}}
    return dict(kind=PROFILE, normal_package_allowed=True, public_release_accepted=False,
                target=dict(kernel='4.19.161', machine='aarch64', page_size=4096,
                            compatibility='arm64-4.19.161-cached-dmabuf-v1'),
                module_note_sha256=pin['note_sha256'], kernel_source=dict(KERNEL),
                host_audit_sha256=pin['audit_sha256'],
                sources=source_inputs(project), files=files)

def candidate(build):
    build = Path(build).absolute()
    pin = pins()
    receipt = regular(build / 'receipt.json')
    require(sha(receipt) == pin['receipt_sha256'], 'unreviewed compile receipt')
    record = json.loads(receipt.read_bytes())
    module = regular(build / 'module/pen_system_heap419.ko')
    require(record['kind'] == 'cherry-legacy419-cached-heap-development' and
            record['module_sha256'] == sha(module) == pin['sha256'] and
            record['source_revision'] == KERNEL['revision'] and
            record['source_archive_sha256'] == KERNEL['snapshot_sha256'] and
            record['module_metadata_rewritten'] is False and record['firmware_written'] is False,
            'compile cohort changed')
    require(record['outcome'] == 'compiled-not-load-approved' and
            record['loading_allowed'] is False and record['automatic_loading_enabled'] is False and
            record['normal_package_enabled'] is False and record['no_kernel_image_built'] is True and
            record['generated_config_sha256'] == record['reference_config_sha256'] == CONFIG_SHA and
            record['missing_exports'] == [], 'invalid legacy compile outcome')
    require(record['builder_sha256'] == sha(PROJECT/'chromium/scripts/build_legacy_heap.py') and
            record['common_builder_sha256'] == sha(PROJECT/'chromium/scripts/build_system_heap.py'),
            'stale legacy builder')
    compiled = record['preferred_source_inventory']
    require(compiled == {SOURCE_ROOT + n: sha(PROJECT / (SOURCE_ROOT + n)) for n in SOURCE_NAMES},
            'stale compiled module source or delivery inventory')
    verify_host_audit(build, record, pin, legacy=True)
    require(record['source_patch_sha256'] == sha(PROJECT / (SOURCE_ROOT + 'legacy419/source-abi.patch')),
            'changed kernel ABI patch')
    require(sha(regular(build / 'reference.config')) == CONFIG_SHA, 'changed reference config')
    from elftools.elf.elffile import ELFFile
    with module.open('rb') as stream:
        elf = ELFFile(stream)
        info = elf.get_section_by_name('.modinfo')
        note = elf.get_section_by_name('.note.gnu.build-id')
        scaffold = elf.get_section_by_name('.gnu.linkonce.this_module')
        require(elf['e_machine'] == 'EM_AARCH64' and elf['e_type'] == 'ET_REL' and
                elf.little_endian and info and note and scaffold and scaffold['sh_size'] == 896 and
                b'vermagic=4.19.161 SMP mod_unload aarch64' in info.data().split(b'\0') and
                b'license=GPL v2' in info.data().split(b'\0') and
                hashlib.sha256(note.data()).hexdigest() == pin['note_sha256'] and
                elf.get_section_by_name('__versions') is None, 'module ABI/identity changed')
    for name, digest in LICENSES.items():
        require(sha(regular(build / name)) == digest, 'changed upstream license ' + name)
    return dict(build=str(build), descriptor=descriptor())

def verify_assembly(args):
    if getattr(args, 'native_system_heap419', None) is None:
        return
    require(getattr(args, 'native_system_heap', None) is not None and
            args.variant == 'gpu-private' and args.engine == 'pen_browser' and
            args.platform == 'cooperative' and not getattr(args, 'mali_experiment', False) and
            not args.diagnostic_gpu_owner and not args.browser_pm_diagnostic,
            'requires cooperative development g29 and normal native heap ownership')

def stage(root, inputs):
    require(candidate(inputs['build']) == inputs, 'inputs changed before staging')
    root, build = Path(root), Path(inputs['build'])
    payload = {MODULE: build / 'module/pen_system_heap419.ko',
               LICENSE_ROOT + '/BUILD-RECEIPT.json': build / 'receipt.json',
               LICENSE_ROOT + '/reference.config': build / 'reference.config',
               **{LICENSE_ROOT + '/' + name: build / name for name in LICENSES}}
    generated = {MARKER: MARKER_BYTES, LICENSE_ROOT + '/SOURCE.tar.gz': source_archive(),
                 LICENSE_ROOT + '/KERNEL-SOURCE.json': kernel_reference()}
    for name in payload.keys() | generated.keys():
        out = root / name
        require(not out.exists() and not out.is_symlink(), 'existing staged input ' + name)
        out.parent.mkdir(parents=True, exist_ok=True)
        if name in payload:
            shutil.copyfile(payload[name], out)
        else:
            out.write_bytes(generated[name])
        out.chmod(0o644)
    for name, digest in inputs['descriptor']['files'].items():
        require(sha(root / name) == digest, 'staged file changed ' + name)

def verify_manifest(manifest, project=None):
    meta = manifest.get('gpu_system_heap_legacy419')
    rows = manifest.get('files', [])
    launcher = manifest.get('launcher_inputs', {})
    if meta is None:
        require(launcher.get('gpu_system_heap_legacy419') is None and not any(
            row.get('path') in (MODULE, MARKER) or row.get('path', '').startswith(LICENSE_ROOT + '/')
            for row in rows), 'unmarked legacy payload')
        return False
    require(meta == descriptor(project), 'stale legacy descriptor')
    from system_heap_inputs import verify_manifest as verify_base
    require(verify_base(manifest, project), 'missing native base heap admission')
    require(manifest.get('mali_driver_experiment') is None and
            manifest.get('mali_driver_profile') == 'g29p1-gles-dev-v1' and
            launcher.get('gpu_system_heap_legacy419') == meta, 'wrong ownership/driver')
    for section in ('helper_inputs', 'launcher_inputs'):
        require(all(manifest.get(section, {}).get(name) == digest for name, digest in meta['sources'].items()),
                'missing legacy source binding in ' + section)
    listed = {row.get('path') for row in rows if row.get('path', '').startswith(LICENSE_ROOT + '/')}
    require(listed == {name for name in meta['files'] if name.startswith(LICENSE_ROOT + '/')},
            'unexpected legacy source payload')
    for name, digest in meta['files'].items():
        matches = [row for row in rows if row.get('path') == name]
        require(len(matches) == 1 and matches[0].get('sha256') == digest and
                type(matches[0].get('bytes')) is int and matches[0]['bytes'] > 0,
                'missing legacy payload ' + name)
    return True

def verify_runtime(root, manifest):
    root = Path(root)
    if not verify_manifest(manifest):
        require(not any((root / name).exists() or (root / name).is_symlink()
                        for name in (MODULE, MARKER, LICENSE_ROOT)), 'unmarked legacy runtime')
        return set()
    meta = manifest['gpu_system_heap_legacy419']
    for name, digest in meta['files'].items():
        path = regular(root / name)
        row = next(row for row in manifest['files'] if row['path'] == name)
        require(not path.stat().st_mode & 0o022 and sha(path) == digest and
                path.stat().st_size == row['bytes'], 'unsafe/changed legacy input ' + name)
    require(not any(p.is_symlink() for p in (root / LICENSE_ROOT).rglob('*')),
            'linked legacy license input')
    require({p.relative_to(root).as_posix() for p in (root / LICENSE_ROOT).rglob('*') if not p.is_dir()} ==
            {name for name in meta['files'] if name.startswith(LICENSE_ROOT + '/')},
            'unexpected legacy license file')
    return {MODULE}
