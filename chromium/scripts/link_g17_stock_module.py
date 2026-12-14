#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Link a stock-target Mali candidate with Kbuild; never load or replace a kernel.

The reference export dump is not stock Module.symvers. Its selected rows only
support non-MODVERSIONS GPL linking, after actual stock export/namespace checks.
Structure/layout, runtime ownership and hardware admission remain separate.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import tempfile

import compile_g17_candidate as policy
from compare_g17_objects import compare
from inspect_gpu_module import inspect, verify as verify_helper
from inspect_stock_kernel_exports import inspect_image, parse_kallsyms
from inspect_stock_platform_abi import KNOWN_IMAGES
from verify_g17_mmio_object import verify as verify_native
from verify_g17_retirement import verify_reference_pair, verify_reset_object
from verify_g17_fault import verify as verify_fault_object

STOCK_SCAFFOLD_SHA = '8abc96fb83c27bfe5c76324d8d779c406d00d5ef64276df2c79650b5877ef023'
TEMPLATE = policy.PROJECT/'chromium/driver-module/Kbuild'
OBJECT = Path('module/drivers/gpu/arm/bifrost/bifrost_kbase.o')
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
REVIEWED_TARGETS = ('g17-counter-ack', 'g17-reset-refs')
DIAGNOSTIC_TARGET = 'g17-reset-fault'


