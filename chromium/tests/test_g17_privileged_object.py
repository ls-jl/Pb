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
"""Mutate private copies of the real ARM64 privileged-owner aggregate."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from test_g17_result_object import VERIFIER, OBJECT, rewrite_call
from test_g17_ring_object import remove_instruction
from test_g17_fence_object import edit_symbol


def reject(path,reason):
    try:VERIFIER.verify(path,privileged=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid privileged aggregate accepted')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,privileged=True)
    failures={'old_target':reject(args.control,'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-privileged-object-') as tmp:
        root=Path(tmp);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)

        def check(name,reason):
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,reason)

        for key in ('kbasep_reset_failed->pen_mali_privileged_wake_failed',
                'pen_mali_context_drain_live->pen_mali_privileged_retire',
                'pen_mali_privileged_retire->kbasep_js_release_privileged_ctx',
                'pen_mali_privileged_wake_failed->__wake_up',
                'kbasep_js_release_privileged_ctx->kbase_pm_context_active_for_teardown',
                'kbasep_js_release_privileged_ctx->kbasep_js_runpool_release_ctx',
                'kbasep_js_release_privileged_ctx->kbase_pm_context_idle_for_teardown',
                'kbasep_js_release_privileged_ctx->__wake_up',
                'kbase_backend_use_ctx->pen_mali_pm_job_error',
                'kbase_backend_use_ctx->kbase_ctx_sched_retain_ctx_refcount',
                'kbasep_hwcnt_backend_jm_init->kbasep_js_schedule_privileged_ctx',
                'kbasep_hwcnt_backend_jm_destroy->kbasep_js_release_privileged_ctx',
                'kbase_dummy_job_wa_load->kbasep_js_schedule_privileged_ctx',
                'kbase_dummy_job_wa_load->kbasep_js_release_privileged_ctx',
                'kbase_js_sched->pen_mali_pm_job_error',
                'kbasep_js_schedule_privileged_ctx->schedule'):
            target.write_bytes(raw);remove_instruction(target,passed['functions'][key],remove_relocation=True)
            check('missing_'+key,'lacks required call')
        target.write_bytes(raw)
        remove_instruction(target,passed['functions']['kbasep_js_schedule_privileged_ctx->pen_mali_pm_job_error'],remove_relocation=True)
        check('missing_request_gate','lacks admission, wait and final failure checks')
        for caller,a,b,reason in (
                ('kbasep_js_release_privileged_ctx','kbase_pm_context_active_for_teardown','kbasep_js_runpool_release_ctx','Privileged lifetime/PM ordering'),
                ('kbasep_reset_quiesce','__wake_up','pen_mali_counter_wait','Actual counter lacks stop/abort/join')):
            target.write_bytes(raw)
            rewrite_call(target,caller,a,'try_module_get')
            rewrite_call(target,caller,b,a)
            rewrite_call(target,caller,'try_module_get',b)
            check('swapped_'+caller,reason)
        for caller,guard in passed['privileged_client_error_branches'].items():
            edge=passed['functions'][caller+'->kbasep_js_schedule_privileged_ctx']
            with source.open('rb') as stream:
                from elftools.elf.elffile import ELFFile
                elf=ELFFile(stream);word=struct.unpack_from('<I',elf.get_section(edge['section']).data(),guard['branch'])[0]
            for name,value in (('missing',0xd503201f),('inverted',word^(1<<24))):
                target.write_bytes(raw)
                edit_symbol(target,caller,guard['branch']-edge['start'],word=value)
                check(name+'_error_branch_'+caller,'does not save/check the request error')
        target.write_bytes(raw)
        failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_instructions_relocations_and_client_branches_mutated=True,
        hardware_accepted=False,global_reset_pm_and_module_leases_returned=False),indent=2))


if __name__=='__main__':main()
