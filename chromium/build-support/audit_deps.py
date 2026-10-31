#!/usr/bin/env python3
"""Verify actual dependency HEADs against a retained gclient revision receipt."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--manifest', type=Path, required=True)
parser.add_argument('--solution', default='src')
args = parser.parse_args()
source = args.source.resolve(strict=True)
entries = json.loads(args.manifest.read_text())['solutions']
failures = []
count = 0
env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
for name, entry in entries.items():
    if not entry.get('was_processed') or entry.get('scm') != 'git':
        continue
    relative = PurePosixPath(name.rstrip('/'))
    if relative.is_absolute() or '..' in relative.parts or relative.parts[:1] != (args.solution,):
        parser.error('Unexpected dependency path in revision receipt')
    path = source.joinpath(*relative.parts[1:])
    if not path.resolve().is_relative_to(source):
        parser.error('Dependency escapes the source checkout')
    count += 1
    result = subprocess.run(['git', '-C', str(path), 'rev-parse', '--verify', 'HEAD'],
                            capture_output=True, text=True, env=env)
    actual = result.stdout.strip() if result.returncode == 0 else None
    if not (path / '.git').exists() or actual != entry['revision']:
        failures.append(dict(path=str(path), expected=entry['revision'], actual=actual))
if not count:
    parser.error('Revision receipt contains no processed Git dependencies')
print(json.dumps(dict(checked=count, failures=failures), indent=2))
raise SystemExit(bool(failures))
