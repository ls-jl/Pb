#!/usr/bin/env python3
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
"""Compile pinned GPU candidates; optional helper-only linking, never install/load."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import struct
import subprocess
import tarfile
import tempfile

PROJECT = Path(__file__).resolve().parents[2]


def work_root():
    # Keep exported source kits self-contained: these controllers only need an
    # output root, not the browser's SDK-selection module.
    root = Path(os.environ.get('CHROMIUM_WORK_ROOT') or '/srv/Pb-build').resolve()
    forbidden = (Path('/srv')/'wpe-build', PROJECT.parent/'web_browser')
    if any(root == path or path in root.parents for path in forbidden):
        raise ValueError('Legacy WPE paths are not Chromium work roots')
    return root

REVISION = 'acdf68dc443a7c9a68be769abc6cf4d85617f283'
CONFIG_SHA = 'be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076'
BIFROST = Path('drivers/gpu/arm/bifrost')
PATCHES = ('0001-g17-balance-opp-helper-reference.patch',
           '0002-g17-unwind-platform-power-on-failures.patch',
           '0003-g17-own-opp-regulator-enables.patch',
           '0004-g17-unwind-prepared-clock-references.patch',
           '0005-g17-drain-platform-power-before-detach.patch',
           '0006-g17-track-runtime-pm-and-drain-suspend-work.patch',
           '0007-g17-drain-and-unregister-per-device-monitor.patch',
           '0008-g17-account-platform-regulator-enables.patch',
           '0009-g17-retain-failed-platform-regulator-returns.patch',
           '0010-g17-retain-opp-rollback-outside-kbdev.patch')
OPP_PATCHES = ('0001-opp-quarantine-failed-exclusive-regulator-release.patch',
               '0002-opp-manage-registration-ownership-before-io.patch')
ROCKCHIP_OPP_PATCHES = (*OPP_PATCHES,
    '0003-rockchip-release-opp-initialization-references.patch',
    '0004-rockchip-bound-calibration-snapshots-and-error-lookups.patch')
ROCKCHIP_OPP = Path('drivers/soc/rockchip')
G17_TARGETS = ('g17', 'g17-managed', 'g17-handoff', 'g17-bootstrap', 'g17-binding', 'g17-pm', 'g17-resources', 'g17-thermal', 'g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
STOCK_TARGETS = ('g17-handoff', 'g17-bootstrap', 'g17-binding', 'g17-pm', 'g17-resources', 'g17-thermal', 'g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
OWNED_TARGETS = ('g17-bootstrap', 'g17-binding', 'g17-pm', 'g17-resources', 'g17-thermal', 'g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
RESOURCE_TARGETS = ('g17-resources', 'g17-thermal', 'g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
THERMAL_TARGETS = ('g17-thermal', 'g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
MMIO_TARGETS = ('g17-mmio', 'g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
JOB_TARGETS = ('g17-jobs', 'g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
RESET_TARGETS = ('g17-reset', 'g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
RESULT_TARGETS = ('g17-result', 'g17-quiesce', 'g17-retire', 'g17-cancel')
QUIESCE_TARGETS = ('g17-quiesce', 'g17-retire', 'g17-cancel')
RING_TARGETS = ('g17-retire', 'g17-cancel')
CONTEXT_TARGETS = ('g17-cancel', 'g17-close', 'g17-counter', 'g17-counter-ack')
# Each close candidate preserves the exact admission/ownership gates of cancel.
G17_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
STOCK_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
OWNED_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
RESOURCE_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
THERMAL_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
MMIO_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
JOB_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
RESET_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
RESULT_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
QUIESCE_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
RING_TARGETS += ('g17-close', 'g17-counter', 'g17-counter-ack')
CLOSE_TARGETS = ('g17-close', 'g17-counter', 'g17-counter-ack')
COUNTER_TARGETS = ('g17-counter', 'g17-counter-ack')
RESET_FAULT_TARGETS = ('g17-reset-fault',)
RESET_STATUS_TARGETS = ('g17-reset-status', *RESET_FAULT_TARGETS)
RESET_REFS_TARGETS = ('g17-reset-refs', *RESET_STATUS_TARGETS)
DEVFREQ_LIFECYCLE_TARGETS = ('g17-devfreq-lifecycle', *RESET_REFS_TARGETS)
DEVFREQ_REFS_TARGETS = ('g17-devfreq-refs', *DEVFREQ_LIFECYCLE_TARGETS)
DEVFREQ_CLIENT_TARGETS = ('g17-devfreq-owner', *DEVFREQ_REFS_TARGETS)
DEVFREQ_PUBLICATION_TARGETS = ('g17-devfreq-publication', *DEVFREQ_CLIENT_TARGETS)
PM_DRAIN_TARGETS = ('g17-pm-drain', *DEVFREQ_PUBLICATION_TARGETS)
INSTRUMENTATION_TARGETS = ('g17-instrumentation', *PM_DRAIN_TARGETS)
CLIENT_FAILURE_TARGETS = ('g17-client-error', *INSTRUMENTATION_TARGETS)
PRIVILEGED_TARGETS = ('g17-privileged', *CLIENT_FAILURE_TARGETS)
CONTEXT_DRAIN_TARGETS = ('g17-context-drain', *PRIVILEGED_TARGETS)
FENCE_TARGETS = ('g17-fence-owner', *CONTEXT_DRAIN_TARGETS)
COUNTER_TERMINAL_TARGETS = ('g17-counter-terminal', *FENCE_TARGETS)
G17_TARGETS += COUNTER_TERMINAL_TARGETS
STOCK_TARGETS += COUNTER_TERMINAL_TARGETS
OWNED_TARGETS += COUNTER_TERMINAL_TARGETS
RESOURCE_TARGETS += COUNTER_TERMINAL_TARGETS
THERMAL_TARGETS += COUNTER_TERMINAL_TARGETS
MMIO_TARGETS += COUNTER_TERMINAL_TARGETS
JOB_TARGETS += COUNTER_TERMINAL_TARGETS
RESET_TARGETS += COUNTER_TERMINAL_TARGETS
RESULT_TARGETS += COUNTER_TERMINAL_TARGETS
QUIESCE_TARGETS += COUNTER_TERMINAL_TARGETS
RING_TARGETS += COUNTER_TERMINAL_TARGETS
CONTEXT_TARGETS += COUNTER_TERMINAL_TARGETS
CLOSE_TARGETS += COUNTER_TERMINAL_TARGETS
COUNTER_TARGETS += COUNTER_TERMINAL_TARGETS
JOB_ENTRY_POINTS = {'kbase_pm_context_active_handle_suspend_checked'}
PM_OVERLAYS = {f'chromium/driver-overlays/pen_mali_pm.{suffix}': f'pen_mali_pm.{suffix}'
               for suffix in ('c', 'h')}
PM_ENTRY_POINTS = {'pen_mali_pm_bind', 'pen_mali_pm_error', 'pen_mali_pm_power_on_locked',
    'pen_mali_pm_power_off_locked', 'pen_mali_pm_after_disable_locked', 'pen_mali_pm_target',
    'pen_mali_pm_system_resume', 'pen_mali_pm_prepare_system_suspend_locked', 'kbase_pen_power_context'}
RESET_ENTRY_POINTS = {'pen_mali_pm_abort'}
RESULT_ENTRY_POINTS = {'kbase_reset_gpu_wait_result'}
QUIESCE_ENTRY_POINTS = {'pen_mali_pm_quiesce'}
RING_ENTRY_POINTS = {'kbase_backend_fail_quiesced_jobs'}
CONTEXT_ENTRY_POINTS = {'pen_mali_pm_job_error','pen_mali_context_init','pen_mali_context_publish',
    'pen_mali_context_begin_destroy','pen_mali_context_term','pen_mali_context_cancel_all','kbase_jd_cancel_context'}
CLOSE_ENTRY_POINTS = {'kbase_pm_context_active_for_teardown', 'kbase_pm_context_idle_for_teardown'}
COUNTER_ENTRY_POINTS = {'pen_mali_counter_init', 'pen_mali_counter_start', 'pen_mali_counter_wait',
    'pen_mali_counter_enable', 'pen_mali_counter_term', 'kbase_instr_hwcnt_on_quiesced_error'}
COUNTER_TERMINAL_ENTRY_POINTS = {'pen_mali_counter_release_failed', 'kbase_hwcnt_context_release_failed_disable'}
FENCE_ENTRY_POINTS = {'pen_mali_fence_alloc', 'pen_mali_fence_free_rcu', 'pen_mali_fence_release'}
CONTEXT_DRAIN_ENTRY_POINTS = {'pen_mali_context_device_init', 'pen_mali_context_track_begin',
    'pen_mali_context_publish_checked', 'pen_mali_context_track_end',
    'pen_mali_context_close_begin_locked', 'pen_mali_context_close_end', 'pen_mali_context_drain_all'}
PRIVILEGED_ENTRY_POINTS = {'pen_mali_privileged_retire', 'pen_mali_privileged_wake_failed',
    'kbasep_js_schedule_privileged_ctx', 'kbasep_js_release_privileged_ctx', 'kbase_backend_use_ctx'}
INSTRUMENTATION_ENTRY_POINTS = {'pen_mali_instrumentation_stop','kbase_vinstr_fail','kbase_kinstr_prfcnt_fail'}
PM_DRAIN_ENTRY_POINTS = {'pen_mali_pm_wake_failed','pen_mali_pm_drain','pen_mali_pm_is_drained'}
RESOURCE_ENTRY_POINTS = {'pen_mali_resources_init', 'pen_mali_resources_term'}
THERMAL_ENTRY_POINTS = {'pen_gpu_thermal_get', 'pen_gpu_thermal_stop', 'pen_gpu_thermal_put',
    'pen_gpu_thermal_abort', 'pen_gpu_thermal_error', 'pen_gpu_thermal_refresh'}
TARGET_OVERLAYS = {'g17-pm': PM_OVERLAYS,
    'g17-resources': dict(PM_OVERLAYS, **{f'chromium/driver-overlays/pen_mali_resources.{suffix}':
        f'pen_mali_resources.{suffix}' for suffix in ('c', 'h')})}
TARGET_OVERLAYS['g17-thermal'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-mmio'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-jobs'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-reset'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-result'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-quiesce'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-retire'] = TARGET_OVERLAYS['g17-resources']
TARGET_OVERLAYS['g17-cancel'] = dict(TARGET_OVERLAYS['g17-resources'],
    **{f'chromium/driver-overlays/pen_mali_context.{suffix}':f'pen_mali_context.{suffix}'for suffix in ('c','h')})
TARGET_OVERLAYS['g17-close'] = TARGET_OVERLAYS['g17-cancel']
TARGET_OVERLAYS['g17-counter'] = dict(TARGET_OVERLAYS['g17-close'],
    **{f'chromium/driver-overlays/pen_mali_counter.{suffix}': f'pen_mali_counter.{suffix}' for suffix in ('c', 'h')})
TARGET_OVERLAYS['g17-counter-ack'] = TARGET_OVERLAYS['g17-counter']
TARGET_OVERLAYS['g17-counter-terminal'] = TARGET_OVERLAYS['g17-counter']
TARGET_OVERLAYS['g17-fence-owner'] = dict(TARGET_OVERLAYS['g17-counter-terminal'],
    **{f'chromium/driver-overlays/{name}': name for name in
        ('pen_mali_fence.c', 'pen_mali_fence.h', 'pen_mali_fence_release.S')})
TARGET_OVERLAYS['g17-context-drain'] = dict(TARGET_OVERLAYS['g17-fence-owner'],
    **{f'chromium/driver-overlays/pen_mali_context_drain.{suffix}':
        f'pen_mali_context_drain.{suffix}' for suffix in ('c', 'h')})
TARGET_OVERLAYS['g17-privileged'] = dict(TARGET_OVERLAYS['g17-context-drain'],
    **{f'chromium/driver-overlays/pen_mali_privileged.{suffix}':
        f'pen_mali_privileged.{suffix}' for suffix in ('c', 'h')})
TARGET_OVERLAYS['g17-client-error'] = TARGET_OVERLAYS['g17-privileged']
TARGET_OVERLAYS['g17-instrumentation'] = dict(TARGET_OVERLAYS['g17-client-error'],
    **{f'chromium/driver-overlays/pen_mali_instrumentation.{suffix}':
        f'pen_mali_instrumentation.{suffix}' for suffix in ('c','h')})
TARGET_OVERLAYS['g17-pm-drain'] = dict(TARGET_OVERLAYS['g17-instrumentation'],
    **{f'chromium/driver-overlays/pen_mali_pm_drain.{suffix}':
        f'pen_mali_pm_drain.{suffix}' for suffix in ('c','h')})
TARGET_OVERLAYS['g17-devfreq-publication'] = TARGET_OVERLAYS['g17-pm-drain']
TARGET_OVERLAYS['g17-devfreq-owner'] = TARGET_OVERLAYS['g17-devfreq-publication']
TARGET_OVERLAYS['g17-devfreq-refs'] = TARGET_OVERLAYS['g17-devfreq-owner']
TARGET_OVERLAYS['g17-devfreq-lifecycle'] = TARGET_OVERLAYS['g17-devfreq-refs']
TARGET_OVERLAYS['g17-reset-refs'] = TARGET_OVERLAYS['g17-devfreq-lifecycle']
TARGET_OVERLAYS['g17-reset-status'] = TARGET_OVERLAYS['g17-reset-refs']
TARGET_OVERLAYS['g17-reset-fault'] = TARGET_OVERLAYS['g17-reset-status']
SUPPLY_TARGETS = ('supply-owner', 'supply-bridge')
MANAGED_DRIVER_PATCHES = (*PATCHES, '0011-g17-use-core-owned-opp-registration.patch')
TARGET_MODULES = dict(g17=BIFROST, opp=Path('drivers/opp'),
    **{'rockchip-opp': ROCKCHIP_OPP, 'g17-managed': BIFROST, 'g17-handoff': BIFROST,
       'g17-bootstrap': BIFROST,
       'g17-binding': BIFROST,
       'g17-pm': BIFROST,
       'g17-resources': BIFROST,
       'g17-thermal': BIFROST,
       'g17-mmio': BIFROST,
       'g17-jobs': BIFROST,
       'g17-reset': BIFROST,
       'g17-result': BIFROST,
       'g17-quiesce': BIFROST,
       'g17-retire': BIFROST,
       'g17-cancel': BIFROST,
       'g17-close': BIFROST,
       'g17-counter': BIFROST,
       'g17-counter-ack': BIFROST,
       'g17-counter-terminal': BIFROST,
       'g17-fence-owner': BIFROST,
       'g17-context-drain': BIFROST,
       'g17-privileged': BIFROST,
       'g17-client-error': BIFROST,
       'g17-instrumentation': BIFROST,
       'g17-pm-drain': BIFROST,
       'g17-devfreq-publication': BIFROST,
       'g17-devfreq-owner': BIFROST,
       'g17-devfreq-refs': BIFROST,
       'g17-devfreq-lifecycle': BIFROST,
       'g17-reset-refs': BIFROST,
       'g17-reset-status': BIFROST,
       'g17-reset-fault': BIFROST,
       'supply-owner': Path('pen-gpu-supply'), 'supply-bridge': Path('pen-gpu-supply')})
TARGET_PATCHES = dict(g17=PATCHES, opp=OPP_PATCHES,
    **{'rockchip-opp': ROCKCHIP_OPP_PATCHES,
       'g17-handoff': (*PATCHES, '0012-g17-guard-stock-platform-handoff.patch'),
       'g17-bootstrap': (*PATCHES, '0012-g17-guard-stock-platform-handoff.patch',
                         '0013-g17-prepare-owned-power-before-platform-register.patch'),
       'g17-binding': (*PATCHES, '0012-g17-guard-stock-platform-handoff.patch',
                       '0013-g17-prepare-owned-power-before-platform-register.patch',
                       '0014-g17-hold-nonce-binding-through-owned-teardown.patch'),
       'g17-pm': (*PATCHES, '0012-g17-guard-stock-platform-handoff.patch',
                  '0013-g17-prepare-owned-power-before-platform-register.patch',
                  '0014-g17-hold-nonce-binding-through-owned-teardown.patch',
                  '0015-g17-route-runtime-pm-through-owned-domain.patch'),
       'supply-owner': (), 'supply-bridge': ()})
TARGET_PATCHES['g17-resources'] = (*TARGET_PATCHES['g17-pm'],
    '0016-g17-borrow-only-observer-clock-references.patch')
TARGET_PATCHES['g17-thermal'] = (*TARGET_PATCHES['g17-resources'],
    '0017-g17-use-owned-thermal-subscription.patch')
TARGET_PATCHES['g17-mmio'] = (*TARGET_PATCHES['g17-thermal'],
    '0018-g17-guard-register-access-after-power-failure.patch')
TARGET_PATCHES['g17-jobs'] = (*TARGET_PATCHES['g17-mmio'],
    '0019-g17-check-job-pm-reference-acquisition.patch')
TARGET_PATCHES['g17-reset'] = (*TARGET_PATCHES['g17-jobs'],
    '0020-g17-retire-jobs-only-after-successful-reset.patch')
TARGET_PATCHES['g17-result'] = (*TARGET_PATCHES['g17-reset'],
    '0021-g17-separate-reset-result-from-retirement-wait.patch')
TARGET_PATCHES['g17-quiesce'] = (*TARGET_PATCHES['g17-result'],
    '0022-g17-quiesce-failed-runtime-before-draining.patch')
TARGET_PATCHES['g17-retire'] = (*TARGET_PATCHES['g17-quiesce'],
    '0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch')
TARGET_PATCHES['g17-cancel'] = (*TARGET_PATCHES['g17-retire'],
    '0024-g17-cancel-live-contexts-and-gate-failed-submission.patch')
TARGET_PATCHES['g17-close'] = (*TARGET_PATCHES['g17-cancel'],
    '0025-g17-balance-context-close-after-fatal-quiescence.patch')
TARGET_PATCHES['g17-counter'] = (*TARGET_PATCHES['g17-close'],
    '0026-g17-bound-reset-counter-disable-and-drain-after-off.patch')
TARGET_PATCHES['g17-counter-ack'] = (*TARGET_PATCHES['g17-counter'],
    '0027-g17-retain-counter-dma-until-disable-ack.patch')
TARGET_PATCHES['g17-counter-terminal'] = (*TARGET_PATCHES['g17-counter-ack'],
    '0028-g17-return-failed-counter-disable-without-restarting.patch')
TARGET_PATCHES['g17-fence-owner'] = (*TARGET_PATCHES['g17-counter-terminal'],
    '0029-g17-pin-exported-fences-through-rcu-release.patch')
TARGET_PATCHES['g17-context-drain'] = (*TARGET_PATCHES['g17-fence-owner'],
    '0030-g17-track-contexts-through-job-and-close-retirement.patch')
TARGET_PATCHES['g17-privileged'] = (*TARGET_PATCHES['g17-context-drain'],
    '0031-g17-own-privileged-context-retirement.patch')
TARGET_PATCHES['g17-client-error'] = TARGET_PATCHES['g17-privileged']
TARGET_PATCHES['g17-instrumentation'] = (*TARGET_PATCHES['g17-client-error'],
    '0032-g17-stop-sampling-adaptors-after-fatal-counter-drain.patch')
TARGET_PATCHES['g17-pm-drain'] = (*TARGET_PATCHES['g17-instrumentation'],
    '0033-g17-propagate-fatal-pm-errors-and-join-workers.patch')
TARGET_PATCHES['g17-devfreq-publication'] = (*TARGET_PATCHES['g17-pm-drain'],
    '0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch')
TARGET_PATCHES['g17-devfreq-owner'] = (*TARGET_PATCHES['g17-devfreq-publication'],
    '0035-g17-detach-devfreq-through-independent-profile-owner.patch')
TARGET_PATCHES['g17-devfreq-refs'] = (*TARGET_PATCHES['g17-devfreq-owner'],
    '0036-g17-seal-devfreq-work-and-return-owned-suspend.patch')
TARGET_PATCHES['g17-devfreq-lifecycle'] = (*TARGET_PATCHES['g17-devfreq-refs'],
    '0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch')
TARGET_PATCHES['g17-reset-refs'] = (*TARGET_PATCHES['g17-devfreq-lifecycle'],
    '0038-g17-return-reset-references-after-complete-fatal-drain.patch')
TARGET_PATCHES['g17-reset-status'] = (*TARGET_PATCHES['g17-reset-refs'],
    '0039-g17-expose-readonly-reset-retirement-status.patch')
TARGET_PATCHES['g17-reset-fault'] = (*TARGET_PATCHES['g17-reset-status'],
    '0040-g17-add-one-shot-diagnostic-init-failure.patch')
TARGET_OBJECTS = dict(g17='bifrost_kbase.o', opp='core.o',
    **{'rockchip-opp': 'rockchip_opp_select.o', 'g17-managed': 'bifrost_kbase.o',
       'g17-handoff': 'bifrost_kbase.o',
       'g17-bootstrap': 'bifrost_kbase.o',
       'g17-binding': 'bifrost_kbase.o',
       'g17-pm': 'bifrost_kbase.o',
       'g17-resources': 'bifrost_kbase.o',
       'g17-thermal': 'bifrost_kbase.o',
       'g17-mmio': 'bifrost_kbase.o',
       'g17-jobs': 'bifrost_kbase.o',
       'g17-reset': 'bifrost_kbase.o',
       'g17-result': 'bifrost_kbase.o',
       'g17-quiesce': 'bifrost_kbase.o',
       'g17-retire': 'bifrost_kbase.o',
       'g17-cancel': 'bifrost_kbase.o',
       'g17-close': 'bifrost_kbase.o',
       'g17-counter': 'bifrost_kbase.o',
       'g17-counter-ack': 'bifrost_kbase.o',
       'g17-counter-terminal': 'bifrost_kbase.o',
       'g17-fence-owner': 'bifrost_kbase.o',
       'g17-context-drain': 'bifrost_kbase.o',
       'g17-privileged': 'bifrost_kbase.o',
       'g17-client-error': 'bifrost_kbase.o',
       'g17-instrumentation': 'bifrost_kbase.o',
       'g17-pm-drain': 'bifrost_kbase.o',
       'g17-devfreq-publication': 'bifrost_kbase.o',
       'g17-devfreq-owner': 'bifrost_kbase.o',
       'g17-devfreq-refs': 'bifrost_kbase.o',
       'g17-devfreq-lifecycle': 'bifrost_kbase.o',
       'g17-reset-refs': 'bifrost_kbase.o',
       'g17-reset-status': 'bifrost_kbase.o',
       'g17-reset-fault': 'bifrost_kbase.o',
       'supply-owner': 'pen_gpu_supply.o', 'supply-bridge': 'pen_gpu_power.o'})
GCC_ARCHIVE_SHA = '1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84'
GCC_PREFIX = 'gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu'
REFERENCE_SYMVERS_SHA = 'cd77b7755c0d118e8e7e0d8ddebc27e49e7037d15abbb05bfe830e12da0c453d'
SUPPLY_OWNER_IMPORTS = {
    '__mutex_init', '__this_module', '_dev_err', 'get_device', 'put_device',
    'kfree', 'kmalloc_caches', 'kmem_cache_alloc', 'memcpy', 'module_put',
    'mutex_lock', 'mutex_unlock', 'regulator_disable', 'regulator_enable',
    'regulator_get_optional', 'regulator_get_voltage', 'regulator_put',
    'regulator_set_voltage', 'strcmp', 'strlen', 'try_module_get',
    'regulator_count_voltages', 'regulator_list_voltage', 'regulator_get_linear_step',
    '__stack_chk_fail', '__stack_chk_guard',
}
SUPPLY_BRIDGE_IMPORTS = SUPPLY_OWNER_IMPORTS | {
    '__root_device_register', 'root_device_unregister', 'rdev_get_dev', 'rdev_get_drvdata',
    'regulator_register', 'regulator_unregister', 'regulator_register_supply_alias',
    'regulator_unregister_supply_alias', 'snprintf',
    'ktime_get', 'usleep_range', 'printk',
    'of_machine_is_compatible', 'of_device_is_compatible', 'of_find_property',
    'of_property_match_string', 'of_property_read_string_helper', 'of_clk_get',
    'clk_get_rate', 'clk_set_rate', 'clk_prepare', 'clk_enable', 'clk_disable',
    'clk_unprepare', 'clk_put',
    'of_parse_phandle', 'of_get_next_available_child', 'of_node_put',
    'of_property_count_elems_of_size', 'of_property_read_u32_index',
    'of_property_read_u64', 'of_property_read_u64_index',
    'of_property_read_variable_u32_array', 'of_property_read_variable_u64_array',
    'of_nvmem_cell_get', 'nvmem_cell_read', 'nvmem_cell_put', 'strscpy', 'memmove',
    'dev_pm_opp_get_opp_count', 'dev_pm_opp_get_opp_table', 'dev_pm_opp_put_opp_table',
    'dev_pm_opp_set_prop_name', 'dev_pm_opp_put_prop_name', 'dev_pm_opp_of_add_table',
    'dev_pm_opp_of_remove_table', 'dev_pm_opp_find_freq_exact', 'dev_pm_opp_get_voltage',
    'dev_pm_opp_adjust_voltage', 'dev_pm_opp_put',
    'of_find_compatible_node', 'of_device_is_available', 'of_property_read_string',
    'thermal_zone_get_temp', 'thermal_zone_get_zone_by_name',
    'dev_pm_qos_add_request', 'dev_pm_qos_update_request', 'dev_pm_qos_remove_request',
    'rockchip_system_monitor_register_notifier', 'rockchip_system_monitor_unregister_notifier',
    'mod_delayed_work_on', 'cancel_delayed_work_sync', 'system_freezable_wq',
    'init_timer_key', 'delayed_work_timer_fn',
    'of_get_parent', 'syscon_node_to_regmap', 'regmap_read',
}
DEVFREQ_OWNER_IMPORTS = {'devfreq_add_device', 'devfreq_remove_device', 'devfreq_resume_device', 'kmemdup',
    'alloc_workqueue', 'destroy_workqueue', 'queue_work_on', 'call_rcu', 'rcu_barrier',
    'refcount_warn_saturate', 'queued_spin_lock_slowpath', 'gic_pmr_sync',
    'gic_nonsecure_priorities', '_dev_warn'}
DEVFREQ_OWNER_ENTRY_POINTS = {'pen_gpu_devfreq_add', 'pen_gpu_devfreq_remove',
    'pen_gpu_devfreq_remove_suspended',
    'pen_gpu_devfreq_prepare_core_exit', 'pen_gpu_devfreq_core_exit', 'pen_gpu_devfreq_core_exit_rcu',
    'pen_gpu_devfreq_init', 'pen_gpu_devfreq_term'}


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def check_arm64_relocatable(path):
    # readelf descriptions are localized; identity must come from ELF fields.
    with path.open('rb') as stream:
        header = stream.read(64)
    if (len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01' or
            struct.unpack_from('<HHI', header, 16) != (1, 183, 1) or
            struct.unpack_from('<H', header, 52)[0] != 64):
        raise RuntimeError('Candidate is not an AArch64 relocatable object')


def stage_module_inputs(source, module_root, target):
    """Kernel-integrated targets stage private headers, never through symlinks."""
    if target not in TARGET_MODULES:
        raise ValueError('Unknown compile-only target')
    if module_root.resolve().is_relative_to(source.resolve()) or module_root.exists() or module_root.is_symlink():
        raise RuntimeError('Module staging must be new and outside the source tree')
    new_header = source / 'include/linux/pm_opp_safe.h'
    if target != 'g17' and (new_header.exists() or new_header.is_symlink()):
        raise RuntimeError('OPP reference already contains the candidate header')
    relative = TARGET_MODULES[target]
    module = module_root / relative
    module.parent.mkdir(parents=True)
    origin = PROJECT / 'chromium/kernel-compat' if target in SUPPLY_TARGETS else source / relative
    shutil.copytree(origin, module, symlinks=True)
    if target == 'g17' or target in STOCK_TARGETS or target in SUPPLY_TARGETS:
        (module_root / 'include').symlink_to(source / 'include', target_is_directory=True)
    else:
        (module_root / 'include').mkdir()
    if target in ('rockchip-opp', 'g17-managed'):
        shutil.copytree(source / 'drivers/opp', module_root / 'drivers/opp', symlinks=True)
        if target == 'g17-managed':
            (module_root / ROCKCHIP_OPP).parent.mkdir(parents=True)
            shutil.copytree(source / ROCKCHIP_OPP, module_root / ROCKCHIP_OPP, symlinks=True)
        for name in ('clk', 'devfreq'):
            (module_root / 'drivers' / name).symlink_to(source / 'drivers' / name, target_is_directory=True)
    if target not in SUPPLY_TARGETS:
        (module_root / 'drivers/base').symlink_to(source / 'drivers/base', target_is_directory=True)
    if target in STOCK_TARGETS:
        shutil.copy2(PROJECT / 'chromium/kernel-compat/pen_gpu_platform.h', module / 'pen_gpu_platform.h')
    if target in OWNED_TARGETS:
        for name in ('pen_gpu_opps.h', 'pen_gpu_domain.h'):
            shutil.copy2(PROJECT / 'chromium/kernel-compat' / name, module / name)
    if target in THERMAL_TARGETS:
        shutil.copy2(PROJECT / 'chromium/kernel-compat/pen_gpu_thermal.h', module / 'pen_gpu_thermal.h')
    if target in DEVFREQ_CLIENT_TARGETS:
        shutil.copy2(PROJECT / 'chromium/kernel-compat/pen_gpu_devfreq.h', module / 'pen_gpu_devfreq.h')
    if target in TARGET_OVERLAYS:
        for origin, name in TARGET_OVERLAYS[target].items():
            if (module / name).exists() or (module / name).is_symlink():
                raise RuntimeError('PM overlay would replace an existing upstream source')
            shutil.copy2(PROJECT / origin, module / name)
    return module


def check_stock_bootstrap_imports(symbols):
    required = {'__symbol_get', '__symbol_put', 'pen_gpu_opps_get', 'pen_gpu_opps_snapshot',
                'pen_gpu_opps_put', 'pen_gpu_domain_get', 'pen_gpu_domain_prepare',
                'pen_gpu_domain_get_status', 'pen_gpu_domain_power_off',
                'pen_gpu_domain_put', 'pen_gpu_domain_abort'}
    forbidden = {'dev_pm_opp_manage_regulators', 'dev_pm_opp_finish_managed_regulators',
                 'dev_pm_opp_check_regulator_release'}
    if required - symbols or forbidden & symbols:
        raise RuntimeError('Stock bootstrap lacks owned preparation/cleanup or needs new built-in APIs')
    return sorted(required)


def check_stock_binding_imports(symbols):
    required = set(check_stock_bootstrap_imports(symbols)) | {'pen_gpu_opps_abort'}
    if required - symbols:
        raise RuntimeError('Stock binding lacks non-mutating metadata retention')
    return sorted(required)


def check_stock_pm_imports(symbols, defined):
    required = set(check_stock_binding_imports(symbols)) | {
        'pen_gpu_domain_activate', 'pen_gpu_domain_deactivate', 'pen_gpu_domain_set_target',
        '__pm_runtime_resume', '__pm_runtime_suspend'}
    if required - symbols or PM_ENTRY_POINTS - defined:
        raise RuntimeError('Owned PM/DVFS client or its runtime/domain operations were not compiled')
    return sorted(required)


def check_stock_resource_imports(symbols, defined):
    required = check_stock_pm_imports(symbols, defined)
    forbidden = {'clk_prepare', 'clk_unprepare', 'regulator_get_optional',
        'dev_pm_opp_set_regulators', 'dev_pm_opp_register_set_opp_helper', 'dev_pm_opp_of_remove_table'}
    if forbidden & symbols or RESOURCE_ENTRY_POINTS - defined:
        raise RuntimeError('Observer-only resource wiring is missing or legacy core owners remain')
    return required


def check_stock_thermal_imports(symbols, defined):
    required = set(check_stock_resource_imports(symbols, defined)) | THERMAL_ENTRY_POINTS
    forbidden = {'rockchip_system_monitor_register', 'rockchip_system_monitor_unregister',
        'rockchip_monitor_volt_adjust_lock', 'rockchip_monitor_volt_adjust_unlock',
        'rockchip_monitor_check_rate_volt', 'rockchip_monitor_dev_high_temp_adjust',
        'rockchip_monitor_dev_low_temp_adjust', 'rockchip_init_opp_table', 'rockchip_get_opp_data'}
    if required - symbols or forbidden & symbols or 'kbase_pen_thermal_refresh' not in defined:
        raise RuntimeError('Owned thermal wiring is missing or old monitor/calibration calls remain')
    return sorted(required)


def check_stock_mmio_imports(symbols, defined):
    required = set(check_stock_thermal_imports(symbols, defined)) | {'pen_gpu_domain_error'}
    if required - symbols or 'pen_mali_pm_io_error' not in defined:
        raise RuntimeError('The real non-sleeping MMIO failure gate was not compiled')
    return sorted(required)


def check_stock_job_imports(symbols, defined):
    required = check_stock_mmio_imports(symbols, defined)
    if JOB_ENTRY_POINTS - defined:
        raise RuntimeError('The checked job PM acquisition was not compiled')
    return required


def check_stock_reset_imports(symbols, defined):
    required = set(check_stock_job_imports(symbols, defined)) | {'try_module_get', 'module_put'}
    if required - symbols or RESET_ENTRY_POINTS - defined:
        raise RuntimeError('Reset lifetime ownership and fatal power latch were not compiled')
    return sorted(required)


def check_stock_result_imports(symbols, defined):
    required = check_stock_reset_imports(symbols, defined)
    if RESULT_ENTRY_POINTS - defined:
        raise RuntimeError('Terminal reset-result reporting was not compiled')
    return required


def check_stock_quiesce_imports(symbols, defined):
    required = set(check_stock_result_imports(symbols, defined)) | {
        'pm_runtime_barrier', '__pm_runtime_disable', 'pen_gpu_domain_confirm_off'}
    forbidden = {'pm_runtime_force_suspend', 'pm_runtime_force_resume',
        'rockchip_pmu_pd_off', 'rockchip_pmu_idle_request', 'disable_irq', 'disable_irq_nosync'}
    if required - symbols or QUIESCE_ENTRY_POINTS - defined or forbidden & symbols:
        raise RuntimeError('Fatal PM/physical readback is missing or bypasses owned PM/shared IRQs')
    return sorted(required)


def check_stock_ring_imports(symbols, defined):
    required = check_stock_quiesce_imports(symbols, defined)
    if RING_ENTRY_POINTS - defined:
        raise RuntimeError('Quiesced ring retirement was not compiled')
    return required


def check_stock_context_imports(symbols, defined):
    required = check_stock_ring_imports(symbols, defined)
    if CONTEXT_ENTRY_POINTS - defined:
        raise RuntimeError('Context cancellation/admission lifecycle was not compiled')
    return required


def check_stock_close_imports(symbols, defined):
    required = check_stock_context_imports(symbols, defined)
    if CLOSE_ENTRY_POINTS - defined:
        raise RuntimeError('Context close PM lease pairing was not compiled')
    return required


def check_stock_counter_imports(symbols, defined):
    required = set(check_stock_close_imports(symbols, defined)) | {
        'system_unbound_wq', 'wait_for_completion_timeout', 'complete', 'flush_work', 'cancel_work_sync'}
    if required - symbols or COUNTER_ENTRY_POINTS - defined:
        raise RuntimeError('Bounded counter work and quiesced terminal wake were not compiled')
    return sorted(required)


def check_stock_counter_terminal_imports(symbols, defined):
    required = check_stock_counter_imports(symbols, defined)
    if COUNTER_TERMINAL_ENTRY_POINTS - defined:
        raise RuntimeError('Terminal counter ownership API was not compiled')
    return required


def check_stock_fence_imports(symbols, defined):
    required = set(check_stock_counter_terminal_imports(symbols, defined)) | {'call_rcu', 'rcu_barrier'}
    if required - symbols or FENCE_ENTRY_POINTS - defined:
        raise RuntimeError('Output fence ownership and RCU unload join were not compiled')
    return sorted(required)


def check_stock_context_drain_imports(symbols, defined):
    required = set(check_stock_fence_imports(symbols, defined)) | {'flush_workqueue', 'schedule_timeout'}
    if required - symbols or CONTEXT_DRAIN_ENTRY_POINTS - defined:
        raise RuntimeError('Context lifetime admission, completion and PM close join were not compiled')
    return sorted(required)


def check_stock_privileged_imports(symbols, defined):
    required = check_stock_context_drain_imports(symbols, defined)
    if PRIVILEGED_ENTRY_POINTS - defined:
        raise RuntimeError('Privileged request/retain/release ownership was not compiled')
    return required


def check_stock_client_failure_imports(symbols, defined):
    required = set(check_stock_privileged_imports(symbols, defined)) | {'pen_gpu_domain_fail_client'}
    if required - symbols:
        raise RuntimeError('Pure GPU failure classification was not compiled')
    return sorted(required)


def check_stock_instrumentation_imports(symbols, defined):
    required = check_stock_client_failure_imports(symbols, defined)
    if INSTRUMENTATION_ENTRY_POINTS - defined:
        raise RuntimeError('Permanent sampling producer stop was not compiled')
    return required


def check_stock_pm_drain_imports(symbols, defined):
    required = check_stock_instrumentation_imports(symbols, defined)
    if PM_DRAIN_ENTRY_POINTS - defined:
        raise RuntimeError('Failure-aware PM wait and worker drain were not compiled')
    return required


def check_stock_devfreq_owner_imports(symbols, defined):
    required = set(check_stock_pm_drain_imports(symbols, defined)) | {
        'pen_gpu_devfreq_add', 'pen_gpu_devfreq_remove'}
    if required - symbols or symbols & {'devfreq_add_device', 'devfreq_remove_device'}:
        raise RuntimeError('Mali must use the independent profile add/detach APIs exclusively')
    return sorted(required)


def check_stock_devfreq_refs_imports(symbols, defined):
    required = set(check_stock_devfreq_owner_imports(symbols, defined)) | {'pen_gpu_devfreq_remove_suspended'}
    if required - symbols:
        raise RuntimeError('Owned suspend reference must return through the closed helper')
    return sorted(required)


def check_stock_devfreq_lifecycle_imports(symbols, defined):
    required = check_stock_devfreq_refs_imports(symbols, defined)
    if {'kbase_devfreq_lifecycle_init', 'kbase_devfreq_drain', 'kbase_devfreq_is_drained'} - defined:
        raise RuntimeError('Devfreq initialization, teardown and fatal-drain serialization missing')
    return required


def check_stock_reset_refs_imports(symbols, defined):
    required = check_stock_devfreq_lifecycle_imports(symbols, defined)
    if 'kbase_pm_retire_failed_reset' not in defined:
        raise RuntimeError('Reset-owned PM return and retirement publication not compiled')
    return required


def check_stock_reset_fault_imports(symbols, defined):
    required = check_stock_reset_refs_imports(symbols, defined)
    if {'kbase_reset_gpu_test_request', 'kbase_reset_gpu_test_fault',
        'kbase_device_debugfs_reset_fault_read', 'kbase_device_debugfs_reset_fault_write'} - defined:
        raise RuntimeError('Explicit diagnostic fault gate/consume/callbacks were not compiled')
    return required


def check_managed_imports(symbols):
    required = {'dev_pm_opp_manage_regulators', 'dev_pm_opp_finish_managed_regulators',
                'dev_pm_opp_check_regulator_release'}
    forbidden = {'dev_pm_opp_set_regulators', 'dev_pm_opp_put_regulators',
                 'dev_pm_opp_register_set_opp_helper', 'dev_pm_opp_unregister_set_opp_helper'}
    if required - symbols or forbidden & symbols:
        raise RuntimeError('Managed driver has missing new APIs or legacy ownership imports')
    return sorted(required)


def check_supply_owner_imports(symbols):
    required = {'regulator_get_optional', 'regulator_enable', 'regulator_disable',
                'regulator_set_voltage', 'regulator_put', 'get_device', 'put_device',
                'try_module_get', 'module_put'}
    if required - symbols or symbols - SUPPLY_OWNER_IMPORTS:
        raise RuntimeError('Supply owner has missing ownership operations or unreviewed kernel imports')
    return sorted(symbols)


def check_supply_bridge_imports(symbols, *, devfreq_owner=False):
    required = {'regulator_get_optional', 'regulator_enable', 'regulator_disable',
                '__root_device_register', 'root_device_unregister', 'rdev_get_dev',
                'regulator_register', 'regulator_unregister', 'regulator_register_supply_alias',
                'regulator_unregister_supply_alias', 'try_module_get', 'module_put',
                'of_clk_get', 'clk_get_rate', 'clk_set_rate', 'clk_prepare', 'clk_enable',
                'clk_disable', 'clk_unprepare', 'clk_put',
                'dev_pm_opp_of_add_table', 'dev_pm_opp_of_remove_table',
                'dev_pm_opp_adjust_voltage', 'of_nvmem_cell_get', 'nvmem_cell_put'}
    allowed = set(SUPPLY_BRIDGE_IMPORTS)
    if devfreq_owner:
        allowed |= DEVFREQ_OWNER_IMPORTS
        required |= {'devfreq_add_device', 'devfreq_remove_device', 'devfreq_resume_device', 'call_rcu', 'rcu_barrier',
                     'queue_work_on', 'alloc_workqueue', 'destroy_workqueue'}
    if required - symbols or symbols - allowed:
        raise RuntimeError('Supply bridge has missing lifecycle operations or unreviewed kernel imports')
    return sorted(symbols)


def verify_gcc_tree(archive, root):
    """Read-only verification against every member of the pinned Arm archive."""
    if sha(archive) != GCC_ARCHIVE_SHA:
        raise RuntimeError('GCC archive checksum does not match the pinned Arm release')
    root = root.resolve()
    expected = {}
    with tarfile.open(archive) as stream:
        for member in stream.getmembers():
            name = Path(member.name)
            if name.is_absolute() or '..' in name.parts or name.parts[0] != GCC_PREFIX:
                raise RuntimeError('Unexpected toolchain archive path')
            relative = Path(*name.parts[1:])
            path = root / relative
            if not path.resolve().is_relative_to(root):
                raise RuntimeError('Toolchain member escapes its root: ' + str(relative))
            if member.isdir():
                if not path.is_dir() or path.is_symlink():
                    raise RuntimeError('Missing toolchain directory: ' + str(relative))
                expected[str(relative)] = dict(kind='directory')
            elif member.issym():
                if not path.is_symlink() or str(path.readlink()) != member.linkname:
                    raise RuntimeError('Toolchain symlink differs: ' + str(relative))
                expected[str(relative)] = dict(kind='symlink', target=member.linkname)
            elif member.isfile() or member.islnk():
                if not path.is_file() or path.is_symlink():
                    raise RuntimeError('Missing toolchain file: ' + str(relative))
                digest = hashlib.sha256()
                with stream.extractfile(member) as content:
                    for block in iter(lambda: content.read(1024 * 1024), b''):
                        digest.update(block)
                if sha(path) != digest.hexdigest() or path.stat().st_mode & 0o111 != member.mode & 0o111:
                    raise RuntimeError('Toolchain file content/mode differs: ' + str(relative))
                expected[str(relative)] = dict(kind='file', sha256=digest.hexdigest(), executable=member.mode & 0o111)
            else:
                raise RuntimeError('Unsupported toolchain member type: ' + str(relative))
    extras = {str(path.relative_to(root)) for path in root.rglob('*')} - set(expected)
    if extras:
        raise RuntimeError('Uninventoried toolchain files: ' + ', '.join(sorted(extras)[:5]))
    return dict(archive_sha256=GCC_ARCHIVE_SHA, root=str(root), members=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--build-root', type=Path, default=work_root()/'research/mali-g17')
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--gcc-root', type=Path)
    parser.add_argument('--gcc-archive', type=Path)
    parser.add_argument('--unpatched', action='store_true')
    parser.add_argument('--target', choices=tuple(TARGET_MODULES), default='g17')
    parser.add_argument('--historical-config', action='store_true')
    parser.add_argument('--link-helper', action='store_true')
    parser.add_argument('--reference-symvers', type=Path)
    parser.add_argument('--readonly-probe', action='store_true')
    parser.add_argument('--platform-helper', action='store_true')
    parser.add_argument('--bootstrap-probe', action='store_true')
    parser.add_argument('--thermal-helper', action='store_true')
    parser.add_argument('--devfreq-helper', action='store_true')
    parser.add_argument('--pmu-probe', action='store_true')
    args = parser.parse_args()
    source = args.source_root.resolve()
    config = args.config.resolve()
    if not 1 <= args.jobs <= 64:
        parser.error('--jobs must be in 1..64')
    if bool(args.gcc_root) != bool(args.gcc_archive):
        parser.error('--gcc-root and --gcc-archive must be provided together')
    if args.historical_config and not args.gcc_root:
        parser.error('--historical-config requires the pinned GCC toolchain')
    if bool(args.link_helper) != bool(args.reference_symvers) or ((args.readonly_probe or args.platform_helper or args.bootstrap_probe or args.pmu_probe) and not args.link_helper):
        parser.error('helper linking needs paired --link-helper/--reference-symvers; probe needs helper linking')
    if args.bootstrap_probe and args.readonly_probe:
        parser.error('bootstrap and readonly probes are separate helper trial modes')
    if args.thermal_helper and (not args.link_helper or args.target != 'supply-bridge'):
        parser.error('owned thermal helper requires explicit supply-bridge linking')
    if args.devfreq_helper and (not args.link_helper or args.target != 'supply-bridge'):
        parser.error('owned devfreq helper requires explicit supply-bridge linking')
    if args.link_helper and (args.target != 'supply-bridge' or not args.historical_config or args.unpatched):
        parser.error('helper linking requires supply-bridge, pinned GCC historical config and unchanged helper sources')
    if args.target in STOCK_TARGETS and args.unpatched:
        parser.error('stock platform handoff requires its production patch and interface')
    if args.build_root.resolve().is_relative_to(source):
        raise RuntimeError('Build root must be outside the source tree')

    def git(*command):
        return subprocess.check_output(['git', '-C', str(source), *command], text=True).strip()

    if git('rev-parse', 'HEAD') != REVISION or git('status', '--porcelain', '--untracked-files=no'):
        raise RuntimeError('Requires the clean pinned migrated source, not another kernel tree')
    if sha(config) != CONFIG_SHA:
        raise RuntimeError('Not the inventoried preparation config; stock ABI remains unverified')
    if args.thermal_helper or args.target in THERMAL_TARGETS:
        options = set(config.read_text().splitlines())
        if not {'CONFIG_ROCKCHIP_SYSTEM_MONITOR=y', 'CONFIG_THERMAL=y', 'CONFIG_PM_DEVFREQ=y'} <= options:
            raise RuntimeError('Owned thermal needs the inventoried builtin monitor, thermal and devfreq')
    if (source / '.config').exists() or (source / 'include/config/auto.conf').exists():
        raise RuntimeError('Source tree contains generated config; do not clean or overwrite it')
    if args.reference_symvers and sha(args.reference_symvers) != REFERENCE_SYMVERS_SHA:
        raise RuntimeError('Helper link needs the pinned coherent-reference export dump, not invented stock metadata')
    gcc = verify_gcc_tree(args.gcc_archive, args.gcc_root) if args.gcc_root else None
    tools = ('git', 'make', 'cc', 'readelf', 'flex', 'bison')
    if args.link_helper:
        tools += ('modinfo',)
    paths = {tool: shutil.which(tool) for tool in tools}
    target_names = dict(CC='gcc', LD='ld', AS='as', AR='ar', NM='nm', OBJCOPY='objcopy',
                        OBJDUMP='objdump', STRIP='strip')
    if gcc:
        prefix = str(args.gcc_root.resolve() / 'bin/aarch64-none-linux-gnu-')
        paths.update({name: prefix + tool for name, tool in target_names.items()})
    else:
        prefix = 'aarch64-linux-gnu-'
        paths.update({name: shutil.which('clang-18' if name in ('CC', 'AS') else
            'ld.lld-18' if name == 'LD' else 'llvm-' + tool + '-18') for name, tool in target_names.items()})
    missing = [tool for tool, path in paths.items() if not path]
    if missing:
        raise RuntimeError('Missing host tools: ' + ', '.join(missing))
    if shutil.disk_usage(args.build_root).free < 1024 * 1024 * 1024:
        raise RuntimeError('Need at least 1GiB free under the explicit build root')
    relative_module = TARGET_MODULES[args.target]
    if args.target == 'g17-managed':
        patches = [PROJECT / 'chromium/kernel-patches' / name for name in ROCKCHIP_OPP_PATCHES]
        patches += [PROJECT / 'chromium/driver-patches' / name for name in MANAGED_DRIVER_PATCHES]
    else:
        directory = 'driver-patches' if args.target in G17_TARGETS else 'kernel-patches'
        patches = [PROJECT / 'chromium' / directory / name for name in TARGET_PATCHES[args.target]]
    if args.unpatched:
        patches = []
    inputs = dict(revision=REVISION, config_sha256=sha(config), jobs=args.jobs,
                  compiler_profile='gcc103' if gcc else 'clang18', gcc_tree=gcc,
                  historical_config=args.historical_config, unpatched=args.unpatched, target=args.target,
                  controller_sha256=sha(Path(__file__)),
                  patches={path.name: sha(path) for path in patches}, tools={})
    if args.target in STOCK_TARGETS:
        inputs['platform_interface_sha256'] = sha(PROJECT / 'chromium/kernel-compat/pen_gpu_platform.h')
    if args.target in OWNED_TARGETS:
        inputs['bootstrap_interfaces'] = {name: sha(PROJECT / 'chromium/kernel-compat' / name)
            for name in ('pen_gpu_opps.h', 'pen_gpu_domain.h')}
    if args.target in THERMAL_TARGETS:
        inputs['thermal_interface_sha256'] = sha(PROJECT / 'chromium/kernel-compat/pen_gpu_thermal.h')
    if args.target in DEVFREQ_CLIENT_TARGETS:
        inputs['devfreq_interface_sha256'] = sha(PROJECT / 'chromium/kernel-compat/pen_gpu_devfreq.h')
    if args.target in TARGET_OVERLAYS:
        inputs['mali_overlays'] = {name: sha(PROJECT / name) for name in TARGET_OVERLAYS[args.target]}
    if args.link_helper:
        inputs['reference_exports'] = dict(path=str(args.reference_symvers.resolve()),
            sha256=REFERENCE_SYMVERS_SHA, stock_kernel_metadata=False)
        inputs['readonly_probe'] = args.readonly_probe
        inputs['platform_helper'] = args.platform_helper
        inputs['bootstrap_probe'] = args.bootstrap_probe
        inputs['thermal_helper'] = args.thermal_helper
        inputs['devfreq_helper'] = args.devfreq_helper
        inputs['pmu_probe'] = args.pmu_probe
        if args.pmu_probe:
            inputs['pmu_observer_validator_sha256'] = sha(PROJECT / 'chromium/scripts/inspect_gpu_module.py')
    for name, path in paths.items():
        inputs['tools'][name] = dict(path=str(Path(path).resolve()), sha256=sha(Path(path)),
            version=subprocess.check_output([path, '--version'], text=True).splitlines()[0])
    source_key = ('helper_sources' if args.target in SUPPLY_TARGETS else
                  'bifrost_sources' if args.target in G17_TARGETS else 'opp_sources')
    inventory_root = PROJECT if args.target in SUPPLY_TARGETS else source
    source_modules = [Path('chromium/kernel-compat') if args.target in SUPPLY_TARGETS else relative_module]
    if args.target in ('rockchip-opp', 'g17-managed'):
        source_modules.append(Path('drivers/opp'))
    if args.target == 'g17-managed':
        source_modules.append(ROCKCHIP_OPP)
    inputs[source_key] = {str(path.relative_to(inventory_root)): sha(path)
        for relative in source_modules for path in sorted((inventory_root / relative).rglob('*')) if path.is_file()}
    output = Path(tempfile.mkdtemp(prefix='helper-module-' if args.link_helper else 'compile-only-', dir=args.build_root))
    print(output, flush=True)
    module_root = output / 'module'
    module = stage_module_inputs(source, module_root, args.target)
    kernel_out = output / 'kernel-out'
    kernel_out.mkdir()
    shutil.copy2(config, kernel_out / '.config')
    # Keep modifications in the new module/config copies, never in migrated inputs.
    log_path = output / 'compile.log'
    receipt = dict(kind=args.target + '-source-compile-only', inputs=inputs, outcome='preparing',
        source_root=str(source), output=str(output), kernel_abi_accepted=False,
        hardware_accepted=False, opp_consumer_ownership_fixed=False)
    compiler = paths['CC']
    if args.historical_config:
        wrapper = source / 'scripts/gcc-wrapper.py'
        inputs['gcc_wrapper_sha256'] = sha(wrapper)
        compiler = shlex.join([str(wrapper), compiler])
    make = [paths['make'], '-C', str(source), 'O=' + str(kernel_out), 'ARCH=arm64',
        'CC=' + compiler, 'HOSTCC=' + paths['cc'], 'CROSS_COMPILE=' + prefix,
        'KCFLAGS=-fmacro-prefix-map=' + str(module_root) + '/=']
    if args.target != 'g17':
        make[-1] += ' -I' + str(module_root / 'include')
    if args.target in STOCK_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_PLATFORM_HANDOFF=1'
    if args.target in OWNED_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_OWNED_BOOTSTRAP=1'
    if args.target in ('g17-binding', 'g17-pm', *RESOURCE_TARGETS):
        make[-1] += ' -DPEN_GPU_STOCK_GUARDED_BINDING=1'
    if args.target in TARGET_OVERLAYS:
        make[-1] += ' -DPEN_GPU_STOCK_OWNED_PM=1'
    if args.target in RESOURCE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_OWNED_RESOURCES=1'
    if args.target in THERMAL_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_OWNED_THERMAL=1'
    if args.target in MMIO_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_MMIO_GUARD=1'
    if args.target in QUIESCE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_FATAL_QUIESCE=1'
    if args.target in RING_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_RING_RETIRE=1'
    if args.target in CONTEXT_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_CONTEXT_CANCEL=1'
    if args.target in CLOSE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_CONTEXT_CLOSE=1'
    if args.target in COUNTER_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_COUNTER_DRAIN=1'
    if args.target in COUNTER_TERMINAL_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_COUNTER_TERMINAL=1'
    if args.target in FENCE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_FENCE_OWNER=1'
    if args.target in CONTEXT_DRAIN_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_CONTEXT_DRAIN=1'
    if args.target in PRIVILEGED_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_PRIVILEGED_RETIRE=1'
    if args.target in CLIENT_FAILURE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_CLIENT_FAILURE=1'
    if args.target in INSTRUMENTATION_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_INSTRUMENTATION_STOP=1'
    if args.target in PM_DRAIN_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_PM_DRAIN=1'
    if args.target in DEVFREQ_CLIENT_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_DEVFREQ_OWNER=1'
    if args.target in DEVFREQ_REFS_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_DEVFREQ_REFS=1'
    if args.target in DEVFREQ_LIFECYCLE_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_DEVFREQ_LIFECYCLE=1'
    if args.target in RESET_REFS_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_RESET_REFS=1'
    if args.target in RESET_STATUS_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_RESET_STATUS=1'
    if args.target in RESET_FAULT_TARGETS:
        make[-1] += ' -DPEN_GPU_STOCK_RESET_FAULT=1'
    make.extend(name + '=' + paths[name] for name in target_names if name != 'CC')
    if not gcc:
        make.append('LLVM_IAS=1')
    if args.thermal_helper:
        make.append('PEN_GPU_OWNED_THERMAL=1')
    if args.devfreq_helper:
        make.append('PEN_GPU_OWNED_DEVFREQ=1')
    commands = []
    for patch in patches:
        commands.extend([['git', 'apply', '--check', '--whitespace=error-all', str(patch)],
                         ['git', 'apply', '--whitespace=error-all', str(patch)]])
    if not args.historical_config and args.target in G17_TARGETS:
        commands.append([str(source / 'scripts/config'), '--file', str(kernel_out / '.config'), '-m', 'MALI_BIFROST'])
    object_name = TARGET_OBJECTS[args.target]
    commands.extend([[*make, 'olddefconfig'], [*make, 'modules_prepare'],
                     [*make, 'M=' + str(module),
                      *(['CONFIG_MALI_BIFROST=m'] if args.target in G17_TARGETS else []),
                      *(['PEN_MALI_OWNED_PM=1'] if args.target in TARGET_OVERLAYS else []),
                      *(['PEN_MALI_OWNED_RESOURCES=1'] if args.target in RESOURCE_TARGETS else []),
                      *(['PEN_MALI_OWNED_CONTEXT=1'] if args.target in CONTEXT_TARGETS else []),
                      *(['PEN_MALI_OWNED_COUNTER=1'] if args.target in COUNTER_TARGETS else []),
                      *(['PEN_MALI_OWNED_FENCE=1'] if args.target in FENCE_TARGETS else []),
                      *(['PEN_MALI_OWNED_CONTEXT_DRAIN=1'] if args.target in CONTEXT_DRAIN_TARGETS else []),
                      *(['PEN_MALI_OWNED_PRIVILEGED=1'] if args.target in PRIVILEGED_TARGETS else []),
                      *(['PEN_MALI_OWNED_INSTRUMENTATION=1'] if args.target in INSTRUMENTATION_TARGETS else []),
                      *(['PEN_MALI_OWNED_PM_DRAIN=1'] if args.target in PM_DRAIN_TARGETS else []),
                      '-j' + str(args.jobs), object_name]])
    if args.target in ('rockchip-opp', 'g17-managed'):
        commands.append([*make, 'M=' + str(module_root / 'drivers/opp'), '-j' + str(args.jobs), 'core.o'])
    if args.target == 'g17-managed':
        commands.append([*make, 'M=' + str(module_root / ROCKCHIP_OPP), '-j' + str(args.jobs), 'rockchip_opp_select.o'])
    environment = dict(os.environ)
    for key in ('KBUILD_OUTPUT', 'KCONFIG_CONFIG', 'KCFLAGS', 'KCPPFLAGS', 'MAKEFLAGS', 'MFLAGS',
                'LD_PRELOAD', 'LD_LIBRARY_PATH', 'LLVM', 'LLVM_IAS'):
        environment.pop(key, None)
    try:
        with log_path.open('w') as log:
            for command in commands:
                log.write(json.dumps(command) + '\n')
                log.flush()
                subprocess.run(command, cwd=module_root, env=environment,
                    stdout=log, stderr=subprocess.STDOUT, check=True)
        obj = module / object_name
        header = subprocess.check_output([paths['readelf'], '-h', str(obj)], text=True)
        check_arm64_relocatable(obj)
        if list(module_root.rglob('*.ko')):
            raise RuntimeError('Unexpected loadable module output')
        receipt.update(outcome='compiled-relocatable-only', object_sha256=sha(obj),
            generated_config_sha256=sha(kernel_out / '.config'), object_header=header,
            commands={str(path.relative_to(output)): sha(path)
                      for root in (kernel_out, module) for path in sorted(root.rglob('*.cmd'))})
        if args.target in STOCK_TARGETS:
            symbols = subprocess.check_output([paths['readelf'], '-Ws', str(obj)], text=True)
            undefined = {fields[7] for line in symbols.splitlines()
                         if len(fields := line.split()) >= 8 and fields[6] == 'UND'}
            if not {'__symbol_get', '__symbol_put'} <= undefined:
                raise RuntimeError('Compiled driver is missing the stock platform handoff')
            receipt['stock_platform_handoff_compiled'] = True
            receipt['undefined_imports'] = sorted(undefined)
            if args.target in OWNED_TARGETS:
                if args.target in TARGET_OVERLAYS:
                    defined = {fields[7] for line in symbols.splitlines()
                               if len(fields := line.split()) >= 8 and fields[6].isdigit()}
                    checker = (check_stock_reset_fault_imports if args.target in RESET_FAULT_TARGETS else
                        check_stock_reset_refs_imports if args.target in RESET_REFS_TARGETS else
                        check_stock_devfreq_lifecycle_imports if args.target in DEVFREQ_LIFECYCLE_TARGETS else
                        check_stock_devfreq_refs_imports if args.target in DEVFREQ_REFS_TARGETS else
                        check_stock_devfreq_owner_imports if args.target in DEVFREQ_CLIENT_TARGETS else
                        check_stock_pm_drain_imports if args.target in PM_DRAIN_TARGETS else
                        check_stock_instrumentation_imports if args.target in INSTRUMENTATION_TARGETS else
                        check_stock_client_failure_imports if args.target in CLIENT_FAILURE_TARGETS else
                        check_stock_privileged_imports if args.target in PRIVILEGED_TARGETS else
                        check_stock_context_drain_imports if args.target in CONTEXT_DRAIN_TARGETS else
                        check_stock_fence_imports if args.target in FENCE_TARGETS else
                        check_stock_counter_terminal_imports if args.target in COUNTER_TERMINAL_TARGETS else
                        check_stock_counter_imports if args.target in COUNTER_TARGETS else
                        check_stock_close_imports if args.target in CLOSE_TARGETS else
                        check_stock_context_imports if args.target in CONTEXT_TARGETS else
                        check_stock_ring_imports if args.target in RING_TARGETS else
                        check_stock_quiesce_imports if args.target in QUIESCE_TARGETS else
                        check_stock_result_imports if args.target in RESULT_TARGETS else
                        check_stock_reset_imports if args.target in RESET_TARGETS else
                        check_stock_job_imports if args.target in JOB_TARGETS else
                        check_stock_mmio_imports if args.target in MMIO_TARGETS else
                        check_stock_thermal_imports if args.target in THERMAL_TARGETS else
                        check_stock_resource_imports if args.target in RESOURCE_TARGETS else check_stock_pm_imports)
                    receipt['owned_pm_imports'] = checker(undefined, defined)
                    receipt['mali_pm_entry_points'] = sorted(PM_ENTRY_POINTS)
                    receipt['legacy_initialization_pending'] = args.target not in RESOURCE_TARGETS
                    if args.target in RESOURCE_TARGETS:
                        receipt['mali_resource_entry_points'] = sorted(RESOURCE_ENTRY_POINTS)
                        receipt['core_resource_initialization_owned'] = True
                    receipt['thermal_integration_pending'] = args.target not in THERMAL_TARGETS
                    if args.target in THERMAL_TARGETS:
                        receipt['owned_thermal_imports'] = sorted(THERMAL_ENTRY_POINTS)
                        receipt['mali_thermal_entry_points'] = ['kbase_pen_thermal_refresh']
                    if args.target in MMIO_TARGETS:
                        receipt['mali_mmio_entry_points'] = ['pen_mali_pm_io_error']
                        receipt['dma_quiescence_not_proven'] = True
                    if args.target in JOB_TARGETS:
                        receipt['mali_job_entry_points'] = sorted(JOB_ENTRY_POINTS)
                        receipt['submitted_job_cleanup_pending'] = True
                    if args.target in RESET_TARGETS:
                        receipt['mali_reset_entry_points'] = sorted(RESET_ENTRY_POINTS)
                        receipt['reset_failure_retains_leases'] = True
                        receipt['failed_waiter_recovery_pending'] = True
                    if args.target in RESULT_TARGETS:
                        receipt['mali_result_entry_points'] = sorted(RESULT_ENTRY_POINTS)
                        receipt['reset_result_is_not_retirement_permission'] = True
                    if args.target in QUIESCE_TARGETS:
                        receipt['mali_quiesce_entry_points'] = sorted(QUIESCE_ENTRY_POINTS)
                        receipt['fatal_pm_and_drain_wiring_compiled'] = True
                        receipt['physical_stop_is_not_context_retirement'] = True
                    if args.target in RING_TARGETS:
                        receipt['mali_ring_entry_points'] = sorted(RING_ENTRY_POINTS)
                        receipt['ring_cancellation_and_context_wait_compiled'] = True
                        receipt['global_failed_context_recovery_pending'] = True
                    if args.target in CONTEXT_TARGETS:
                        receipt['mali_context_entry_points'] = sorted(CONTEXT_ENTRY_POINTS)
                        receipt['software_cancel_admission_and_lifetime_compiled'] = True
                        receipt['failed_fence_and_global_lease_recovery_pending'] = True
                    if args.target in CLOSE_TARGETS:
                        receipt['mali_close_entry_points'] = sorted(CLOSE_ENTRY_POINTS)
                        receipt['close_logical_pm_pairing_compiled'] = True
                        receipt['unknown_physical_stop_still_blocks_close'] = True
                    if args.target in COUNTER_TARGETS:
                        receipt['mali_counter_entry_points'] = sorted(COUNTER_ENTRY_POINTS)
                        receipt['bounded_counter_wait_and_quiesced_abort_compiled'] = True
                        receipt['counter_disable_lease_retained_on_failure'] = True
                    if args.target in COUNTER_TERMINAL_TARGETS:
                        receipt.pop('counter_disable_lease_retained_on_failure', None)
                        receipt['mali_counter_terminal_entry_points'] = sorted(COUNTER_TERMINAL_ENTRY_POINTS)
                        receipt['quiesced_counter_disable_return_compiled'] = True
                        receipt['counter_disable_retained_if_quiescence_or_join_unproven'] = True
                        receipt['global_pm_module_reset_leases_pending'] = True
                    if args.target in ('g17-counter-ack', *COUNTER_TERMINAL_TARGETS):
                        receipt['counter_hardware_ack_retention_compiled'] = True
                        receipt['pending_counter_disable_is_not_sample_completion'] = True
                    if args.target in FENCE_TARGETS:
                        receipt['mali_fence_entry_points'] = sorted(FENCE_ENTRY_POINTS)
                        receipt['exported_fence_module_pin_and_rcu_join_compiled'] = True
                        receipt['fence_release_requires_arm64_tail_transfer_proof'] = True
                    if args.target in CONTEXT_DRAIN_TARGETS:
                        receipt['mali_context_drain_entry_points'] = sorted(CONTEXT_DRAIN_ENTRY_POINTS)
                        receipt['constructor_close_and_job_drain_lifetime_compiled'] = True
                        receipt['unproven_context_retirement_retains_reset_leases'] = True
                    if args.target in PRIVILEGED_TARGETS:
                        receipt['mali_privileged_entry_points'] = sorted(PRIVILEGED_ENTRY_POINTS)
                        receipt['privileged_retain_owner_and_pm_safe_return_compiled'] = True
                        receipt['global_reset_pm_module_lease_return_pending'] = args.target not in RESET_REFS_TARGETS
                    if args.target in CLIENT_FAILURE_TARGETS:
                        receipt['pure_gpu_failure_keeps_known_provider_ownership_compiled'] = True
                        receipt['provider_error_still_requires_quarantine'] = True
                    if args.target in INSTRUMENTATION_TARGETS:
                        receipt['mali_instrumentation_entry_points'] = sorted(INSTRUMENTATION_ENTRY_POINTS)
                        receipt['sampling_adaptors_permanently_sealed_and_joined_compiled'] = True
                        receipt['ordinary_suspend_nesting_not_consumed'] = True
                    if args.target in PM_DRAIN_TARGETS:
                        receipt['mali_pm_drain_entry_points'] = sorted(PM_DRAIN_ENTRY_POINTS)
                        receipt['pm_error_is_not_reset_or_retirement_success'] = True
                        receipt['pm_workers_join_and_protected_disable_return_compiled'] = True
                        receipt['reset_owned_pm_and_module_references_still_pending'] = args.target not in RESET_REFS_TARGETS
                    if args.target in DEVFREQ_CLIENT_TARGETS:
                        receipt['independent_devfreq_profile_add_detach_compiled'] = True
                        receipt['fatal_devfreq_and_suspend_reference_retirement_pending'] = args.target not in DEVFREQ_LIFECYCLE_TARGETS
                    if args.target in DEVFREQ_REFS_TARGETS:
                        receipt['devfreq_queue_owned_reference_and_close_gates_compiled'] = True
                        receipt['terminal_reference_return_requires_helper_callback_close'] = True
                        receipt['fatal_devfreq_lifecycle_serialization_still_pending'] = args.target not in DEVFREQ_LIFECYCLE_TARGETS
                    if args.target in DEVFREQ_LIFECYCLE_TARGETS:
                        receipt['devfreq_lifecycle_and_reset_coordinator_compiled'] = True
                        receipt['client_drain_marker_requires_pm_proof_and_detach_success'] = True
                    if args.target in RESET_REFS_TARGETS:
                        receipt['reset_owned_reference_return_and_separate_retirement_wait_compiled'] = True
                        receipt['failure_state_preserved_and_unknown_owners_retained'] = True
                    if args.target in RESET_FAULT_TARGETS:
                        receipt['diagnostic_init_failure_compiled'] = True
                        receipt['diagnostic_only_not_production_profile'] = True
                        receipt['fault_hardware_accepted'] = False
                    receipt['runtime_job_failure_pending'] = True
                else:
                    checker = check_stock_binding_imports if args.target == 'g17-binding' else check_stock_bootstrap_imports
                    receipt['stock_bootstrap_imports'] = checker(undefined)
                if args.target in ('g17-binding', 'g17-pm', *RESOURCE_TARGETS) and not all(
                        name.encode()+b'\0' in obj.read_bytes() for name in
                        ('pen_gpu_platform_begin_release', 'pen_gpu_platform_end_release')):
                    raise RuntimeError('Compiled binding is missing the pinned release lease interfaces')
                receipt['driver_loading_allowed'] = False
                receipt['legacy_physical_imports'] = sorted(undefined & {
                    'dev_pm_opp_set_rate', 'dev_pm_opp_set_regulators',
                    'dev_pm_opp_register_set_opp_helper', 'rockchip_system_monitor_register',
                    'regulator_set_voltage', 'regulator_enable', 'regulator_disable', 'regulator_get_optional',
                    'clk_set_rate', 'clk_prepare', 'clk_enable', 'clk_disable'})
        if args.target == 'g17-managed' and not args.unpatched:
            symbols = subprocess.check_output([paths['readelf'], '-Ws', str(obj)], text=True)
            undefined = {fields[7] for line in symbols.splitlines()
                         if len(fields := line.split()) >= 8 and fields[6] == 'UND'}
            receipt['managed_opp_imports'] = check_managed_imports(undefined)
            receipt['undefined_imports'] = sorted(undefined)
        if args.target in SUPPLY_TARGETS:
            symbols = subprocess.check_output([paths['readelf'], '-Ws', str(obj)], text=True)
            checker = (check_supply_owner_imports if args.target == 'supply-owner' else
                lambda symbols: check_supply_bridge_imports(symbols, devfreq_owner=args.devfreq_helper))
            receipt['undefined_imports'] = checker({fields[7] for line in symbols.splitlines()
                if len(fields := line.split()) >= 8 and fields[6] == 'UND' and fields[4] == 'GLOBAL'})
        if args.link_helper:
            command = [*make, 'M=' + str(module), '-j' + str(args.jobs),
                'KBUILD_EXTRA_SYMBOLS=' + str(args.reference_symvers.resolve()),
                'PEN_GPU_READONLY_PROBE=' + ('1' if args.readonly_probe else '0'),
                'PEN_GPU_PLATFORM_HELPER=' + ('1' if args.platform_helper else '0'),
                'PEN_GPU_BOOTSTRAP_PROBE=' + ('1' if args.bootstrap_probe else '0'),
                'PEN_GPU_PMU_PROBE=' + ('1' if args.pmu_probe else '0'), 'modules']
            with log_path.open('a') as log:
                log.write(json.dumps(command) + '\n'); log.flush()
                subprocess.run(command, cwd=module_root, env=environment,
                    stdout=log, stderr=subprocess.STDOUT, check=True)
            wanted = {'pen_gpu_power.ko'} | ({'pen_gpu_probe.ko'} if args.readonly_probe else set())
            if args.platform_helper: wanted.add('pen_gpu_platform.ko')
            if args.bootstrap_probe: wanted.add('pen_gpu_bootstrap.ko')
            if args.pmu_probe: wanted.add('pen_gpu_pmu_observer.ko')
            modules = {path.name: path for path in module_root.rglob('*.ko')}
            if set(modules) != wanted:
                raise RuntimeError('Unexpected linked helper/diagnostic module set')
            receipt['modules'] = {}
            for name, path in modules.items():
                header = subprocess.check_output([paths['readelf'], '-h', str(path)], text=True)
                check_arm64_relocatable(path)
                info = {key: subprocess.check_output([paths['modinfo'], '-F', key, str(path)], text=True).strip()
                        for key in ('name', 'vermagic', 'license', 'depends')}
                if info['vermagic'] != '5.10.160 SMP mod_unload aarch64' or info['license'] != 'GPL v2':
                    raise RuntimeError('Helper metadata differs from inventoried stock scaffold')
                symbols = subprocess.check_output([paths['readelf'], '-Ws', str(path)], text=True)
                imports = {fields[7] for line in symbols.splitlines()
                    if len(fields := line.split()) >= 8 and fields[6] == 'UND' and fields[4] == 'GLOBAL'}
                if name == 'pen_gpu_power.ko':
                    check_supply_bridge_imports(imports - {'module_layout'}, devfreq_owner=args.devfreq_helper)
                    if info['depends']:
                        raise RuntimeError('Unexpected helper module dependency')
                    if args.devfreq_helper:
                        defined = {fields[7] for line in symbols.splitlines()
                            if len(fields := line.split()) >= 8 and fields[6].isdigit()}
                        if DEVFREQ_OWNER_ENTRY_POINTS - defined:
                            raise RuntimeError('Independent devfreq owner and release trampoline were not linked')
                        receipt['devfreq_helper_compiled'] = True
                        receipt['devfreq_profile_release_requires_tail_transfer_proof'] = True
                        receipt['mali_devfreq_integration_pending'] = True
                    if args.thermal_helper:
                        defined = {fields[7] for line in symbols.splitlines()
                            if len(fields := line.split()) >= 8 and fields[6].isdigit()}
                        required = {'thermal_zone_get_temp','thermal_zone_get_zone_by_name',
                            'dev_pm_qos_add_request','dev_pm_qos_update_request','dev_pm_qos_remove_request',
                            'rockchip_system_monitor_register_notifier','rockchip_system_monitor_unregister_notifier',
                            'mod_delayed_work_on','cancel_delayed_work_sync'}
                        if THERMAL_ENTRY_POINTS - defined or required - imports:
                            raise RuntimeError('Real thermal sampling/subscription/QoS implementation was not linked')
                        receipt['thermal_helper_compiled'] = True
                elif name == 'pen_gpu_pmu_observer.ko':
                    from inspect_gpu_module import PMU_OBSERVER_IMPORTS
                    if (info['depends'] or imports - PMU_OBSERVER_IMPORTS or
                            not {'regmap_read','syscon_node_to_regmap'} <= imports):
                        raise RuntimeError('PMU observer has non-read-only dependencies')
                elif name == 'pen_gpu_probe.ko':
                    if info['depends'] != 'pen_gpu_power' or imports & {
                        'regulator_enable', 'regulator_disable', 'regulator_set_voltage',
                        'regulator_force_disable', 'of_update_property', 'of_platform_populate'}:
                        raise RuntimeError('Diagnostic has unexpected dependency or mutating imports')
                elif name == 'pen_gpu_bootstrap.ko':
                    if info['depends'] != 'pen_gpu_power' or imports & {
                        'regulator_enable', 'regulator_disable', 'regulator_set_voltage',
                        'clk_set_rate', 'pen_gpu_domain_activate', 'pen_gpu_domain_deactivate',
                        'pen_gpu_domain_set_target', 'of_update_property', 'of_platform_populate'}:
                        raise RuntimeError('Bootstrap client may prepare/return only, not run GPU or change rates')
                elif info['depends'] or imports & {'of_update_property', 'of_platform_populate',
                        'clk_set_rate', 'regulator_enable', 'regulator_disable', 'regulator_set_voltage'}:
                    raise RuntimeError('Platform helper has unexpected dependency or hardware/DT mutation')
                receipt['modules'][name] = dict(sha256=sha(path), bytes=path.stat().st_size,
                    metadata=info, undefined_imports=sorted(imports))
            receipt.update(kind='reference-linked-helper-candidate', outcome='linked-helper-candidate',
                diagnostic_only=True, kernel_abi_accepted=False, hardware_accepted=False)
        if args.target in ('rockchip-opp', 'g17-managed'):
            companion = module_root / 'drivers/opp/core.o'
            companion_header = subprocess.check_output([paths['readelf'], '-h', str(companion)], text=True)
            if 'AArch64' not in companion_header or 'REL (Relocatable file)' not in companion_header:
                raise RuntimeError('Companion OPP core is not an AArch64 relocatable object')
            receipt['companion_opp_object_sha256'] = sha(companion)
            receipt['companion_opp_commands'] = {str(path.relative_to(output)): sha(path)
                for path in sorted((module_root / 'drivers/opp').rglob('*.cmd'))}
        if args.target == 'g17-managed':
            companion = module_root / ROCKCHIP_OPP / 'rockchip_opp_select.o'
            companion_header = subprocess.check_output([paths['readelf'], '-h', str(companion)], text=True)
            if 'AArch64' not in companion_header or 'REL (Relocatable file)' not in companion_header:
                raise RuntimeError('Companion Rockchip object is not an AArch64 relocatable object')
            receipt['companion_rockchip_object_sha256'] = sha(companion)
            receipt['companion_rockchip_commands'] = {str(path.relative_to(output)): sha(path)
                for path in sorted((module_root / ROCKCHIP_OPP).rglob('*.cmd'))}
    except Exception as error:
        receipt.update(outcome='failed', error=str(error))
        raise
    finally:
        receipt['log_sha256'] = sha(log_path)
        receipt['source_unchanged'] = (git('rev-parse', 'HEAD') == REVISION and
            not git('status', '--porcelain', '--untracked-files=no') and sha(config) == CONFIG_SHA and
            all(sha(inventory_root / name) == digest for name, digest in inputs[source_key].items()) and
            (args.target == 'g17' or not ((source / 'include/linux/pm_opp_safe.h').exists() or
                                        (source / 'include/linux/pm_opp_safe.h').is_symlink())))
        receipt['controller_patches_unchanged'] = (sha(Path(__file__)) == inputs['controller_sha256'] and
            all(sha(path) == inputs['patches'][path.name] for path in patches) and
            (args.target not in STOCK_TARGETS or
             sha(PROJECT / 'chromium/kernel-compat/pen_gpu_platform.h') == inputs['platform_interface_sha256']) and
            (args.target not in OWNED_TARGETS or all(
                sha(PROJECT / 'chromium/kernel-compat' / name) == digest
                for name, digest in inputs['bootstrap_interfaces'].items())) and
            (args.target not in THERMAL_TARGETS or sha(PROJECT / 'chromium/kernel-compat/pen_gpu_thermal.h') ==
                inputs['thermal_interface_sha256']) and
            (args.target not in TARGET_OVERLAYS or all(
                sha(PROJECT / name) == digest and sha(module / TARGET_OVERLAYS[args.target][name]) == digest
                for name, digest in inputs['mali_overlays'].items())) and
            (not args.reference_symvers or sha(args.reference_symvers) == REFERENCE_SYMVERS_SHA) and
            (not args.pmu_probe or sha(PROJECT / 'chromium/scripts/inspect_gpu_module.py') ==
                inputs['pmu_observer_validator_sha256']))
        receipt['toolchain_unchanged'] = (all(sha(Path(info['path'])) == info['sha256']
            for info in inputs['tools'].values()) and
            (not gcc or verify_gcc_tree(args.gcc_archive, args.gcc_root) == gcc))
        path = output / 'receipt.json'
        path.write_text(json.dumps(receipt, indent=2) + '\n')
        path.chmod(0o600)
    if not all(receipt[name] for name in ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged')):
        raise RuntimeError('Inputs changed during compile; do not promote this result')


if __name__ == '__main__':
    main()
