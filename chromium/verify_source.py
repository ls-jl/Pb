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
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from source_patches import dependency_scope, verify_repository
from sdk_config import SDKConfig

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
receipt_path = SDKConfig().root / 'logs/source-inputs.json'
receipt_path.parent.mkdir(parents=True, exist_ok=True)
receipt_path.write_text(json.dumps(receipt, indent=2))
print(f'Patch replay matches tracked working tree: {len(entries)} patches')
for name, definition in dependencies.items():
    print(f'Dependency replay matches {name}@{definition["revision"]}: {len(definition["patches"])} patches')
