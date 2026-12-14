#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Inspect a helper/probe against a resident stock scaffold; never load anything.

Requires the existing pyelftools environment. Module-layout compatibility here
does not prove regulator/device/Mali ABI or hardware safety.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path


PEER_API = {'pen_gpu_proxy_attach', 'pen_gpu_proxy_detach', 'pen_gpu_proxy_get_status'}
READONLY_SUPPLY_API = {'pen_gpu_supply_get', 'pen_gpu_supply_get_voltage',
                       'pen_gpu_supply_get_status', 'pen_gpu_supply_put'}
MUTATORS = {'regulator_enable', 'regulator_disable', 'regulator_set_voltage',
            'regulator_force_disable', 'of_update_property', 'of_platform_populate',
            'of_platform_device_create_pdata', 'platform_device_register_full'}
PMU_OBSERVER_IMPORTS = {
    'of_machine_is_compatible','of_device_is_compatible','of_device_is_available',
    'of_property_count_elems_of_size','of_property_read_u32_index',
    'of_property_read_variable_u32_array','of_parse_phandle','of_get_parent','of_find_property',
    'of_find_node_opts_by_path','of_node_put','syscon_node_to_regmap','regmap_read',
    'param_ops_bool','param_ops_string','param_ops_uint','printk','strlen','strspn',
    'memset','memcpy','__stack_chk_guard','__stack_chk_fail',
}
READONLY_PROBE_IMPORTS = PEER_API | READONLY_SUPPLY_API | {
    '__symbol_get', '__symbol_put',
    'of_device_is_available', 'of_find_compatible_node', 'of_find_device_by_node',
    'param_ops_bool', 'param_ops_int', 'param_ops_string', 'printk', 'put_device',
    'regulator_count_voltages', 'regulator_get_drvdata', 'regulator_get_linear_step',
    'regulator_get_optional', 'regulator_get_voltage', 'regulator_put',
    'strcmp', 'strlen', 'strspn', '__stack_chk_fail', '__stack_chk_guard',
}
BOOTSTRAP_PEER_API = {'pen_gpu_opps_get', 'pen_gpu_opps_snapshot', 'pen_gpu_opps_put',
    'pen_gpu_domain_get', 'pen_gpu_domain_prepare', 'pen_gpu_domain_get_status',
    'pen_gpu_domain_power_off', 'pen_gpu_domain_put', 'pen_gpu_domain_abort'}
BOOTSTRAP_IMPORTS = BOOTSTRAP_PEER_API | {
    '__symbol_get', '__symbol_put', 'of_find_node_opts_by_path', 'of_device_is_compatible',
    'of_device_is_available', 'of_find_device_by_node', 'put_device', 'mutex_lock', 'mutex_unlock',
    'param_ops_bool', 'param_ops_int', 'param_ops_string', 'printk', 'strcmp', 'strlen', 'strspn',
    '__stack_chk_guard', '__stack_chk_fail',
}
PLATFORM_LAYOUT_FIELDS = (
    'device.sizeof', 'platform_device.sizeof', 'platform_device.dev', 'platform_device.driver_override',
    'device.bus', 'device.driver', 'device.mutex', 'device.of_node', 'device.dma_mask',
    'device.coherent_dma_mask', 'kobject.sizeof', 'kobject.kref',
    'resource.sizeof', 'resource.start', 'resource.end', 'resource.flags',
)
PLATFORM_API = {'pen_gpu_platform_get_device', 'pen_gpu_platform_allow_driver',
                'pen_gpu_platform_restore_guard'}
PLATFORM_V3_API = PLATFORM_API | {'pen_gpu_platform_begin_release', 'pen_gpu_platform_end_release'}
PLATFORM_IMPORTS = {
    'of_machine_is_compatible', 'of_find_compatible_node', 'of_device_is_available',
    'of_find_node_opts_by_path', 'of_device_is_compatible',
    'of_find_device_by_node', 'of_device_alloc', 'platform_get_resource',
    'platform_device_put', 'platform_device_unregister', 'platform_bus_type',
    'device_add', 'get_device', 'put_device', 'mutex_lock', 'mutex_unlock',
    'kstrdup', 'kfree', 'try_module_get', 'module_put',
    'strcmp', 'strlen', 'strspn', 'snprintf', 'printk',
    'param_ops_bool', 'param_ops_string', 'param_ops_int',
    '__stack_chk_guard', '__stack_chk_fail', 'memcpy', 'memset',
}