def validate_native_target(native, helper, *, diagnostic=False):
    target = native.get('inputs', {}).get('target')
    if diagnostic is not (target == DIAGNOSTIC_TARGET):
        raise ValueError('Diagnostic target requires its explicit opt-in, never a production profile')
    if (native.get('outcome') != 'compiled-relocatable-only' or target not in (*REVIEWED_TARGETS, DIAGNOSTIC_TARGET)
            or native['inputs'].get('compiler_profile') != 'gcc103'
            or native['inputs'].get('unpatched') is not False
            or native['inputs'].get('historical_config') is not False
            or not all(native.get(k) is True for k in
                ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged'))):
        raise ValueError('Requires a completed reviewed stock aggregate, not an intermediate/managed candidate')
    if target in ('g17-reset-refs', DIAGNOSTIC_TARGET):
        if not all(native.get(k) is True for k in (
                'reset_owned_reference_return_and_separate_retirement_wait_compiled',
                'failure_state_preserved_and_unknown_owners_retained',
                'devfreq_lifecycle_and_reset_coordinator_compiled',
                'terminal_reference_return_requires_helper_callback_close')) or \
                native.get('reset_owned_pm_and_module_references_still_pending') is not False:
            raise ValueError('Incomplete failed-reset ownership candidate')
        if (helper.get('devfreq_helper_compiled') is not True or
                helper.get('inputs', {}).get('devfreq_helper') is not True or
                helper['inputs'].get('platform_helper') is not True or
                any(helper['inputs'].get(k) is not False for k in
                    ('readonly_probe', 'pmu_probe', 'bootstrap_probe'))):
            raise ValueError('Reset retirement requires the complete independent devfreq helper')
    if diagnostic and (native.get('diagnostic_init_failure_compiled') is not True or
            native.get('diagnostic_only_not_production_profile') is not True or
            native.get('fault_hardware_accepted') is not False):
        raise ValueError('Incomplete or promoted diagnostic fault source')
    return target


def reviewed_make_profile(target, *, diagnostic=False):
    if diagnostic is not (target == DIAGNOSTIC_TARGET) or target not in (*REVIEWED_TARGETS, DIAGNOSTIC_TARGET):
        raise ValueError('Unreviewed stock native make target')
    owned = ('PM', 'RESOURCES', 'CONTEXT', 'COUNTER')
    names = ('PLATFORM_HANDOFF', 'OWNED_BOOTSTRAP', 'GUARDED_BINDING', 'OWNED_PM',
        'OWNED_RESOURCES', 'OWNED_THERMAL', 'MMIO_GUARD', 'FATAL_QUIESCE',
        'RING_RETIRE', 'CONTEXT_CANCEL', 'CONTEXT_CLOSE', 'COUNTER_DRAIN')
    if target in ('g17-reset-refs', DIAGNOSTIC_TARGET):
        owned += ('FENCE', 'CONTEXT_DRAIN', 'PRIVILEGED', 'INSTRUMENTATION', 'PM_DRAIN')
        names += ('COUNTER_TERMINAL', 'FENCE_OWNER', 'CONTEXT_DRAIN', 'PRIVILEGED_RETIRE',
            'CLIENT_FAILURE', 'INSTRUMENTATION_STOP', 'PM_DRAIN', 'DEVFREQ_OWNER',
            'DEVFREQ_REFS', 'DEVFREQ_LIFECYCLE', 'RESET_REFS')
    if diagnostic:
        names += ('RESET_STATUS', 'RESET_FAULT')
    return ({'PEN_MALI_OWNED_'+name: '1' for name in owned},
            {'-DPEN_GPU_STOCK_'+name+'=1' for name in names})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_snapshot(root):
    result = {}
    for p in sorted(root.rglob('*')):
        name = str(p.relative_to(root))
        if p.is_symlink():
            result[name] = dict(kind='symlink', target=str(p.readlink()))
        elif p.is_file():
            result[name] = dict(kind='file', sha256=sha(p), mode=p.stat().st_mode & 0o777)
        elif p.is_dir():
            result[name] = dict(kind='directory')
        else:
            raise ValueError('Unexpected special build input: '+name)
    return result


def parse_symvers(text):
    result = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) not in (4, 5):
            raise ValueError('Invalid reference export row')
        crc, name, owner, kind = fields[:4]
        namespace = fields[4] if len(fields) == 5 else ''
        if (crc != '0x00000000' or not IDENTIFIER.fullmatch(name) or name in result or
                kind not in ('EXPORT_SYMBOL', 'EXPORT_SYMBOL_GPL') or
                (namespace and not IDENTIFIER.fullmatch(namespace))):
            raise ValueError('Duplicate, versioned or malformed reference export')
        result[name] = dict(crc=crc, name=name, owner=owner, kind=kind, namespace=namespace, row=line)
    if not result:
        raise ValueError('Empty reference export dump')
    return result


def validate_config(text):
    fields = dict(line.split('=', 1) for line in text.splitlines() if line.startswith('CONFIG_') and '=' in line)
    if not all(fields.get(k) == v for k, v in dict(CONFIG_MODULES='y', CONFIG_MODULE_UNLOAD='y',
            CONFIG_MALI_BIFROST='m', CONFIG_ARM64='y', CONFIG_SMP='y').items()):
        raise ValueError('Requires the inventoried ARM64 modular Mali configuration')
    if '# CONFIG_MODVERSIONS is not set' not in text.splitlines() or fields.get('CONFIG_MODVERSIONS') == 'y':
        raise ValueError('Versioned kernel configuration requires genuine stock CRC metadata')
    if fields.get('CONFIG_MALI_CSF_SUPPORT') == 'y':
        raise ValueError('This entry only supports the JM candidate')


def modinfo(path):
    from elftools.elf.elffile import ELFFile
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        section = elf.get_section_by_name('.modinfo')
        if section is None:
            raise ValueError('Native aggregate lacks module metadata')
        result = {}
        for raw in section.data().split(b'\0'):
            if raw and b'=' in raw:
                key, value = raw.decode('ascii').split('=', 1)
                result.setdefault(key, []).append(value)
        return result


def select_exports(imports, metadata, stock, reference, helper_rows, helper_exports):
    if metadata.get('license') not in (['GPL'], ['GPL v2']):
        raise ValueError('Only the GPL Mali aggregate is supported by this reference-link entry')
    namespaces = set(metadata.get('import_ns', []))
    chosen, ownership = [], {}
    for name in sorted(set(imports)-{'__this_module'}):
        if name in helper_exports:
            row = helper_rows.get(name)
            if row is None or Path(row['owner']).name != 'pen_gpu_power':
                raise ValueError('Missing or wrongly owned helper export: '+name)
            origin = 'paired-helper'
        else:
            actual, row = stock.get(name), reference.get(name)
            if actual is None or row is None or row['owner'] != 'vmlinux':
                raise ValueError('Missing actual stock/reference kernel export: '+name)
            if row['namespace'] != actual['namespace']:
                raise ValueError('Stock/reference namespace mismatch: '+name)
            origin = 'stock-name-and-namespace/reference-link-row'
        if row['namespace'] and row['namespace'] not in namespaces:
            raise ValueError('Native aggregate does not import the required namespace: '+name)
        chosen.append(row['row'])
        ownership[name] = dict(origin=origin, namespace=row['namespace'], reference_kind=row['kind'])
    return '\n'.join(chosen)+'\n', ownership


def make_command(receipt, old_root, new_root, jobs, *, diagnostic=False):
    log = old_root/'compile.log'
    if sha(log) != receipt['log_sha256']:
        raise ValueError('Changed aggregate build log')
    found = []
    for line in log.read_text().splitlines():
        if not line.startswith('["'):
            continue
        try:
            command = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (isinstance(command, list) and command and command[0] == receipt['inputs']['tools']['make']['path']
                and 'M='+str(old_root/'module/drivers/gpu/arm/bifrost') in command and command[-1] == 'bifrost_kbase.o'):
            found.append(command)
    if len(found) != 1:
        raise ValueError('Missing/ambiguous original aggregate make command')
    command = found[0]
    if command[:3] != [receipt['inputs']['tools']['make']['path'], '-C', receipt['source_root']]:
        raise ValueError('Unexpected kernel source make entry')
    # A build log is evidence, not authority to execute extra make variables.
    variables = {}
    for arg in command[3:-1]:
        if arg == '-j'+str(receipt['inputs']['jobs']):
            continue
        key, separator, value = arg.partition('=')
        if not separator or key in variables:
            raise ValueError('Unexpected or duplicate native make option')
        variables[key] = value
    tools = receipt['inputs']['tools']
    owned, macros = reviewed_make_profile(receipt['inputs'].get('target'), diagnostic=diagnostic)
    expected = dict(O=str(old_root/'kernel-out'), ARCH='arm64', CC=tools['CC']['path'],
                    HOSTCC=tools['cc']['path'], CROSS_COMPILE=str(Path(tools['CC']['path']).parent/'aarch64-none-linux-gnu-'),
                    M=str(old_root/'module/drivers/gpu/arm/bifrost'), CONFIG_MALI_BIFROST='m', **owned)
    expected.update({key: tools[key]['path'] for key in ('LD', 'AS', 'AR', 'NM', 'OBJCOPY', 'OBJDUMP', 'STRIP')})
    host = variables.get('HOSTCC', '')
    if host and Path(host).is_absolute() and Path(host).resolve() == Path(expected['HOSTCC']).resolve():
        variables['HOSTCC'] = expected['HOSTCC']
    if set(variables) != set(expected)|{'KCFLAGS'} or any(variables.get(k) != v for k, v in expected.items()):
        raise ValueError('Unreviewed native make variable or compiler')
    flags = shlex.split(variables['KCFLAGS'])
    if (flags[:2] != ['-fmacro-prefix-map='+str(old_root/'module')+'/=', '-I'+str(old_root/'module/include')]
            or len(flags) != len(macros)+2 or set(flags[2:]) != macros):
        raise ValueError('Unexpected native KCFLAGS')
    for path in (old_root, new_root, Path(receipt['source_root']), Path(tools['CC']['path'])):
        if not path.is_absolute() or any(not(c.isalnum() or c in '/._-') for c in str(path)):
            raise ValueError('Make paths must be absolute and free of shell metacharacters')
    output = []
    for arg in command[:-1]:
        if arg == 'O='+str(old_root/'kernel-out'):
            arg = 'O='+str(new_root/'kernel-out')
        elif arg.startswith('M='):
            arg = 'M='+str(new_root/'module')
        elif arg.startswith('KCFLAGS='):
            arg = arg.replace(str(old_root/'module'), str(new_root/'module'))
        elif arg.startswith('HOSTCC='):
            arg = 'HOSTCC='+tools['cc']['path']
        elif arg.startswith('-j'):
            arg = '-j'+str(jobs)
        output.append(arg)
    return [*output, 'KBUILD_EXTRA_SYMBOLS='+str(new_root/'reference-selected.symvers'), 'modules']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('mali-receipt', 'helper-receipt', 'kernel-exports', 'kernel-image', 'kernel-kallsyms',
                 'reference-symvers', 'stock-module', 'gcc-archive'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--build-root', type=Path, default=policy.work_root()/'research/mali-g17')
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--diagnostic-fault', action='store_true', help='Explicit diagnostic profile; never loading approval')
    args = parser.parse_args()
    if not 1 <= args.jobs <= 64:
        parser.error('--jobs must be in 1..64')
    raw = args.mali_receipt.read_bytes(); native = json.loads(raw)
    helper = json.loads(args.helper_receipt.read_bytes()); old_root = Path(native['output'])
    source = Path(native['source_root'])
    target = validate_native_target(native, helper, diagnostic=args.diagnostic_fault)
    full_retirement = target in ('g17-reset-refs', DIAGNOSTIC_TARGET)
    if native['inputs']['controller_sha256'] != sha(Path(policy.__file__)):
        raise ValueError('Compile policy differs from the native receipt')
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != policy.REVISION or
            subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Pinned vendor tree changed')
    if (source/'.config').exists() or (source/'include/config/auto.conf').exists():
        raise ValueError('Vendor source contains generated configuration')
    if args.build_root.resolve().is_relative_to(source.resolve()) or not args.build_root.is_dir():
        raise ValueError('Use an existing build root outside the source tree')
    if shutil.disk_usage(args.build_root).free < 512*1024**2:
        raise ValueError('Need at least512MiB free for isolated linking')
    if sha(args.reference_symvers) != policy.REFERENCE_SYMVERS_SHA or sha(args.stock_module) != STOCK_SCAFFOLD_SHA:
        raise ValueError('Unreviewed reference dump or resident module scaffold')
    original = old_root/OBJECT
    if sha(original) != native['object_sha256'] or sha(old_root/'kernel-out/.config') != native['generated_config_sha256']:
        raise ValueError('Aggregate/config does not match native build')
    validate_config((old_root/'kernel-out/.config').read_text())
    exports = json.loads(args.kernel_exports.read_bytes())
    image, symbols = args.kernel_image.read_bytes(), args.kernel_kallsyms.read_bytes()
    if (hashlib.sha256(image).hexdigest() not in KNOWN_IMAGES or
            hashlib.sha256(image).hexdigest() != exports['image_sha256'] or
            hashlib.sha256(symbols).hexdigest() != exports['kallsyms_sha256']):
        raise ValueError('Unknown or mismatched actual stock Image/live-symbol inputs')
    measured = inspect_image(image, parse_kallsyms(symbols.decode('ascii')))
    if measured['exports'] != exports['exports']:
        raise ValueError('Stock export receipt is not reproduced by its actual Image')
    if (helper.get('outcome') != 'linked-helper-candidate' or not helper.get('thermal_helper_compiled') or
            not all(helper.get(k) is True for k in ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged'))):
        raise ValueError('Requires the matched complete power/thermal helper')
    helper_root = Path(helper['output'])/'module/pen-gpu-supply'
    power = helper_root/'pen_gpu_power.ko'
    helper_info = verify_helper(power, args.stock_module, exports['exports'],
        'helper-devfreq' if full_retirement else 'helper')
    if helper_info['sha256'] != helper['modules']['pen_gpu_power.ko']['sha256']:
        raise ValueError('Changed paired helper module')
    for name, digest in native['inputs']['bootstrap_interfaces'].items():
        if helper['inputs']['helper_sources'].get('chromium/kernel-compat/'+name) != digest:
            raise ValueError('Helper/driver interface mismatch: '+name)
    for name, key in (('pen_gpu_platform.h', 'platform_interface_sha256'), ('pen_gpu_thermal.h', 'thermal_interface_sha256')):
        if helper['inputs']['helper_sources'].get('chromium/kernel-compat/'+name) != native['inputs'][key]:
            raise ValueError('Helper/driver ABI interface mismatch: '+name)
    if full_retirement and helper['inputs']['helper_sources'].get(
            'chromium/kernel-compat/pen_gpu_devfreq.h') != native['inputs']['devfreq_interface_sha256']:
        raise ValueError('Helper/driver independent devfreq interface mismatch')
    helper_rows = parse_symvers((helper_root/'Module.symvers').read_text())
    if {n for n, v in helper_rows.items() if Path(v['owner']).name == 'pen_gpu_power'} != set(helper_info['exports']):
        raise ValueError('Helper export dump and actual ELF disagree')
    reference = parse_symvers(args.reference_symvers.read_text())
    selected, ownership = select_exports(native['undefined_imports'], modinfo(original), exports['exports'],
                                         reference, helper_rows, set(helper_info['exports']))
    tools = native['inputs']['tools']; gcc_root = Path(tools['CC']['path']).parent.parent
    if policy.verify_gcc_tree(args.gcc_archive, gcc_root) != native['inputs']['gcc_tree']:
        raise ValueError('Pinned toolchain differs from the native aggregate')
    checked = [args.mali_receipt, args.helper_receipt, args.kernel_exports, args.kernel_image, args.kernel_kallsyms,
               args.reference_symvers, args.stock_module, args.gcc_archive, original, power, helper_root/'Module.symvers',
               old_root/'kernel-out/.config', old_root/'compile.log', TEMPLATE, Path(__file__), Path(policy.__file__)]
    checked += [policy.PROJECT/'chromium/scripts'/name for name in
        ('verify_g17_retirement.py', 'verify_g17_mmio_object.py', 'inspect_gpu_module.py', 'compare_g17_objects.py')]
    if args.diagnostic_fault:
        checked.append(policy.PROJECT/'chromium/scripts/verify_g17_fault.py')
    checked += [policy.PROJECT/'chromium/driver-patches'/n for n in native['inputs']['patches']]
    checked += [policy.PROJECT/n for n in native['inputs']['mali_overlays']]
    checked += [policy.PROJECT/n for n in helper['inputs']['helper_sources']]
    checked += [Path(v['path']) for v in tools.values()]
    before = {str(p.resolve()): sha(p) for p in checked}
    for name, digest in native['inputs']['patches'].items():
        if sha(policy.PROJECT/'chromium/driver-patches'/name) != digest:
            raise ValueError('Native patch changed: '+name)
    for name, digest in (*native['inputs']['mali_overlays'].items(), *helper['inputs']['helper_sources'].items()):
        if sha(policy.PROJECT/name) != digest:
            raise ValueError('Canonical input changed: '+name)
    for row in tools.values():
        if sha(Path(row['path'])) != row['sha256']:
            raise ValueError('Native build tool changed')
    proof = verify_native(args.mali_receipt, pm_drain=True, diagnostic_fault=args.diagnostic_fault) if full_retirement else \
        verify_native(args.mali_receipt, counter_ack=True)
    retirement = None
    if full_retirement:
        pair = verify_reference_pair(args.mali_receipt, args.helper_receipt, diagnostic_fault=args.diagnostic_fault)
        if args.diagnostic_fault:
            regions = verify_fault_object(original, native['object_sha256'])
        else:
            regions, _ = verify_reset_object(original, native['object_sha256'])
        retirement = dict(kind='diagnostic-init-failure-retirement-v1' if args.diagnostic_fault else 'reset-owned-reference-retirement-v1', client_helper=pair,
            checked_regions=regions, driver_loading_allowed=False, hardware_accepted=False)
    original_kernel_snapshot = tree_snapshot(old_root/'kernel-out')
    out = Path(tempfile.mkdtemp(prefix='stock-mali-module-', dir=args.build_root)); out.chmod(0o700)
    print(out, flush=True)
    report = dict(kind='stock-target-reference-linked-mali', output=str(out), outcome='preparing',
                  inputs_sha256=before, native_target=target, native_call_proof=proof,
                  reset_reference_proof=retirement, reference_is_stock_metadata=False,
                  diagnostic_only=args.diagnostic_fault,
                  kernel_export_license_classes_verified=False, crc_or_vermagic_rewritten=False,
                  original_kernel_snapshot=original_kernel_snapshot,
                  kernel_abi_accepted=False, driver_loading_allowed=False, hardware_accepted=False)
    try:
        shutil.copytree(old_root/'kernel-out', out/'kernel-out', symlinks=True)
        module = out/'module'; module.mkdir()
        shutil.copytree(old_root/'module/include', module/'include')
        shutil.copyfile(TEMPLATE, module/'Kbuild')
        shutil.copyfile(original, module/'pen_mali_native.o_shipped')
        (out/'reference-selected.symvers').write_text(selected)
        command = make_command(native, old_root, out, args.jobs, diagnostic=args.diagnostic_fault)
        report['command'] = command
        environment = {k: v for k, v in os.environ.items() if not k.startswith(('KBUILD_', 'KCONFIG_', 'CROSS_COMPILE', 'LLVM'))
                       and k not in ('MAKEFLAGS', 'MFLAGS', 'KCFLAGS', 'KCPPFLAGS', 'HOSTCFLAGS', 'HOSTLDFLAGS',
                                     'LD_PRELOAD', 'LD_LIBRARY_PATH', 'ARCH', 'SUBARCH', 'LOCALVERSION')}
        environment['LC_ALL'] = 'C'
        with (out/'link.log').open('w') as log:
            subprocess.run(command, cwd=out, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
        path = module/'bifrost_kbase.ko'; info = inspect(path); stock_info = inspect(args.stock_module)
        if (info['metadata'].get('name') != 'bifrost_kbase' or info['metadata'].get('license') not in ('GPL', 'GPL v2') or
                info['metadata'].get('depends') != 'pen_gpu_power' or
                info['metadata'].get('vermagic') != stock_info['metadata'].get('vermagic')):
            raise ValueError('Linked Mali identity/license/dependencies/vermagic differ')
        for key in ('module_bytes', 'name_offset', 'neutral_scaffold_sha256', 'relocations'):
            if info[key] != stock_info[key]:
                raise ValueError('Linked module scaffold differs: '+key)
        if set(info['imports']) != set(ownership):
            raise ValueError('Final module imports differ from reviewed stock/helper inputs')
        difference = compare(original, path)
        if difference['different_names'] or difference['missing_right'] or difference['added_right']:
            raise ValueError('Final module changes the native function bodies/direct relocations')
        if sha(module/'pen_mali_native.o') != native['object_sha256']:
            raise ValueError('Kbuild did not preserve the shipped native object')
        if sha(out/'kernel-out/.config') != native['generated_config_sha256']:
            raise ValueError('Link unexpectedly changed the kernel configuration')
        report.update(outcome='linked-stock-target-candidate', module=info, import_ownership=ownership,
                      module_scaffold_matches=True, native_function_symbols=len(difference['matched_names']),
                      all_native_functions_and_direct_relocations_match=True,
                      comparison_inspector_sha256=difference['analyzer_sha256'],
                      kbuild_metadata_inputs={str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*.cmd'))},
                      artifacts={str(p.relative_to(out)): sha(p) for p in (path, module/'bifrost_kbase.mod.c',
                                 module/'Module.symvers', module/'.pen_mali_native.o.cmd', out/'reference-selected.symvers')})
    except BaseException as error:
        report.update(outcome='failed', error=str(error)); raise
    finally:
        try:
            report['inputs_unchanged'] = all(sha(Path(p)) == digest for p, digest in before.items())
            report['original_kernel_unchanged'] = tree_snapshot(old_root/'kernel-out') == original_kernel_snapshot
            report['vendor_source_unchanged'] = (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() == policy.REVISION
                and not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)
                and not (source/'.config').exists() and not (source/'include/config/auto.conf').exists())
            report['toolchain_unchanged'] = policy.verify_gcc_tree(args.gcc_archive, gcc_root) == native['inputs']['gcc_tree']
        except BaseException as error:
            report.update(postcheck_error=str(error), inputs_unchanged=False, toolchain_unchanged=False)
        p = out/'receipt.json'; p.write_text(json.dumps(report, indent=2)+'\n'); p.chmod(0o600)
    if not all(report.get(k) is True for k in ('inputs_unchanged', 'original_kernel_unchanged', 'vendor_source_unchanged', 'toolchain_unchanged')):
        raise RuntimeError('Link inputs changed; do not promote the module')


if __name__ == '__main__':
    main()
