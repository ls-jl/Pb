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
