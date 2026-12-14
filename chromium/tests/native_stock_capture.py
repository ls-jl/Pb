# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Pure bounded system-AV intent admission, with no archive or device IO.

Main owns native-only single-session execution, archive/source integrity,
module pins, live native ownership, real source evidence and final cleanup.
Passing these functions is not capture or hardware acceptance.
"""
from pathlib import Path


URL = 'http://127.0.0.1:49153/rotation-seat.html?gpu=1'


def capture_scope(args):
    """Admit only explicitly isolated normal-GPU Orange/Y02 system AV."""
    measured = {'x7-landscape': 'MEB0400008900794', 'y02': 'MEA2300009007113'}
    profile = getattr(args, 'device_profile', None)
    assert profile in measured and getattr(args, 'serial', None) == measured[profile], \
        'System AV requires the measured Orange/Y02 serial/profile'
    required = {'native_stock_gpu', 'gpu_actions', 'system_av_actions'}
    assert all(getattr(args, name, None) is True for name in required), \
        'System AV requires explicit native stock ownership, GPU and system-AV actions'
    fixture = getattr(args, 'fixture_directory', None)
    assert isinstance(fixture, (str, Path)) and str(fixture).strip(), 'Owned fixture directory required'

    # These are main's infrastructure inputs, not grants of device authority.
    infrastructure = {'serial', 'device_profile', 'fixture_directory', 'archive', 'output', 'capture_tool'}
    # The parser supplies these even when the performance action is disabled.
    inert_performance = {'performance_layout', 'performance_rounds', 'performance_duration', 'performance_sampling'}
    for name, value in vars(args).items():
        if name in required:
            continue
        if name in ('native_stock_power_rounds', 'native_stock_home_rounds'):
            assert type(value) is int and value == 0, 'System AV cannot overlap lifecycle rounds'
        elif type(value) is bool:
            assert not value, 'System AV cannot overlap flag: ' + name
        elif name not in infrastructure | inert_performance:
            assert value is None or (type(value) is str and value == ''), \
                'System AV cannot overlap experiment input: ' + name
    return 'system-av'


def validate_package(receipt, args):
    """Match package intent only; main must independently verify real payloads."""
    capture_scope(args)
    assert isinstance(receipt, dict), 'System AV requires package metadata'
    assert receipt.get('appid') == '8001237796221269' and receipt.get('gpu_mode') == 'auto', \
        'System AV requires the exact normal-GPU test app'
    assert receipt.get('distribution_variant') == 'gpu-private', 'GPU-private package required'
    assert all(receipt.get(name) is True for name in ('touch_trial', 'diagnostics', 'diagnostic_capture')), \
        'System AV requires explicit touch, diagnostics and diagnostic capture'
    assert receipt.get('capture_policy') == 'system-ask', 'Native per-document capture consent required'
    assert receipt.get('gpu_startup_override', '') == '', 'System AV requires normal GPU startup'
    assert receipt.get('diagnostic_gpu', False) is False and 'diagnostic_gpu_owner' not in receipt, \
        'Diagnostic fault-owner capability is not admitted'
    assert 'browser_pm_diagnostic' not in receipt, 'Browser PM capability is not admitted'
    timeout = receipt.get('diagnostic_timeout_seconds')
    assert type(timeout) is int and timeout == 600, 'System AV requires an exact 600-second package bound'
    assert receipt.get('test_url') == URL, 'Exact owned rotation fixture URL required'
