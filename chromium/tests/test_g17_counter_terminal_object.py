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
"""Real ARM64 terminal-return edges; mutations are private, never loadable."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from test_g17_result_object import VERIFIER, OBJECT
from test_g17_ring_object import remove_instruction


def reject(path, text):
    try:
        VERIFIER.verify(path,counter_terminal=True)
    except ValueError as error:
        if text not in str(error):raise
        return str(error)
    raise AssertionError('Invalid terminal object was accepted')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,counter_terminal=True)
    failures={'old_target':reject(args.control,'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-counter-terminal-object-') as temporary:
        root=Path(temporary);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)
        for name in ('kbasep_reset_quiesce->pen_mali_counter_release_failed',
                'pen_mali_counter_release_failed->kbase_hwcnt_context_release_failed_disable',
                'kbase_hwcnt_context_release_failed_disable->mutex_lock',
                'kbase_hwcnt_context_release_failed_disable->mutex_unlock'):
            target.write_bytes(raw);edge=passed['functions'][name]
            remove_instruction(target,edge,remove_relocation=True)
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest();local.write_text(json.dumps(receipt))
            failures['missing_'+name]=reject(local,'lacks required call')
        target.write_bytes(raw)
        first=passed['functions']['kbasep_reset_quiesce->pen_mali_counter_wait']
        second=passed['functions']['kbasep_reset_quiesce->pen_mali_counter_release_failed']
        assert first['section']==second['section'] and len(first['calls'])==len(second['calls'])==1
        with target.open('rb') as stream:
            elf=ELFFile(stream);locations=[]
            for section in elf.iter_sections():
                if isinstance(section,RelocationSection) and section['sh_info']==first['section']:
                    for index,relocation in enumerate(section.iter_relocations()):
                        if relocation['r_offset'] in (first['calls'][0],second['calls'][0]):
                            locations.append((section['sh_offset']+index*section['sh_entsize'],relocation['r_offset']))
        assert len(locations)==2
        with target.open('r+b') as stream:
            for location,offset in locations:
                stream.seek(location);stream.write((second['calls'][0] if offset==first['calls'][0] else first['calls'][0]).to_bytes(8,'little'))
        receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest();local.write_text(json.dumps(receipt))
        failures['return_before_join']=reject(local,'not after physical/worker drain')
        target.write_bytes(raw)
        failures['digest_mismatch']=reject(local,'does not match')
    if source.read_bytes()!=raw or args.candidate.read_bytes()!=original:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        native_call_and_relocation_order_mutations=True,hardware_accepted=False,
        global_pm_module_reset_leases_complete=False),indent=2))


if __name__=='__main__':main()
