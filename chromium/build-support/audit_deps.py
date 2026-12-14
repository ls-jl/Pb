#!/usr/bin/env python3
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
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
