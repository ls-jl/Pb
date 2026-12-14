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
"""Import pinned reviewed patches, preflight all of them, then apply once."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from sdk_config import SDKConfig

project = Path(__file__).resolve().parent
spec = json.loads((project / 'sources.json').read_text())
config = SDKConfig()
source = config.source
vendor = Path(os.environ.get('ROCKCHIP_META_SOURCE', config.work/'research/chromium/meta-rockchip'))
root = config.root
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
