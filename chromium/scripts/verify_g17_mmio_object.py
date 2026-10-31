#!/usr/bin/env python3
"""Inspect real AArch64 MMIO caller relocations; not a driver loading approval."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

CALLERS=('kbase_reg_write','kbase_reg_read','kbase_is_gpu_removed')
PM_TARGETS=('g17-pm-drain', 'g17-devfreq-publication', 'g17-devfreq-owner', 'g17-devfreq-refs', 'g17-devfreq-lifecycle', 'g17-reset-refs')
JOB_CALLERS={'kbase_js_sched':'kbase_pm_context_active_handle_suspend_checked',
    'kbase_dump_cpu_gpu_time':'kbase_pm_context_active_handle_suspend_checked',
    'kbase_jm_kick':'pen_mali_pm_io_error'}
RESET_CALLERS={
    'kbasep_reset_timeout_worker': ('kbase_pm_context_active_handle_suspend_checked',
        'kbase_pm_init_hw','kbase_backend_reset','module_put'),
    'kbasep_reset_failed': ('pen_mali_pm_abort',),
    'kbase_prepare_to_reset_gpu_locked': ('try_module_get','module_put'),
    'kbase_reset_gpu_silent': ('try_module_get','module_put'),
}
RESULT_CALLERS={
    'kbase_device_debugfs_reset_write': ('kbase_reset_gpu_wait_result',),
    'kbase_reset_gpu_wait_result': ('pen_mali_pm_error',),
    'kbase_jm_wait_for_zero_jobs': ('kbase_reset_gpu_wait',),
}
RESULT_FORBIDDEN={
    ('kbase_device_debugfs_reset_write','kbase_reset_gpu_wait'),
    ('kbase_jm_wait_for_zero_jobs','kbase_reset_gpu_wait_result'),
}
QUIESCE_CALLERS={
    'kbasep_reset_timeout_worker': ('kbasep_reset_quiesce',),
    'kbasep_reset_quiesce': ('pen_mali_pm_quiesce','kbase_synchronize_irqs','kbase_flush_mmu_wqs'),
    'pen_mali_pm_quiesce': ('cancel_delayed_work_sync','pm_runtime_barrier',
        '__pm_runtime_suspend','__pm_runtime_disable','pen_gpu_domain_confirm_off'),
    'rk_pm_callback_runtime_on': ('pen_mali_pm_error',),
}
RING_CALLERS={
    'kbasep_reset_quiesce': ('kbase_backend_fail_quiesced_jobs',),
    'kbase_backend_fail_quiesced_jobs': ('kbase_gpu_inspect','kbase_jm_complete'),
    'kbase_jm_wait_for_zero_jobs': ('prepare_to_wait_event','finish_wait','schedule','schedule_timeout'),
}
CANCEL_CALLERS={
    'kbasep_reset_quiesce': ('pen_mali_context_cancel_all',),
    'pen_mali_context_cancel_all': ('kbase_jd_cancel_context','__wake_up'),
    'pen_mali_context_begin_destroy': ('mutex_lock','mutex_unlock','prepare_to_wait_event','finish_wait'),
    'kbase_create_context': ('pen_mali_context_init','pen_mali_context_publish'),
    'kbase_destroy_context': ('pen_mali_context_begin_destroy',),
    'kbase_context_free': ('pen_mali_context_term',),
    'kbase_release': ('pen_mali_context_begin_destroy','kbasep_mem_profile_debugfs_remove',
        'kbase_context_debugfs_term','kbase_destroy_context'),
    'kbase_jd_submit': ('pen_mali_pm_job_error',),
    'kbase_jd_cancel_context': ('kbase_js_zap_context','kbase_cancel_soft_job','pen_mali_pm_job_error','__wake_up'),
    'kbase_jd_zap_context': ('kbase_jd_cancel_context','kbase_jm_wait_for_zero_jobs'),
    'pen_mali_pm_job_error': ('pen_gpu_domain_error',),
}
CLOSE_CALLERS={
    'kbase_destroy_context': ('kbase_pm_context_active_for_teardown','kbase_pm_context_idle_for_teardown'),
    'kbase_pm_context_active_for_teardown': ('kbase_pm_context_active_handle_suspend_checked',
        'prepare_to_wait_event','finish_wait','schedule'),
    'kbase_pm_context_idle_for_teardown': ('kbase_pm_context_idle','__wake_up','kbase_clk_rate_trace_manager_gpu_idle'),
    'kbasep_reset_quiesce': ('__wake_up',),
}
COUNTER_CALLERS={
    'kbasep_reset_timeout_worker': ('pen_mali_counter_start','pen_mali_counter_wait','pen_mali_counter_enable'),
    'kbasep_reset_quiesce': ('kbase_instr_hwcnt_on_quiesced_error','pen_mali_counter_wait'),
    'kbase_reset_gpu_init': ('pen_mali_counter_init',),
    'kbase_reset_gpu_term': ('destroy_workqueue','pen_mali_counter_term'),
    'pen_mali_counter_work': ('kbase_hwcnt_context_disable','complete'),
    'pen_mali_counter_start': ('queue_work_on',),
    'pen_mali_counter_wait': ('wait_for_completion_timeout','flush_work'),
    'pen_mali_counter_enable': ('kbase_hwcnt_context_enable',),
    'pen_mali_counter_term': ('cancel_work_sync',),
    'kbase_instr_hwcnt_on_quiesced_error': ('__wake_up',),
}
ACK_CALLERS={
    'wait_prfcnt_ready': ('pen_mali_pm_io_error','kbase_reg_read'),
    'kbasep_instr_hwc_disable_hw_prfcnt': ('wait_prfcnt_ready','pen_mali_pm_io_error',
        'kbase_is_gpu_removed','kbase_reg_read','kbase_reg_write'),
    'kbase_instr_hwcnt_disable_internal': ('kbasep_instr_hwc_disable_hw_prfcnt',
        'kbase_prepare_to_reset_gpu_locked','kbase_reset_gpu_locked'),
    'kbase_instr_hwcnt_on_unrecoverable_error': ('kbasep_instr_hwc_disable_hw_prfcnt','__wake_up'),
}


def verify(receipt_path, *, job_admission=False, reset_lifetime=False, reset_result=False, fatal_quiesce=False, ring_retire=False, context_cancel=False, context_close=False, counter_drain=False, counter_ack=False, counter_terminal=False, fence_owner=False, context_drain=False, privileged=False, client_failure=False, instrumentation=False, pm_drain=False, diagnostic_fault=False):
    instrumentation=instrumentation or pm_drain
    client_failure=client_failure or instrumentation
    privileged=privileged or client_failure
    context_drain=context_drain or privileged
    fence_owner=fence_owner or context_drain
    counter_terminal=counter_terminal or fence_owner
    counter_ack=counter_ack or counter_terminal
    counter_drain=counter_drain or counter_ack
    context_close=context_close or counter_drain
    context_cancel=context_cancel or context_close
    ring_retire=ring_retire or context_cancel
    fatal_quiesce=fatal_quiesce or ring_retire
    reset_result=reset_result or fatal_quiesce
    reset_lifetime=reset_lifetime or reset_result
    receipt_raw=receipt_path.read_bytes()
    receipt=json.loads(receipt_raw)
    pm_targets = PM_TARGETS
    if diagnostic_fault:
        if not pm_drain or receipt['inputs']['target'] != 'g17-reset-fault' or not all(receipt.get(k) is True for k in
                ('diagnostic_init_failure_compiled','diagnostic_only_not_production_profile')) or receipt.get('fault_hardware_accepted') is not False:
            raise ValueError('Requires explicit unpromoted diagnostic PM profile')
        pm_targets = (*PM_TARGETS, 'g17-reset-fault')
    if pm_drain and receipt['inputs']['target'] not in pm_targets:
        raise ValueError('PM drain proof requires its explicit candidate target')
    if instrumentation and receipt['inputs']['target'] not in ('g17-instrumentation', *pm_targets):
        raise ValueError('Sampling stop proof requires its explicit candidate target')
    if client_failure and receipt['inputs']['target'] not in ('g17-client-error','g17-instrumentation', *pm_targets):
        raise ValueError('Client failure proof requires its explicit candidate target')
    if privileged and receipt['inputs']['target'] not in ('g17-privileged','g17-client-error','g17-instrumentation', *pm_targets):
        raise ValueError('Privileged retirement proof requires its explicit candidate target')
    if context_drain and receipt['inputs']['target'] not in ('g17-context-drain','g17-privileged','g17-client-error','g17-instrumentation', *pm_targets):
        raise ValueError('Context drain proof requires its explicit candidate target')
    if fence_owner and receipt['inputs']['target'] not in ('g17-fence-owner','g17-context-drain','g17-privileged','g17-client-error','g17-instrumentation', *pm_targets):
        raise ValueError('Fence ownership proof requires its explicit candidate target')
    if counter_terminal and receipt['inputs']['target'] not in ('g17-counter-terminal','g17-fence-owner','g17-context-drain','g17-privileged','g17-client-error','g17-instrumentation', *pm_targets):
        raise ValueError('Terminal counter proof requires its explicit candidate target')
    path=Path(receipt['output'])/'module/drivers/gpu/arm/bifrost/bifrost_kbase.o'
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=receipt['object_sha256']:
        raise ValueError('Object does not match the compile receipt')
    with path.open('rb')as handle:
        elf=ELFFile(handle)
        if elf['e_machine']!='EM_AARCH64' or elf['e_type']!='ET_REL':
            raise ValueError('Requires the actual ARM64 relocatable Mali aggregate')
        symbols=elf.get_section_by_name('.symtab')
        if symbols is None:raise ValueError('Missing symbols')
        required={name:(name,'pen_mali_pm_io_error')for name in CALLERS}
        if job_admission or reset_lifetime:
            required.update({name:(name,callee)for name,callee in JOB_CALLERS.items()})
        if reset_lifetime:
            required.update({name+'->'+callee:(name,callee)for name,callees in RESET_CALLERS.items()for callee in callees})
        if reset_result:
            required.update({name+'->'+callee:(name,callee)for name,callees in RESULT_CALLERS.items()
                if not(ring_retire and name=='kbase_jm_wait_for_zero_jobs')for callee in callees})
        if fatal_quiesce:
            required.update({name+'->'+callee:(name,callee)for name,callees in QUIESCE_CALLERS.items()for callee in callees})
        if ring_retire:
            required.update({name+'->'+callee:(name,callee)for name,callees in RING_CALLERS.items()for callee in callees})
        if context_cancel:
            required.update({name+'->'+callee:(name,callee)for name,callees in CANCEL_CALLERS.items()for callee in callees})
        if context_close:
            required.update({name+'->'+callee:(name,callee)for name,callees in CLOSE_CALLERS.items()for callee in callees})
        if counter_drain:
            required.update({name+'->'+callee:(name,callee)for name,callees in COUNTER_CALLERS.items()for callee in callees})
        if counter_ack:
            required.update({name+'->'+callee:(name,callee)for name,callees in ACK_CALLERS.items()for callee in callees})
        if counter_terminal:
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbasep_reset_quiesce':('pen_mali_counter_release_failed',),
                'pen_mali_counter_release_failed':('kbase_hwcnt_context_release_failed_disable',),
                'kbase_hwcnt_context_release_failed_disable':('mutex_lock','mutex_unlock')}.items() for callee in callees})
        if fence_owner:
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbase_fence_out_new':('pen_mali_fence_alloc',),
                'pen_mali_fence_alloc':('try_module_get','module_put'),
                'pen_mali_fence_free_rcu':('kfree','module_put'),
                'pen_mali_fence_release':('call_rcu',),
                'kbase_driver_exit':('rcu_barrier',)}.items() for callee in callees})
        if context_drain:
            del required['kbase_create_context->pen_mali_context_publish']
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbase_device_misc_init':('pen_mali_context_device_init',),
                'kbase_create_context':('pen_mali_context_track_begin','pen_mali_context_publish_checked','kbase_destroy_context'),
                'pen_mali_context_begin_destroy':('pen_mali_context_close_begin_locked',),
                'pen_mali_context_term':('pen_mali_context_track_end',),
                'kbase_destroy_context':('pen_mali_context_close_end',),
                'kbasep_reset_quiesce':('pen_mali_context_drain_all',),
                'pen_mali_context_drain_all':('pen_mali_context_drain_live','mutex_lock','mutex_unlock',
                    'prepare_to_wait_event','finish_wait','schedule_timeout'),
                'pen_mali_context_drain_live':('kbase_jd_cancel_context','flush_workqueue',
                    'prepare_to_wait_event','finish_wait','schedule_timeout'),
                'pen_mali_context_close_end':('mutex_lock','mutex_unlock','__wake_up'),
                'pen_mali_context_track_end':('mutex_lock','mutex_unlock','__wake_up'),
                }.items() for callee in callees})
        if privileged:
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbasep_reset_failed':('pen_mali_privileged_wake_failed',),
                'pen_mali_context_drain_live':('pen_mali_privileged_retire',),
                'pen_mali_privileged_retire':('kbasep_js_release_privileged_ctx','__wake_up'),
                'pen_mali_privileged_wake_failed':('mutex_lock','mutex_unlock','__wake_up'),
                'kbasep_js_schedule_privileged_ctx':('pen_mali_pm_job_error','kbase_ctx_sched_inc_refcount',
                    'prepare_to_wait_event','finish_wait','schedule'),
                'kbasep_js_release_privileged_ctx':('kbase_pm_context_active_for_teardown',
                    'kbasep_js_runpool_release_ctx','kbase_pm_context_idle_for_teardown','__wake_up'),
                'kbase_backend_use_ctx':('pen_mali_pm_job_error','kbase_ctx_sched_retain_ctx_refcount'),
                'kbase_js_sched':('pen_mali_pm_job_error',),
                'kbasep_hwcnt_backend_jm_init':('kbasep_js_schedule_privileged_ctx',),
                'kbasep_hwcnt_backend_jm_destroy':('kbasep_js_release_privileged_ctx','kbase_destroy_context'),
                'kbase_dummy_job_wa_load':('kbasep_js_schedule_privileged_ctx','kbasep_js_release_privileged_ctx','kbase_destroy_context'),
                }.items() for callee in callees})
        if client_failure:
            required['pen_mali_pm_abort->pen_gpu_domain_fail_client'] = ('pen_mali_pm_abort','pen_gpu_domain_fail_client')
            required['pen_mali_pm_quiesce->pen_gpu_domain_abort'] = ('pen_mali_pm_quiesce','pen_gpu_domain_abort')
            for caller in ('pen_mali_pm_power_on_locked', 'pen_mali_pm_power_off_locked'):
                required[caller+'->pen_gpu_domain_abort'] = (caller,'pen_gpu_domain_abort')
        if instrumentation:
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbasep_reset_quiesce':('pen_mali_instrumentation_stop',),
                'pen_mali_instrumentation_stop':('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail'),
                'kbase_vinstr_fail':('mutex_lock','mutex_unlock','hrtimer_cancel','cancel_work_sync'),
                'kbase_kinstr_prfcnt_fail':('mutex_lock','mutex_unlock','hrtimer_cancel','cancel_work_sync'),
                'kbase_vinstr_resume':('mutex_unlock','kbase_hwcnt_virtualizer_queue_work'),
                'kbase_kinstr_prfcnt_resume':('mutex_unlock','kbase_hwcnt_virtualizer_queue_work'),
                }.items() for callee in callees})
        if pm_drain:
            required.update({caller+'->'+callee:(caller,callee) for caller,callees in {
                'kbasep_reset_failed':('pen_mali_pm_wake_failed',),
                'kbasep_reset_quiesce':('pen_mali_pm_drain',),
                'pen_mali_pm_wake_failed':('__wake_up',),
                'pen_mali_pm_drain':('pen_mali_pm_is_drained','hrtimer_cancel','cancel_work_sync',
                    'mutex_lock','mutex_unlock','kbase_hwcnt_context_enable','__wake_up','pen_mali_pm_drain_ready_locked'),
                'pen_mali_pm_is_drained':('pen_mali_pm_drain_ready_locked',),
                'kbase_hwaccess_pm_halt':('pen_mali_pm_is_drained','kbase_pm_do_poweroff'),
                'kbase_reset_gpu_init':('__init_waitqueue_head','alloc_workqueue'),
                'kbase_pm_wait_for_desired_state':('pen_mali_pm_job_error','schedule_timeout','finish_wait'),
                'kbase_pm_wait_for_l2_powered':('pen_mali_pm_job_error','schedule_timeout','finish_wait'),
                'kbase_pm_wait_for_reset':('pen_mali_pm_job_error','schedule','finish_wait'),
                # GCC inlines do_reset and pm_handle_power_off in these wrappers.
                'kbase_pm_protected_mode_disable':('pen_mali_pm_job_error','hrtimer_cancel'),
                'kbase_pm_update_state':('pen_mali_pm_job_error',),
                'shader_tick_timer_callback':('pen_mali_pm_job_error','hrtimer_forward'),
                'kbase_pm_gpu_poweroff_wait_wq':('pen_mali_pm_job_error','kbase_pm_clock_off'),
                'kbasep_reset_timeout_worker':('kbase_pm_wait_for_desired_state','kbase_disjoint_state_down'),
                'kbase_backend_late_init':('kbase_reset_gpu_init',),
                }.items() for callee in callees})
        callees={callee for _,callee in required.values()}
        forbidden=set(RESULT_FORBIDDEN)if reset_result else set()
        if client_failure:
            forbidden.add(('pen_mali_pm_abort','pen_gpu_domain_abort'))
        if instrumentation:
            forbidden.update((caller,callee) for caller in ('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail',
                'pen_mali_instrumentation_stop') for callee in
                ('module_put','kbase_reg_read','kbase_reg_write','kbase_hwcnt_context_enable'))
        if pm_drain:
            forbidden.update({('kbase_backend_late_init','__init_waitqueue_head'),
                ('pen_mali_pm_drain','module_put'),('pen_mali_pm_wake_failed','kbase_pm_reset_done')})
            forbidden.update(('pen_mali_pm_drain',name) for name in ('kbase_reg_read','kbase_reg_write','kbase_pm_context_idle'))
        if ring_retire:forbidden.add(('kbase_jm_wait_for_zero_jobs','kbase_reset_gpu_wait'))
        if context_close:
            forbidden.update({('kbase_destroy_context','kbase_pm_context_active_handle_suspend'),
                ('kbase_destroy_context','kbase_pm_context_idle'),
                ('kbase_pm_context_active_for_teardown','kbase_pm_context_active_handle_suspend')})
        if counter_drain:
            forbidden.update({('kbasep_reset_timeout_worker','kbase_hwcnt_context_disable'),
                ('kbasep_reset_timeout_worker','kbase_hwcnt_context_enable'),
                *[('kbase_instr_hwcnt_on_quiesced_error',name) for name in
                  ('kbase_reg_read','kbase_reg_write','kbasep_instr_hwc_disable_hw_prfcnt')]})
        if counter_terminal:
            forbidden.update((caller,callee) for caller in ('pen_mali_counter_release_failed','kbase_hwcnt_context_release_failed_disable')
                for callee in ('kbase_reg_read','kbase_reg_write','kbase_hwcnt_context_enable','kbasep_hwcnt_accumulator_enable'))
        if context_drain:
            forbidden.update((caller,callee) for caller in ('pen_mali_context_drain_all','pen_mali_context_drain_live',
                'pen_mali_context_track_end','pen_mali_context_close_end') for callee in
                ('kbase_reg_read','kbase_reg_write','module_put','kbase_hwcnt_context_enable'))
        callees.update(callee for _,callee in forbidden)
        functions={}
        sampling_guards={}
        pm_guards={}
        for name,(caller,callee) in required.items():
            rows=symbols.get_symbol_by_name(caller) or []
            rows=[row for row in rows if row['st_info']['type']=='STT_FUNC' and isinstance(row['st_shndx'],int)]
            if len(rows)!=1 or not rows[0]['st_size']:raise ValueError('Missing/ambiguous actual function: '+name)
            row=rows[0];functions[name]=dict(section=row['st_shndx'],start=row['st_value'],size=row['st_size'],caller=caller,callee=callee,calls=[])
        relocated_calls=set()
        for section in elf.iter_sections():
            if not isinstance(section,RelocationSection):continue
            table=elf.get_section(section['sh_link'])
            for relocation in section.iter_relocations():
                callee=table.get_symbol(relocation['r_info_sym']).name
                # AArch64 JUMP26/CALL26: a function call, not an address/data reference.
                if relocation['r_info_type'] not in (282,283):continue
                offset=relocation['r_offset']
                relocated_calls.add((section['sh_info'],offset))
                if callee not in callees:continue
                data=elf.get_section(section['sh_info']).data()
                if offset%4 or offset+4>len(data):raise ValueError('Call relocation is outside aligned code')
                opcode=struct.unpack_from('<I',data,offset)[0]&0xfc000000
                if opcode!=(0x94000000 if relocation['r_info_type']==283 else 0x14000000):
                    raise ValueError('Call relocation has no matching branch instruction: '+callee)
                for function in functions.values():
                    if (section['sh_info']==function['section'] and
                            function['start']<=offset<function['start']+function['size']):
                        if (function['caller'],callee)in forbidden:
                            raise ValueError('Diagnostic/retirement wait crossed: '+function['caller']+'->'+callee)
                        if callee==function['callee']:function['calls'].append(offset)
        # Same-section static calls can be resolved by the assembler without
        # a relocation. Inspect only the new worker-to-helper edge this way.
        if fatal_quiesce:
            edge=functions['kbasep_reset_timeout_worker->kbasep_reset_quiesce']
            target=functions['kbasep_reset_quiesce->pen_mali_pm_quiesce']
            if edge['section']!=target['section']:raise ValueError('Quiesce helper is not in the worker section')
            data=elf.get_section(edge['section']).data()
            for at in range(edge['start'],edge['start']+edge['size'],4):
                if (edge['section'],at)in relocated_calls:continue
                word=struct.unpack_from('<I',data,at)[0]
                if word&0x7c000000!=0x14000000:continue
                immediate=word&0x3ffffff
                if immediate&(1<<25):immediate-=1<<26
                if at+immediate*4==target['start']:edge['calls'].append(at)
        if counter_ack:
            # GCC can resolve same-TU static helper calls without relocations.
            for caller,callees_ in ACK_CALLERS.items():
                for callee in callees_:
                    edge=functions[caller+'->'+callee]
                    rows=[r for r in symbols.get_symbol_by_name(callee)or[]
                        if r['st_info']['type']=='STT_FUNC' and r['st_shndx']==edge['section']]
                    if len(rows)!=1:continue
                    data=elf.get_section(edge['section']).data()
                    for at in range(edge['start'],edge['start']+edge['size'],4):
                        if (edge['section'],at)in relocated_calls:continue
                        word=struct.unpack_from('<I',data,at)[0]
                        if word&0x7c000000!=0x14000000:continue
                        immediate=word&0x3ffffff
                        if immediate&(1<<25):immediate-=1<<26
                        if at+immediate*4==rows[0]['st_value']:edge['calls'].append(at)
        if context_drain:
            edge=functions['pen_mali_context_drain_all->pen_mali_context_drain_live']
            target=functions['pen_mali_context_drain_live->flush_workqueue']
            if edge['section']!=target['section']:raise ValueError('Context drain helper moved out of caller section')
            data=elf.get_section(edge['section']).data()
            for at in range(edge['start'],edge['start']+edge['size'],4):
                if (edge['section'],at) in relocated_calls:continue
                word=struct.unpack_from('<I',data,at)[0]
                if word&0x7c000000!=0x14000000:continue
                immediate=word&0x3ffffff
                if immediate&(1<<25):immediate-=1<<26
                if at+immediate*4==target['start']:edge['calls'].append(at)
        if pm_drain:
            for caller in ('pen_mali_pm_drain','pen_mali_pm_is_drained'):
                edge=functions[caller+'->pen_mali_pm_drain_ready_locked']
                rows=symbols.get_symbol_by_name('pen_mali_pm_drain_ready_locked') or []
                if len(rows)!=1 or rows[0]['st_shndx']!=edge['section']:raise ValueError('Missing native PM readiness helper')
                data=elf.get_section(edge['section']).data()
                for at in range(edge['start'],edge['start']+edge['size'],4):
                    if (edge['section'],at) in relocated_calls:continue
                    word=struct.unpack_from('<I',data,at)[0]
                    if word&0x7c000000!=0x14000000:continue
                    immediate=word&0x3ffffff
                    if immediate&(1<<25):immediate-=1<<26
                    if at+immediate*4==rows[0]['st_value']:edge['calls'].append(at)
        missing=[name for name,function in functions.items()if not function['calls']]
        if missing:raise ValueError('Actual caller lacks required call: '+', '.join(missing))
        if client_failure:
            for caller in ('pen_mali_pm_power_on_locked', 'pen_mali_pm_power_off_locked'):
                if len(functions[caller+'->pen_gpu_domain_abort']['calls']) != 2:
                    raise ValueError('Actual external PM error classification changed: '+caller)
        if pm_drain:
            counts={
                'pen_mali_pm_wake_failed->__wake_up':2,
                'pen_mali_pm_drain->hrtimer_cancel':2,'pen_mali_pm_drain->cancel_work_sync':5,
                'pen_mali_pm_drain->kbase_hwcnt_context_enable':1,
                'pen_mali_pm_drain->pen_mali_pm_drain_ready_locked':2,
                'pen_mali_pm_is_drained->pen_mali_pm_drain_ready_locked':1,
                'kbase_pm_wait_for_desired_state->pen_mali_pm_job_error':4,
                'kbase_pm_wait_for_l2_powered->pen_mali_pm_job_error':4,
                'kbase_pm_wait_for_reset->pen_mali_pm_job_error':2,
                'kbase_pm_protected_mode_disable->pen_mali_pm_job_error':4,
                'kbase_pm_protected_mode_disable->hrtimer_cancel':2,
                'kbase_pm_gpu_poweroff_wait_wq->pen_mali_pm_job_error':2,
                'kbasep_reset_timeout_worker->kbase_disjoint_state_down':2,
            }
            for key,count in counts.items():
                if len(functions[key]['calls'])!=count:raise ValueError('Incomplete native PM failure/drain calls: '+key)
            for caller,callees in (
                ('kbasep_reset_quiesce',('pen_mali_context_drain_all','pen_mali_pm_drain')),
                ('kbase_reset_gpu_init',('__init_waitqueue_head','alloc_workqueue'))):
                a,b=[functions[caller+'->'+callee]['calls'] for callee in callees]
                if len(a)!=1 or len(b)!=1 or a[0]>=b[0]:raise ValueError('Native PM publication/join ordering: '+caller)
            edge=functions['pen_mali_pm_drain->cancel_work_sync'];data=elf.get_section(edge['section']).data()
            timer=functions['pen_mali_pm_drain->hrtimer_cancel']['calls'];work=edge['calls']
            lock=functions['pen_mali_pm_drain->mutex_lock']['calls'][0]
            put=functions['pen_mali_pm_drain->kbase_hwcnt_context_enable']['calls'][0]
            if not max(timer)<min(work) or not max(work)<lock<put:
                raise ValueError('Native PM joins execute under locks or after reference return')
            # Explicit argument templates for the pinned JM GCC/config, not a
            # general ARM64 interpreter or approval for another private layout.
            refs_layout=receipt['inputs']['target'] in ('g17-devfreq-refs','g17-devfreq-lifecycle','g17-reset-refs') or diagnostic_fault
            # The reference ledger adds eight private kbase bytes after the
            # queue. PM itself precedes it; reset/protected resources follow it.
            templates=[(timer[0],(0xd284d600 if refs_layout else 0xd284d500,0x8b000260)),(timer[1],(0x910a0260,)),
                (work[0],(0x91098260,)),(work[1],(0xd2850601 if refs_layout else 0xd2850501,0x8b010260)),
                (work[2],(0x910e8260,)),(work[3],(0x910f4260,)),
                (work[4],(0x910ba260,0x91046277))]
            for at,words in templates:
                if struct.unpack_from('<'+'I'*len(words),data,at-4*len(words))!=words:
                    raise ValueError('Native PM join argument does not match its owned resource')
            load=work[3]-12;branch=work[3]-8
            if struct.unpack_from('<II',data,load)!=(0x394f2260,0x34000060):
                raise ValueError('Native PM optional clock work lacks its initialization gate')
            if (struct.unpack_from('<I',data,put-12)[0]!=(0x3960aea0 if refs_layout else 0x39608ea0) or
                    struct.unpack_from('<I',data,put-8)[0]!=0x34000080 or
                    struct.unpack_from('<I',data,put+4)[0]!=(0x3920aebf if refs_layout else 0x39208ebf)):
                raise ValueError('Native PM protected counter put lacks its actual-owner gate')
            edge=functions['kbasep_reset_timeout_worker->kbase_pm_wait_for_desired_state']
            data=elf.get_section(edge['section']).data();at=edge['calls'][0]
            save=struct.unpack_from('<I',data,at+4)[0];reg=save&31
            branch=struct.unpack_from('<I',data,at+16)[0]
            if (save&0xffffffe0)!=0x2a0003e0 or (branch&0xff00001f)!=(0x35000000|reg):
                raise ValueError('Native reset tail does not preserve/check the PM error')
            immediate=(branch>>5)&0x7ffff
            if immediate&(1<<18):immediate-=1<<19
            target=at+16+immediate*4
            if not edge['start']<=target<edge['start']+edge['size']:
                raise ValueError('Native reset PM error target is outside the worker')
            if struct.unpack_from('<I',data,target)[0]!=(0x2a0003e1|(reg<<16)):
                raise ValueError('Native reset PM error is not routed to failed cleanup')
            step=target+4;failed=functions['kbasep_reset_failed->pen_mali_pm_abort']['start'];failed_call=None
            for _ in range(6):
                if not edge['start']<=step<edge['start']+edge['size']:break
                word=struct.unpack_from('<I',data,step)[0]
                if word==0xaa1303e0:step+=4;continue  # Move retained kbdev into x0.
                if word&0x7c000000!=0x14000000:break
                relative=word&0x3ffffff
                if relative&(1<<25):relative-=1<<26
                destination=step+relative*4
                if word&0xfc000000==0x94000000:
                    if destination==failed:failed_call=step
                    break
                step=destination
            if failed_call is None:raise ValueError('Native reset PM error does not reach the failed handler')
            pm_guards=dict(join_templates=[dict(call=at,words=list(words)) for at,words in templates],
                optional_clock_load=load,optional_clock_branch=work[3]-8,
                protected_load=put-12,protected_branch=put-8,protected_clear=put+4,
                tail_save=at+4,tail_branch=at+16,tail_error_target=target,tail_register=reg,tail_failed_call=failed_call)
        if instrumentation:
            for caller,callees in (
                ('kbasep_reset_quiesce',('pen_mali_counter_release_failed','pen_mali_instrumentation_stop','pen_mali_context_cancel_all')),
                ('pen_mali_instrumentation_stop',('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail')),
                ('kbase_vinstr_fail',('mutex_lock','mutex_unlock','hrtimer_cancel','cancel_work_sync')),
                ('kbase_kinstr_prfcnt_fail',('mutex_lock','mutex_unlock','hrtimer_cancel','cancel_work_sync'))):
                order=[functions[caller+'->'+callee]['calls'] for callee in callees]
                if any(len(v)!=1 for v in order) or not all(a[0]<b[0] for a,b in zip(order,order[1:])):
                    raise ValueError('Sampling producer stop/join order is invalid: '+caller)
            for caller in ('kbase_vinstr_fail','kbase_kinstr_prfcnt_fail'):
                edge=functions[caller+'->mutex_lock'];data=elf.get_section(edge['section']).data()
                unlock=functions[caller+'->mutex_unlock']['calls'][0]
                # Pinned GCC/config: x19 retains the context; pen_failed is the
                # byte at64, not suspend_count at56. Reject changed code/layout.
                capture=any(struct.unpack_from('<I',data,at)[0]==0xaa0003f3
                    for at in range(edge['start'],edge['calls'][0],4))
                stores=[at for at in range(edge['calls'][0]+4,unlock-3,4)
                    if struct.unpack_from('<II',data,at)==(0x52800020,0x39010260)]
                if not capture or len(stores)!=1:
                    raise ValueError('Sampling failure latch is not set under its mutex: '+caller)
                sampling_guards[caller]=dict(move=stores[0],store=stores[0]+4,field_offset=64)
                resume=caller.replace('_fail','_resume')
                edge=functions[resume+'->mutex_unlock'];data=elf.get_section(edge['section']).data()
                candidates=[]
                for at in range(edge['start'],edge['start']+edge['size']-4,4):
                    load,branch=struct.unpack_from('<II',data,at)
                    if load!=0x39410260 or branch&0xff00001f!=0x35000000:continue
                    immediate=(branch>>5)&0x7ffff
                    if immediate&(1<<18):immediate-=1<<19
                    target=at+4+immediate*4
                    if target==edge['calls'][0]-4:candidates.append(dict(load=at,branch=at+4,target=target))
                if len(candidates)!=1:
                    raise ValueError('Sampling resume lacks its terminal failure branch: '+resume)
                sampling_guards[resume]=candidates[0]
        if reset_lifetime:
            prefix='kbasep_reset_timeout_worker->'
            reset=functions[prefix+'kbase_pm_init_hw'];retire=functions[prefix+'kbase_backend_reset']
            if reset['section']!=retire['section'] or len(reset['calls'])!=1 or len(retire['calls'])!=1 or reset['calls'][0]>=retire['calls'][0]:
                raise ValueError('Actual worker lacks ordered reset-before-retirement calls')
        if fatal_quiesce:
            ordered=[functions['kbasep_reset_quiesce->'+callee]['calls']for callee in
                ('pen_mali_pm_quiesce','kbase_synchronize_irqs','kbase_flush_mmu_wqs')]
            if any(len(calls)!=1 for calls in ordered)or not ordered[0][0]<ordered[1][0]<ordered[2][0]:
                raise ValueError('Actual fatal helper lacks ordered physical-stop/IRQ/MMU calls')
        if ring_retire:
            for callee,count in (('prepare_to_wait_event',4),('finish_wait',4),('schedule',2),('schedule_timeout',2)):
                if len(functions['kbase_jm_wait_for_zero_jobs->'+callee]['calls'])!=count:
                    raise ValueError('Actual context waiter lacks both independent condition waits: '+callee)
        if context_cancel:
            for callee in ('mutex_lock','mutex_unlock'):
                if len(functions['pen_mali_context_begin_destroy->'+callee]['calls'])!=2:
                    raise ValueError('Actual context destroy lacks final-signaller synchronization')
            if len(functions['kbase_jd_submit->pen_mali_pm_job_error']['calls'])!=5:
                raise ValueError('Actual submit lacks entry/locked/reuse-wait admission calls')
            order=[functions['kbase_release->'+callee]['calls']for callee in
                ('pen_mali_context_begin_destroy','kbasep_mem_profile_debugfs_remove',
                 'kbase_context_debugfs_term','kbase_destroy_context')]
            if any(len(v)!=1 for v in order)or not all(a[0]<b[0]for a,b in zip(order,order[1:])):
                raise ValueError('Actual file release tears down debug/context before its lifetime barrier')
            ordered=[functions['kbasep_reset_quiesce->'+callee]['calls']for callee in
                ('kbase_flush_mmu_wqs','pen_mali_context_cancel_all','kbase_backend_fail_quiesced_jobs')]
            if any(len(v)!=1 for v in ordered)or not all(a[0]<b[0]for a,b in zip(ordered,ordered[1:])):
                raise ValueError('Actual worker lacks drain/context/ring cancellation ordering')
        if context_close:
            for caller,callees in (
                ('kbasep_reset_quiesce',('kbase_flush_mmu_wqs','__wake_up','pen_mali_context_cancel_all')),
                ('kbase_destroy_context',('pen_mali_context_begin_destroy','kbase_pm_context_active_for_teardown',
                    'kbase_pm_context_idle_for_teardown'))):
                order=[functions[caller+'->'+callee]['calls']for callee in callees]
                if any(len(v)!=1 for v in order)or not all(a[0]<b[0]for a,b in zip(order,order[1:])):
                    raise ValueError('Actual close lacks quiesced wake or balanced lifetime ordering: '+caller)
        if counter_drain:
            for caller,callees in (
                ('kbasep_reset_quiesce',('kbase_flush_mmu_wqs','kbase_instr_hwcnt_on_quiesced_error',
                    *(('__wake_up','pen_mali_counter_wait') if privileged else ('pen_mali_counter_wait','__wake_up')),
                    'pen_mali_context_cancel_all')),
                ('pen_mali_counter_work',('kbase_hwcnt_context_disable','complete')),
                ('pen_mali_counter_wait',('wait_for_completion_timeout','flush_work')),
                ('kbase_reset_gpu_term',('destroy_workqueue','pen_mali_counter_term'))):
                order=[functions[caller+'->'+callee]['calls']for callee in callees]
                if any(len(v)!=1 for v in order)or not all(a[0]<b[0]for a,b in zip(order,order[1:])):
                    raise ValueError('Actual counter lacks stop/abort/join or signaller lifetime order: '+caller)
        if counter_ack:
            for caller,callee,count in (
                ('wait_prfcnt_ready','pen_mali_pm_io_error',2),
                ('kbasep_instr_hwc_disable_hw_prfcnt','wait_prfcnt_ready',2),
                ('kbasep_instr_hwc_disable_hw_prfcnt','pen_mali_pm_io_error',4),
                ('kbasep_instr_hwc_disable_hw_prfcnt','kbase_is_gpu_removed',2),
                ('kbasep_instr_hwc_disable_hw_prfcnt','kbase_reg_read',2),
                ('kbasep_instr_hwc_disable_hw_prfcnt','kbase_reg_write',2)):
                if len(functions[caller+'->'+callee]['calls'])!=count:
                    raise ValueError('Actual counter lacks both-side MMIO and disable acknowledgement checks: '+caller+'->'+callee)
        if counter_terminal:
            order=[functions['kbasep_reset_quiesce->'+callee]['calls'] for callee in
                ('kbase_flush_mmu_wqs','pen_mali_counter_wait','pen_mali_counter_release_failed','pen_mali_context_cancel_all')]
            if any(len(v)!=1 for v in order) or not all(a[0]<b[0] for a,b in zip(order,order[1:])):
                raise ValueError('Terminal counter return is not after physical/worker drain and before cancellation')
        if fence_owner:
            release=functions['pen_mali_fence_release->call_rcu']
            code=elf.get_section(release['section']).data()[release['start']:release['start']+release['size']]
            # Fixed ABI transfer: no saved module LR, C return path or sibling-call assumption.
            expected=(0xd503245f,0xd1004000,0x90000001,0x91000021,0x14000000)
            if len(code)!=20 or struct.unpack('<5I',code)!=expected:
                raise ValueError('Fence release is not the exact ARM64 tail transfer')
            relocations=[]; ops_binding=[]
            ops=symbols.get_symbol_by_name('kbase_fence_ops') or []
            if len(ops)!=1:raise ValueError('Ambiguous fence operations table')
            for section in elf.iter_sections():
                if not isinstance(section,RelocationSection):continue
                table=elf.get_section(section['sh_link'])
                for relocation in section.iter_relocations():
                    offset=relocation['r_offset'];name=table.get_symbol(relocation['r_info_sym']).name
                    if (section['sh_info']==release['section'] and
                            release['start']<=offset<release['start']+release['size']):
                        relocations.append((offset-release['start'],relocation['r_info_type'],name,relocation['r_addend']))
                    if (section['sh_info']==ops[0]['st_shndx'] and
                            ops[0]['st_value']<=offset<ops[0]['st_value']+ops[0]['st_size'] and
                            name=='pen_mali_fence_release'):
                        ops_binding.append((offset-ops[0]['st_value'],relocation['r_info_type'],relocation['r_addend']))
            if relocations!=[(8,275,'pen_mali_fence_free_rcu',0),(12,277,'pen_mali_fence_free_rcu',0),(16,282,'call_rcu',0)]:
                raise ValueError('Fence release handoff has incorrect callback/branch relocations')
            # Both audited stock dma_fence_release implementations load ops+48.
            # This selected-field check is not general kernel ABI approval.
            if ops_binding!=[(48,257,0)]:
                raise ValueError('Fence operations do not bind the owned release trampoline')
            order=[functions['pen_mali_fence_free_rcu->'+callee]['calls'] for callee in ('kfree','module_put')]
            if any(len(v)!=1 for v in order) or order[0][0]>=order[1][0]:
                raise ValueError('Fence callback does not free before returning its module reference')
        if context_drain:
            order=[functions['kbase_destroy_context->'+callee]['calls'] for callee in
                ('kbase_pm_context_idle_for_teardown','pen_mali_context_close_end')]
            if any(len(v)!=1 for v in order) or order[0][0]>=order[1][0]:
                raise ValueError('Context closing lease is returned before its final PM idle')
            order=[functions['kbasep_reset_quiesce->'+callee]['calls'] for callee in
                ('kbase_backend_fail_quiesced_jobs','pen_mali_context_drain_all')]
            if any(len(v)!=1 for v in order) or order[0][0]>=order[1][0]:
                raise ValueError('Context drain is not after ring retirement')
            for callee in ('prepare_to_wait_event','finish_wait','schedule_timeout'):
                if len(functions['pen_mali_context_drain_live->'+callee]['calls'])!=2:
                    raise ValueError('Context drain lacks both independent job/scheduled waits: '+callee)
            for callee in ('mutex_lock','mutex_unlock'):
                if len(functions['pen_mali_context_drain_all->'+callee]['calls'])!=4:
                    raise ValueError('Context drain lacks gate, selection, reference and final-signaller locks')
            clock_reads={name:0 for name in ('pen_mali_context_drain_live','pen_mali_context_drain_all')}
            for section in elf.iter_sections():
                if not isinstance(section,RelocationSection):continue
                table=elf.get_section(section['sh_link'])
                for relocation in section.iter_relocations():
                    if relocation['r_info_type']!=286 or table.get_symbol(relocation['r_info_sym']).name!='jiffies':continue
                    for caller in clock_reads:
                        f=functions[caller+'->'+('flush_workqueue' if caller.endswith('_live') else 'mutex_lock')]
                        at=relocation['r_offset']
                        if f['section']==section['sh_info'] and f['start']<=at<f['start']+f['size']:
                            word=struct.unpack_from('<I',elf.get_section(f['section']).data(),at)[0]
                            if word&0xffc00000!=0xf9400000:raise ValueError('Clock relocation is not an actual jiffies load')
                            clock_reads[caller]+=1
            if clock_reads!={'pen_mali_context_drain_live':1,'pen_mali_context_drain_all':2}:
                raise ValueError('Context deadline uses repeated clock reads instead of one snapshot')
        if privileged:
            for caller,callees in (
                ('kbasep_js_release_privileged_ctx',('kbase_pm_context_active_for_teardown',
                    'kbasep_js_runpool_release_ctx','kbase_pm_context_idle_for_teardown','__wake_up')),
                ('pen_mali_context_drain_live',('kbase_jd_cancel_context','pen_mali_privileged_retire','flush_workqueue')),
                ('kbasep_hwcnt_backend_jm_destroy',('kbasep_js_release_privileged_ctx','kbase_destroy_context'))):
                order=[functions[caller+'->'+callee]['calls'] for callee in callees]
                if any(len(v)!=1 for v in order) or not all(a[0]<b[0] for a,b in zip(order,order[1:])):
                    raise ValueError('Privileged lifetime/PM ordering is not proven: '+caller)
            if len(functions['kbasep_js_schedule_privileged_ctx->pen_mali_pm_job_error']['calls'])!=5:
                raise ValueError('Privileged request lacks admission, wait and final failure checks')
            client_guards={}
            for caller,branch_kind in (('kbasep_hwcnt_backend_jm_init',0x35000000),('kbase_dummy_job_wa_load',0x34000000)):
                edge=functions[caller+'->kbasep_js_schedule_privileged_ctx']
                if len(edge['calls'])!=1:raise ValueError('Ambiguous privileged client request')
                at=edge['calls'][0];data=elf.get_section(edge['section']).data()
                saved,branch=struct.unpack_from('<II',data,at+4)
                if saved!=0x2a0003f5 or branch&0xff00001f!=branch_kind:
                    raise ValueError('Privileged client does not save/check the request error: '+caller)
                immediate=(branch>>5)&0x7ffff
                if immediate&(1<<18):immediate-=1<<19
                target=at+8+immediate*4
                if not edge['start']<=target<edge['start']+edge['size']:
                    raise ValueError('Privileged client error branch escapes its function')
                if caller=='kbasep_hwcnt_backend_jm_init':
                    destroy=symbols.get_symbol_by_name('kbasep_hwcnt_backend_jm_destroy') or []
                    if len(destroy)!=1 or destroy[0]['st_shndx']!=edge['section']:
                        raise ValueError('Counter client lacks its actual error destructor')
                    arg,call=struct.unpack_from('<II',data,target)
                    imm=call&0x3ffffff
                    if imm&(1<<25):imm-=1<<26
                    if arg!=0xaa1303e0 or call&0xfc000000!=0x94000000 or target+4+imm*4!=destroy[0]['st_value']:
                        raise ValueError('Counter client error branch does not reach backend cleanup')
                else:
                    release=functions[caller+'->kbasep_js_release_privileged_ctx']['calls']
                    destroy=functions[caller+'->kbase_destroy_context']['calls']
                    if release!=[at+20] or at+28 not in destroy or target<=at+28:
                        raise ValueError('Dummy client error does not release/destroy before success publication')
                client_guards[caller]=dict(request=at,branch=at+8,target=target)
    if receipt_path.read_bytes()!=receipt_raw or path.read_bytes()!=raw:
        raise RuntimeError('Inputs changed during ELF inspection')
    return dict(receipt_sha256=hashlib.sha256(receipt_raw).hexdigest(),object_sha256=receipt['object_sha256'],
        inspector_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        functions=functions,actual_call_relocations_verified=True,actual_call_opcodes_verified=True,
        job_admission_calls_verified=job_admission or reset_lifetime,
        reset_lifetime_calls_verified=reset_lifetime,linear_reset_before_retirement_verified=reset_lifetime,
        reset_result_separated_from_retirement_verified=reset_result,
        fatal_quiesce_calls_verified=fatal_quiesce,
        ring_retire_calls_verified=ring_retire,context_condition_wait_calls_verified=ring_retire,
        context_uses_strict_reset_wait=reset_result and not ring_retire,
        context_cancel_and_lifetime_calls_verified=context_cancel,
        context_close_pm_and_wake_calls_verified=context_close,
        bounded_counter_work_and_quiesced_abort_calls_verified=counter_drain,
        counter_ack_and_recovery_calls_verified=counter_ack,
        terminal_counter_return_calls_verified=counter_terminal,
        fence_module_pin_calls_and_arm64_tail_transfer_verified=fence_owner,
        context_lifetime_and_final_pm_close_calls_verified=context_drain,
        context_deadline_native_clock_samples_verified=context_drain,
        privileged_retain_release_clients_and_pm_calls_verified=privileged,
        privileged_client_error_branches=client_guards if privileged else {},
        pure_gpu_failure_call_classification_verified=client_failure,
        sampling_adaptor_join_calls_and_order_verified=instrumentation,
        sampling_failure_latch_and_resume_guards=sampling_guards,
        pm_failure_drain_calls_and_pinned_arguments_verified=pm_drain,
        pm_failure_guards=pm_guards,
        control_flow_execution_tested=False,
        dma_quiescence_proven=False,driver_loading_allowed=False,hardware_accepted=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--job-admission',action='store_true')
    parser.add_argument('--reset-lifetime',action='store_true')
    parser.add_argument('--reset-result',action='store_true')
    parser.add_argument('--fatal-quiesce',action='store_true')
    parser.add_argument('--ring-retire',action='store_true')
    parser.add_argument('--context-cancel',action='store_true')
    parser.add_argument('--context-close',action='store_true')
    parser.add_argument('--counter-drain',action='store_true')
    parser.add_argument('--counter-ack',action='store_true')
    parser.add_argument('--counter-terminal',action='store_true')
    parser.add_argument('--fence-owner',action='store_true')
    parser.add_argument('--context-drain',action='store_true')
    parser.add_argument('--privileged',action='store_true')
    parser.add_argument('--client-failure',action='store_true')
    parser.add_argument('--instrumentation',action='store_true')
    parser.add_argument('--pm-drain',action='store_true')
    args=parser.parse_args()
    print(json.dumps(verify(args.receipt,job_admission=args.job_admission,reset_lifetime=args.reset_lifetime,
        reset_result=args.reset_result,fatal_quiesce=args.fatal_quiesce,ring_retire=args.ring_retire,
        context_cancel=args.context_cancel,context_close=args.context_close,counter_drain=args.counter_drain,
        counter_ack=args.counter_ack,counter_terminal=args.counter_terminal,fence_owner=args.fence_owner,context_drain=args.context_drain,privileged=args.privileged,client_failure=args.client_failure,instrumentation=args.instrumentation,pm_drain=args.pm_drain),indent=2))