def inspect(path):
    from elftools.elf.elffile import ELFFile
    from elftools.elf.relocation import RelocationSection
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        stream.seek(0)
        elf = ELFFile(stream)
        if elf['e_machine'] != 'EM_AARCH64' or elf['e_type'] != 'ET_REL' or not elf.little_endian:
            raise ValueError('Requires a little-endian AArch64 module')
        symbols = elf.get_section_by_name('.symtab')
        info_section = elf.get_section_by_name('.modinfo')
        module = elf.get_section_by_name('.gnu.linkonce.this_module')
        if symbols is None or module is None or info_section is None:
            raise ValueError('Missing module scaffold or metadata')
        info = {}
        for item in info_section.data().split(b'\0'):
            if not item or b'=' not in item:
                continue
            key, value = item.decode('ascii').split('=', 1)
            if key in ('name', 'vermagic', 'license', 'depends', 'version'):
                if key in info:
                    raise ValueError('Duplicate identity metadata')
                info[key] = value
        if not info.get('name') or elf.get_section_by_name('__versions') is not None:
            raise ValueError('Missing name or unsupported versioned-CRC module')
        needle = info['name'].encode() + b'\0'
        data = module.data()
        if data.count(needle) != 1:
            raise ValueError('Ambiguous embedded module name')
        name_offset = data.index(needle)
        muted = bytearray(data)
        muted[name_offset:name_offset + len(needle)] = bytes(len(needle))
        records = []
        for section in elf.iter_sections():
            if isinstance(section, RelocationSection) and elf.get_section(section['sh_info']).name == module.name:
                table = elf.get_section(section['sh_link'])
                for relocation in section.iter_relocations():
                    records.append((relocation['r_offset'], table.get_symbol(relocation['r_info_sym']).name,
                                    relocation['r_info_type'], relocation['r_addend']))
        records.sort()
        if {row[1] for row in records} != {'init_module', 'cleanup_module'} or len(records) != 2 or any(
                row[2:] != (257, 0) for row in records):
            raise ValueError('Unexpected module entry/exit relocations')
        init = [symbol for symbol in symbols.iter_symbols() if symbol.name == 'init_module' and
                symbol['st_info']['type'] == 'STT_FUNC' and isinstance(symbol['st_shndx'], int)]
        if len(init) != 1:
            raise ValueError('Ambiguous module initializer')
        fn = init[0]
        section = elf.get_section(fn['st_shndx'])
        start, size = fn['st_value'] - section['sh_addr'], fn['st_size']
        if not size or start < 0 or start + size > section['sh_size']:
            raise ValueError('Invalid initializer extent')
        body = section.data()[start:start + size]
        imports = {symbol.name for symbol in symbols.iter_symbols() if symbol['st_shndx'] == 'SHN_UNDEF' and
                   symbol['st_info']['bind'] == 'STB_GLOBAL' and symbol.name}
        exports = {symbol.name[len('__ksymtab_'):] for symbol in symbols.iter_symbols()
                   if symbol.name.startswith('__ksymtab_') and isinstance(symbol['st_shndx'], int)}
        build_id = elf.get_section_by_name('.note.gnu.build-id')
        layout = None
        records_layout = [s for s in symbols.iter_symbols() if s.name == 'pen_gpu_platform_layout']
        if records_layout:
            if len(records_layout) != 1 or records_layout[0]['st_size'] != 4 * len(PLATFORM_LAYOUT_FIELDS):
                raise ValueError('Invalid platform layout record')
            record = records_layout[0]
            if not isinstance(record['st_shndx'], int): raise ValueError('Undefined platform layout')
            section = elf.get_section(record['st_shndx'])
            offset = record['st_value'] - section['sh_addr']
            if offset < 0 or offset + record['st_size'] > section['sh_size']:
                raise ValueError('Platform layout exceeds section')
            layout = dict(zip(PLATFORM_LAYOUT_FIELDS, struct.unpack('<'+str(len(PLATFORM_LAYOUT_FIELDS))+'I',
                section.data()[offset:offset+record['st_size']]), strict=True))
        return dict(sha256=sha, metadata=info, module_bytes=module['sh_size'], name_offset=name_offset,
                    neutral_scaffold_sha256=hashlib.sha256(muted).hexdigest(), relocations=records,
                    initializer_hex=body.hex(), imports=sorted(imports), exports=sorted(exports),
                    build_note_sha256=hashlib.sha256(build_id.data()).hexdigest() if build_id else None,
                    platform_layout=layout)


