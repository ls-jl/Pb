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
