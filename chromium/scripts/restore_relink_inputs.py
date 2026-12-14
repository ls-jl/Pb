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
"""Restore omitted build inputs in authenticated, privately extracted Pb kits."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

PREFIXES = ('source/build/linux/debian_bullseye_arm64-sysroot/',
            'source/third_party/llvm-build/')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def restore(root, src, manifest, pin):
    index = root/manifest
    if index.resolve() != index or digest(index) != pin:
        raise ValueError('Wrong kit manifest: '+manifest)
    pending = []
    for name, fingerprint in json.loads(index.read_bytes())['files'].items():
        target = root/name
        if not target.is_relative_to(root) or target.resolve() != target or '..' in target.parts:
            raise ValueError('Unsafe kit path: '+name)
        if target.exists():
            if not target.is_file() or digest(target) != fingerprint:
                raise ValueError('Changed kit file: '+name)
            continue
        if not name.startswith(PREFIXES):
            raise ValueError('Missing non-toolchain file: '+name)
        origin = (src/name.removeprefix('source/')).resolve(strict=True)
        if not origin.is_relative_to(src) or not origin.is_file() or digest(origin) != fingerprint:
            raise ValueError('Unmatched external input: '+name)
        pending.append((origin, target, fingerprint))
    for origin, target, fingerprint in pending:
        target.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            copy = Path(tmp)/'input'
            shutil.copyfile(origin, copy)
            if digest(copy) != fingerprint:
                raise ValueError('External input changed during copy')
            target.hardlink_to(copy)
    return len(pending)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Fresh extraction of both thin kits')
    parser.add_argument('--source', type=Path, required=True, help='Chromium checkout with sysroot and LLVM')
    parser.add_argument('--binding', type=Path, required=True, help='Authenticated Pb linked-source JSON')
    args = parser.parse_args()
    pins = json.loads(args.binding.read_bytes())['native']
    source = args.source.resolve(strict=True)
    for kit, manifest, key in [('ffmpeg-kit', 'relink.json', 'kit_manifest'),
                               ('lgpl-objects', 'objects.json', 'manifest')]:
        count = restore(args.root.resolve()/kit, source, manifest, pins[key])
        print(f'{kit}: restored {count} inputs')
