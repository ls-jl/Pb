# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Verify the retained-context diagnostic, not browser or fatal-path acceptance."""


def verify_result(result):
    assert type(result) is dict and result.get('initial') is True and result.get('closed') is True, 'Reset workload did not render/close'
    assert result.get('reset_error') is False, 'Reset returned an error'
    for name,expected in (('completed',3),('contexts_created',1),('programs_created',1)):
        assert type(result.get(name)) is int and result[name]==expected, 'Unexpected reset/context count'
    assert type(result.get('rounds')) is list and len(result['rounds'])==3, 'Incomplete reset rounds'
    for i,row in enumerate(result['rounds']):
        assert row.get('returned') is True and row.get('drawn') is True, 'Missing reset/post-reset draw'
        assert all(type(row.get(key)) is int and 0<=row[key]<2**32 for key in ('before','after')), 'Invalid disjoint counter'
        assert 2<=(row['after']-row['before'])%(2**32)<=1000000, 'No reset disjoint transition'
        color=[(i+2)*32,(i+3)*32,192-(i+1)*16,255]
        pixel=row.get('rgba')
        assert type(pixel) is list and len(pixel)==4 and all(type(v) is int and 0<=v<=255 for v in pixel), 'Invalid retained pixels'
        assert all(abs(a-b)<=3 for a,b in zip(pixel,color)), 'Post-reset pixels do not match the new frame'
    return dict(same_egl_context_verified=True,reset_rounds=3,fatal_recovery_accepted=False,browser_accepted=False)
