"""Real keyboard payloads with synthetic engine provenance for host unit tests."""
import copy
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pinyin_inputs as pinyin
import stage_embedder

PROJECT = Path(__file__).resolve().parents[2]


def install_local_keyboard(root, manifest):
    """Bind current overlays/resources without claiming an engine ELF rebuild."""
    assert manifest.get('engine') == 'pen_browser', 'Keyboard fixture requires Pen Browser'
    assert 'local_keyboard' not in manifest, 'Keyboard fixture already installed'
    overlay = {name:row[1] for name, row in stage_embedder.inputs().items()}
    receipt = (json.dumps(overlay, indent=2)+'\n').encode()
    engine = dict(kind='completed_engine_build_v1', engine='pen_browser',
        inputs=dict(embedder_inputs=hashlib.sha256(receipt).hexdigest()))
    descriptor = pinyin.verify_build(overlay, engine, receipt, project=PROJECT)
    pinyin.install(root, descriptor, project=PROJECT)
    manifest.update(local_keyboard=descriptor, embedder_inputs=overlay, engine_build=engine)
    for section in ('helper_inputs', 'launcher_inputs'):
        inputs = manifest.setdefault(section, {})
        for name, digest in descriptor['inputs'].items():
            assert name not in inputs or inputs[name] == digest, 'Keyboard fixture input conflict: '+name
        inputs.update(descriptor['inputs'])
    manifest['launcher_inputs']['local_keyboard'] = copy.deepcopy(descriptor)
    manifest.setdefault('files', []).extend(dict(path=name, **record)
        for name, record in descriptor['payload'].items())
    pinyin.verify_package(root, manifest)
    return descriptor
