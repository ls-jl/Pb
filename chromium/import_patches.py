#!/usr/bin/env python3
"""Import pinned reviewed patches, preflight all of them, then apply once."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

project = Path(__file__).resolve().parent
spec = json.loads((project / 'sources.json').read_text())
source = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/wpe-build/research/chromium/chromium-150'))
vendor = Path(os.environ.get('ROCKCHIP_META_SOURCE', '/srv/wpe-build/research/chromium/meta-rockchip'))
root = Path(os.environ.get('CHROMIUM_PEN_ROOT', '/srv/wpe-build/chromium-pen'))
root.mkdir(parents=True, exist_ok=True)

def git(path, *args, **kwargs):
    return subprocess.check_output(['git', '-C', str(path), *args], **kwargs)

assert git(source, 'rev-parse', 'HEAD', text=True).strip() == spec['chromium']['revision']
assert git(vendor, 'rev-parse', 'HEAD', text=True).strip() == spec['meta_rockchip']['revision']
assert not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Preserve modified source; explicit replay required'
patches = []
for number in spec['meta_rockchip']['selected_patches']:
    matches = list((vendor / spec['meta_rockchip']['patch_directory']).glob(f'{number:04d}-*.patch'))
    assert len(matches) == 1, number
    patch = matches[0]
    dest = project / 'patches/upstream' / patch.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(patch.read_bytes()).hexdigest()
    if dest.exists():
        assert hashlib.sha256(dest.read_bytes()).hexdigest() == digest
    else:
        shutil.copy2(patch, dest)
    patches.append({'file': 'upstream/' + patch.name, 'sha256': digest})

with tempfile.TemporaryDirectory(prefix='patch-index-', dir=root) as temporary:
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(temporary) / 'index'))
    git(source, 'read-tree', spec['chromium']['revision'], env=env)
    for entry in patches:
        git(source, 'apply', '--cached', str(project / 'patches' / entry['file']), env=env)
for entry in patches:
    git(source, 'apply', str(project / 'patches' / entry['file']))
(project / 'patches/upstream-manifest.json').write_text(json.dumps(patches, indent=2) + '\n')
(project / 'patches/series').write_text(''.join(entry['file'] + '\n' for entry in patches))
print(json.dumps({'baseline': spec['chromium']['revision'], 'patches': len(patches)}, indent=2))
