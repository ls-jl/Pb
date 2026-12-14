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
"""Remove sealed-AMR-identical staging copies; native libraries need explicit opt-in."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from package_launch import APP_ID, archive_filename, package_metadata

TREES = ('assets/browser-runtime', '.falcon_/assets/browser-runtime')
NATIVE_TREES = ('libs', '.falcon_/libs')
ARCHIVE = archive_filename(package_metadata()['version'])


def identity(path):
    s = path.lstat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(tree):
    result = {}
    def failed(error):
        raise error
    for directory, dirs, files in os.walk(tree, followlinks=False, onerror=failed):
        for path in [Path(directory), *(Path(directory)/n for n in dirs+files)]:
            value = identity(path)
            assert stat.S_ISREG(value[2]) or stat.S_ISDIR(value[2]), 'Refuse links or special staging entries'
            result[path.relative_to(tree).as_posix()] = value
    return result


def prune_package(package, root, apply=False, native_libs=False):
    root = root.resolve(strict=True)
    assert not package.is_symlink() and package.resolve(strict=True).parent == root
    assert re.fullmatch(r'miniapp-[A-Za-z0-9_-]{4,64}', package.name), 'Not an owned MiniApp stage'
    package = package.resolve(strict=True)
    archive, receipt = package/ARCHIVE, package/'package-receipt.json'
    before = {p: identity(p) for p in (archive, receipt)}
    assert all(stat.S_ISREG(s[2]) for s in before.values()), 'Archive/receipt must be regular files'
    metadata = json.loads(receipt.read_text())
    assert metadata['kind'] == 'private_miniapp_integration_test' and metadata['appid'] == APP_ID
    archive_hash = digest(archive)
    assert metadata['archive_sha256'] == archive_hash, 'Sealed archive hash mismatch'
    checked = []
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        assert len(names) == len(set(names)), 'Ambiguous duplicate archive members'
        expected = {};native = {}
        prefix = 'assets/browser-runtime/'
        for name in names:
            assert not name.startswith('/') and '..' not in PurePosixPath(name).parts and '\\' not in name
            if name.startswith(prefix) and not name.endswith('/'):
                expected[name[len(prefix):]] = name
            if name.startswith('libs/') and not name.endswith('/'):
                native[name[len('libs/'):]] = name
        assert expected and 'pen_browser' in expected and 'runtime-manifest.json' in expected
        trees = [(relative,expected) for relative in TREES]
        if native_libs:
            assert 'libjsapi_browser_12345.so' in native, 'Missing sealed native library'
            with z.open(native['libjsapi_browser_12345.so']) as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest()==metadata.get('jsapi_sha256'), 'Native library differs from receipt'
            trees += [(relative,native) for relative in NATIVE_TREES]
        for relative, members in trees:
            tree = package/relative
            # Check ancestors too: a missing leaf must not hide a linked parent.
            missing = False
            for parent in reversed((tree, *tree.parents)):
                if parent == package or not parent.is_relative_to(package):
                    continue
                try:
                    value = identity(parent)
                except FileNotFoundError:
                    missing = True;break
                assert stat.S_ISDIR(value[2]), 'Linked or non-directory staging ancestor'
            if missing:
                continue
            entries = inventory(tree)
            files = {n: value for n, value in entries.items() if stat.S_ISREG(value[2])}
            assert files.keys() == members.keys(), 'Expanded staging inventory differs'
            for name, value in files.items():
                assert value[3] == z.getinfo(members[name]).file_size
                with z.open(members[name]) as stream:
                    assert digest(tree/name) == hashlib.file_digest(stream, 'sha256').hexdigest(), 'Expanded staging content differs'
            checked.append((tree, entries, sum(value[3] for value in files.values()), len(files)))
    assert all(identity(p) == value for p, value in before.items()), 'Archive/receipt changed during validation'
    assert all(inventory(tree) == entries for tree, entries, _, _ in checked), 'Stage changed during validation'
    free_before = shutil.disk_usage(root).free
    if apply:
        for tree, _, _, _ in checked:
            shutil.rmtree(tree)
    return dict(package=package.name, archive_sha256=archive_hash, applied=apply,
        logical_bytes_removed=sum(row[2] for row in checked) if apply else 0,
        candidates=[dict(path=str(tree.relative_to(package)), bytes=size, files=count)
                    for tree, _, size, count in checked],
        free_bytes_before=free_before, free_bytes_after=shutil.disk_usage(root).free,
        sealed_archive_preserved=identity(archive) == before[archive])


def main():
    from sdk_config import SDKConfig
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=SDKConfig().root/'packages')
    parser.add_argument('--package', type=Path, action='append', required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--native-libs', action='store_true', help='Also verify/prune libs and .falcon_/libs against the sealed AMR')
    args = parser.parse_args()
    assert args.receipt.parent.is_dir() and not args.receipt.exists() and not args.receipt.is_symlink()
    assert not any(args.receipt.resolve().is_relative_to(p.resolve()/tree) for p in args.package for tree in (*TREES,*NATIVE_TREES))
    lock = os.open(args.root.resolve(strict=True).parent/'build.lock', os.O_CREAT|os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW, 0o600)
    result = dict(kind='verified_package_staging_cleanup', completed=False, packages=[])
    try:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        for package in args.package:
            result['packages'].append(prune_package(package, args.root, args.apply, args.native_libs))
        result['completed'] = True
    finally:
        os.close(lock)
        fd = os.open(args.receipt, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(result, stream, indent=2);stream.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
