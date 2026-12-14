# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Y07 native receipt check; a timeout/forced kill is not Home success."""
import json
import re


def orderly_home_receipt(log, session):
    assert re.fullmatch('[0-9a-f]{32}', session)
    records = []
    for match in re.finditer(r'^Pen exit receipt: (\{[^\n]+\})$', log, re.M):
        value = json.loads(match[1])
        if value.get('session') == session: records.append((match.start(), value))
    assert len(records) == 1, 'Missing/ambiguous current-session native Home exit'
    position, value = records[0]
    assert value.get('reason') == 'host_stop' and type(value.get('code')) is int and value['code'] == 143
    assert value.get('shutdown') == 'orderly', 'Native storage stop did not finish orderly'
    assert 'browser database barrier and storage callbacks completed' in log[:position]
    return value
