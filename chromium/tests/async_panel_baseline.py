"""Frozen historical snippets, not a second editable production implementation."""
import hashlib
import json
from pathlib import Path

REVISION='5853408a4f8367accc5bd734b2fff7917e824b89'
SOURCE_SHA='b46cdf36d132623236c7903849362fabe1064da371853f386c635a906d6b7d37'
FIXTURE_SHA='ba067655291e791675475c20d39529c3e72ca0e515e25794219bfa7bb5b2ac2a'


def load_baseline():
    raw=Path(__file__).with_name('fixtures').joinpath('async-panel-baseline.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==FIXTURE_SHA,'Historical regression input changed'
    value=json.loads(raw)
    assert value['version']==1 and value['revision']==REVISION and value['source_sha256']==SOURCE_SHA
    assert value['unit']=='chromium/embedder/pen_window_menus.cc'
    return value
