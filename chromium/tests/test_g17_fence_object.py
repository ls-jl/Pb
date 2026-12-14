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
"""Mutate copies of the actual ARM64 aggregate; no copy may be loaded."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from test_g17_result_object import VERIFIER, OBJECT, rewrite_call
from test_g17_ring_object import remove_instruction


def reject(path, reason):
    try:
        VERIFIER.verify(path, fence_owner=True)
    except ValueError as error:
        if reason not in str(error):
            raise
        return str(error)
    raise AssertionError('Invalid fence object accepted')


def edit_symbol(path, symbol, offset, *, word=None, kind=None):
    raw=bytearray(path.read_bytes())
    with path.open('rb') as handle:
        elf=ELFFile(handle)
        rows=elf.get_section_by_name('.symtab').get_symbol_by_name(symbol)
        assert len(rows)==1
        row=rows[0];at=row['st_value']+offset
        if word is not None:
            struct.pack_into('<I',raw,elf.get_section(row['st_shndx'])['sh_offset']+at,word)
        if kind is not None:
            matches=[]
            for section in elf.iter_sections():
                if not isinstance(section,RelocationSection) or section['sh_info']!=row['st_shndx']:
                    continue
                for index,relocation in enumerate(section.iter_relocations()):
                    if relocation['r_offset']==at:
                        matches.append((section['sh_offset']+index*section['sh_entsize']+8,
                                        (relocation['r_info_sym']<<32)|kind))
            assert len(matches)==1
            struct.pack_into('<Q',raw,*matches[0])
    path.write_bytes(raw)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,fence_owner=True)
    failures={'old_target':reject(args.control,'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-fence-object-') as tmp:
        root=Path(tmp);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)

        def check(name,reason):
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt))
            failures[name]=reject(local,reason)

        for name in ('kbase_fence_out_new->pen_mali_fence_alloc',
                     'pen_mali_fence_alloc->try_module_get',
                     'pen_mali_fence_alloc->module_put',
                     'pen_mali_fence_free_rcu->kfree',
                     'pen_mali_fence_free_rcu->module_put',
                     'kbase_driver_exit->rcu_barrier'):
            target.write_bytes(raw)
            remove_instruction(target,passed['functions'][name],remove_relocation=True)
            check('missing_'+name,'lacks required call')
        target.write_bytes(raw)
        edit_symbol(target,'pen_mali_fence_release',16,word=0x94000000,kind=283)
        check('release_call_not_tail','exact ARM64 tail transfer')
        target.write_bytes(raw)
        edit_symbol(target,'pen_mali_fence_release',4,word=0xd1002000)
        check('wrong_wrapper_offset','exact ARM64 tail transfer')
        target.write_bytes(raw)
        edit_symbol(target,'pen_mali_fence_release',8,kind=276)
        check('wrong_callback_relocation','incorrect callback/branch relocations')
        target.write_bytes(raw)
        with target.open('rb') as stream:
            elf=ELFFile(stream)
            row=elf.get_section_by_name('.symtab').get_symbol_by_name('kbase_fence_ops')[0]
            offsets=[]
            for section in elf.iter_sections():
                if not isinstance(section,RelocationSection) or section['sh_info']!=row['st_shndx']:
                    continue
                symbols=elf.get_section(section['sh_link'])
                for rel in section.iter_relocations():
                    if (row['st_value']<=rel['r_offset']<row['st_value']+row['st_size'] and
                            symbols.get_symbol(rel['r_info_sym']).name=='pen_mali_fence_release'):
                        offsets.append(rel['r_offset']-row['st_value'])
        assert len(offsets)==1
        edit_symbol(target,'kbase_fence_ops',offsets[0],kind=0)
        check('unbound_release_ops','do not bind')
        target.write_bytes(raw)
        edit_symbol(target,'kbase_fence_ops',offsets[0],kind=258)
        check('wrong_release_pointer_width','do not bind')
        target.write_bytes(raw)
        # Swap both actual relocation targets, retaining one call to each API.
        rewrite_call(target,'pen_mali_fence_free_rcu','kfree','try_module_get')
        rewrite_call(target,'pen_mali_fence_free_rcu','module_put','kfree')
        rewrite_call(target,'pen_mali_fence_free_rcu','try_module_get','module_put')
        check('module_put_before_free','does not free before')
        target.write_bytes(raw)
        failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_call_instructions_and_relocations_mutated=True,
        hardware_accepted=False,global_reset_retirement_complete=False),indent=2))


if __name__=='__main__':
    main()
