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
"""Verify real runtime ELFs and declared firmware dependencies, not SDK stubs."""
import argparse
import hashlib
import json
from build_paths import isolated_path, verify_loader_path, verify_provenance
import subprocess
from pathlib import Path

from elftools.elf.elffile import ELFFile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('runtime', type=Path)
parser.add_argument('--read-only', action='store_true', help='Validate without changing the runtime report')
parser.add_argument('--diagnostic-gpu', action='store_true', help='Explicit separate fault-cohort verification; never inferred from the manifest')
parser.add_argument('--mali-experiment', action='store_true', help='Explicit fixed g29 experiment; never normal admission')
args = parser.parse_args()
runtime = isolated_path(args.runtime)
manifest = json.loads((runtime / 'runtime-manifest.json').read_text())
from media_inputs import verify_runtime_media
from memory_policy_payload import check_inventory as verify_memory_policy
from runtime_policy import verify_distribution
from encoder_inputs import runtime_encoder_library
import runtime_assets
verify_provenance(manifest)
if manifest.get('engine') == 'pen_browser' and not manifest.get('engine_notices'):
    raise ValueError('Missing Pen Browser linked notices')
variant = verify_distribution(runtime,manifest,diagnostic_gpu=args.diagnostic_gpu,mali_experiment=args.mali_experiment)
runtime_assets.verify_runtime(runtime, manifest)
verify_runtime_media(manifest)
verify_memory_policy(manifest)
from weston_supervised import verify_runtime as verify_supervised_weston
verify_supervised_weston(runtime,manifest)
encoder_library=runtime_encoder_library(manifest,current=not args.read_only)
if manifest.get('mpp_backend') == 'direct':
    from mpp_license import REVIEW, verify_notices
    direct = manifest['direct_mpp_inputs']
    if not args.read_only or REVIEW in direct['inputs']['sources']:
        verify_notices(direct['files'])
        if encoder_library:
            verify_notices(manifest['mpp_encoder_inputs']['files'])
        prefix = 'share/licenses/direct-mpp/'
        verify_notices({'licenses/'+row['path'][len(prefix):]: row['sha256']
                        for row in manifest['files'] if row['path'].startswith(prefix)})
limits = {'GLIBC_': (2, 36), 'GLIBCXX_': (3, 4, 29), 'CXXABI_': (1, 3, 13)}
if 'firmware_abi' in manifest:
    profile = manifest['firmware_abi']
    floor=profile.get('minimum_glibc')
    if (floor not in ('2.29','2.31') or profile.get('architecture')!='aarch64' or
            profile.get('test_kind')!='version-nodes-and-symbols' or
            (floor=='2.29' and not manifest.get('glibc229_libraries'))):
        raise ValueError('Unknown firmware ABI profile')
    limits['GLIBC_'] = tuple(map(int,floor.split('.')))
firmware = {'libc.so.6', 'libm.so.6', 'libpthread.so.0', 'libdl.so.2', 'librt.so.1',
            'libresolv.so.2', 'ld-linux-aarch64.so.1', 'libstdc++.so.6'}
entries = {}
for entry in manifest['files']:
    relative = Path(entry['path'])
    assert not relative.is_absolute() and '..' not in relative.parts
    path = runtime / relative
    if path != isolated_path(path):
        raise ValueError(f'Linked runtime member: {relative}')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert digest == entry['sha256'] and path.stat().st_size == entry['bytes'], path
    assert path.suffix not in ('.a', '.la', '.pc', '.h'), f'Development file in runtime: {path}'
    with path.open('rb') as stream:
        magic = stream.read(4)
    if magic != b'\x7fELF':
        continue
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        assert elf['e_machine'] == 'EM_AARCH64', path
        code_sections = {'.text'}
        if relative.parts[:2] == ('gpu', 'modules') and path.suffix == '.ko':
            assert elf['e_type'] == 'ET_REL', path
            code_sections.update({'.text.unlikely', '.init.text', '.exit.text'})
        else:
            assert elf['e_type'] in ('ET_DYN','ET_EXEC'), f'Non-runtime ELF type: {path}'
        assert any(section.name in code_sections and section['sh_size']
                   for section in elf.iter_sections()), f'No code section / possible SDK stub: {path}'
        requirements = []
        version_section = elf.get_section_by_name('.gnu.version_r')
        if version_section:
            for _, auxiliaries in version_section.iter_versions():
                for auxiliary in auxiliaries:
                    name = auxiliary.name
                    requirements.append(name)
                    for prefix, ceiling in limits.items():
                        tail = name.removeprefix(prefix)
                        if name.startswith(prefix) and all(p.isdecimal() for p in tail.split('.')):
                            assert tuple(map(int, tail.split('.'))) <= ceiling, (path, name)
        dynamic = elf.get_section_by_name('.dynamic')
        needed = [tag.needed for tag in dynamic.iter_tags('DT_NEEDED')] if dynamic else []
        for name in needed:
            verify_loader_path(relative.as_posix(), 'DT_NEEDED', name)
        if dynamic:
            for kind in ('DT_RPATH', 'DT_RUNPATH'):
                for tag in dynamic.iter_tags(kind):
                    verify_loader_path(relative.as_posix(), kind, tag.rpath if kind == 'DT_RPATH' else tag.runpath)
        segments = list(elf.iter_segments(type='PT_LOAD'))
        pages = [size for size in (4096, 16384, 65536) if segments and all(
            segment['p_offset'] % size == segment['p_vaddr'] % size and
            segment['p_filesz'] <= segment['p_memsz'] and
            segment['p_offset'] + segment['p_filesz'] <= entry['bytes'] for segment in segments)]
        if relative.parts[:3] == ('gpu', 'mali', 'lib') and 4096 not in pages:
            raise ValueError(f'GPU library cannot be mapped on 4 KiB systems: {relative}')
        for segment in elf.iter_segments(type='PT_INTERP'):
            verify_loader_path(relative.as_posix(), 'PT_INTERP', segment.get_interp_name())
        sonames = [tag.soname for tag in dynamic.iter_tags('DT_SONAME')] if dynamic else []
        if relative.name.startswith('libpen_mpp_encoder.so'):
            assert encoder_library and relative.as_posix()=='lib/'+encoder_library and sonames==[encoder_library], 'Encoder SONAME mismatch'
        if variant=='cpu-clean':
            assert not any('mali' in name.lower() for name in needed+sonames), 'CPU runtime links Mali: '+str(relative)
            mpp_names=[name for name in needed+sonames if 'rockchip_mpp' in name.lower() or 'pen_mpp' in name.lower()]
            if mpp_names:
                allowed_mpp={'lib/libpen_mpp.so.1','lib/librockchip_mpp.so.1'}
                if encoder_library:allowed_mpp.add('lib/'+encoder_library)
                assert manifest.get('mpp_backend')=='direct' and relative.as_posix() in allowed_mpp, 'CPU runtime links undeclared MPP: '+str(relative)
    entries[relative.as_posix()] = {'needed': needed, 'compatible_load_pages': pages,
                                       'versions': sorted(set(requirements))}

