"""The small runtime policy is bound to the same inventory as the engine."""

import hashlib
import json


NAME = 'memory-policy.json'
BASELINE = {'accepted': False, 'compiler_profile': '4-2'}


def payload(policy):
    if (not isinstance(policy, dict) or set(policy) != set(BASELINE) or
            type(policy['accepted']) is not bool or policy['compiler_profile'] not in ('4-2', '2-1', '1-1')):
        raise ValueError('Invalid runtime memory policy')
    return (json.dumps({'memory_policy': policy}, sort_keys=True) + '\n').encode()


def check_inventory(manifest):
    data = payload(manifest.get('memory_policy'))
    rows = [item for item in manifest['files'] if item['path'] == NAME]
    if len(rows) != 1 or rows[0]['bytes'] != len(data) or rows[0]['sha256'] != hashlib.sha256(data).hexdigest():
        raise ValueError('Runtime memory policy does not match the sealed payload')
