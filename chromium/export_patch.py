#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Export an incremental patch without touching the checkout's real Git index."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from source_patches import dependency_scope, verify_repository
from sdk_config import SDKConfig

parser = argparse.ArgumentParser()
parser.add_argument('--name', required=True)
parser.add_argument('--new-files', nargs='*', default=[])
parser.add_argument('--refresh-last', action='store_true')
parser.add_argument('--subrepository', help='Explicit pinned dependency from sources.json')
args = parser.parse_args()
root = Path(__file__).resolve().parent
config = SDKConfig()
source = config.source
spec = json.loads((root/'sources.json').read_text())
target = root / 'patches' / args.name
series_path = root / 'patches/series'
if args.subrepository:
    source, series_path = dependency_scope(root, source, args.subrepository,
                                           spec)
    target = series_path.parent / args.name
series = series_path.read_text().splitlines()
if Path(args.name).name != args.name or not args.name.endswith('.patch'):
    raise SystemExit('Require a flat .patch filename')
if args.refresh_last:
    if not target.exists() or series[-1] != args.name:
        raise SystemExit('Only the last patch may be explicitly refreshed')
    series = series[:-1]
elif target.exists():
    raise SystemExit('Existing patches are preserved; use --refresh-last for the last entry')
subprocess.run(['git', '-C', str(source), 'diff', '--cached', '--quiet'], check=True)
with tempfile.TemporaryDirectory(dir=config.root) as directory:
    index = subprocess.check_output(['git', '-C', str(source), 'rev-parse',
        '--path-format=absolute', '--git-path', 'index'], text=True).strip()
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(directory) / 'index'))
    shutil.copy2(index, env['GIT_INDEX_FILE'])
    paths = set()
    for entry in series:
        stats = subprocess.check_output(['git', 'apply', '--numstat', '-z', str(series_path.parent / entry)])
        paths.update(row.rsplit(b'\t', 1)[-1].decode() for row in stats.split(b'\0') if row)
        subprocess.run(['git', '-C', str(source), 'apply', '--cached',
                        str(series_path.parent / entry)], env=env, check=True)
    changed = subprocess.check_output(['git', '-C', str(source), 'diff', '--name-only', '-z'])
    changed = {p.decode() for p in changed.split(b'\0') if p}
    if not args.subrepository:
        for name in spec.get('patched_dependencies', {}):
            repo, dependency_series = dependency_scope(root, source, name, spec)
            verify_repository(repo, dependency_series)
            changed.discard(name)
    paths.update(changed)
    for name in args.new_files:
        if Path(name).is_absolute() or '..' in Path(name).parts or not (source / name).is_file():
            raise SystemExit('Invalid new source: ' + name)
        tracked = subprocess.run(['git', '-C', str(source), 'ls-files', '--error-unmatch', '--', name],
                                 env=env, capture_output=True).returncode == 0
        if not tracked:
            subprocess.run(['git', '-C', str(source), 'add', '--intent-to-add', '--', name], env=env, check=True)
        paths.add(name)
    delta = subprocess.check_output(['git', '-C', str(source), 'diff', '--binary',
                                    '--', *sorted(paths)], env=env)
if not delta:
    raise SystemExit('No incremental changes')
temporary = target.with_suffix('.patch.tmp')
temporary.write_bytes(delta)
os.replace(temporary, target)
series_path.write_text('\n'.join([*series, args.name]) + '\n')
print(target)