def verify(path, stock, exports, role, peer=None):
    actual, reference = inspect(path), inspect(stock)
    for key in ('module_bytes', 'name_offset', 'neutral_scaffold_sha256', 'relocations'):
        if actual[key] != reference[key]:
            raise ValueError('Module scaffold differs from resident stock module: ' + key)
    if actual['metadata'].get('vermagic') != reference['metadata'].get('vermagic'):
        raise ValueError('Vermagic differs from stock, never override it')
    if actual['metadata'].get('license') != 'GPL v2':
        raise ValueError('Unexpected helper/probe license')
    imports = set(actual['imports'])
    if role in ('helper', 'helper-devfreq'):
        if actual['metadata']['name'] != 'pen_gpu_power' or actual['metadata'].get('depends', ''):
            raise ValueError('Unexpected helper identity/dependencies')
        if role == 'helper':
            if actual['initializer_hex'] not in ('00008052c0035fd6', 'e0031f2ac0035fd6'):
                raise ValueError('Helper initializer is not exactly return-zero')
        else:
            required = {'pen_gpu_devfreq_add', 'pen_gpu_devfreq_remove', 'pen_gpu_devfreq_remove_suspended'}
            if not required <= set(actual['exports']):
                raise ValueError('Independent devfreq helper API missing')
            from verify_g17_retirement import verify_devfreq_helper
            verify_devfreq_helper(path, actual['sha256'])
            actual['devfreq_lifetime_native_checked'] = True
        if not PEER_API <= set(actual['exports']):
            raise ValueError('Missing exported helper API')
    elif role == 'probe':
        if (actual['metadata']['name'] != 'pen_gpu_probe' or
            actual['metadata'].get('depends') != 'pen_gpu_power' or
            actual['metadata'].get('version') != 'readonly-3' or imports & MUTATORS or
            imports - READONLY_PROBE_IMPORTS):
            raise ValueError('Unexpected diagnostic identity or mutating import')
        if peer is None:
            raise ValueError('Probe requires the exact paired helper')
        paired = verify(peer, stock, exports, 'helper')
        if not PEER_API <= imports:
            raise ValueError('Probe does not use the checked helper API')
        imports -= set(paired['exports'])
    elif role == 'platform':
        api = {'guarded-platform-2': PLATFORM_API, 'guarded-platform-3': PLATFORM_V3_API,
               'guarded-platform-4': PLATFORM_V3_API}.get(
            actual['metadata'].get('version'))
        if (actual['metadata']['name'] != 'pen_gpu_platform' or actual['metadata'].get('depends', '') or
                api is None or
                imports - PLATFORM_IMPORTS or actual['platform_layout'] is None or
                set(actual['exports']) != api):
            raise ValueError('Unexpected guarded platform identity/layout/imports')
    elif role == 'pmu-observer':
        if (actual['metadata']['name'] != 'pen_gpu_pmu_observer' or
                actual['metadata'].get('depends', '') or
                actual['metadata'].get('version') != 'pmu-readonly-1' or
                actual['exports'] or imports - PMU_OBSERVER_IMPORTS or
                not {'regmap_read','syscon_node_to_regmap'} <= imports):
            raise ValueError('Unexpected PMU observer identity or non-read-only API')
    elif role == 'bootstrap':
        if (actual['metadata']['name'] != 'pen_gpu_bootstrap' or
                actual['metadata'].get('depends') != 'pen_gpu_power' or
                actual['metadata'].get('version') != 'bootstrap-1' or
                imports - BOOTSTRAP_IMPORTS or not BOOTSTRAP_PEER_API <= imports):
            raise ValueError('Bootstrap must use only the explicit prepare/return APIs')
        if peer is None:
            raise ValueError('Bootstrap requires its paired metadata/power helper')
        paired = verify(peer, stock, exports, 'helper')
        if not BOOTSTRAP_PEER_API <= set(paired['exports']):
            raise ValueError('Bootstrap helper is missing the paired policy/domain APIs')
        imports -= set(paired['exports'])
    else:
        raise ValueError('Unknown module role')
    if imports - set(exports):
        raise ValueError('Missing stock kernel exports: ' + ', '.join(sorted(imports - set(exports))))
    actual.update(module_scaffold_matches=True, role=role,
                  stock_scaffold_sha256=reference['sha256'],
                  full_driver_abi_accepted=False, hardware_accepted=False)
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', type=Path, required=True)
    parser.add_argument('--stock-module', type=Path, required=True)
    parser.add_argument('--kernel-exports', type=Path, required=True)
    parser.add_argument('--role', choices=('helper', 'helper-devfreq', 'probe', 'platform', 'bootstrap', 'pmu-observer'), required=True)
    parser.add_argument('--peer-helper', type=Path)
    args = parser.parse_args()
    exports = json.loads(args.kernel_exports.read_text())['exports']
    print(json.dumps(verify(args.module, args.stock_module, exports, args.role, args.peer_helper), indent=2))


if __name__ == '__main__':
    main()
