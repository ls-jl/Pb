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
"""Save local adaptation relative to the imported vendor series, not a second mirror."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from sdk_config import SDKConfig

root = Path(__file__).resolve().parent
spec = json.loads((root / 'sources.json').read_text())
config = SDKConfig()
source = config.source
patches = json.loads((root / 'patches/upstream-manifest.json').read_text())
if (root / 'patches/series').read_text().splitlines()[-1] != '0100-pen-libv4l2-runtime-lifetime.patch':
    raise SystemExit('Incremental patches exist; use export_patch.py instead of rewriting the base adaptation')
with tempfile.TemporaryDirectory(dir=config.root) as temp:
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
