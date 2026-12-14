# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Pure workload admission; archive/kernel/owner verification belongs to main."""
from urllib.parse import parse_qs, urlsplit


def performance_scope(args):
    """Admit only the measured normal-GPU steady, soak or input-latency workload."""
    measured = {'x7-landscape': 'MEB0400008900794', 'y02': 'MEA2300009007113'}
    profile = getattr(args, 'device_profile', None)
    assert profile in measured and measured[profile] == getattr(args, 'serial', None), \
        'Native stock performance requires the measured Orange/Y02 serial/profile'
    required = ('native_stock_gpu', 'gpu_actions', 'performance_actions')
    assert all(getattr(args, name, False) is True for name in required), \
        'Native stock performance requires explicit native ownership, GPU and performance actions'
    assert getattr(args, 'fixture_directory', None), 'Native stock performance requires its owned fixture'
    isolated = ('stock_gpu_owner', 'retained_gpu_ownership', 'remote_media_host',
        'browser_pm_mode', 'kernel_fault_tool', 'kernel_reset_tool', 'performance_stack_engine',
        'performance_stack_libc', 'y07_ime_language_reference', 'stats_iterator_kind')
    assert not any(getattr(args, name, None) for name in isolated), \
        'Native stock performance cannot overlap legacy owners, PM, faults, media or stack experiments'
    assert all(getattr(args, name, 0) == 0 for name in
        ('native_stock_power_rounds', 'native_stock_home_rounds')), \
        'Native stock performance cannot overlap lifecycle rounds'
    optional = ('performance_heavy', 'performance_webgl', 'physical_scroll_untraced')
    assert all(type(getattr(args, name, False)) is bool for name in optional), \
        'Performance workload flags must be booleans'
    allowed = set(required + optional)
    assert not any(value for name, value in vars(args).items()
        if type(value) is bool and name not in allowed), 'Native stock performance must remain isolated and untraced'

    heavy = getattr(args, 'performance_heavy', False)
    webgl = getattr(args, 'performance_webgl', False)
    physical = getattr(args, 'physical_scroll_untraced', False)
    assert not (heavy and webgl), 'Select one simple, heavy DOM or WebGL workload'
    assert getattr(args, 'performance_sampling', 'full') == 'full', 'Only full resource sampling is admitted'
    layout = getattr(args, 'performance_layout', 'both')
    rounds = getattr(args, 'performance_rounds', 3)
    duration = getattr(args, 'performance_duration', 20)
    assert layout in ('native', 'rotate90', 'both'), 'Unknown performance layout'
    assert type(rounds) is int and type(duration) is int, 'Performance bounds must be integer values'
    if physical:
        assert heavy and not webgl and layout == 'native' and rounds == 1 and duration == 10, \
            'Physical scroll requires the isolated ten-second heavy/native/one-round workload'
        return 'physical-scroll'
    if rounds == 15:
        assert duration == 60 and layout != 'both' and (heavy or webgl), \
            'Soak requires fifteen 60-second heavy/WebGL windows in one layout'
        return 'soak'
    assert rounds in (1, 3) and duration in (20, 60), 'Unknown steady performance bounds'
    return 'performance'


def validate_package(receipt, args):
    """Match receipt workload intent, not archive integrity or module ownership."""
    scope = performance_scope(args)
    assert receipt.get('appid') == '8001237796221269' and receipt.get('gpu_mode') == 'auto', \
        'Native stock performance requires the exact GPU test app'
    assert receipt.get('distribution_variant') == 'gpu-private', 'GPU-private package required'
    assert all(receipt.get(name) is True for name in ('touch_trial', 'diagnostic_capture', 'diagnostics')), \
        'Touch, capture and diagnostics must be explicitly enabled'
    assert receipt.get('gpu_startup_override', '') == '', 'Performance requires normal GPU startup'
    assert receipt.get('diagnostic_gpu', False) is False and 'diagnostic_gpu_owner' not in receipt, \
        'Diagnostic GPU fault capability is not admitted'
    assert 'browser_pm_diagnostic' not in receipt, 'Browser PM capability is not admitted'
    timeout = receipt.get('diagnostic_timeout_seconds')
    assert type(timeout) is int and timeout == (1800 if scope == 'soak' else 600), \
        'Package timeout must match the bounded performance scope'

    url = receipt.get('test_url')
    assert isinstance(url, str) and url and all('!' <= char <= '~' for char in url), \
        'Performance URL must be an explicit ASCII URL without whitespace or controls'
    try:
        parsed = urlsplit(url)
        query = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
    except ValueError as error:
        raise AssertionError('Invalid performance fixture URL') from error
    assert (parsed.scheme, parsed.netloc, parsed.path) == \
        ('http', '127.0.0.1:49153', '/rotation-seat.html') and '#' not in url, \
        'Performance requires the exact owned loopback fixture without a fragment'
    expected = {'performance': ['1'], 'duration': [str(getattr(args, 'performance_duration', 20) * 1000)],
        'gpu': ['1']}
    for name, key in (('performance_heavy', 'heavy'), ('performance_webgl', 'webgl'),
            ('physical_scroll_untraced', 'physical')):
        if getattr(args, name, False):
            expected[key] = ['1']
    assert query == expected, 'Performance URL query must match the workload exactly, without duplicates or extras'
