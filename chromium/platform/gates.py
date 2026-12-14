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
"""Kernel feasibility is distinct from full sandbox/hole acceptance."""


def assess(kernel, overlay, miniapp_unchanged, drm_unchanged, sandbox_mode='required'):
    if sandbox_mode not in ('required', 'development-disabled'):
        raise ValueError('Unknown sandbox mode')
    required = ('nonroot_user_pid_network', 'privileged_pid_network_primitives',
                'nonroot_seccomp')
    for name in required:
        if not isinstance(kernel.get(name), dict) or type(kernel[name].get('supported')) is not bool:
            raise ValueError('Invalid kernel probe field: ' + name)
    if kernel.get('production_sandbox_verified') is not False:
        raise ValueError('Kernel probe cannot certify the Chromium sandbox')
    if overlay.get('test_only') is not True or type(overlay.get('passed')) is not bool:
        raise ValueError('Only a DRM TEST_ONLY report is accepted')
    if overlay.get('physical_hole_verified') is not False:
        raise ValueError('TEST_ONLY cannot certify physical hole output')
    feasible = kernel['nonroot_seccomp']['supported'] and (
        kernel['nonroot_user_pid_network']['supported'] or
        kernel['privileged_pid_network_primitives']['supported'])
    if type(kernel.get('kernel_feasible')) is not bool or feasible != kernel['kernel_feasible']:
        raise ValueError('Inconsistent kernel feasibility result')
    failures = []
    security_deferred = sandbox_mode == 'development-disabled'
    if not feasible and not security_deferred:
        failures.append('firmware_sandbox_capabilities')
    if not overlay['passed']:
        failures.append('overlay_atomic_test')
    if not miniapp_unchanged:
        failures.append('miniapp_identity_or_state_changed')
    if not drm_unchanged:
        failures.append('display_state_changed_during_probe')
    passed_status = 'development_preflight_passed' if security_deferred else 'preflight_passed'
    return {'status': 'blocked' if failures else passed_status,
            'blockers': failures, 'kernel_feasible': feasible,
            'sandbox_mode': sandbox_mode,
            'security_deferred': security_deferred,
            'development_work_allowed': not failures,
            'overlay_test_supported': overlay['passed'],
            'production_sandbox_verified': False, 'physical_hole_verified': False,
            'cutover_ready': False}
