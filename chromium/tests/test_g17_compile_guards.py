# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real source-compile entry refuses unsafe paths/unpinned inputs before staging."""
import os
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

ENTRY = Path(__file__).resolve().parents[1] / 'scripts/compile_g17_candidate.py'
SPEC = importlib.util.spec_from_file_location('g17_compile_guard_entry', ENTRY)
COMPILER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPILER)


class CompileGuardTests(unittest.TestCase):
    def test_fault_is_a_separate_explicit_profile_with_real_gate_and_consumer(self):
        target='g17-reset-fault'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-reset-status'],
            '0040-g17-add-one-shot-diagnostic-init-failure.patch'))
        for name, group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group, tuple) and 'g17-reset-status' in group:
                self.assertIn(target, group, name)
        self.assertEqual(COMPILER.TARGET_OVERLAYS[target], COMPILER.TARGET_OVERLAYS['g17-reset-status'])
        self.assertNotIn('0040-g17-add-one-shot-diagnostic-init-failure.patch',
                         COMPILER.TARGET_PATCHES['g17-reset-status'])
        defined={'kbase_reset_gpu_test_request', 'kbase_reset_gpu_test_fault',
                 'kbase_device_debugfs_reset_fault_read', 'kbase_device_debugfs_reset_fault_write'}
        with mock.patch.object(COMPILER,'check_stock_reset_refs_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_reset_fault_imports({'known'},defined),['known'])
            for missing in defined:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_reset_fault_imports({'known'},defined-{missing})

    def test_reset_status_extends_refs_without_changing_existing_cohort(self):
        target = 'g17-reset-status'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-reset-refs'],
            '0039-g17-expose-readonly-reset-retirement-status.patch'))
        for name, group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group, tuple) and 'g17-reset-refs' in group:
                self.assertIn(target, group, name)
        self.assertNotIn('0039-g17-expose-readonly-reset-retirement-status.patch',
                         COMPILER.TARGET_PATCHES['g17-reset-refs'])
        self.assertEqual(COMPILER.TARGET_OVERLAYS[target], COMPILER.TARGET_OVERLAYS['g17-reset-refs'])
        self.assertEqual(COMPILER.TARGET_OBJECTS[target], 'bifrost_kbase.o')

    def test_reset_refs_requires_lifecycle_and_its_actual_pm_return(self):
        target='g17-reset-refs'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-devfreq-lifecycle'],
            '0038-g17-return-reset-references-after-complete-fatal-drain.patch'))
        for name,group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group,tuple) and 'g17-devfreq-lifecycle' in group:
                self.assertIn(target,group,name)
        with mock.patch.object(COMPILER,'check_stock_devfreq_lifecycle_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_reset_refs_imports({'known'},{'kbase_pm_retire_failed_reset'}),['known'])
            with self.assertRaises(RuntimeError):COMPILER.check_stock_reset_refs_imports({'known'},set())

    def test_devfreq_lifecycle_preserves_all_refs_gates_and_requires_real_entrypoints(self):
        target='g17-devfreq-lifecycle'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-devfreq-refs'],
            '0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch'))
        for name,group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group,tuple) and 'g17-devfreq-refs' in group:
                self.assertIn(target,group,name)
        defined={'kbase_devfreq_lifecycle_init','kbase_devfreq_drain','kbase_devfreq_is_drained'}
        with mock.patch.object(COMPILER,'check_stock_devfreq_refs_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_devfreq_lifecycle_imports({'known'},defined),['known'])
            for entry in defined:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_devfreq_lifecycle_imports({'known'},defined-{entry})

    def test_devfreq_refs_target_retains_client_and_requires_owned_return(self):
        target = 'g17-devfreq-refs'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-devfreq-owner'],
            '0036-g17-seal-devfreq-work-and-return-owned-suspend.patch'))
        for name, group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group, tuple) and 'g17-devfreq-owner' in group:
                self.assertIn(target, group, name)
        with mock.patch.object(COMPILER, 'check_stock_devfreq_owner_imports', return_value=['known']):
            self.assertEqual(COMPILER.check_stock_devfreq_refs_imports(
                {'known', 'pen_gpu_devfreq_remove_suspended'}, set()), ['known', 'pen_gpu_devfreq_remove_suspended'])
            with self.assertRaises(RuntimeError):
                COMPILER.check_stock_devfreq_refs_imports({'known'}, set())

    def test_devfreq_client_keeps_pm_gates_and_excludes_raw_registration(self):
        target = 'g17-devfreq-owner'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-devfreq-publication'],
            '0035-g17-detach-devfreq-through-independent-profile-owner.patch'))
        self.assertEqual(COMPILER.TARGET_OVERLAYS[target], COMPILER.TARGET_OVERLAYS['g17-devfreq-publication'])
        for name, group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group, tuple) and 'g17-devfreq-publication' in group:
                self.assertIn(target, group, name)
        with mock.patch.object(COMPILER, 'check_stock_pm_drain_imports', return_value=['known']):
            required = {'known', 'pen_gpu_devfreq_add', 'pen_gpu_devfreq_remove'}
            self.assertEqual(COMPILER.check_stock_devfreq_owner_imports(required, set()), sorted(required))
            for missing in ('pen_gpu_devfreq_add', 'pen_gpu_devfreq_remove'):
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_devfreq_owner_imports(required - {missing}, set())
            for raw in ('devfreq_add_device', 'devfreq_remove_device'):
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_devfreq_owner_imports(required | {raw}, set())

    def test_devfreq_imports_need_explicit_helper_flag_without_mutating_old_guard(self):
        baseline = set(COMPILER.SUPPLY_BRIDGE_IMPORTS)
        required = {'regulator_get_optional', 'regulator_enable', 'regulator_disable',
            '__root_device_register', 'root_device_unregister', 'rdev_get_dev',
            'regulator_register', 'regulator_unregister', 'regulator_register_supply_alias',
            'regulator_unregister_supply_alias', 'try_module_get', 'module_put',
            'of_clk_get', 'clk_get_rate', 'clk_set_rate', 'clk_prepare', 'clk_enable',
            'clk_disable', 'clk_unprepare', 'clk_put', 'dev_pm_opp_of_add_table',
            'dev_pm_opp_of_remove_table', 'dev_pm_opp_adjust_voltage', 'of_nvmem_cell_get', 'nvmem_cell_put'}
        owner = {'devfreq_add_device', 'devfreq_remove_device', 'devfreq_resume_device', 'call_rcu', 'rcu_barrier',
                 'queue_work_on', 'alloc_workqueue', 'destroy_workqueue'}
        self.assertEqual(COMPILER.check_supply_bridge_imports(required | owner, devfreq_owner=True),
                         sorted(required | owner))
        self.assertEqual(COMPILER.SUPPLY_BRIDGE_IMPORTS, baseline)
        with self.assertRaises(RuntimeError):
            COMPILER.check_supply_bridge_imports(required | owner)
        for missing in owner:
            with self.assertRaises(RuntimeError):
                COMPILER.check_supply_bridge_imports((required | owner) - {missing}, devfreq_owner=True)

    def test_devfreq_publication_target_keeps_all_pm_and_failure_gates(self):
        target = 'g17-devfreq-publication'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-pm-drain'],
            '0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch'))
        self.assertEqual(COMPILER.TARGET_OVERLAYS[target], COMPILER.TARGET_OVERLAYS['g17-pm-drain'])
        for name, group in vars(COMPILER).items():
            if name.endswith('_TARGETS') and isinstance(group, tuple) and 'g17-pm-drain' in group:
                self.assertIn(target, group, name)
        self.assertEqual(COMPILER.TARGET_MODULES[target], COMPILER.BIFROST)
        self.assertEqual(COMPILER.TARGET_OBJECTS[target], 'bifrost_kbase.o')

    def test_pm_drain_target_preserves_sampling_and_counter_ownership(self):
        target = 'g17-pm-drain'
        self.assertEqual(COMPILER.TARGET_PATCHES[target],(*COMPILER.TARGET_PATCHES['g17-instrumentation'],
            '0033-g17-propagate-fatal-pm-errors-and-join-workers.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS','COUNTER_TERMINAL_TARGETS',
                'FENCE_TARGETS','CONTEXT_DRAIN_TARGETS','PRIVILEGED_TARGETS','CLIENT_FAILURE_TARGETS',
                'INSTRUMENTATION_TARGETS'):
            self.assertIn(target,getattr(COMPILER,group))
        with mock.patch.object(COMPILER,'check_stock_instrumentation_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_pm_drain_imports({'known'},COMPILER.PM_DRAIN_ENTRY_POINTS),['known'])
            for missing in COMPILER.PM_DRAIN_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_pm_drain_imports({'known'},COMPILER.PM_DRAIN_ENTRY_POINTS-{missing})

    def test_instrumentation_target_requires_real_stop_and_all_prior_gates(self):
        target = 'g17-instrumentation'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], (*COMPILER.TARGET_PATCHES['g17-client-error'],
            '0032-g17-stop-sampling-adaptors-after-fatal-counter-drain.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS','COUNTER_TERMINAL_TARGETS',
                'FENCE_TARGETS','CONTEXT_DRAIN_TARGETS','PRIVILEGED_TARGETS','CLIENT_FAILURE_TARGETS'):
            self.assertIn(target,getattr(COMPILER,group))
        with mock.patch.object(COMPILER,'check_stock_client_failure_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_instrumentation_imports(
                {'known'},COMPILER.INSTRUMENTATION_ENTRY_POINTS),['known'])
            for missing in COMPILER.INSTRUMENTATION_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_instrumentation_imports({'known'},COMPILER.INSTRUMENTATION_ENTRY_POINTS-{missing})

    def test_client_failure_target_keeps_privileged_gates_and_requires_new_api(self):
        target = 'g17-client-error'
        self.assertEqual(COMPILER.TARGET_PATCHES[target], COMPILER.TARGET_PATCHES['g17-privileged'])
        self.assertEqual(COMPILER.TARGET_OVERLAYS[target], COMPILER.TARGET_OVERLAYS['g17-privileged'])
        for group in ('G17_TARGETS', 'STOCK_TARGETS', 'OWNED_TARGETS', 'RESOURCE_TARGETS',
                'THERMAL_TARGETS', 'MMIO_TARGETS', 'JOB_TARGETS', 'RESET_TARGETS',
                'RESULT_TARGETS', 'QUIESCE_TARGETS', 'RING_TARGETS', 'CONTEXT_TARGETS',
                'CLOSE_TARGETS', 'COUNTER_TARGETS', 'COUNTER_TERMINAL_TARGETS',
                'FENCE_TARGETS', 'CONTEXT_DRAIN_TARGETS', 'PRIVILEGED_TARGETS', 'CLIENT_FAILURE_TARGETS'):
            self.assertIn(target, getattr(COMPILER, group))
        with mock.patch.object(COMPILER, 'check_stock_privileged_imports', return_value=['known']):
            self.assertEqual(COMPILER.check_stock_client_failure_imports(
                {'known', 'pen_gpu_domain_fail_client'}, set()), ['known', 'pen_gpu_domain_fail_client'])
            with self.assertRaises(RuntimeError):
                COMPILER.check_stock_client_failure_imports({'known'}, set())

    def test_privileged_target_preserves_context_fence_and_physical_gates(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-privileged'],
            (*COMPILER.TARGET_PATCHES['g17-context-drain'], '0031-g17-own-privileged-context-retirement.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS','COUNTER_TERMINAL_TARGETS',
                'FENCE_TARGETS','CONTEXT_DRAIN_TARGETS'):
            self.assertIn('g17-privileged',getattr(COMPILER,group))
        with mock.patch.object(COMPILER,'check_stock_context_drain_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_privileged_imports({'known'},COMPILER.PRIVILEGED_ENTRY_POINTS),['known'])
            for missing in COMPILER.PRIVILEGED_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_privileged_imports({'known'},COMPILER.PRIVILEGED_ENTRY_POINTS-{missing})

    def test_context_drain_target_preserves_fence_and_physical_gates(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-context-drain'],
            (*COMPILER.TARGET_PATCHES['g17-fence-owner'], '0030-g17-track-contexts-through-job-and-close-retirement.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS','COUNTER_TERMINAL_TARGETS','FENCE_TARGETS'):
            self.assertIn('g17-context-drain',getattr(COMPILER,group))
        required={'known','flush_workqueue','schedule_timeout'}
        with mock.patch.object(COMPILER,'check_stock_fence_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_context_drain_imports(required,COMPILER.CONTEXT_DRAIN_ENTRY_POINTS),sorted(required))
            for missing in required-{'known'}:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_context_drain_imports(required-{missing},COMPILER.CONTEXT_DRAIN_ENTRY_POINTS)
            for missing in COMPILER.CONTEXT_DRAIN_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_context_drain_imports(required,COMPILER.CONTEXT_DRAIN_ENTRY_POINTS-{missing})

    def test_fence_target_preserves_terminal_counter_gates_and_requires_rcu(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-fence-owner'],
            (*COMPILER.TARGET_PATCHES['g17-counter-terminal'], '0029-g17-pin-exported-fences-through-rcu-release.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS','COUNTER_TERMINAL_TARGETS'):
            self.assertIn('g17-fence-owner',getattr(COMPILER,group))
        required={'known','call_rcu','rcu_barrier'}
        with mock.patch.object(COMPILER,'check_stock_counter_terminal_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_fence_imports(required,COMPILER.FENCE_ENTRY_POINTS),sorted(required))
            for missing in required-{'known'}:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_fence_imports(required-{missing},COMPILER.FENCE_ENTRY_POINTS)
            for missing in COMPILER.FENCE_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_fence_imports(required,COMPILER.FENCE_ENTRY_POINTS-{missing})

    def test_terminal_counter_target_preserves_physical_gates_and_requires_real_api(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-counter-terminal'],
            (*COMPILER.TARGET_PATCHES['g17-counter-ack'],'0028-g17-return-failed-counter-disable-without-restarting.patch'))
        for group in ('G17_TARGETS','STOCK_TARGETS','OWNED_TARGETS','RESOURCE_TARGETS','THERMAL_TARGETS',
                'MMIO_TARGETS','JOB_TARGETS','RESET_TARGETS','RESULT_TARGETS','QUIESCE_TARGETS',
                'RING_TARGETS','CONTEXT_TARGETS','CLOSE_TARGETS','COUNTER_TARGETS'):
            self.assertIn('g17-counter-terminal',getattr(COMPILER,group))
        self.assertEqual(COMPILER.TARGET_OVERLAYS['g17-counter-terminal'],COMPILER.TARGET_OVERLAYS['g17-counter-ack'])
        with mock.patch.object(COMPILER,'check_stock_counter_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_counter_terminal_imports({'known'},COMPILER.COUNTER_TERMINAL_ENTRY_POINTS),['known'])
            for missing in COMPILER.COUNTER_TERMINAL_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_counter_terminal_imports({'known'},COMPILER.COUNTER_TERMINAL_ENTRY_POINTS-{missing})

    def test_counter_ack_target_preserves_all_previous_ownership_gates(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-counter-ack'],
            (*COMPILER.TARGET_PATCHES['g17-counter'], '0027-g17-retain-counter-dma-until-disable-ack.patch'))
        for group in ('G17_TARGETS', 'STOCK_TARGETS', 'OWNED_TARGETS', 'RESOURCE_TARGETS', 'THERMAL_TARGETS',
                      'MMIO_TARGETS', 'JOB_TARGETS', 'RESET_TARGETS', 'RESULT_TARGETS', 'QUIESCE_TARGETS',
                      'RING_TARGETS', 'CONTEXT_TARGETS', 'CLOSE_TARGETS', 'COUNTER_TARGETS'):
            self.assertIn('g17-counter-ack', getattr(COMPILER, group))
        self.assertEqual(COMPILER.TARGET_OVERLAYS['g17-counter-ack'], COMPILER.TARGET_OVERLAYS['g17-counter'])

    def test_counter_target_keeps_close_and_requires_bounded_work_imports(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-counter'],
            (*COMPILER.TARGET_PATCHES['g17-close'], '0026-g17-bound-reset-counter-disable-and-drain-after-off.patch'))
        required = {'known', 'system_unbound_wq', 'wait_for_completion_timeout', 'complete', 'flush_work', 'cancel_work_sync'}
        with mock.patch.object(COMPILER, 'check_stock_close_imports', return_value=['known']):
            self.assertEqual(COMPILER.check_stock_counter_imports(required, COMPILER.COUNTER_ENTRY_POINTS), sorted(required))
            for missing in required-{'known'}:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_counter_imports(required-{missing}, COMPILER.COUNTER_ENTRY_POINTS)
            for missing in COMPILER.COUNTER_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_counter_imports(required, COMPILER.COUNTER_ENTRY_POINTS-{missing})
        for group in ('G17_TARGETS', 'STOCK_TARGETS', 'OWNED_TARGETS', 'RESOURCE_TARGETS', 'THERMAL_TARGETS',
                      'MMIO_TARGETS', 'JOB_TARGETS', 'RESET_TARGETS', 'RESULT_TARGETS', 'QUIESCE_TARGETS',
                      'RING_TARGETS', 'CONTEXT_TARGETS', 'CLOSE_TARGETS'):
            self.assertIn('g17-counter', getattr(COMPILER, group))
        self.assertIn('chromium/driver-overlays/pen_mali_counter.c', COMPILER.TARGET_OVERLAYS['g17-counter'])

    def test_close_target_preserves_prior_gates_and_requires_pm_pair(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-close'],
            (*COMPILER.TARGET_PATCHES['g17-cancel'], '0025-g17-balance-context-close-after-fatal-quiescence.patch'))
        with mock.patch.object(COMPILER, 'check_stock_context_imports', return_value=['known']):
            self.assertEqual(COMPILER.check_stock_close_imports({'known'}, COMPILER.CLOSE_ENTRY_POINTS), ['known'])
            for missing in COMPILER.CLOSE_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):
                    COMPILER.check_stock_close_imports({'known'}, COMPILER.CLOSE_ENTRY_POINTS-{missing})
        for group in ('G17_TARGETS', 'STOCK_TARGETS', 'OWNED_TARGETS', 'RESOURCE_TARGETS',
                      'THERMAL_TARGETS', 'MMIO_TARGETS', 'JOB_TARGETS', 'RESET_TARGETS',
                      'RESULT_TARGETS', 'QUIESCE_TARGETS', 'RING_TARGETS', 'CONTEXT_TARGETS'):
            self.assertIn('g17-close', getattr(COMPILER, group))
        self.assertEqual(COMPILER.TARGET_OVERLAYS['g17-close'], COMPILER.TARGET_OVERLAYS['g17-cancel'])

    def test_context_target_requires_real_lifecycle_and_keeps_ring_guards(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-cancel'],
            (*COMPILER.TARGET_PATCHES['g17-retire'],'0024-g17-cancel-live-contexts-and-gate-failed-submission.patch'))
        with mock.patch.object(COMPILER,'check_stock_ring_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_context_imports({'known'},COMPILER.CONTEXT_ENTRY_POINTS),['known'])
            for missing in COMPILER.CONTEXT_ENTRY_POINTS:
                with self.assertRaises(RuntimeError):COMPILER.check_stock_context_imports({'known'},COMPILER.CONTEXT_ENTRY_POINTS-{missing})
        self.assertIn('g17-cancel',COMPILER.RING_TARGETS)
        self.assertIn('chromium/driver-overlays/pen_mali_context.c',COMPILER.TARGET_OVERLAYS['g17-cancel'])

    def test_ring_retirement_does_not_remove_quiescence_or_loading_gates(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-retire'],
            (*COMPILER.TARGET_PATCHES['g17-quiesce'],'0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch'))
        with mock.patch.object(COMPILER,'check_stock_quiesce_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_ring_imports({'known'},COMPILER.RING_ENTRY_POINTS),['known'])
            with self.assertRaises(RuntimeError):COMPILER.check_stock_ring_imports({'known'},set())
        self.assertIn('g17-retire',COMPILER.QUIESCE_TARGETS)
        self.assertIn('g17-retire',COMPILER.RESULT_TARGETS)

    def test_quiesce_keeps_retirement_barrier_and_rejects_forced_pm_or_irq_shutdown(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-quiesce'],
            (*COMPILER.TARGET_PATCHES['g17-result'],'0022-g17-quiesce-failed-runtime-before-draining.patch'))
        symbols={'known','pm_runtime_barrier','__pm_runtime_disable','pen_gpu_domain_confirm_off'}
        with mock.patch.object(COMPILER,'check_stock_result_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_quiesce_imports(symbols,COMPILER.QUIESCE_ENTRY_POINTS),sorted(symbols))
            for missing in symbols-{'known'}:
                with self.assertRaises(RuntimeError):COMPILER.check_stock_quiesce_imports(symbols-{missing},COMPILER.QUIESCE_ENTRY_POINTS)
            with self.assertRaises(RuntimeError):COMPILER.check_stock_quiesce_imports(symbols,set())
            for forbidden in ('pm_runtime_force_suspend','rockchip_pmu_pd_off','disable_irq'):
                with self.assertRaises(RuntimeError):COMPILER.check_stock_quiesce_imports(symbols|{forbidden},COMPILER.QUIESCE_ENTRY_POINTS)
        self.assertIn('g17-quiesce',COMPILER.RESULT_TARGETS)

    def test_result_reporting_does_not_remove_reset_ownership_gates(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-result'],
            (*COMPILER.TARGET_PATCHES['g17-reset'],'0021-g17-separate-reset-result-from-retirement-wait.patch'))
        with mock.patch.object(COMPILER,'check_stock_reset_imports',return_value=['known']):
            self.assertEqual(COMPILER.check_stock_result_imports({'known'},COMPILER.RESULT_ENTRY_POINTS),['known'])
            with self.assertRaises(RuntimeError):COMPILER.check_stock_result_imports({'known'},set())
        self.assertIn('g17-result',COMPILER.RESET_TARGETS)
        self.assertIn('g17-result',COMPILER.JOB_TARGETS)

    def test_reset_target_requires_pins_and_fatal_latch_without_loading(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-reset'],
            (*COMPILER.TARGET_PATCHES['g17-jobs'],'0020-g17-retire-jobs-only-after-successful-reset.patch'))
        with mock.patch.object(COMPILER,'check_stock_job_imports',return_value=['known']):
            symbols={'known','try_module_get','module_put'}
            self.assertEqual(COMPILER.check_stock_reset_imports(symbols,COMPILER.RESET_ENTRY_POINTS),sorted(symbols))
            with self.assertRaises(RuntimeError):COMPILER.check_stock_reset_imports(symbols-{'module_put'},COMPILER.RESET_ENTRY_POINTS)
            with self.assertRaises(RuntimeError):COMPILER.check_stock_reset_imports(symbols,set())
        self.assertIn('g17-reset',COMPILER.JOB_TARGETS)
        self.assertIn('g17-reset',COMPILER.MMIO_TARGETS)

    def test_arm64_relocatable_identity_uses_elf_fields(self):
        header=bytearray(64)
        header[:7]=b'\x7fELF\x02\x01\x01'
        struct.pack_into('<HHI',header,16,1,183,1)
        struct.pack_into('<H',header,52,64)
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'candidate.o'
            path.write_bytes(header)
            with mock.patch.dict(os.environ,{'LC_ALL':'zh_CN.UTF-8'}):
                COMPILER.check_arm64_relocatable(path)
            for field,value in ((4,1),(5,2),(6,0),(16,2),(18,62),(20,0),(52,0)):
                broken=bytearray(header);broken[field]=value;path.write_bytes(broken)
                with self.subTest(field=field),self.assertRaises(RuntimeError):
                    COMPILER.check_arm64_relocatable(path)
            path.write_bytes(header[:63])
            with self.assertRaises(RuntimeError):COMPILER.check_arm64_relocatable(path)

    def test_jobs_keep_mmio_and_require_checked_acquisition(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-jobs'],
            (*COMPILER.TARGET_PATCHES['g17-mmio'],'0019-g17-check-job-pm-reference-acquisition.patch'))
        with mock.patch.object(COMPILER,'check_stock_mmio_imports',return_value=['known']) as mmio:
            self.assertEqual(COMPILER.check_stock_job_imports({'known'},COMPILER.JOB_ENTRY_POINTS),['known'])
            mmio.assert_called_once_with({'known'},COMPILER.JOB_ENTRY_POINTS)
            with self.assertRaises(RuntimeError):COMPILER.check_stock_job_imports({'known'},set())
        self.assertIn('g17-jobs',COMPILER.MMIO_TARGETS)
        self.assertIn('g17-jobs',COMPILER.THERMAL_TARGETS)

    def test_mmio_gate_needs_fast_error_import_and_real_definition(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-mmio'],
            (*COMPILER.TARGET_PATCHES['g17-thermal'],'0018-g17-guard-register-access-after-power-failure.patch'))
        symbols={'__symbol_get','__symbol_put','pen_gpu_opps_get','pen_gpu_opps_snapshot','pen_gpu_opps_put',
            'pen_gpu_opps_abort','pen_gpu_domain_get','pen_gpu_domain_prepare','pen_gpu_domain_get_status',
            'pen_gpu_domain_power_off','pen_gpu_domain_put','pen_gpu_domain_abort','pen_gpu_domain_activate',
            'pen_gpu_domain_deactivate','pen_gpu_domain_set_target','__pm_runtime_resume','__pm_runtime_suspend',
            'pen_gpu_domain_error'}|COMPILER.THERMAL_ENTRY_POINTS
        defined=COMPILER.PM_ENTRY_POINTS|COMPILER.RESOURCE_ENTRY_POINTS|{'kbase_pen_thermal_refresh','pen_mali_pm_io_error'}
        self.assertEqual(COMPILER.check_stock_mmio_imports(symbols,defined),sorted(symbols))
        with self.assertRaises(RuntimeError):COMPILER.check_stock_mmio_imports(symbols-{'pen_gpu_domain_error'},defined)
        with self.assertRaises(RuntimeError):COMPILER.check_stock_mmio_imports(symbols,defined-{'pen_mali_pm_io_error'})

    def test_owned_thermal_is_explicit_and_rejects_old_monitor(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-thermal'],
            (*COMPILER.TARGET_PATCHES['g17-resources'],'0017-g17-use-owned-thermal-subscription.patch'))
        required={'__symbol_get','__symbol_put','pen_gpu_opps_get','pen_gpu_opps_snapshot','pen_gpu_opps_put',
            'pen_gpu_opps_abort','pen_gpu_domain_get','pen_gpu_domain_prepare','pen_gpu_domain_get_status',
            'pen_gpu_domain_power_off','pen_gpu_domain_put','pen_gpu_domain_abort','pen_gpu_domain_activate',
            'pen_gpu_domain_deactivate','pen_gpu_domain_set_target','__pm_runtime_resume','__pm_runtime_suspend'}
        required |= COMPILER.THERMAL_ENTRY_POINTS
        defined=COMPILER.PM_ENTRY_POINTS|COMPILER.RESOURCE_ENTRY_POINTS|{'kbase_pen_thermal_refresh'}
        self.assertEqual(COMPILER.check_stock_thermal_imports(required,defined),sorted(required))
        for forbidden in ('rockchip_system_monitor_register','rockchip_monitor_volt_adjust_lock','rockchip_init_opp_table'):
            with self.subTest(forbidden=forbidden),self.assertRaises(RuntimeError):
                COMPILER.check_stock_thermal_imports(required|{forbidden},defined)
        with self.assertRaises(RuntimeError):
            COMPILER.check_stock_thermal_imports(required-{'pen_gpu_thermal_stop'},defined)

    def test_resources_require_real_entries_and_reject_legacy_core_ownership(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-resources'],
            (*COMPILER.TARGET_PATCHES['g17-pm'],'0016-g17-borrow-only-observer-clock-references.patch'))
        symbols={'__symbol_get','__symbol_put','pen_gpu_opps_get','pen_gpu_opps_snapshot','pen_gpu_opps_put',
                 'pen_gpu_opps_abort','pen_gpu_domain_get','pen_gpu_domain_prepare','pen_gpu_domain_get_status',
                 'pen_gpu_domain_power_off','pen_gpu_domain_put','pen_gpu_domain_abort',
                 'pen_gpu_domain_activate','pen_gpu_domain_deactivate','pen_gpu_domain_set_target',
                 '__pm_runtime_resume','__pm_runtime_suspend'}
        defined=COMPILER.PM_ENTRY_POINTS|{'pen_mali_resources_init','pen_mali_resources_term'}
        self.assertEqual(COMPILER.check_stock_resource_imports(symbols,defined),sorted(symbols))
        for stale in ('clk_prepare','regulator_get_optional','dev_pm_opp_register_set_opp_helper'):
            with self.subTest(stale=stale),self.assertRaises(RuntimeError):
                COMPILER.check_stock_resource_imports(symbols|{stale},defined)
        with self.assertRaises(RuntimeError):
            COMPILER.check_stock_resource_imports(symbols,COMPILER.PM_ENTRY_POINTS)

    def test_pm_target_requires_the_real_owned_client_and_runtime_operations(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-pm'],
                         (*COMPILER.TARGET_PATCHES['g17-binding'],
                          '0015-g17-route-runtime-pm-through-owned-domain.patch'))
        symbols={'__symbol_get','__symbol_put','pen_gpu_opps_get','pen_gpu_opps_snapshot','pen_gpu_opps_put',
                 'pen_gpu_opps_abort','pen_gpu_domain_get','pen_gpu_domain_prepare','pen_gpu_domain_get_status',
                 'pen_gpu_domain_power_off','pen_gpu_domain_put','pen_gpu_domain_abort',
                 'pen_gpu_domain_activate','pen_gpu_domain_deactivate','pen_gpu_domain_set_target',
                 '__pm_runtime_resume','__pm_runtime_suspend'}
        self.assertEqual(COMPILER.check_stock_pm_imports(symbols,COMPILER.PM_ENTRY_POINTS),sorted(symbols))
        for missing in ('pen_gpu_domain_activate','__pm_runtime_suspend'):
            with self.subTest(missing=missing),self.assertRaises(RuntimeError):
                COMPILER.check_stock_pm_imports(symbols-{missing},COMPILER.PM_ENTRY_POINTS)
        with self.assertRaises(RuntimeError):COMPILER.check_stock_pm_imports(symbols,set())

    def test_binding_target_keeps_historical_targets_and_requires_metadata_abort(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-binding'],
                         (*COMPILER.TARGET_PATCHES['g17-bootstrap'],
                          '0014-g17-hold-nonce-binding-through-owned-teardown.patch'))
        names = {'__symbol_get','__symbol_put','pen_gpu_opps_get','pen_gpu_opps_snapshot','pen_gpu_opps_put',
                 'pen_gpu_opps_abort','pen_gpu_domain_get','pen_gpu_domain_prepare','pen_gpu_domain_get_status',
                 'pen_gpu_domain_power_off','pen_gpu_domain_put','pen_gpu_domain_abort'}
        self.assertEqual(COMPILER.check_stock_binding_imports(names),sorted(names))
        with self.assertRaises(RuntimeError):COMPILER.check_stock_binding_imports(names-{'pen_gpu_opps_abort'})

    def test_bootstrap_target_requires_owned_preparation_without_driver_linking(self):
        self.assertEqual(COMPILER.TARGET_MODULES['g17-bootstrap'], COMPILER.BIFROST)
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-bootstrap'],
                         (*COMPILER.TARGET_PATCHES['g17-handoff'],
                          '0013-g17-prepare-owned-power-before-platform-register.patch'))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base = [sys.executable, str(ENTRY), '--target', 'g17-bootstrap',
                    '--source-root', str(root / 'absent'), '--config', str(root / 'absent-config'),
                    '--build-root', str(root / 'out')]
            for extra in (['--unpatched'], ['--link-helper', '--reference-symvers', str(root / 'x')]):
                done = subprocess.run(base + extra, text=True, capture_output=True, timeout=10)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertFalse((root / 'out').exists())

    def test_bootstrap_import_gate_requires_real_policy_and_domain_lifetimes(self):
        names = {'__symbol_get', '__symbol_put', 'pen_gpu_opps_get', 'pen_gpu_opps_snapshot',
                 'pen_gpu_opps_put', 'pen_gpu_domain_get', 'pen_gpu_domain_prepare',
                 'pen_gpu_domain_get_status', 'pen_gpu_domain_power_off',
                 'pen_gpu_domain_put', 'pen_gpu_domain_abort'}
        self.assertEqual(COMPILER.check_stock_bootstrap_imports(names), sorted(names))
        for changed in (names - {'pen_gpu_domain_prepare'}, names - {'pen_gpu_opps_put'},
                        names | {'dev_pm_opp_manage_regulators'},
                        names | {'dev_pm_opp_finish_managed_regulators'}):
            with self.subTest(symbols=changed), self.assertRaises(RuntimeError):
                COMPILER.check_stock_bootstrap_imports(changed)

    def test_handoff_target_requires_its_patch_and_cannot_link_a_driver_module(self):
        self.assertEqual(COMPILER.TARGET_MODULES['g17-handoff'], COMPILER.BIFROST)
        self.assertEqual(COMPILER.TARGET_PATCHES['g17-handoff'],
                         (*COMPILER.PATCHES, '0012-g17-guard-stock-platform-handoff.patch'))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base = [sys.executable, str(ENTRY), '--target', 'g17-handoff',
                    '--source-root', str(root / 'absent'), '--config', str(root / 'absent-config'),
                    '--build-root', str(root / 'out')]
            for extra, message in ((['--unpatched'], 'requires its production patch'),
                                   (['--link-helper', '--reference-symvers', str(root / 'x')],
                                    'helper linking requires')):
                done = subprocess.run(base + extra, text=True, capture_output=True, timeout=10)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn(message, done.stderr)
                self.assertFalse((root / 'out').exists())

    def test_ko_linking_is_opt_in_helper_only_and_reference_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base = [sys.executable, str(ENTRY), '--source-root', str(root / 'absent'),
                    '--config', str(root / 'absent-config'), '--build-root', str(root / 'out')]
            for extra in (['--link-helper'], ['--readonly-probe'], ['--platform-helper'], ['--bootstrap-probe'],
                          ['--reference-symvers', str(root / 'absent-symvers')],
                          ['--target', 'g17', '--link-helper', '--reference-symvers', str(root / 'x')]):
                with self.subTest(extra=extra):
                    done = subprocess.run(base + extra, text=True, capture_output=True, timeout=10)
                    self.assertEqual(done.returncode, 2)
                    self.assertIn('helper', done.stderr)
                    self.assertFalse((root / 'out').exists())

    def test_supply_bridge_requires_normal_lifecycle_and_forbids_kernel_patching(self):
        names = COMPILER.SUPPLY_BRIDGE_IMPORTS - {'__stack_chk_fail', '__stack_chk_guard'}
        self.assertEqual(COMPILER.check_supply_bridge_imports(names), sorted(names))
        for changed in (names - {'rdev_get_dev'}, names - {'regulator_unregister'},
                        names - {'clk_set_rate'}, names - {'clk_unprepare'},
                        names - {'dev_pm_opp_of_remove_table'}, names - {'nvmem_cell_put'},
                        names | {'dev_pm_opp_manage_regulators'}, names | {'of_update_property'}):
            with self.subTest(symbols=changed), self.assertRaises(RuntimeError):
                COMPILER.check_supply_bridge_imports(changed)

    def test_supply_owner_never_imports_new_opp_or_unreviewed_hardware_apis(self):
        names = COMPILER.SUPPLY_OWNER_IMPORTS - {'__stack_chk_fail', '__stack_chk_guard'}
        self.assertEqual(COMPILER.check_supply_owner_imports(names), sorted(names))
        for changed in (names - {'module_put'}, names - {'regulator_disable'},
                        names | {'dev_pm_opp_manage_regulators'},
                        names | {'regulator_force_disable'}, names | {'of_update_property'}):
            with self.subTest(symbols=changed), self.assertRaises(RuntimeError):
                COMPILER.check_supply_owner_imports(changed)

    def test_unknown_compile_target_is_rejected_before_staging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = subprocess.run([sys.executable, str(ENTRY), '--target', 'stock-module',
                '--source-root', str(root / 'absent'), '--config', str(root / 'absent-config'),
                '--build-root', str(root / 'output')], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn('invalid choice', result.stderr)
            self.assertEqual(list(root.iterdir()), [])

    def test_gcc_arguments_are_explicit_and_paired(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for extra, message in ((['--gcc-root', str(root)], 'must be provided together'),
                                   (['--gcc-archive', str(root)], 'must be provided together'),
                                   (['--historical-config'], 'requires the pinned GCC')):
                with self.subTest(extra=extra):
                    result = subprocess.run([sys.executable, str(ENTRY), '--source-root', str(root / 'absent'),
                        '--config', str(root / 'absent-config'), '--build-root', str(root / 'output'), *extra],
                        text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(message, result.stderr)
                    self.assertEqual(list(root.iterdir()), [])

    def test_invalid_jobs_do_not_create_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = subprocess.run([sys.executable, str(ENTRY), '--source-root', str(root / 'absent'),
                '--config', str(root / 'absent-config'), '--build-root', str(root / 'output'), '--jobs', '0'],
                text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn('--jobs must be in 1..64', result.stderr)
            self.assertEqual(list(root.iterdir()), [])

    def test_source_subdirectory_is_not_an_allowed_build_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            for output in (source, source / 'new-output'):
                with self.subTest(output=output):
                    result = subprocess.run([sys.executable, str(ENTRY), '--source-root', str(source),
                        '--config', str(root / 'absent-config'), '--build-root', str(output)],
                        text=True, capture_output=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Build root must be outside the source tree', result.stderr)
                    self.assertEqual(list(source.iterdir()), [])

    def test_unpinned_real_git_tree_never_runs_build_tools(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, tools = root / 'source', root / 'bin'
            source.mkdir(); tools.mkdir()
            (source / 'marker').write_text('preserve\n')
            subprocess.run(['git', 'init', '-q', str(source)], check=True, timeout=10)
            subprocess.run(['git', '-C', str(source), 'add', 'marker'], check=True, timeout=10)
            subprocess.run(['git', '-C', str(source), '-c', 'user.name=Fixture', '-c',
                'user.email=fixture@example.invalid', 'commit', '-q', '-m', 'fixture'], check=True, timeout=10)
            for name in ('make', 'cc', 'clang-18', 'ld.lld-18'):
                path = tools / name
                path.write_text('#!/bin/sh\nprintf invoked > "$FORBIDDEN_TRACE"\nexit 99\n')
                path.chmod(0o700)
            before = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True)
            result = subprocess.run([sys.executable, str(ENTRY), '--source-root', str(source),
                '--config', str(root / 'absent-config'), '--build-root', str(root / 'output')],
                env=dict(os.environ, PATH=str(tools) + ':' + os.environ['PATH'], FORBIDDEN_TRACE=str(root / 'trace')),
                text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Requires the clean pinned migrated source', result.stderr)
            self.assertFalse((root / 'trace').exists())
            self.assertFalse((root / 'output').exists())
            self.assertEqual((source / 'marker').read_text(), 'preserve\n')
            self.assertEqual(subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True), before)
            self.assertEqual(subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain'], text=True), '')


class GCCArchiveTests(unittest.TestCase):
    def fixture(self, root):
        original = root / 'original' / COMPILER.GCC_PREFIX
        (original / 'bin').mkdir(parents=True)
        program = original / 'bin/cc'
        program.write_text('inert compiler fixture, never execute\n')
        program.chmod(0o755)
        (original / 'bin/cc-link').symlink_to('cc')
        os.link(program, original / 'bin/cc-hard')
        archive = root / 'archive.tar.xz'
        with tarfile.open(archive, 'w:xz') as stream:
            stream.add(original, arcname=COMPILER.GCC_PREFIX)
        output = root / 'output'
        output.mkdir()
        with tarfile.open(archive) as stream:
            stream.extractall(output, filter='data')
        return archive, output / COMPILER.GCC_PREFIX

    def test_every_member_and_executable_mode_are_verified_without_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, tree = self.fixture(root)
            with mock.patch.object(COMPILER, 'GCC_ARCHIVE_SHA', COMPILER.sha(archive)):
                with mock.patch.object(COMPILER.subprocess, 'check_output', side_effect=AssertionError('Must not execute')):
                    report = COMPILER.verify_gcc_tree(archive, tree)
            self.assertEqual(report['members']['bin/cc-link'], dict(kind='symlink', target='cc'))
            self.assertEqual(report['members']['bin/cc']['sha256'], report['members']['bin/cc-hard']['sha256'])
            self.assertEqual(report['members']['bin/cc']['executable'], 0o111)

    def test_changed_missing_extra_or_redirected_members_are_rejected(self):
        for mutation in ('content', 'mode', 'missing', 'extra', 'redirect'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive, tree = self.fixture(root)
                if mutation == 'content': (tree / 'bin/cc').write_text('changed\n')
                elif mutation == 'mode': (tree / 'bin/cc').chmod(0o644)
                elif mutation == 'missing': (tree / 'bin/cc').unlink()
                elif mutation == 'extra': (tree / 'unexpected').write_text('not inventoried\n')
                else:
                    (tree / 'bin/cc-link').unlink()
                    (tree / 'bin/cc-link').symlink_to('../../../outside')
                with mock.patch.object(COMPILER, 'GCC_ARCHIVE_SHA', COMPILER.sha(archive)):
                    with self.assertRaises(RuntimeError): COMPILER.verify_gcc_tree(archive, tree)

    def test_unpinned_bytes_are_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / 'not-a-tar'
            archive.write_bytes(b'not an approved compiler')
            with mock.patch.object(COMPILER.tarfile, 'open', side_effect=AssertionError('Must not parse')):
                with self.assertRaisesRegex(RuntimeError, 'checksum'):
                    COMPILER.verify_gcc_tree(archive, root)

    def test_archive_paths_must_stay_under_the_pinned_prefix(self):
        for name in ('/absolute', COMPILER.GCC_PREFIX + '/../escape', 'another-prefix/file'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive = root / 'bad.tar'
                with tarfile.open(archive, 'w') as stream:
                    stream.addfile(tarfile.TarInfo(name))
                with mock.patch.object(COMPILER, 'GCC_ARCHIVE_SHA', hashlib.sha256(archive.read_bytes()).hexdigest()):
                    with self.assertRaisesRegex(RuntimeError, 'archive path'):
                        COMPILER.verify_gcc_tree(archive, root)


class ModuleStagingTests(unittest.TestCase):
    def source(self, root):
        source = root / 'source'
        (source / 'include/linux').mkdir(parents=True)
        (source / 'include/sentinel').write_text('unchanged upstream header\n')
        for relative in ('drivers/opp', str(COMPILER.BIFROST), 'drivers/base',
                         str(COMPILER.ROCKCHIP_OPP), 'drivers/clk', 'drivers/devfreq'):
            (source / relative).mkdir(parents=True)
            (source / relative / 'sentinel').write_text('unchanged source\n')
        return source

    def test_supply_owner_copies_only_project_helper_without_kernel_patches(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            output = root / 'module'
            module = COMPILER.stage_module_inputs(source, output, 'supply-owner')
            self.assertEqual(module, output / 'pen-gpu-supply')
            self.assertEqual(COMPILER.TARGET_PATCHES['supply-owner'], ())
            self.assertEqual(COMPILER.TARGET_OBJECTS['supply-owner'], 'pen_gpu_supply.o')
            for name in ('pen_gpu_supply.c', 'pen_gpu_supply.h', 'Makefile'):
                self.assertEqual((module / name).read_bytes(),
                    (COMPILER.PROJECT / 'chromium/kernel-compat' / name).read_bytes())
                self.assertFalse((module / name).is_symlink())
            self.assertTrue((output / 'include').is_symlink())
            self.assertEqual((source / 'include/sentinel').read_text(), 'unchanged upstream header\n')
            self.assertFalse((output / 'drivers').exists())

    def test_bootstrap_stages_only_exact_owned_interfaces_without_a_second_implementation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            module = COMPILER.stage_module_inputs(source, root / 'module', 'g17-bootstrap')
            for name in ('pen_gpu_platform.h', 'pen_gpu_opps.h', 'pen_gpu_domain.h'):
                self.assertFalse((module / name).is_symlink())
                self.assertEqual((module / name).read_bytes(),
                    (COMPILER.PROJECT / 'chromium/kernel-compat' / name).read_bytes())
            self.assertFalse((module / 'pen_gpu_opps.c').exists())
            self.assertFalse((source / COMPILER.BIFROST / 'pen_gpu_opps.h').exists())

    def test_binding_target_stages_the_same_public_owned_interfaces(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source=self.source(root)
            module=COMPILER.stage_module_inputs(source,root/'module','g17-binding')
            for name in ('pen_gpu_platform.h','pen_gpu_opps.h','pen_gpu_domain.h'):
                self.assertEqual((module/name).read_bytes(),
                    (COMPILER.PROJECT/'chromium/kernel-compat'/name).read_bytes())
            self.assertFalse((module/'pen_gpu_platform.c').exists())

    def test_pm_overlay_is_copied_from_its_single_project_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source=self.source(root)
            module=COMPILER.stage_module_inputs(source,root/'module','g17-pm')
            for origin,target in COMPILER.PM_OVERLAYS.items():
                self.assertEqual((module/target).read_bytes(),(COMPILER.PROJECT/origin).read_bytes())
                self.assertFalse((module/target).is_symlink())
                self.assertFalse((source/COMPILER.BIFROST/target).exists())

    def test_bridge_uses_same_helper_sources_and_no_kernel_patch_series(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            module = COMPILER.stage_module_inputs(source, root / 'module', 'supply-bridge')
            self.assertEqual(COMPILER.TARGET_PATCHES['supply-bridge'], ())
            self.assertEqual(COMPILER.TARGET_OBJECTS['supply-bridge'], 'pen_gpu_power.o')
            for name in ('pen_gpu_supply.c', 'pen_gpu_proxy.c', 'pen_gpu_proxy.h'):
                self.assertEqual((module / name).read_bytes(),
                    (COMPILER.PROJECT / 'chromium/kernel-compat' / name).read_bytes())

    def test_new_opp_header_is_written_only_to_the_private_real_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            output = root / 'module'
            module = COMPILER.stage_module_inputs(source, output, 'opp')
            self.assertEqual(module, output / 'drivers/opp')
            self.assertTrue((output / 'include').is_dir())
            self.assertFalse((output / 'include').is_symlink())
            patch = ('diff --git a/include/linux/pm_opp_safe.h b/include/linux/pm_opp_safe.h\n'
                'new file mode 100644\n--- /dev/null\n+++ b/include/linux/pm_opp_safe.h\n'
                '@@ -0,0 +1 @@\n+fixture header, never compile\n')
            subprocess.run(['git', 'apply', '--whitespace=error-all', '-'], input=patch,
                           text=True, cwd=output, check=True, timeout=10)
            self.assertEqual((output / 'include/linux/pm_opp_safe.h').read_text(), 'fixture header, never compile\n')
            self.assertFalse((source / 'include/linux/pm_opp_safe.h').exists())
            self.assertEqual((source / 'include/sentinel').read_text(), 'unchanged upstream header\n')
            self.assertEqual((source / 'drivers/opp/sentinel').read_text(), 'unchanged source\n')

    def test_default_g17_keeps_its_existing_header_search_without_source_edits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            output = root / 'module'
            self.assertEqual(COMPILER.stage_module_inputs(source, output, 'g17'), output / COMPILER.BIFROST)
            self.assertTrue((output / 'include').is_symlink())
            self.assertEqual((output / 'include').resolve(), source / 'include')
            self.assertEqual((source / 'include/sentinel').read_text(), 'unchanged upstream header\n')

    def test_rockchip_target_copies_both_patch_roots_and_only_reads_support_headers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            output = root / 'module'
            module = COMPILER.stage_module_inputs(source, output, 'rockchip-opp')
            self.assertEqual(module, output / COMPILER.ROCKCHIP_OPP)
            self.assertFalse((output / 'include').is_symlink())
            self.assertFalse((output / 'drivers/opp').is_symlink())
            for name in ('clk', 'devfreq', 'base'):
                self.assertTrue((output / 'drivers' / name).is_symlink())
                self.assertEqual((output / 'drivers' / name).resolve(), source / 'drivers' / name)
            patch = ('diff --git a/drivers/opp/sentinel b/drivers/opp/sentinel\n'
                '--- a/drivers/opp/sentinel\n+++ b/drivers/opp/sentinel\n'
                '@@ -1 +1 @@\n-unchanged source\n+private fixture change\n')
            subprocess.run(['git', 'apply', '--whitespace=error-all', '-'], input=patch,
                           text=True, cwd=output, check=True, timeout=10)
            self.assertEqual((source / 'drivers/opp/sentinel').read_text(), 'unchanged source\n')
            self.assertEqual((output / 'drivers/opp/sentinel').read_text(), 'private fixture change\n')

    def test_new_target_does_not_expand_existing_patch_or_object_selection(self):
        self.assertEqual(COMPILER.TARGET_PATCHES['opp'], COMPILER.OPP_PATCHES)
        self.assertEqual(len(COMPILER.TARGET_PATCHES['opp']), 2)
        self.assertEqual(COMPILER.TARGET_PATCHES['rockchip-opp'][:len(COMPILER.OPP_PATCHES)], COMPILER.OPP_PATCHES)
        self.assertEqual(len(COMPILER.TARGET_PATCHES['rockchip-opp']), 4)
        self.assertEqual(COMPILER.TARGET_PATCHES['g17'], COMPILER.PATCHES)
        self.assertEqual(COMPILER.TARGET_OBJECTS['g17'], 'bifrost_kbase.o')
        self.assertEqual(COMPILER.TARGET_OBJECTS['rockchip-opp'], 'rockchip_opp_select.o')

    def test_rockchip_target_rejects_a_reference_with_a_candidate_header(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            (source / 'include/linux/pm_opp_safe.h').write_text('not a clean reference\n')
            with self.assertRaisesRegex(RuntimeError, 'already contains'):
                COMPILER.stage_module_inputs(source, root / 'new', 'rockchip-opp')
            self.assertFalse((root / 'new').exists())

    def test_managed_g17_has_three_private_patch_roots_without_source_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            output = root / 'module'
            self.assertEqual(COMPILER.stage_module_inputs(source, output, 'g17-managed'), output / COMPILER.BIFROST)
            for path in (COMPILER.BIFROST, COMPILER.ROCKCHIP_OPP, Path('drivers/opp')):
                self.assertFalse((output / path).is_symlink())
                self.assertEqual((output / path / 'sentinel').read_text(), 'unchanged source\n')
                self.assertEqual((source / path / 'sentinel').read_text(), 'unchanged source\n')
            self.assertFalse((output / 'include').is_symlink())
            self.assertEqual(len(COMPILER.MANAGED_DRIVER_PATCHES), 11)
            self.assertEqual(COMPILER.MANAGED_DRIVER_PATCHES[:-1], COMPILER.PATCHES)

    def test_unsafe_or_already_modified_staging_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            with self.assertRaisesRegex(RuntimeError, 'outside the source'):
                COMPILER.stage_module_inputs(source, source / 'new', 'opp')
            existing = root / 'exists'
            existing.mkdir()
            with self.assertRaisesRegex(RuntimeError, 'must be new'):
                COMPILER.stage_module_inputs(source, existing, 'opp')
            with self.assertRaisesRegex(ValueError, 'Unknown'):
                COMPILER.stage_module_inputs(source, root / 'invalid', 'another')
            (source / 'include/linux/pm_opp_safe.h').symlink_to('missing')
            with self.assertRaisesRegex(RuntimeError, 'already contains'):
                COMPILER.stage_module_inputs(source, root / 'new', 'opp')
            self.assertFalse((root / 'new').exists())


class ManagedImportTests(unittest.TestCase):
    def test_new_apis_are_required_and_void_ownership_is_forbidden(self):
        required = {'dev_pm_opp_manage_regulators', 'dev_pm_opp_finish_managed_regulators',
                    'dev_pm_opp_check_regulator_release'}
        self.assertEqual(COMPILER.check_managed_imports(required | {'clk_put'}), sorted(required))
        for symbol in required:
            with self.subTest(missing=symbol), self.assertRaises(RuntimeError):
                COMPILER.check_managed_imports(required - {symbol})
        for symbol in ('dev_pm_opp_set_regulators', 'dev_pm_opp_put_regulators',
                       'dev_pm_opp_register_set_opp_helper', 'dev_pm_opp_unregister_set_opp_helper'):
            with self.subTest(forbidden=symbol), self.assertRaises(RuntimeError):
                COMPILER.check_managed_imports(required | {symbol})


if __name__ == '__main__':
    unittest.main()
