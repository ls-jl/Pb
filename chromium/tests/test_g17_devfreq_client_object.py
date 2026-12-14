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
"""Inspect and mutate real ARM64 Mali registration, detach and table returns."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from test_g17_result_object import VERIFIER, OBJECT


def verify(receipt_path):
    receipt = json.loads(receipt_path.read_bytes())
    if receipt['inputs']['target'] != 'g17-devfreq-owner':
        raise ValueError('Explicit devfreq client candidate required')
    inherited = VERIFIER.verify(receipt_path, pm_drain=True)
    path = Path(receipt['output']) / OBJECT
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt['object_sha256']:
        raise ValueError('Aggregate hash mismatch')
    regions = {}; calls = {}
    with path.open('rb') as handle:
        elf = ELFFile(handle); symbols = elf.get_section_by_name('.symtab')
        if symbols.get_symbol_by_name('kbase_devfreq_exit'):
            raise ValueError('Legacy client exit callback remains')
        if any(s.name in ('devfreq_add_device', 'devfreq_remove_device') and s['st_shndx'] == 'SHN_UNDEF'
               for s in symbols.iter_symbols()):
            raise ValueError('Raw core registration remains')

        def method(name):
            rows = [r for r in symbols.get_symbol_by_name(name) or []
                    if r['st_info']['type'] == 'STT_FUNC' and isinstance(r['st_shndx'], int)]
            if len(rows) != 1:
                raise ValueError('Actual client method missing: ' + name)
            return rows[0]

        def edge(caller, callee):
            row = method(caller); found = []
            for section in elf.iter_sections():
                if not isinstance(section, RelocationSection) or section['sh_info'] != row['st_shndx']:
                    continue
                table = elf.get_section(section['sh_link'])
                for r in section.iter_relocations():
                    if (row['st_value'] <= r['r_offset'] < row['st_value'] + row['st_size'] and
                            r['r_info_type'] == 283 and table.get_symbol(r['r_info_sym']).name == callee):
                        data = elf.get_section(row['st_shndx']).data()
                        if struct.unpack_from('<I', data, r['r_offset'])[0] != 0x94000000:
                            raise ValueError('Required client relocation is not BL: ' + callee)
                        found.append(r['r_offset'])
            if len(found) != 1:
                raise ValueError('Required client call missing: ' + caller + '->' + callee)
            calls[caller + '->' + callee] = found[0]
            return found[0]

        def region(name, caller, words):
            row = method(caller); section = elf.get_section(row['st_shndx']); data = section.data()
            found = [at for at in range(row['st_value'], row['st_value'] + row['st_size'] - len(words) * 4 + 1, 4)
                     if list(struct.unpack_from('<' + 'I' * len(words), data, at)) == words]
            if len(found) != 1:
                raise ValueError('Pinned client ownership sequence changed: ' + name)
            regions[name] = dict(at=found[0], file_offset=section['sh_offset'] + found[0], words=words)
            return found[0]

        init_add = edge('kbase_devfreq_init', 'pen_gpu_devfreq_add')
        init_remove = edge('kbase_devfreq_init', 'pen_gpu_devfreq_remove')
        term_remove = edge('kbase_devfreq_term', 'pen_gpu_devfreq_remove')
        cooling = edge('kbase_devfreq_term', 'devfreq_cooling_unregister')
        notifier = edge('kbase_devfreq_term', 'devfreq_unregister_opp_notifier')
        region('add-arguments', 'kbase_devfreq_init',
               [0xf9401360, 0xd2846b03, 0xaa1303e2, 0x8b030361, 0x94000000, 0xf911cf60])
        at = regions['add-arguments']['at']
        if at + 16 != init_add:
            raise ValueError('Client add arguments do not bind the real call')
        for name, caller, words, call in (
            ('error-detach', 'kbase_devfreq_init',
             [0xf951cf60, 0xf900541f, 0xf9401360, 0xf951cf61, 0x94000000, 0xf911cf7f], init_remove),
            ('normal-detach', 'kbase_devfreq_term',
             [0xf951ce60, 0xf900541f, 0xf9401260, 0xf951ce61, 0x94000000, 0xf911ce7f], term_remove)):
            if region(name, caller, words) + 16 != call:
                raise ValueError('Client detach arguments do not bind the real call')
        table = region('normal-table-return', 'kbase_devfreq_term', [0xf951c660, 0x94000000, 0xf911c67f])
        region('normal-model-return', 'kbase_devfreq_term', [0xf9520660, 0x94000000, 0xf912067f])
        region('error-model-return', 'kbase_devfreq_init', [0xf9520760, 0x2a1503f3, 0x94000000, 0xf912077f])
        term = method('kbase_devfreq_term'); worker = method('kbase_devfreq_work_term')
        data = elf.get_section(term['st_shndx']).data(); joins = []
        for at in range(term['st_value'], term['st_value'] + term['st_size'], 4):
            word = struct.unpack_from('<I', data, at)[0]
            if word & 0xfc000000 != 0x94000000:
                continue
            immediate = word & 0x3ffffff
            if immediate & (1 << 25): immediate -= 1 << 26
            if term['st_shndx'] == worker['st_shndx'] and at + immediate * 4 == worker['st_value']:
                joins.append(at)
        if len(joins) != 1 or not cooling < notifier < joins[0] < term_remove < table:
            raise ValueError('Client term join/detach/free ordering changed')
        work_join = dict(at=joins[0], file_offset=elf.get_section(term['st_shndx'])['sh_offset'] + joins[0])
    return dict(regions=regions, calls=calls, work_join=work_join,
                inherited_pm_checks=inherited['pm_failure_drain_calls_and_pinned_arguments_verified'],
                pinned_gcc_jm_templates_only=True, full_error_control_flow_requires_source_tests=True,
                fatal_devfreq_and_global_reset_retirement_pending=True, driver_loading_allowed=False,
                hardware_accepted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    original = args.candidate.read_bytes(); receipt = json.loads(original)
    source = Path(receipt['output']) / OBJECT; raw = source.read_bytes()
    passed = verify(args.candidate); rejected = []
    try:
        verify(args.control)
    except ValueError as error:
        assert 'Explicit devfreq client' in str(error)
    else:
        raise AssertionError('Parent target accepted as client integration')
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-client-native-') as tmp:
        root = Path(tmp); target = root / OBJECT; target.parent.mkdir(parents=True)
        local = root / 'receipt.json'; receipt['output'] = str(root)

        def check(changed, name, expected):
            target.write_bytes(changed)
            receipt['object_sha256'] = hashlib.sha256(changed).hexdigest()
            local.write_text(json.dumps(receipt))
            try:
                verify(local)
            except ValueError as error:
                if expected not in str(error): raise
                rejected.append(name)
            else:
                raise AssertionError('Actual ownership mutation accepted: ' + name)

        for name, region in passed['regions'].items():
            for index in range(len(region['words'])):
                changed = bytearray(raw)
                struct.pack_into('<I', changed, region['file_offset'] + index * 4, 0xd503201f)
                expected = 'ownership sequence'
                if region['words'][index] == 0x94000000:
                    expected = ('not BL' if name in ('add-arguments', 'error-detach', 'normal-detach')
                                else 'matching branch instruction')
                check(changed, name + ':' + str(index), expected)
        changed = bytearray(raw)
        struct.pack_into('<I', changed, passed['work_join']['file_offset'], 0xd503201f)
        check(changed, 'missing-work-join', 'join/detach/free ordering')
    assert source.read_bytes() == raw and args.candidate.read_bytes() == original
    print(json.dumps(dict(candidate=passed, failed_controls=rejected, parent_refused=True,
        actual_arm64_instructions_mutated=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
