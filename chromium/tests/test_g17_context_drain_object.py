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
"""Verify actual ARM64 context admission/drain/close edges; mutate private copies."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from test_g17_result_object import VERIFIER, OBJECT, rewrite_call
from test_g17_ring_object import remove_instruction


def reject(path,reason):
    try:VERIFIER.verify(path,context_drain=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid context-drain object accepted')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    parser.add_argument('--double-read-control',type=Path)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,context_drain=True)
    failures={'old_target':reject(args.control,'explicit candidate target')}
    if args.double_read_control:
        failures['draft_double_clock_read']=reject(args.double_read_control,'repeated clock reads')
    with tempfile.TemporaryDirectory(prefix='pen-context-drain-object-') as tmp:
        root=Path(tmp);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)

        def check(name,reason):
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,reason)

        for edge in ('kbase_device_misc_init->pen_mali_context_device_init',
                'kbase_create_context->pen_mali_context_track_begin',
                'kbase_create_context->pen_mali_context_publish_checked',
                'kbase_create_context->kbase_destroy_context',
                'pen_mali_context_begin_destroy->pen_mali_context_close_begin_locked',
                'pen_mali_context_term->pen_mali_context_track_end',
                'kbase_destroy_context->pen_mali_context_close_end',
                'kbasep_reset_quiesce->pen_mali_context_drain_all',
                'pen_mali_context_drain_live->flush_workqueue',
                'pen_mali_context_close_end->__wake_up'):
            target.write_bytes(raw);remove_instruction(target,passed['functions'][edge],remove_relocation=True)
            check('missing_'+edge,'lacks required call')
        target.write_bytes(raw)
        remove_instruction(target,passed['functions']['pen_mali_context_drain_all->pen_mali_context_drain_live'],remove_relocation=False)
        check('missing_actual_live_drain','lacks required call')
        target.write_bytes(raw)
        remove_instruction(target,passed['functions']['pen_mali_context_drain_live->schedule_timeout'],remove_relocation=True)
        check('missing_one_independent_wait','both independent job/scheduled waits')
        target.write_bytes(raw)
        edge=dict(passed['functions']['pen_mali_context_drain_all->mutex_lock'])
        edge['calls']=edge['calls'][-1:]
        remove_instruction(target,edge,remove_relocation=True)
        check('missing_final_signaller_join','final-signaller locks')
        target.write_bytes(raw)
        rewrite_call(target,'kbase_destroy_context','kbase_pm_context_idle_for_teardown','try_module_get')
        rewrite_call(target,'kbase_destroy_context','pen_mali_context_close_end','kbase_pm_context_idle_for_teardown')
        rewrite_call(target,'kbase_destroy_context','try_module_get','pen_mali_context_close_end')
        check('close_lease_before_pm_idle','before its final PM idle')
        target.write_bytes(raw)
        failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_call_bytes_and_relocations_mutated=True,hardware_accepted=False,
        global_pm_and_reset_pin_return_complete=False),indent=2))


if __name__=='__main__':main()
