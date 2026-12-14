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
"""Real AArch64 ring-retirement calls and context-wait corruption controls."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from test_g17_result_object import VERIFIER,OBJECT,rewrite_call


def reject(path,reason):
    try:VERIFIER.verify(path,ring_retire=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid ring-retirement object passed')


def remove_instruction(path, function, *, remove_relocation):
    offset=function['calls'][0];raw=bytearray(path.read_bytes())
    with path.open('rb')as handle:
        elf=ELFFile(handle);section=elf.get_section(function['section'])
        struct.pack_into('<I',raw,section['sh_offset']+offset,0xd503201f)
        if remove_relocation:
            matches=[]
            for relocations in elf.iter_sections():
                if not isinstance(relocations,RelocationSection)or relocations['sh_info']!=function['section']:continue
                for i,relocation in enumerate(relocations.iter_relocations()):
                    if relocation['r_offset']==offset and relocation['r_info_type']in (282,283):
                        matches.append((relocations['sh_offset']+i*relocations['sh_entsize']+8,relocation['r_info_sym']<<32))
            if len(matches)!=1:raise AssertionError('Expected one real call relocation')
            struct.pack_into('<Q',raw,*matches[0])
    path.write_bytes(raw)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,ring_retire=True)
    failures={'old_object':reject(args.control,'Missing/ambiguous actual function')}
    with tempfile.TemporaryDirectory(prefix='pen-ring-object-')as temporary:
        root=Path(temporary);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)
        for name,caller,old,new in (
            ('ordinary_reset_instead_of_fatal','kbasep_reset_quiesce','kbase_backend_fail_quiesced_jobs','kbase_backend_reset'),
            ('missing_cancel_completion','kbase_backend_fail_quiesced_jobs','kbase_jm_complete','kbase_pm_context_idle')):
            target.write_bytes(raw);rewrite_call(target,caller,old,new)
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,'lacks required call')
        edge=passed['functions']['kbase_jm_wait_for_zero_jobs->schedule']
        for remove_relocation in (False,True):
            target.write_bytes(raw);remove_instruction(target,edge,remove_relocation=remove_relocation)
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest();local.write_text(json.dumps(receipt))
            failures['missing_condition_wait'if remove_relocation else'fake_call_metadata']=reject(local,
                'both independent condition waits'if remove_relocation else'no matching branch instruction')
        target.write_bytes(raw);failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:raise RuntimeError('Original input changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_call_bytes_and_relocations_mutated=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
