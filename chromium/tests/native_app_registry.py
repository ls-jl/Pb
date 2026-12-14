# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Fail closed before a fresh-install actor can overwrite a registered app."""


def _identifier(value):
    assert type(value) is int or (type(value) is str and value.isascii() and value.isdecimal()), \
        'Unsupported registry app id; preserve existing application'
    result=int(value)
    assert result>0,'Unsupported registry app id; preserve existing application'
    return result


def fresh_test_home(registry,test_id):
    test_id=_identifier(test_id)
    assert isinstance(registry,dict) and isinstance(registry.get('PackageList'),list),'Unsupported application registry'
    for entry in registry['PackageList']:
        assert isinstance(entry,dict),'Unsupported application registration'
        assert _identifier(entry.get('id'))!=test_id,'Test app ID already registered; preserve existing application'
    homes=[entry for entry in registry['PackageList'] if entry.get('Category')=='HOME' and entry.get('SystemApp') is True]
    assert len(homes)==1,'Require a unique registered system Home before installation'
    return str(int(homes[0]['id']))
