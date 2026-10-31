#!/usr/bin/env python3
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from source_patches import dependency_scope, verify_repository

root = Path(__file__).resolve().parent
spec = json.loads((root / 'sources.json').read_text())
source = Path(sys.argv[1])
base = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
assert base == spec['chromium']['revision'], base
dependencies = {}
for name, definition in spec.get('patched_dependencies', {}).items():
    repo, series = dependency_scope(root, source, name, spec)
    dependencies[name] = dict(revision=definition['revision'],
                             patches=verify_repository(repo, series))
entries = verify_repository(source, root / 'patches/series', dependencies)
receipt = {'revision': base, 'patches': entries,
           'args_sha256': hashlib.sha256((root / 'args.gn').read_bytes()).hexdigest()}
if dependencies:
    receipt['patched_dependencies'] = dependencies
receipt_path = Path(os.environ.get('CHROMIUM_PEN_ROOT', '/srv/wpe-build/chromium-pen')) / 'logs/source-inputs.json'
receipt_path.parent.mkdir(parents=True, exist_ok=True)
receipt_path.write_text(json.dumps(receipt, indent=2))
print(f'Patch replay matches tracked working tree: {len(entries)} patches')
for name, definition in dependencies.items():
    print(f'Dependency replay matches {name}@{definition["revision"]}: {len(definition["patches"])} patches')
