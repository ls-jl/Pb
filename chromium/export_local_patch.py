#!/usr/bin/env python3
"""Save local adaptation relative to the imported vendor series, not a second mirror."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
spec = json.loads((root / 'sources.json').read_text())
source = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/wpe-build/research/chromium/chromium-150'))
patches = json.loads((root / 'patches/upstream-manifest.json').read_text())
if (root / 'patches/series').read_text().splitlines()[-1] != '0100-pen-libv4l2-runtime-lifetime.patch':
    raise SystemExit('Incremental patches exist; use export_patch.py instead of rewriting the base adaptation')
with tempfile.TemporaryDirectory(dir='/srv/wpe-build/chromium-pen') as temp:
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / 'index'))
    # Preserve sparse-checkout flags; a raw read-tree makes excluded web tests
    # look deleted and can trigger gigabytes of lazy blob downloads during diff.
    index = subprocess.check_output(['git', '-C', str(source), 'rev-parse',
        '--path-format=absolute', '--git-path', 'index'], text=True).strip()
    subprocess.run(['git', '-C', str(source), 'diff', '--cached', '--quiet'], check=True)
    shutil.copy2(index, env['GIT_INDEX_FILE'])
    files = set(spec.get('local_paths', []))
    for patch in patches:
        path = root / 'patches' / patch['file']
        stats = subprocess.check_output(['git', 'apply', '--numstat', '-z', str(path)])
        files.update(row.rsplit(b'\t', 1)[-1].decode() for row in stats.split(b'\0') if row)
        subprocess.run(['git', '-C', str(source), 'apply', '--cached',
                        str(path)], env=env, check=True)
    delta = subprocess.check_output(['git', '-C', str(source), 'diff', '--binary',
                                    '--', *sorted(files)], env=env)
assert delta
name = '0100-pen-libv4l2-runtime-lifetime.patch'
(root / 'patches' / name).write_bytes(delta)
(root / 'patches/series').write_text(''.join(p['file'] + '\n' for p in patches) + name + '\n')
print(name)
