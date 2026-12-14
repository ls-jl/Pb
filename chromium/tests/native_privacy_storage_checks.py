# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Validate actual secure-context fixture state, not policy labels alone."""


def validate_site_storage(value,marker):
    assert value.get('secure') is True, 'Not a real trustworthy browser context'
    assert value.get('cacheMarker')==marker, 'CacheStorage marker differs from active Profile'
    expected=['pen-profile-cache'] if marker is not None else []
    assert value.get('cacheKeys')==expected, 'Unexpected CacheStorage buckets'
    assert value.get('workers')==(['http://127.0.0.1:49153/'] if marker is not None else []), 'Service Worker registration was lost or retained'


def validate_third_party(value,allowed,attempted=True,attempt_value='fixture'):
    frame=value.get('thirdParty')
    assert frame and not frame.get('error') and frame.get('secure') is True, 'Third-party fixture unavailable'
    assert frame.get('attempted') is attempted, 'Expected write/read-only cookie control not executed'
    if attempted:assert frame.get('attemptValue')==attempt_value, 'Wrong synthetic Cookie write attempted'
    assert frame.get('blockedRead') is False and frame.get('blockedSent') is False, 'Blocked third-party write modified the Cookie'
    assert frame.get('read') is allowed and frame.get('sent') is allowed, 'DOM and actual request Cookie policy disagree'


def validate_first_party(value,marker,attempted=False,attempt_value=None):
    assert marker in (None,'base','named','guest','blocked')
    assert type(attempted) is bool and value.get('secure') is True
    result=value.get('firstParty')
    assert isinstance(result,dict) and set(result)=={'profile','server','set','attempted','attemptValue','serverAcknowledged','serverVisibleToScript'}, \
        'First-party HTTP observation missing or malformed'
    assert result['serverVisibleToScript'] is False, 'HttpOnly server Cookie became script-visible'
    assert 'cookie' in value, 'DOM Cookie observation missing'
    assert result.get('attempted') is attempted, 'Expected server Set-Cookie control not executed'
    expected=attempt_value if attempt_value is not None else marker
    assert not attempted or expected in ('base','named','guest','blocked')
    assert result.get('attemptValue')==(expected if attempted else None)
    assert result.get('serverAcknowledged')==(expected if attempted else None), 'Server setter not acknowledged'
    assert result.get('set') is None, 'Final Cookie observation must be a read-only request'
    assert value.get('cookie')==result.get('profile')==result.get('server')==marker, \
        'DOM Cookie, actual request Cookie and server-set Cookie disagree'