profiles = ('cpu',) if variant=='cpu-clean' else ('cpu','gpu')
for profile in profiles:
    search = [runtime, runtime / 'lib']
    if profile == 'gpu':
        search.insert(1, runtime / 'gpu/mali/lib')
    for relative, info in entries.items():
        if profile == 'cpu' and (relative.startswith('gpu/') or relative == 'libexec/pen-gpu-probe'):
            continue
        for name in info['needed']:
            assert name in firmware or any((p / name).is_file() for p in search), (profile, relative, name)
engine = manifest.get('engine', 'content_shell')
assert engine in ('content_shell', 'pen_browser')
assert sum(Path(name).name in ('content_shell', 'pen_browser') for name in entries) == 1
assert engine in entries
if 'browser_pm_diagnostic' in manifest:
    assert 'libexec/pm-device-test' in entries, 'Browser PM requires a verified helper ELF'
if engine == 'pen_browser':
    assert manifest['embedder_inputs'] and manifest['production_dependencies']
    from verify_embedder_deps import check
    check(manifest['production_dependencies']['dependencies'])
    assert not (runtime / 'content_shell.pak').exists()
assert not list(runtime.rglob('*WPEWebKit*.so*'))
if engine == 'pen_browser':
    assert manifest.get('launcher') == 'native_supervisor', 'Pen Browser requires the native supervisor'
    if 'session_policy' in manifest:
        assert manifest['session_policy'] == 'lifetime-v1' and (runtime/'session-policy').read_text() == 'lifetime-v1\n', 'Invalid native session policy'
    if 'session-swap' in manifest.get('launcher_inputs', {}):
        assert (runtime/'session-swap-policy').read_text() == 'private-1g-v1\n', 'Invalid private session swap policy'
    assert {'browser-supervisor', 'libexec/browser-spawn', 'libexec/pen-launch-diag', 'pen-update-verify'} <= set(entries), \
        'Native supervisor, spawn helper and host diagnostics ELFs are required'
    if 'chromium/runtime/pen-orientation-sensor.c' in manifest.get('helper_inputs', {}):
        assert 'pen-orientation-sensor' in entries, 'Missing source-bound orientation sensor guard'
    assert not (runtime / 'run.sh').exists(), 'Native MiniApp runtime must not use run.sh'
    assert not any((runtime / 'runtime' / name).exists() for name in
                   ('watch-session.sh', 'keep-screen.sh', 'cooperative-output.sh')), \
        'Diagnostic shell lifecycle helpers must not enter the native runtime'
else:
    subprocess.run(['sh', '-n', str(runtime / 'run.sh')], check=True)
    assert not any(p in (runtime / 'run.sh').read_text()
                   for p in ('/userdisk/mesa', '/userdisk/wpe', '/opt/wpe', 'chroot'))
result = {'runtime': str(runtime), 'verified_elfs': len(entries), 'profiles': list(profiles), 'distribution_variant':variant,
          'declared_firmware_libraries': sorted(firmware), 'elfs': entries,
          'limits': ['Static dependency closure only; plugins and actual drivers require device tests.',
                     'Firmware ALSA hardware plugin is intentionally not redistributed.',
                     'Not a sandbox/security or public redistribution acceptance.']}
if 'content_identity' in manifest:
    from runtime_cache import verify_identity
    verify_identity(runtime, manifest)
elif not args.read_only:
    (runtime / 'elf-verification.json').write_text(json.dumps(result, indent=2))
print(json.dumps({k: v for k, v in result.items() if k != 'elfs'}, indent=2))
