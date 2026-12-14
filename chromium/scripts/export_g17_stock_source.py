#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 构建编排和产物核对，不含 SDK、上游源片段、驱动、ABI 常量及许可文本。
# Only Pb build orchestration and output checks, excluding SDK, upstream fragments, drivers, ABI constants and license texts.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Export matching stock-GPU sources; never build, load, install or approve KOs.

Build/link controllers bind this checkout via policy.PROJECT. Export requires
fresh receipts from that same checkout, not relocated historical receipts.
An existing sealed kit can still be verified without re-exporting it. A new
export changes source pins and grants no existing cohort's hardware acceptance.

For a new normal cohort, use this checkout's compile_g17_candidate.py for
g17-reset-refs and supply-bridge (platform/thermal/devfreq helpers), then its
link_g17_stock_module.py and this export command, all with new output directories.
Keep --jobs 6 and the separately prepared pinned kernel/toolchain/stock evidence;
see chromium/source-delivery/G17_STOCK_SOURCE.md for the required flags.
--unpackaged-modules records source correspondence, not runtime admission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
import compile_g17_candidate as policy
import export_g17_source_companion as text_export
import package_g17_source_bundle as bundle

KIND = 'stock-gpu-matching-source-kit-v1'
TARGET = 'g17-counter-ack'
KINDS = {TARGET: KIND, 'g17-reset-refs': 'stock-gpu-matching-source-kit-v2',
         'g17-reset-fault': 'stock-gpu-diagnostic-source-kit-v3'}
RESET_TARGETS = ('g17-reset-refs','g17-reset-fault')
SCRIPTS = ('export_g17_stock_source.py', 'compile_g17_candidate.py',
    'export_g17_source_companion.py', 'package_g17_source_bundle.py',
    'build_g17_kernel_candidate.py', 'link_g17_stock_module.py',
    'compare_g17_objects.py', 'inspect_gpu_module.py',
    'inspect_stock_kernel_exports.py', 'inspect_stock_platform_abi.py',
    'verify_g17_mmio_object.py', 'verify_g17_retirement.py', 'verify_g17_fault.py')
TEMPLATE = 'chromium/source-delivery/G17_STOCK_SOURCE.md'
FALSE_GATES = ('binary_release_accepted', 'rebuild_accepted', 'hardware_accepted',
    'fault_recovery_accepted', 'whole_stock_abi_accepted', 'public_delivery_accepted')


def require(value, message):
    if not value:
        raise ValueError(message)


def relative(name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and path.parts
        and str(path) == name, 'Noncanonical relative source path')
    return Path(name)


def check_bound_files(root, bindings):
    root = root.resolve(strict=True)
    for name, digest in bindings.items():
        path = root / relative(name)
        require(stat.S_ISREG(path.lstat().st_mode), 'Source must be a regular file: '+name)
        require(path.resolve(strict=True).is_relative_to(root), 'Source resolves outside its bound root: '+name)
        require(policy.sha(path) == digest, 'Changed bound input: '+name)


