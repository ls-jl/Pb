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
"""Reviewed inputs for the pinned Rockchip MPP configuration."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shlex

PROJECT = Path(__file__).resolve().parent
MPP_DRM_PATCH = 'dependency-patches/mpp/0001-use-selected-drm-primary.patch'
MPP_LICENSE_PATCH = 'dependency-patches/mpp/0002-restore-lgpl.patch'
REVIEW = 'dependency-patches/mpp/reviewed.json'
MPP_NOTICES = {'licenses/mpp/'+name: 'licenses/mpp-'+name+'.txt'
               for name in ('Apache-2.0', 'MIT', 'LGPL-2.1', 'NOTICE')}
MPP_CONTROLS = frozenset(('mpp_license.py', REVIEW, MPP_DRM_PATCH, MPP_LICENSE_PATCH,
                          *MPP_NOTICES.values()))


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Invalid MPP file: '+str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reviewed(project=PROJECT):
    path = project/REVIEW
    if digest(path) != 'd4bcb5bb94aaa30e8fc4ec1aabfc51f8560f4dd36266194cd2c2811e0c2a0a0e':
        raise ValueError('Unreviewed MPP inventory')
    pins = json.loads(path.read_bytes())
    for name, expected in pins['controls'].items():
        if digest(project/name) != expected:
            raise ValueError('Unreviewed MPP control: '+name)
    return pins


def notice_hashes(project=PROJECT):
    controls = reviewed(project)['controls']
    return {name: controls[source] for name, source in MPP_NOTICES.items()}


def verify_notices(files, project=PROJECT, prefix=''):
    for name, expected in notice_hashes(project).items():
        if files.get(prefix+name) != expected:
            raise ValueError('Missing or altered MPP notice: '+prefix+name)


def verify_commands(rows, root, units):
    # CMake emits absolute paths and a single trailing "-c <source>".
    counts = Counter()
    for row in rows:
        source = Path(row['file'])
        name = source.relative_to(root).as_posix()
        args = row['arguments'] if 'arguments' in row else shlex.split(row['command'])
        if (name not in units or args[-2:] != ['-c', str(source)] or
                args.count('-c') != 1 or any(arg.startswith('@') or
                Path(arg).suffix in ('.c', '.cc', '.cpp', '.cxx', '.S', '.s') for arg in args[:-2])):
            raise ValueError('Unexpected MPP compile input: '+name)
        counts[name] += 1
    if counts != {name: count for name, (count, _) in units.items()}:
        raise ValueError('MPP translation unit selection changed')


def verify_mpp(root, commands=None, *, original=False, project=PROJECT):
    """Check the extracted tree, patched tree, or CMake-configured build inputs."""
    pins = reviewed(project)
    if root.is_symlink():
        raise ValueError('Linked MPP root')
    root = root.resolve(strict=True)
    hashes = {}
    for path in root.rglob('*'):
        if path.is_symlink() or not path.is_dir():
            hashes[path.relative_to(root).as_posix()] = digest(path)
    for name, record in pins['corrections'].items():
        if hashes.get(name) != record['pinned' if original else 'backport']:
            raise ValueError('MPP license correction mismatch: '+name)
    if commands is not None:
        if hashes.pop('mpp/version.h', None) != pins['version_header']:
            raise ValueError('Unexpected generated MPP version header')
        units = pins['translation_units']
        verify_commands(json.loads(commands.read_bytes()), root, units)
        for name, (_, expected) in units.items():
            if hashes.get(name) != expected:
                raise ValueError('Unreviewed MPP translation unit: '+name)
    inventory = ''.join(hashes[name]+'  '+name+'\n' for name in sorted(hashes))
    if hashlib.sha256(inventory.encode()).hexdigest() != pins['original_tree' if original else 'patched_tree']:
        raise ValueError('Unreviewed MPP source tree')
