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
"""Exercise the verifier against real ARM64 objects and corrupted call relocations."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

PROJECT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location('g17_result_verifier',
    PROJECT/'chromium/scripts/verify_g17_mmio_object.py')
VERIFIER=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)
OBJECT=Path('module/drivers/gpu/arm/bifrost/bifrost_kbase.o')


def reject(receipt, reason):
    try:
        VERIFIER.verify(receipt,reset_result=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid object passed: '+reason)


def rewrite_call(path, caller, old, new):
    raw=bytearray(path.read_bytes());locations=[]
    with path.open('rb')as handle:
        elf=ELFFile(handle);symbols=elf.get_section_by_name('.symtab')
        functions=symbols.get_symbol_by_name(caller)or []
        if len(functions)!=1:raise AssertionError('Ambiguous caller')
        function=functions[0]
        for section in elf.iter_sections():
            if not isinstance(section,RelocationSection)or section['sh_info']!=function['st_shndx']:continue
            table=elf.get_section(section['sh_link'])
            replacements=[i for i,s in enumerate(table.iter_symbols())if s.name==new]
            if len(replacements)!=1:raise AssertionError('Ambiguous replacement')
            for index,relocation in enumerate(section.iter_relocations()):
                if (relocation['r_info_type']in (282,283)and
                    function['st_value']<=relocation['r_offset']<function['st_value']+function['st_size']and
                    table.get_symbol(relocation['r_info_sym']).name==old):
                    locations.append((section['sh_offset']+index*section['sh_entsize']+8,
                        (replacements[0]<<32)|relocation['r_info_type']))
    if len(locations)!=1:raise AssertionError('Expected one real call to corrupt')
    for offset,value in locations:struct.pack_into('<Q',raw,offset,value)
    path.write_bytes(raw)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args()
    candidate=args.candidate.resolve();control=args.control.resolve()
    original=candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(candidate,reset_result=True)
    failures={'old_object':reject(control,'Missing/ambiguous actual function')}
    with tempfile.TemporaryDirectory(prefix='pen-result-object-')as temporary:
        root=Path(temporary);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)
        mutations=(
            ('diagnostic_uses_retirement','kbase_device_debugfs_reset_write',
             'kbase_reset_gpu_wait_result','kbase_reset_gpu_wait','wait crossed'),
            ('retirement_uses_diagnostic','kbase_jm_wait_for_zero_jobs',
             'kbase_reset_gpu_wait','kbase_reset_gpu_wait_result','wait crossed'),
            ('missing_error_read','kbase_reset_gpu_wait_result',
             'pen_mali_pm_error','kbase_reset_gpu_wait','lacks required call'),
        )
        for name,caller,old,new,reason in mutations:
            target.write_bytes(raw);rewrite_call(target,caller,old,new)
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt))
            failures[name]=reject(local,reason)
        target.write_bytes(raw)
        failures['digest_mismatch']=reject(local,'does not match')
    if candidate.read_bytes()!=original or source.read_bytes()!=raw:
        raise RuntimeError('Original candidate changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_relocations_mutated=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