def validate_headers(native, helper, linked):
    target = native.get('inputs', {}).get('target')
    require(target in KINDS, 'Unreviewed stock source target')
    for row in (native, helper):
        require(all(row.get(key) is True for key in
            ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged')),
            'Incomplete original source/toolchain postchecks')
        inputs = row.get('inputs', {})
        require(inputs.get('revision') == policy.REVISION and inputs.get('compiler_profile') == 'gcc103'
            and inputs.get('unpatched') is False, 'Wrong source/compiler target')
    require(native.get('kind') == target+'-source-compile-only'
        and native.get('outcome') == 'compiled-relocatable-only'
        and native['inputs'].get('target') == target
        and native['inputs'].get('historical_config') is False, 'Not the stock native aggregate')
    require(helper.get('kind') == 'reference-linked-helper-candidate'
        and helper.get('outcome') == 'linked-helper-candidate'
        and helper.get('thermal_helper_compiled') is True
        and helper['inputs'].get('target') == 'supply-bridge'
        and helper['inputs'].get('historical_config') is True
        and helper['inputs'].get('platform_helper') is True
        and all(helper['inputs'].get(key) is False for key in
            ('readonly_probe', 'pmu_probe', 'bootstrap_probe')), 'Not the paired production helper source')
    require(linked.get('kind') == 'stock-target-reference-linked-mali'
        and linked.get('outcome') == 'linked-stock-target-candidate'
        and linked.get('crc_or_vermagic_rewritten') is False
        and all(linked.get(key) is True for key in ('inputs_unchanged', 'original_kernel_unchanged',
            'vendor_source_unchanged', 'toolchain_unchanged', 'module_scaffold_matches',
            'all_native_functions_and_direct_relocations_match')), 'Not the unchanged stock-target link')
    if target in RESET_TARGETS:
        require(native.get('reset_owned_reference_return_and_separate_retirement_wait_compiled') is True
            and native.get('devfreq_lifecycle_and_reset_coordinator_compiled') is True,
            'Native reset ownership source is incomplete')
        require(helper.get('devfreq_helper_compiled') is True
            and helper['inputs'].get('devfreq_helper') is True, 'Missing independent devfreq helper')
        proof = linked.get('reset_reference_proof')
        require(linked.get('native_target') == target and isinstance(proof,dict)
            and proof.get('kind') == ('diagnostic-init-failure-retirement-v1' if target=='g17-reset-fault' else 'reset-owned-reference-retirement-v1')
            and proof.get('driver_loading_allowed') is False and proof.get('hardware_accepted') is False,
            'Missing matching reset ownership native proof')
    if target=='g17-reset-fault':
        require(native.get('diagnostic_init_failure_compiled') is True
            and native.get('diagnostic_only_not_production_profile') is True
            and native.get('fault_hardware_accepted') is False
            and linked.get('diagnostic_only') is True, 'Missing diagnostic-only binding')
    else:
        require(linked.get('diagnostic_only',False) is False, 'Diagnostic link cannot be production source')
    return target


def render_readme(template, target):
    require(target in KINDS, 'Unreviewed README rebuild target')
    require(template.count('@NATIVE_TARGET@') == 1 and template.count('@DEVFREQ_HELPER_FLAG@') == 1,
        'Unexpected source README argument slots')
    require(template.count('@DIAGNOSTIC_LINK_FLAG@') in (0,1)
        and (target!='g17-reset-fault' or template.count('@DIAGNOSTIC_LINK_FLAG@')==1),
        'Diagnostic README needs its explicit link opt-in')
    return template.replace('@NATIVE_TARGET@',target).replace('@DEVFREQ_HELPER_FLAG@',
        '--devfreq-helper ' if target in RESET_TARGETS else '').replace('@DIAGNOSTIC_LINK_FLAG@',
        '--diagnostic-fault ' if target=='g17-reset-fault' else '')


def notice(original, candidate):
    text_export.check_text(candidate)
    if original is None:
        require(b'SPDX-License-Identifier: GPL-2.0-only' in candidate.splitlines()[0],
            'New kernel source needs its explicit GPL grant')
        return dict(original_notice_preserved=True, new_file=True, exception_extended=False)
    # Preserve the original leading notice, including any conflicting SPDX lines.
    # This records bytes, not a new interpretation or extension of a license.
    end = original.find(b'*/')
    prefix = original[:end+2] if end >= 0 else original.splitlines(keepends=True)[0]
    require(candidate.startswith(prefix), 'Original source notice changed')
    return dict(original_notice_preserved=True, new_file=False, exception_extended=False,
        original_notice_sha256=hashlib.sha256(prefix).hexdigest())


def verify_reference(path):
    env = bundle.git_environment()
    env['GIT_NO_LAZY_FETCH'] = '1'
    def git(*args):
        return subprocess.check_output(['git', '-C', str(path), *args], env=env, text=True).strip()
    require(git('rev-parse', 'HEAD') == policy.REVISION and git('rev-parse', 'HEAD^{tree}') == text_export.TREE
        and git('rev-list', '--count', 'HEAD') == '1', 'Not the complete pinned single-commit snapshot')
    require(not (path/'objects/info/alternates').exists() and not (path/'hooks').exists(),
        'Source snapshot depends on external objects/hooks')
    require(all(row.startswith('core.') for row in git('config', '--list').splitlines()),
        'Source snapshot has unexpected Git configuration')
    subprocess.run(['git', '-C', str(path), 'fsck', '--full', '--strict'], env=env,
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)


def verify(root):
    root = root.resolve(strict=True)
    manifest = json.loads((root/'SOURCE-MANIFEST.json').read_text())
    require(manifest.get('kind') in KINDS.values() and all(manifest.get(key) is False for key in FALSE_GATES),
        'Source kit is not binary/hardware/rebuild/public approval')
    inventory = bundle.tree_inventory(root)
    inventory.pop('SOURCE-MANIFEST.json')
    require(inventory == manifest['payload'], 'Source payload hash/mode mismatch')
    target = manifest.get('target')
    require(target in KINDS and manifest.get('kind') == KINDS[target]
        and manifest.get('patch_order') == list(policy.TARGET_PATCHES[target]),
        'Wrong stock source target/patch order')
    if target in RESET_TARGETS:
        require(manifest.get('reset_reference_retirement_included') is True
            and manifest.get('helper_devfreq_owner') is True, 'Incomplete reset source cohort')
        require(manifest.get('runtime_module_binding') in ('verified-runtime-files','unpackaged-modules'),
            'Unknown module packaging scope')
        require((root/'README.md').read_text() == render_readme((root/TEMPLATE).read_text(),target),
            'README rebuild arguments do not match the source cohort')
    if target=='g17-reset-fault':
        require(manifest.get('diagnostic_only') is True and manifest.get('runtime_module_binding')=='unpackaged-modules',
            'Diagnostic source is not production/runtime approval')
    hashes = manifest.get('module_hashes', {})
    require(set(hashes) == {'bifrost_kbase.ko', 'pen_gpu_power.ko', 'pen_gpu_platform.ko'}
        and all(isinstance(value,str) and len(value)==64 and set(value)<=set('0123456789abcdef')
            for value in hashes.values()), 'Incomplete module binding')
    for name, row in inventory.items():
        relative(name)
        require(row['kind'] in ('file', 'directory'), 'Link/special source payload')
        if row['kind'] == 'file' and not name.startswith('reference.git/'):
            text_export.check_text((root/name).read_bytes())
    verify_reference(root/'reference.git')
    require(policy.sha(root/'config/original.config') == policy.CONFIG_SHA,
        'Original config does not match the target')
    require(manifest['upstream'] == dict(revision=policy.REVISION, tree=text_export.TREE),
        'Wrong source identity')
    return dict(verified=True, kind=manifest['kind'], diagnostic_only=target=='g17-reset-fault',
        files=sum(v['kind']=='file' for v in inventory.values()),
        module_hashes=manifest['module_hashes'], binary_release_accepted=False,
        rebuild_accepted=False, public_delivery_accepted=False)


def check_project_link_sources(linked, target):
    # Unlike sealed-kit admission, export must not remap historical receipt keys.
    link_sources = ('chromium/driver-module/Kbuild', 'chromium/scripts/link_g17_stock_module.py',
        'chromium/scripts/compile_g17_candidate.py')
    if target in RESET_TARGETS:
        link_sources += tuple('chromium/scripts/'+n for n in ('verify_g17_retirement.py',
            'verify_g17_mmio_object.py','inspect_gpu_module.py','compare_g17_objects.py'))
    if target=='g17-reset-fault':
        link_sources += ('chromium/scripts/verify_g17_fault.py',)
    bindings = {name:linked['inputs_sha256'].get(str((policy.PROJECT/name).resolve()))
        for name in link_sources}
    require(all(digest is not None for digest in bindings.values()),
        'Stock link lacks current-project source bindings; rebuild native/helper/link from this checkout '
        'and export a new cohort for requalification; never rewrite historical receipts')
    check_bound_files(policy.PROJECT, bindings)


def validate_builds(source, native_root, helper_root, link_root, runtime):
    native, helper, linked = [json.loads((root/'receipt.json').read_text())
        for root in (native_root, helper_root, link_root)]
    target = validate_headers(native, helper, linked)
    check_project_link_sources(linked, target)
    for root, row in ((native_root, native), (helper_root, helper)):
        require(Path(row['output']).resolve() == root and Path(row['source_root']).resolve() == source,
            'Build receipt points to another source/output')
        require(row['inputs']['controller_sha256'] == policy.sha(Path(policy.__file__)),
            'Original compile controller changed')
        require(policy.sha(root/'kernel-out/.config') == row['generated_config_sha256'], 'Changed generated config')
        require(policy.sha(root/'compile.log') == row['log_sha256'], 'Changed build transcript')
        check_bound_files(root, row['commands'])
    require(native['inputs']['gcc_tree']['archive_sha256'] == policy.GCC_ARCHIVE_SHA
        and helper['inputs']['gcc_tree']['archive_sha256'] == policy.GCC_ARCHIVE_SHA, 'Wrong target toolchain')
    check_bound_files(source, native['inputs']['bifrost_sources'])
    check_bound_files(policy.PROJECT, helper['inputs']['helper_sources'])
    check_bound_files(policy.PROJECT, native['inputs']['mali_overlays'])
    patches = {name:policy.sha(policy.PROJECT/'chromium/driver-patches'/name)
        for name in policy.TARGET_PATCHES[target]}
    require(list(patches) == list(native['inputs']['patches']) and patches == native['inputs']['patches'],
        'Driver patch order/content changed')
    require(policy.sha(native_root/'module'/policy.BIFROST/'bifrost_kbase.o') == native['object_sha256'],
        'Native aggregate changed')
    require(Path(linked['output']).resolve() == link_root, 'Link output changed')
    check_bound_files(link_root, linked['artifacts'])
    for root in (native_root, helper_root):
        require(linked['inputs_sha256'].get(str((root/'receipt.json').resolve())) == policy.sha(root/'receipt.json'),
            'Link is paired with another build receipt')
    if target in RESET_TARGETS:
        from verify_g17_retirement import verify_reference_pair, verify_reset_object, OBJECT
        from compare_g17_objects import compare
        diagnostic=target=='g17-reset-fault'
        verify_reference_pair(native_root/'receipt.json',helper_root/'receipt.json',diagnostic_fault=diagnostic)
        if diagnostic:
            from verify_g17_fault import verify as verify_fault
            verify_fault(native_root/OBJECT,native['object_sha256'])
        else:
            verify_reset_object(native_root/OBJECT,native['object_sha256'])
        comparison = compare(native_root/OBJECT,link_root/'module/bifrost_kbase.ko')
        require(not any(comparison[k] for k in ('different_names','missing_right','added_right')),
            'Final KO differs from the preferred-source native functions')
    helper_module = helper_root/'module/pen-gpu-supply'
    for name, digest in helper['inputs']['helper_sources'].items():
        check_bound_files(helper_module, {relative(name).name:digest})
    modules = {'bifrost_kbase.ko':linked['artifacts']['module/bifrost_kbase.ko']}
    for name in ('pen_gpu_power.ko', 'pen_gpu_platform.ko'):
        require(policy.sha(helper_module/name) == helper['modules'][name]['sha256'], 'Changed helper KO')
        modules[name] = helper['modules'][name]['sha256']
    if runtime is None:
        require(target in RESET_TARGETS, 'Unpackaged source export needs the complete reset cohort')
    else:
        require(target!='g17-reset-fault','Diagnostic cohort cannot be exported as a browser runtime')
        runtime_manifest = json.loads((runtime/'runtime-manifest.json').read_text())
        declared = {Path(row['path']).name:row for row in runtime_manifest['files'] if row['path'].endswith('.ko')}
        require(set(declared) == set(modules), 'Runtime does not carry the exact three stock modules')
        for name, digest in modules.items():
            require(declared[name]['sha256'] == digest and policy.sha(runtime/relative(declared[name]['path'])) == digest,
                'Runtime module does not match its source receipts: '+name)
    return native, helper, linked, modules


def export(args):
    source, output = args.source_root.resolve(), args.output.resolve()
    roots = [path.resolve() for path in (args.native_build, args.helper_build, args.stock_link)]
    require(not args.output.exists() and not args.output.is_symlink(), 'Output must be new')
    runtime = args.runtime.resolve() if args.runtime else None
    require(output.parent.is_dir() and all(not output.is_relative_to(root) for root in
        (source, policy.PROJECT, *roots, *([runtime] if runtime else []))), 'Output must be outside source/build/runtime')
    require(shutil.disk_usage(output.parent).free >= 8*1024**3, 'Source export needs at least8GiB free')
    env = bundle.git_environment()
    require(subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], env=env, text=True).strip()
        == policy.REVISION and not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain',
            '--untracked-files=no'], env=env, text=True), 'Requires the clean pinned non-Android source')
    require(not (source/'.config').exists() and not (source/'include/config/auto.conf').exists(),
        'Source has generated configuration; never clean it here')
    require(policy.sha(args.config) == policy.CONFIG_SHA, 'Wrong original config')
    native, helper, linked, modules = validate_builds(source, *roots, runtime)
    target = native['inputs']['target']
    reference = Path(helper['inputs']['reference_exports']['path'])
    require(policy.sha(reference) == policy.REFERENCE_SYMVERS_SHA, 'Changed reference export dump')
    files = {policy.PROJECT/'chromium/scripts'/name for name in SCRIPTS}
    files.update(policy.PROJECT/'chromium/driver-patches'/name for name in native['inputs']['patches'])
    files.update(policy.PROJECT/name for name in (*native['inputs']['mali_overlays'], *helper['inputs']['helper_sources']))
    files.update(policy.PROJECT/name for name in ('chromium/driver-module/Kbuild', TEMPLATE, 'LICENSE'))
    frozen = {path:policy.sha(path) for path in files}
    output.mkdir(mode=0o700)
    kit = output/'source-kit';kit.mkdir(mode=0o700)
    result = dict(kind=KINDS[target], outcome='preparing', **{key:False for key in FALSE_GATES})
    try:
        with (output/'export.log').open('x') as log, tempfile.TemporaryDirectory(prefix='stock-source-replay-',dir=output) as temp:
            staged = policy.stage_module_inputs(source, Path(temp)/'module', target)
            for name in native['inputs']['patches']:
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(policy.PROJECT/'chromium/driver-patches'/name)],
                    cwd=Path(temp)/'module', env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=15)
            replayed = {}
            notices = {}
            for path in sorted(staged.rglob('*')):
                if path.is_dir():continue
                require(path.is_file() and not path.is_symlink(), 'Nonregular driver preferred source')
                name = path.relative_to(staged).as_posix()
                compiled = roots[0]/'module'/policy.BIFROST/name
                require(compiled.is_file() and not compiled.is_symlink() and policy.sha(compiled) == policy.sha(path),
                    'Replayed source differs from compiled driver: '+name)
                replayed[name] = policy.sha(path)
                original = source/policy.BIFROST/name
                # Unmodified assets remain in the full upstream snapshot.
                if not original.exists() or original.read_bytes() != path.read_bytes():
                    notices[name] = notice(original.read_bytes() if original.exists() else None, path.read_bytes())
            for name in helper['inputs']['helper_sources']:
                notices[name] = notice(None, (policy.PROJECT/name).read_bytes())
            print('Replayed driver and paired helper sources match the actual stock builds',flush=True)
            for path in sorted(files):
                text_export.check_text(path.read_bytes())
                destination = kit/path.relative_to(policy.PROJECT)
                destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,destination)
            for name, origin in {'original.config':args.config, 'mali.config':roots[0]/'kernel-out/.config',
                    'helper.config':roots[1]/'kernel-out/.config'}.items():
                (kit/'config').mkdir(exist_ok=True);shutil.copy2(origin,kit/'config'/name)
            (kit/'build-inputs').mkdir()
            shutil.copy2(reference,kit/'build-inputs/reference.symvers')
            shutil.copy2(roots[2]/'reference-selected.symvers',kit/'build-inputs/selected.symvers')
            for name in ('COPYING','LICENSES/preferred/GPL-2.0','LICENSES/exceptions/Linux-syscall-note'):
                destination = kit/'notices'/name
                destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/name,destination)
            (kit/'README.md').write_text(render_readme((policy.PROJECT/TEMPLATE).read_text(),target))
            bundle.snapshot(source,kit/'reference.git',policy.REVISION,log)
            verify_reference(kit/'reference.git')
            print('Complete fixed-commit source snapshot verified without external objects',flush=True)
            bundle.normalize_payload_modes(kit)
            manifest = dict(kind=KINDS[target], upstream=dict(revision=policy.REVISION,tree=text_export.TREE),
                module_hashes=modules, aggregate_sha256=native['object_sha256'],
                compiler_archive_sha256=policy.GCC_ARCHIVE_SHA, target=target,
                reset_reference_retirement_included=target in RESET_TARGETS,
                diagnostic_only=target=='g17-reset-fault',
                helper_devfreq_owner=helper['inputs'].get('devfreq_helper') is True,
                runtime_module_binding='verified-runtime-files' if runtime else 'unpackaged-modules',
                original_receipts={name:policy.sha(root/'receipt.json') for name,root in
                    zip(('native','helper','link'),roots)},
                replayed_driver_sources=replayed, notice_preservation=notices,
                patch_order=list(native['inputs']['patches']), payload=bundle.tree_inventory(kit),
                **{key:False for key in FALSE_GATES})
            (kit/'SOURCE-MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
            (kit/'SOURCE-MANIFEST.json').chmod(0o644)
            result.update(verification=verify(kit))
            require(all(policy.sha(path)==digest for path,digest in frozen.items()), 'Export sources changed during operation')
            validate_builds(source,*roots,runtime)
            require(subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],env=env,text=True).strip()
                == policy.REVISION and not subprocess.check_output(['git','-C',str(source),'status','--porcelain',
                    '--untracked-files=no'],env=env,text=True), 'Reference source changed during export')
            archive=output/'stock-gpu-source.tar.gz'
            epoch=int(subprocess.check_output(['git','-C',str(source),'show','-s','--format=%ct',policy.REVISION],env=env,text=True))
            bundle.write_archive(kit,archive,epoch)
            expected = {name:row for name,row in bundle.tree_inventory(kit).items() if row['kind']=='file'}
            seen=set()
            with tarfile.open(archive,'r|gz') as stream:
                for member in stream:
                    relative(member.name)
                    require(member.name not in seen and (member.isdir() or member.isfile()),'Unexpected archive path/type')
                    seen.add(member.name)
                    if member.isfile():
                        with stream.extractfile(member) as content:digest=hashlib.file_digest(content,'sha256').hexdigest()
                        row=expected[member.name]
                        require((digest,member.size,member.mode)==(row['sha256'],row['bytes'],row['mode']), 'Source archive differs')
            require(set(expected) <= seen,'Incomplete source archive')
            result.update(outcome='exported-matching-stock-source',archive_sha256=policy.sha(archive),
                archive_bytes=archive.stat().st_size,manifest_sha256=policy.sha(kit/'SOURCE-MANIFEST.json'))
    except BaseException as error:
        result.update(outcome='failed',error=str(error));raise
    finally:
        (output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
        (output/'receipt.json').chmod(0o600)
    print(json.dumps(dict(output=str(output),**result),indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest='mode',required=True)
    check=modes.add_parser('verify');check.add_argument('directory',type=Path)
    create=modes.add_parser('export')
    for name in ('source-root','native-build','helper-build','stock-link','config','output'):
        create.add_argument('--'+name,type=Path,required=True)
    binding=create.add_mutually_exclusive_group(required=True)
    binding.add_argument('--runtime',type=Path)
    binding.add_argument('--unpackaged-modules',action='store_true',
        help='Bind the built kernel cohort before browser packaging; grants no runtime acceptance')
    args=parser.parse_args()
    if args.mode=='verify':print(json.dumps(verify(args.directory),indent=2))
    else:export(args)


if __name__=='__main__':
    main()
