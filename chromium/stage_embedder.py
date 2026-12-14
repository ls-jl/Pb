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
"""Publish only declared embedder inputs; preserve foreign or modified files."""
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def inputs():
    result = {}
    mapping = []
    for directory in ('embedder', 'media', 'encoder', 'shared', 'input-method'):
        entries = json.loads((ROOT / directory / 'overlay.json').read_text())
        base = ROOT.parent if directory == 'shared' else ROOT / directory
        mapping.extend((base, name, destination) for name, destination in entries.items())
    for directory, name, destination in mapping:
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Invalid overlay source')
        if not destination.startswith('pen_browser/') or '..' in Path(destination).parts:
            raise ValueError('Invalid overlay destination')
        data = (directory / name).read_bytes()
        if destination in result:
            raise ValueError('Duplicate overlay destination')
        result[destination] = (data, hashlib.sha256(data).hexdigest())
    return result


def stage(source, verify=False):
    source = source.resolve()
    incoming = inputs()
    marker = source / 'pen_browser/.overlay-inputs.json'
    previous = json.loads(marker.read_text()) if marker.exists() else {}
    for name, expected in previous.items():
        if not name.startswith('pen_browser/') or '..' in Path(name).parts:
            raise ValueError('Invalid previous overlay entry')
        path = source / name
        if not path.resolve().is_relative_to(source) or path.is_symlink():
            raise ValueError('Unsafe staged path: ' + name)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Preserve modified staged source: ' + name)
    for name, (data, digest) in incoming.items():
        path = source / name
        if not path.resolve().is_relative_to(source) or path.is_symlink():
            raise ValueError('Unsafe staged path: ' + name)
        if verify:
            if not path.is_file() or path.read_bytes() != data:
                raise ValueError('Overlay differs: ' + name)
        elif path.exists() and name not in previous and path.read_bytes() != data:
            raise ValueError('Preserve foreign source: ' + name)
    if verify:
        if previous != {name: row[1] for name, row in incoming.items()}:
            raise ValueError('Overlay marker differs')
        return previous
    for name in previous.keys() - incoming.keys():
        (source / name).unlink()
    for name, (data, _) in incoming.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.read_bytes() == data:
            continue
        temporary = path.with_name(path.name + '.staging')
        temporary.write_bytes(data)
        os.replace(temporary, path)
    receipt = {name: row[1] for name, row in incoming.items()}
    temporary = marker.with_suffix('.tmp')
    temporary.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    os.replace(temporary, marker)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    print(json.dumps(stage(args.source, args.verify), indent=2, sort_keys=True))
