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
"""Use the public archive's notice checks for assembly and runtime directories."""
import importlib.util
from pathlib import Path
import stat
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parents[1]
NOTICE_DIRECTORY = Path('share/licenses/chromium-engine')
POLICY_PATH = PROJECT / 'scripts/verify_public_archive.py'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_policy():
    spec = importlib.util.spec_from_file_location('_pen_notice_archive_policy', POLICY_PATH)
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    return policy


class DirectoryArchive:
    """Only the read/open interface consumed by verify_engine_notices()."""
    @staticmethod
    def read(entry):
        return entry.path.read_bytes()

    @staticmethod
    def open(entry):
        return entry.path.open('rb')


def inspect_bundle(bundle, manifest, resources):
    bundle = Path(bundle)
    require(bundle.is_dir() and not bundle.is_symlink(), 'Regular engine notice directory required')
    policy = load_policy()
    files = {}
    total = 0

    def add(name, path):
        nonlocal total
        policy.valid_path(name)
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode), 'Link or special engine notice/resource: ' + name)
        require(name not in files and info.st_size <= 128 * 1024**2, 'Duplicate or oversized notice/resource')
        total += info.st_size
        require(total <= 256 * 1024**2 and len(files) < 4096, 'Oversized engine notice inventory')
        files[name] = SimpleNamespace(path=path, file_size=info.st_size)

    for path in sorted(bundle.rglob('*')):
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode), 'Link or special engine notice input')
        if stat.S_ISREG(info.st_mode):
            add(policy.ENGINE_NOTICES + path.relative_to(bundle).as_posix(), path)
    for name, path in resources.items():
        require(name.endswith('.pak'), 'Unreviewed engine resource input')
        add(policy.PREFIX + name, Path(path))
    result = policy.verify_engine_notices(DirectoryArchive(), files, manifest)
    require(result is not None, 'Missing engine notice manifest')
    return result


def verify_runtime_notices(root, manifest):
    root = Path(root)
    cursor = root
    for part in NOTICE_DIRECTORY.parts:
        cursor = cursor / part
        require(not cursor.is_symlink(), 'Linked runtime notice ancestor')
    bundle = root / NOTICE_DIRECTORY
    claimed = manifest.get('engine_notices')
    if not bundle.exists() and not bundle.is_symlink():
        require(claimed is None, 'Declared engine notices are missing')
        return None
    require(isinstance(claimed, dict) and claimed, 'Unbound engine notice directory')
    resources = {path.relative_to(root).as_posix(): path for path in root.rglob('*.pak')}
    actual = inspect_bundle(bundle, manifest, resources)
    require(actual == claimed, 'Engine notice binding differs from runtime manifest')
    return actual
