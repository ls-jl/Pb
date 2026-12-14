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
"""Inspect and mutate actual ARM64 sampling-stop calls; never load this object."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from test_g17_result_object import VERIFIER,OBJECT,rewrite_call
from test_g17_ring_object import remove_instruction
from test_g17_fence_object import edit_symbol


def reject(path,reason):
    try:VERIFIER.verify(path,instrumentation=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid sampling-stop object accepted')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,instrumentation=True)
    failures={'old_target':reject(args.control,'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-instrumentation-object-') as tmp:
        root=Path(tmp);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)

        def check(name,reason):
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,reason)

        keys=['kbasep_reset_quiesce->pen_mali_instrumentation_stop',
            'pen_mali_instrumentation_stop->kbase_vinstr_fail',
            'pen_mali_instrumentation_stop->kbase_kinstr_prfcnt_fail']
        keys += [caller+'->'+callee for caller in ('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail')
            for callee in ('mutex_lock','mutex_unlock','hrtimer_cancel','cancel_work_sync')]
        for key in keys:
            target.write_bytes(raw);remove_instruction(target,passed['functions'][key],remove_relocation=True)
            check('missing_'+key,'lacks required call')
        for index,(caller,a,b) in enumerate((
                ('kbasep_reset_quiesce','pen_mali_counter_release_failed','pen_mali_instrumentation_stop'),
                ('kbasep_reset_quiesce','pen_mali_instrumentation_stop','pen_mali_context_cancel_all'),
                ('pen_mali_instrumentation_stop','kbase_vinstr_fail','kbase_kinstr_prfcnt_fail'),
                ('kbase_vinstr_fail','hrtimer_cancel','cancel_work_sync'),
                ('kbase_kinstr_prfcnt_fail','hrtimer_cancel','cancel_work_sync'))):
            target.write_bytes(raw)
            rewrite_call(target,caller,a,'try_module_get')
            rewrite_call(target,caller,b,a)
            rewrite_call(target,caller,'try_module_get',b)
            check('swapped_'+str(index),'Sampling producer stop/join order')
        for caller in ('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail'):
            target.write_bytes(raw);rewrite_call(target,caller,'mutex_unlock','module_put')
            check('unowned_module_put_'+caller,'wait crossed')
        for caller,guard in passed['sampling_failure_latch_and_resume_guards'].items():
            if caller.endswith('_fail'):
                edge=passed['functions'][caller+'->mutex_lock']
                for name,at,word in (('clear_instead_of_fail',guard['move'],0x52800000),
                        ('missing_latch',guard['store'],0xd503201f)):
                    target.write_bytes(raw);edit_symbol(target,caller,at-edge['start'],word=word)
                    check(name+'_'+caller,'failure latch is not set')
            else:
                edge=passed['functions'][caller+'->mutex_unlock']
                from elftools.elf.elffile import ELFFile
                with source.open('rb') as stream:
                    elf=ELFFile(stream);data=elf.get_section(edge['section']).data()
                    branch=struct.unpack_from('<I',data,guard['branch'])[0]
                for name,at,word in (('missing_branch',guard['branch'],0xd503201f),
                        ('inverted_branch',guard['branch'],branch^(1<<24)),
                        ('wrong_field',guard['load'],0x3940e260)):
                    target.write_bytes(raw);edit_symbol(target,caller,at-edge['start'],word=word)
                    check(name+'_'+caller,'resume lacks its terminal failure branch')
        target.write_bytes(raw);failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_call_instructions_and_relocations_mutated=True,
        rearm_gates_require_source_tests=True,hardware_accepted=False,
        global_reset_pm_and_module_leases_returned=False),indent=2))


if __name__=='__main__':main()
