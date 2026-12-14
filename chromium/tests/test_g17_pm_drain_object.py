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
"""Mutate the actual ARM64 PM aggregate; this never links or loads a KO."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from test_g17_result_object import VERIFIER,OBJECT,rewrite_call
from test_g17_ring_object import remove_instruction
from test_g17_fence_object import edit_symbol


def reject(path,reason):
    try:VERIFIER.verify(path,pm_drain=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid native PM drain accepted')


def redirect_one(path,function,at,new):
    raw=bytearray(path.read_bytes());matches=[]
    with path.open('rb') as h:
        elf=ELFFile(h)
        for rels in elf.iter_sections():
            if not isinstance(rels,RelocationSection) or rels['sh_info']!=function['section']:continue
            symbols=elf.get_section(rels['sh_link'])
            target=[i for i,s in enumerate(symbols.iter_symbols()) if s.name==new]
            assert len(target)==1
            for index,rel in enumerate(rels.iter_relocations()):
                if rel['r_offset']==at and rel['r_info_type'] in (282,283):
                    matches.append((rels['sh_offset']+index*rels['sh_entsize']+8,(target[0]<<32)|rel['r_info_type']))
    assert len(matches)==1
    struct.pack_into('<Q',raw,*matches[0]);path.write_bytes(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--control',type=Path,required=True)
    args=p.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,pm_drain=True);guards=passed['pm_failure_guards']
    failures={'old_target':reject(args.control,'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-pm-drain-object-') as tmp:
        root=Path(tmp);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)

        def check(name,reason):
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,reason)

        keys=('kbasep_reset_failed->pen_mali_pm_wake_failed','kbasep_reset_quiesce->pen_mali_pm_drain',
            'pen_mali_pm_wake_failed->__wake_up','pen_mali_pm_drain->hrtimer_cancel',
            'pen_mali_pm_drain->cancel_work_sync','pen_mali_pm_drain->kbase_hwcnt_context_enable',
            'pen_mali_pm_drain->mutex_lock','pen_mali_pm_drain->mutex_unlock','pen_mali_pm_drain->__wake_up',
            'kbase_reset_gpu_init->__init_waitqueue_head','kbase_hwaccess_pm_halt->pen_mali_pm_is_drained',
            'kbase_pm_wait_for_desired_state->pen_mali_pm_job_error','kbase_pm_wait_for_l2_powered->pen_mali_pm_job_error',
            'kbase_pm_wait_for_reset->pen_mali_pm_job_error','kbase_pm_protected_mode_disable->pen_mali_pm_job_error',
            'kbase_pm_protected_mode_disable->hrtimer_cancel','kbase_pm_update_state->pen_mali_pm_job_error',
            'shader_tick_timer_callback->pen_mali_pm_job_error','kbase_pm_gpu_poweroff_wait_wq->pen_mali_pm_job_error',
            'kbasep_reset_timeout_worker->kbase_pm_wait_for_desired_state')
        for key in keys:
            edge=passed['functions'][key];target.write_bytes(raw);remove_instruction(target,edge,remove_relocation=True)
            check('missing_'+key,'Incomplete native PM' if len(edge['calls'])>1 else 'lacks required call')
        for caller in ('pen_mali_pm_drain','pen_mali_pm_is_drained'):
            edge=passed['functions'][caller+'->pen_mali_pm_drain_ready_locked']
            target.write_bytes(raw);remove_instruction(target,edge,remove_relocation=False)
            check('missing_readiness_'+caller,'Incomplete native PM' if len(edge['calls'])>1 else 'lacks required call')
        for caller,a,b in (
                ('kbase_reset_gpu_init','__init_waitqueue_head','alloc_workqueue'),
                ('kbasep_reset_quiesce','pen_mali_context_drain_all','pen_mali_pm_drain')):
            target.write_bytes(raw);rewrite_call(target,caller,a,'try_module_get')
            rewrite_call(target,caller,b,a);rewrite_call(target,caller,'try_module_get',b)
            check('swapped_'+caller,'Native PM publication/join ordering')
        drain=passed['functions']['pen_mali_pm_drain->cancel_work_sync']
        for index,t in enumerate(guards['join_templates']):
            target.write_bytes(raw);edit_symbol(target,'pen_mali_pm_drain',
                t['call']-4*len(t['words'])-drain['start'],word=0xd503201f)
            check('wrong_resource_'+str(index),'join argument does not match')
        for name,at,word,reason in (
                ('clock_load',guards['optional_clock_load'],0xd503201f,'optional clock work'),
                ('clock_branch',guards['optional_clock_branch'],0x35000060,'optional clock work'),
                ('protected_load',guards['protected_load'],0x39608aa0,'protected counter put'),
                ('protected_branch',guards['protected_branch'],0x35000080,'protected counter put'),
                ('protected_clear',guards['protected_clear'],0xd503201f,'protected counter put')):
            target.write_bytes(raw);edit_symbol(target,'pen_mali_pm_drain',at-drain['start'],word=word)
            check('missing_'+name,reason)
        tail=passed['functions']['kbasep_reset_timeout_worker->kbase_pm_wait_for_desired_state']
        with source.open('rb') as h:
            e=ELFFile(h);branch=struct.unpack_from('<I',e.get_section(tail['section']).data(),guards['tail_branch'])[0]
        for name,at,word,reason in (
                ('save',guards['tail_save'],0xd503201f,'preserve/check the PM error'),
                ('zero',guards['tail_save'],0x52800000|guards['tail_register'],'preserve/check the PM error'),
                ('branch',guards['tail_branch'],0xd503201f,'preserve/check the PM error'),
                ('inverted',guards['tail_branch'],branch^(1<<24),'preserve/check the PM error'),
                ('failed_call',guards['tail_failed_call'],0xd503201f,'does not reach the failed handler')):
            target.write_bytes(raw);edit_symbol(target,'kbasep_reset_timeout_worker',at-tail['start'],word=word)
            check('late_error_'+name,reason)
        for name,caller,old,new in (
                ('unowned_module_put','pen_mali_pm_drain','mutex_unlock','module_put'),
                ('late_waitqueue_reinit','kbase_backend_late_init','kbase_reset_gpu_init','__init_waitqueue_head')):
            target.write_bytes(raw);rewrite_call(target,caller,old,new);check(name,'wait crossed')
        wake=passed['functions']['pen_mali_pm_wake_failed->__wake_up']
        target.write_bytes(raw);redirect_one(target,wake,wake['calls'][0],'kbase_pm_reset_done')
        check('fake_reset_completion','wait crossed')
        target.write_bytes(raw);failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:raise RuntimeError('Original native inputs changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_arm64_calls_arguments_and_error_branches_mutated=True,
        full_control_flow_requires_source_execution_tests=True,hardware_accepted=False,
        global_reset_leases_returned=False),indent=2))


if __name__=='__main__':main()
