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
"""Independent, read-only comparison of rebuilt heaps to the pre-extraction cohort.

The old receipts identify comparison controls only, never new packaging inputs.
No loading, live firmware identity, human sign-off or permission is inferred.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile
from inspect_gpu_module import inspect
from inspect_stock_kernel_exports import inspect_image, parse_kallsyms

CONTROLS = {
    'pen_system_heap.ko': '8e83d1ed2a020813c8736b16deabaca910f7529afbb551e34a13cf680f1ef2c3',
    'pen_system_heap419.ko': '568ca73d08a282a4bd0c50712bd84cc6d7bb6e5d46e4ffd3b77c8f1a2c029be6',
}


def require(ok, reason):
    if not ok:
        raise ValueError('Heap audit: ' + reason)


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def sections(path):
    with path.open('rb') as stream:
        return {s.name: s.data() for s in ELFFile(stream).iter_sections()}


def layouts(path, expected):
    rows = {}
    with path.open('rb') as stream:
        for cu in ELFFile(stream).get_dwarf_info().iter_CUs():
            for die in cu.iter_DIEs():
                if die.tag != 'DW_TAG_structure_type':
                    continue
                name = die.attributes.get('DW_AT_name')
                size = die.attributes.get('DW_AT_byte_size')
                if not name or not size or name.value.decode() not in expected:
                    continue
                fields = []
                for child in die.iter_children():
                    if child.tag == 'DW_TAG_member':
                        field = child.attributes.get('DW_AT_name')
                        loc = child.attributes.get('DW_AT_data_member_location')
                        fields.append([field.value.decode() if field else '?', loc.value if loc else None])
                row = dict(size=size.value, members=fields)
                require(rows.setdefault(name.value.decode(), row) == row, 'ambiguous DWARF')
    require(rows == expected, 'resident ABI mismatch: ' + str(path))
    return rows


def legacy_abi(root, receipt, baseline, module, actual, image):
    audit = root/'candidate-audit.json'
    require(sha(audit) == receipt['kernel_abi_audit_sha256'], 'wrong baseline ABI audit')
    old = json.loads(audit.read_bytes())
    require(old['module']['sha256'] == sha(baseline) and
            old['image_sha256'] == hashlib.sha256(image).hexdigest(), 'reference mismatch')
    resident = root/'hci_uart.ko'
    stock = inspect(resident)
    for key in ('module_bytes', 'name_offset', 'neutral_scaffold_sha256', 'relocations'):
        require(stock[key] == actual[key], 'resident scaffold mismatch: ' + key)
    require(stock['metadata']['vermagic'] == actual['metadata']['vermagic'], 'resident vermagic')
    expected = old['matched_resident_layouts']
    require(len(expected) == 12 and len(old['functions']) == 17, 'incomplete reference ABI')
    layouts(resident, expected)
    measured = layouts(module, expected)
    for name, row in old['functions'].items():
        start, size = row['offset'], row['size']
        require(0 <= start < start + size <= len(image) and
                hashlib.sha256(image[start:start + size]).hexdigest() == row['sha256'],
                'changed archived callback: ' + name)
    return dict(resident_sha256=sha(resident), matched_resident_layouts=measured,
                callback_hashes=old['functions'], reference_audit_sha256=sha(audit))


def compare_sections(baseline, module, legacy):
    old, new = sections(baseline), sections(module)
    require(old.keys() == new.keys(), 'ELF section inventory')
    changed = sorted(key for key in old if old[key] != new[key])
    if not legacy:
        require(sha(baseline) == sha(module), '5.10 binary no longer reproduces')
        return changed
    # 4.19 embeds source paths and WARN_ON line numbers even outside DWARF.
    for key in changed:
        require(key.startswith(('.debug_', '.rela.debug_')) or key in
                ('.note.gnu.build-id', '.symtab', '.rodata.str', '__bug_table'),
                'unexpected section change: ' + key)
    def warnings(data):
        return [(pc, file, flags) for pc, file, line, flags in
                struct.iter_unpack('<IIHH', data['__bug_table'])]
    require(warnings(old) == warnings(new), 'warning flags/relocations changed')
    names = [Path(p.decode()).name for p in new['.rodata.str'].rstrip(b'\0').split(b'\0')]
    require(len(names) == len(warnings(new)) and set(names) ==
            {'pen_system_heap419.c', 'pen_heap_buffer.h', 'dma-mapping.h'}, 'unexpected warning files')
    return changed


def symbols_without_warning_offsets(path):
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        result = []
        strings = elf.get_section_index('.rodata.str')
        data = elf.get_section(strings).data()
        for sym in elf.get_section_by_name('.symtab').iter_symbols():
            row = dict(sym.entry)
            if row['st_shndx'] == strings and row['st_info']['type'] == 'STT_NOTYPE':
                offset = row['st_value']
                require(0 <= offset < len(data) and (not offset or data[offset-1] == 0),
                        'warning string offset')
                row['st_value'] = data.count(b'\0', 0, offset)
            result.append((sym.name, row))
        return result


def audit(module, baseline, exports):
    legacy = module.name == 'pen_system_heap419.ko'
    control = baseline/'receipt.json'
    require(module.name in CONTROLS and sha(control) == CONTROLS[module.name],
            'wrong pre-extraction control')
    receipt = json.loads(control.read_bytes())
    original = baseline/'module'/module.name
    require(sha(original) == receipt['module_sha256' if legacy else 'binary_sha256'],
            'wrong control payload')
    expected, actual = inspect(original), inspect(module)
    for key in ('metadata', 'module_bytes', 'name_offset', 'neutral_scaffold_sha256',
                'relocations', 'initializer_hex', 'imports', 'exports'):
        require(actual[key] == expected[key], 'module mismatch: ' + key)
    require(not actual['exports'] and actual['metadata']['license'] == 'GPL v2' and
            actual['build_note_sha256'], 'wrong module identity')
    changed = compare_sections(original, module, legacy)
    root = exports.parent
    image = (root/'Image').read_bytes()
    symbols = (root/('kernel.kallsyms' if legacy else 'kallsyms.txt')).read_bytes()
    saved = json.loads(exports.read_bytes())
    if not legacy:
        require(sha(exports) == receipt['export_inspection_sha256'], 'wrong stock exports')
    else:
        require(symbols_without_warning_offsets(original) == symbols_without_warning_offsets(module),
                'symbol changes outside warning paths')
    live = parse_kallsyms(symbols.decode('ascii'))
    fresh = inspect_image(image, live, record_size=8 if legacy else 12)
    require(hashlib.sha256(symbols).hexdigest() == saved['kallsyms_sha256'] and
            all(fresh[k] == saved[k] for k in ('image_sha256', 'exports', 'tables', 'anchor_count')),
            'archived export tables do not reproduce')
    require(set(actual['imports']) <= fresh['exports'].keys(), 'missing stock exports')
    abi = legacy_abi(root, receipt, original, module, actual, image) if legacy else {}
    require(sha(module) == actual['sha256'], 'module changed while auditing')
    return dict(kind='pen-heap-independent-host-audit-v1', module=actual,
                baseline_receipt_sha256=sha(control), baseline_module_sha256=sha(original),
                changed_sections=changed, image_sha256=fresh['image_sha256'],
                kallsyms_sha256=saved['kallsyms_sha256'], export_inspection_sha256=sha(exports),
                export_count=len(fresh['exports']), anchor_count=fresh['anchor_count'],
                imports_verified=len(actual['imports']), legacy_abi=abi,
                tools={name: sha(Path(__file__).with_name(name)) for name in
                       ('audit_system_heap.py', 'inspect_gpu_module.py', 'inspect_stock_kernel_exports.py')},
                hardware_tested=False, module_loading_performed=False, loading_allowed=False,
                public_release_accepted=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('module', 'baseline', 'kernel-exports'):
        parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.module, args.baseline, args.kernel_exports), indent=2, sort_keys=True))
