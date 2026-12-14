#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Check pinned GCC/JM devfreq publication instructions; never authorize loading."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from verify_g17_mmio_object import verify as verify_inherited


def verify(receipt_path):
    receipt = json.loads(receipt_path.read_bytes())
    if receipt['inputs']['target'] != 'g17-devfreq-publication':
        raise ValueError('Requires explicit devfreq publication candidate')
    inherited = verify_inherited(receipt_path, pm_drain=True)
    path = Path(receipt['output']) / 'module/drivers/gpu/arm/bifrost/bifrost_kbase.o'
    regions = {}
    with path.open('rb') as handle:
        elf = ELFFile(handle)
        symbols = elf.get_section_by_name('.symtab')

        def method(name):
            rows = [r for r in symbols.get_symbol_by_name(name) or []
                    if r['st_info']['type'] == 'STT_FUNC' and isinstance(r['st_shndx'], int)]
            if len(rows) != 1:
                raise ValueError('Missing/ambiguous production method: ' + name)
            row = rows[0]
            data = elf.get_section(row['st_shndx']).data()
            return row, data[row['st_value']:row['st_value'] + row['st_size']]

        def region(name, words):
            row, data = method(name)
            candidates = [at for at in range(0, len(data) - 4 * len(words) + 1, 4)
                          if all(word is None or struct.unpack_from('<I', data, at + 4 * i)[0] == word
                                 for i, word in enumerate(words))]
            if len(candidates) != 1:
                raise ValueError('Pinned publication/error instruction sequence changed: ' + name)
            at = row['st_value'] + candidates[0]
            result = dict(section=row['st_shndx'], start=row['st_value'], at=at,
                          words=[struct.unpack_from('<I', data, candidates[0] + 4 * i)[0]
                                 for i in range(len(words))])
            regions[name] = result
            return result

        def direct_call(region, index, callee):
            at = region['at'] + index * 4
            word = region['words'][index]
            if word & 0xfc000000 != 0x94000000:
                raise ValueError('Expected actual BL instruction: ' + callee)
            matches = []
            for rels in elf.iter_sections():
                if not isinstance(rels, RelocationSection) or rels['sh_info'] != region['section']:
                    continue
                table = elf.get_section(rels['sh_link'])
                matches += [table.get_symbol(r['r_info_sym']).name for r in rels.iter_relocations()
                            if r['r_offset'] == at and r['r_info_type'] == 283]
            if matches:
                if matches != [callee]:
                    raise ValueError('Wrong native call target: ' + callee)
                return
            immediate = word & 0x3ffffff
            if immediate & (1 << 25):
                immediate -= 1 << 26
            destination = at + 4 * immediate
            if not any(r['st_shndx'] == region['section'] and r['st_value'] == destination
                       for r in symbols.get_symbol_by_name(callee) or []):
                raise ValueError('Wrong same-section native call: ' + callee)

        def work_callback(region, index):
            rows = symbols.get_symbol_by_name('kbase_devfreq_suspend_resume_worker') or []
            if len(rows) != 1:
                raise ValueError('Missing/ambiguous actual devfreq worker')
            row = rows[0]
            actual = []
            for rels in elf.iter_sections():
                if not isinstance(rels, RelocationSection) or rels['sh_info'] != region['section']:
                    continue
                table = elf.get_section(rels['sh_link'])
                for rel in rels.iter_relocations():
                    if rel['r_offset'] not in (region['at'] + index * 4, region['at'] + (index + 1) * 4):
                        continue
                    symbol = table.get_symbol(rel['r_info_sym'])
                    actual.append((rel['r_offset'], rel['r_info_type'], symbol['st_shndx'],
                                   symbol['st_value'] + rel['r_addend']))
            expected = [(region['at'] + (index + i) * 4, kind, row['st_shndx'], row['st_value'])
                        for i, kind in enumerate((275, 277))]
            if sorted(actual) != expected:
                raise ValueError('Initialized work does not point at actual devfreq worker')

        # Nonzero callback W0 jumps straight to the register-only epilogue,
        # preserving W0 and bypassing both resumed publication and enqueue.
        resume = region('kbase_device_runtime_resume', [
            0xd63f0020, 0x35000180, 0x91400a60, 0x52800021, 0x390d0001,
            0xf951ce60, 0xb4000080, 0xaa1303e0, 0x52800041, 0x94000000,
            0x52800000, 0x14000002, 0x12800240, 0xf9400bf3, 0xa8c27bfd, 0xd65f03c0])
        direct_call(resume, 9, 'kbase_devfreq_enqueue_work')
        # GCC inlines work_init into devfreq_init. Exact offsets are private
        # pinned-layout evidence: work at9240, pointer9232, types9272, lock10320.
        init = region('kbase_devfreq_init', [
            0xb27b7be0, 0xd2848402, 0xf9120f60, 0x8b020360, 0xf9121360,
            0xd2850a01, 0xf9001680, 0x90000000, 0x91000000, 0xf9121b60,
            0x8b010375, 0xaa1503e0, None, 0xd2c00041, 0xf9120b73,
            0xf9121f61, 0xaa0003e1, 0xaa1503e0, None])
        direct_call(init, 12, '__raw_spin_lock_irqsave')
        direct_call(init, 18, '__raw_spin_unlock_irqrestore')
        work_callback(init, 7)
        # NULL publication and lock release precede the conditional join.
        term = region('kbase_devfreq_work_term', [
            0xf9520a63, 0xf9120a7f, 0xaa0003e1, 0xaa1403e0, None,
            0xb4000063, 0xaa0303e0, 0x94000000, 0xa94153f3, 0xa8c27bfd, 0xd65f03c0])
        direct_call(term, 4, '__raw_spin_unlock_irqrestore')
        direct_call(term, 7, 'destroy_workqueue')
    return dict(receipt_sha256=hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
                object_sha256=receipt['object_sha256'], regions=regions,
                inherited_pm_checks=inherited['pm_failure_drain_calls_and_pinned_arguments_verified'],
                pinned_gcc_jm_templates_only=True, devfreq_dvfs_optional_configs_require_source_tests=True,
                reference_and_profile_retirement_complete=False, driver_loading_allowed=False,
                hardware_accepted=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.receipt), indent=2))
