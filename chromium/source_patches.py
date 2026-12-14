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
"""Replay patches against private Git indexes, including pinned gitlinks."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def git(source, *args, **kwargs):
    return subprocess.check_output(['git', '-C', str(source), *args], **kwargs)


def relative_path(value):
    assert isinstance(value, str) and value and '\\' not in value
    path = Path(value)
    assert not path.is_absolute() and '..' not in path.parts and path.as_posix() == value
    return path


def dependency_scope(project, source, name, spec):
    relative = relative_path(name)
    definition = spec['patched_dependencies'][name]
    revision = definition['revision']
    assert re.fullmatch(r'[0-9a-f]{40}', revision)
    repo = source / relative
    assert repo.resolve(strict=True).is_relative_to(source.resolve(strict=True))
    assert git(repo, 'rev-parse', '--show-toplevel', text=True).strip() == str(repo.resolve())
    assert git(repo, 'rev-parse', 'HEAD', text=True).strip() == revision, 'Dependency revision differs'
    expected = f'160000 {revision} 0\t{name}\0'.encode()
    assert git(source, 'ls-files', '--stage', '-z', '--', name) == expected, 'Dependency is not the pinned gitlink'
    series = project / relative_path(definition['patch_series'])
    return repo, series


def verify_repository(source, series, allowed_gitlinks=()):
    names = series.read_text().splitlines()
    assert names and len(names) == len(set(names)), 'Empty or duplicate patch series'
    files, entries = set(), []
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / 'index'))
        index = git(source, 'rev-parse', '--path-format=absolute', '--git-path', 'index', text=True).strip()
        subprocess.run(['git', '-C', str(source), 'diff', '--cached', '--quiet'], check=True)
        shutil.copy2(index, env['GIT_INDEX_FILE'])
        for name in names:
            patch = series.parent / relative_path(name)
            assert not patch.is_symlink() and patch.is_file()
            stats = git(source, 'apply', '--numstat', '-z', str(patch))
            files.update(row.rsplit(b'\t', 1)[-1].decode() for row in stats.split(b'\0') if row)
            subprocess.run(['git', '-C', str(source), 'apply', '--cached', str(patch)], env=env, check=True)
            entries.append(dict(file=name, sha256=hashlib.sha256(patch.read_bytes()).hexdigest()))
        changed = {p.decode() for p in git(source, 'diff', '--name-only', '-z').split(b'\0') if p}
        assert changed <= files | set(allowed_gitlinks), 'Unreviewed tracked source edits'
        assert files, 'Patch series changes no files'
        subprocess.run(['git', '-C', str(source), 'diff', '--exit-code', '--quiet',
                        '--', *sorted(files)], env=env, check=True)
    return entries
