"""Frozen source-only regression data; never execute or import the old sources."""
import hashlib
import json
from pathlib import Path

FIXTURE = Path(__file__).with_name('fixtures')/'project-history-baselines.json'
FIXTURE_SHA256 = 'e9df26a2cddd0f74c9d22ec255651963478763faf5ba6285ce85526c1ca28c4c'


def baseline(group):
    data = FIXTURE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FIXTURE_SHA256, 'Project baseline fixture hash mismatch'
    record = json.loads(data)
    assert record['schema'] == 1, 'Unexpected project baseline fixture schema'
    return record['groups'][group]


def source_bytes(group, name):
    record = baseline(group)[str(name)]
    data = record['text'].encode('utf-8')
    assert hashlib.sha256(data).hexdigest() == record['sha256'], 'Project baseline source hash mismatch: '+str(name)
    return data
