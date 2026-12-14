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
"""Locked Linux userspace source; no implicit import or runtime replacement."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile

PROJECT = Path(__file__).resolve().parents[1]
SPEC = PROJECT / 'licenses/rga/source.json'
LOCK = PROJECT / 'licenses/rga/source-files.json'
MAX_FILES = 1024
MAX_FILE_BYTES = 16 * 1024**2
MAX_SOURCE_BYTES = 64 * 1024**2
MAX_TAR_BYTES = MAX_SOURCE_BYTES + MAX_FILES * 8192


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative_path(name):
    require(isinstance(name, str) and name and len(name.encode('utf-8')) <= 4096 and '\x00' not in name,
            'Invalid RGA source path')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and '\\' not in name and
            path.as_posix() == name and name != '.', 'Unsafe/noncanonical RGA source path')
    return path


def source_path(source, name, directory=False):
    parts = relative_path(name).parts
    path = source
    for index, part in enumerate(parts):
        path = path / part
        mode = path.lstat().st_mode
        require(not stat.S_ISLNK(mode), 'Linked RGA source entry')
        if index < len(parts) - 1 or directory:
            require(stat.S_ISDIR(mode), 'Missing/special RGA source directory')
        else:
            require(stat.S_ISREG(mode), 'Missing/special RGA source input')
    return path


def verify_file_map(files):
    require(isinstance(files, dict) and 0 < len(files) <= MAX_FILES, 'Invalid RGA source inventory')
    for name, value in files.items():
        relative_path(name)
        require(isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value), 'Invalid RGA file digest')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate RGA manifest key')
        result[key] = value
    return result


class LimitedTarReader:
    """Bound decompression even while tarfile parses PAX/GNU metadata itself."""
    def __init__(self, stream):
        self.stream = stream
        self.remaining = MAX_TAR_BYTES

    def read(self, size=-1):
        require(self.remaining >= 0, 'Oversized RGA source tar stream')
        amount = self.remaining + 1 if size < 0 else min(size, self.remaining + 1)
        data = self.stream.read(amount)
        self.remaining -= len(data)
        require(self.remaining >= 0, 'Oversized RGA source tar stream')
        return data


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_files(source, spec):
    source = Path(source).resolve(strict=True)
    require(source.is_dir(), 'Missing RGA source directory')
    require(isinstance(spec, dict) and isinstance(spec.get('source_root_files'), list) and
            isinstance(spec.get('source_directories'), list) and isinstance(spec.get('notices'), dict),
            'Invalid RGA source specification')
    paths = [source_path(source, name) for name in spec['source_root_files']]
    for name in spec['source_directories']:
        directory = source_path(source, name, directory=True)
        for path in directory.rglob('*'):
            require(not path.is_symlink(), 'Linked RGA source entry')
            if path.is_dir():
                continue
            paths.append(path)
    result = {}
    total = 0
    for path in paths:
        require(path.is_file() and not path.is_symlink(), 'Missing/special RGA source input')
        size = path.stat().st_size
        total += size
        require(size <= MAX_FILE_BYTES and total <= MAX_SOURCE_BYTES and len(result) < MAX_FILES,
                'Oversized RGA source inventory')
        result[path.relative_to(source).as_posix()] = digest(path)
    require(all(result.get(name) == value for name, value in spec['notices'].items()), 'Changed RGA notices')
    return dict(sorted(result.items()))


def verify_source(source, spec=None, lock=None):
    spec = json.loads(SPEC.read_text()) if spec is None else spec
    lock = json.loads(LOCK.read_text()) if lock is None else lock
    require(isinstance(lock, dict) and lock.get('kind') == 'locked_rga_linux_inputs_v1' and
            lock.get('spec_sha256') == digest(SPEC), 'Stale RGA source lock')
    verify_file_map(lock.get('files'))
    files = source_files(source, spec)
    require(files == lock['files'], 'RGA source content differs from locked Linux inputs')
    return files


def archive_source(source, files, target):
    """Stable source delivery without SDK/git metadata or unused GPL packaging."""
    verify_file_map(files)
    source = Path(source).resolve(strict=True)
    total = 0
    with Path(target).open('xb') as stream:
        with gzip.GzipFile(fileobj=stream, mode='wb', filename='', mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.PAX_FORMAT) as archive:
                for name, expected in sorted(files.items()):
                    file = source_path(source, name)
                    total += file.stat().st_size
                    require(file.stat().st_size <= MAX_FILE_BYTES and total <= MAX_SOURCE_BYTES and digest(file) == expected,
                            'Changed/oversized RGA source archive input')
                    info = tarfile.TarInfo('librga/' + name)
                    info.size = file.stat().st_size
                    info.mode = 0o644
                    info.mtime = 0
                    with file.open('rb') as content:
                        archive.addfile(info, content)


def normalize_workspace(value, workspace):
    if isinstance(value, str):
        return value.replace(str(workspace), '@BUILD@')
    if isinstance(value, list):
        return [normalize_workspace(item, workspace) for item in value]
    if isinstance(value, dict):
        return {key: normalize_workspace(item, workspace) for key, item in value.items()}
    return value


def candidate_fingerprint(inputs, workspace, configuration, files):
    workspace = Path(workspace)
    generated = {str(workspace / 'cross.ini'), str(workspace / 'objects/meson-info/intro-buildoptions.json')}
    normalized = {('build/' + Path(path).relative_to(workspace).as_posix()) if Path(path).is_relative_to(workspace) else path:
                  value for path, value in inputs.items() if path not in generated}
    return hashlib.sha256(json.dumps(dict(inputs=normalized, configuration=normalize_workspace(configuration, workspace),
                                         source=files), sort_keys=True).encode()).hexdigest()


def verify_source_archive(path, files):
    verify_file_map(files)
    info = Path(path).lstat()
    require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_SOURCE_BYTES + 4 * 1024**2,
            'Missing/special/oversized RGA source archive')
    expected = {'librga/' + name: value for name, value in files.items()}
    seen = set()
    total = 0
    # Reject unknown/oversized regular members before hashing their payloads,
    # with a separate decompression limit covering tar's PAX/GNU parsing too.
    with gzip.open(path, 'rb') as decompressed, tarfile.open(fileobj=LimitedTarReader(decompressed), mode='r|') as archive:
        for member in archive:
            require(member.name in expected and member.name not in seen, 'RGA source archive inventory differs')
            require(member.isfile() and not member.issparse() and member.mode == 0o644 and member.mtime == 0 and
                    not member.uid and not member.gid and not member.uname and not member.gname,
                    'Unsafe/noncanonical source entry')
            total += member.size
            require(0 <= member.size <= MAX_FILE_BYTES and total <= MAX_SOURCE_BYTES, 'Oversized RGA source archive')
            with archive.extractfile(member) as content:
                require(hashlib.file_digest(content, 'sha256').hexdigest() == expected[member.name],
                        'RGA source archive content differs')
            seen.add(member.name)
        while block := archive.fileobj.read(65536):
            require(not any(block), 'Trailing data in RGA source archive')
    require(seen == set(expected), 'RGA source archive inventory differs')


def verify_candidate(directory):
    require(not Path(directory).is_symlink(), 'Linked RGA candidate')
    directory = Path(directory).resolve(strict=True)
    root_info = directory.lstat()
    require(stat.S_ISDIR(root_info.st_mode) and not root_info.st_mode & 0o7022, 'Unsafe RGA candidate directory')
    manifest_file = directory / 'rga-manifest.json'
    info = manifest_file.lstat()
    require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o7022 and 0 < info.st_size <= 8 * 1024**2,
            'Unsafe/oversized RGA candidate manifest')
    with manifest_file.open('rb') as stream:
        raw = stream.read(8 * 1024**2 + 1)
    require(len(raw) <= 8 * 1024**2, 'Oversized RGA candidate manifest')
    manifest = json.loads(raw, object_pairs_hook=unique_object)
    require(isinstance(manifest, dict) and manifest.get('kind') == 'rga_source_candidate_v1', 'Invalid RGA candidate kind')
    require(manifest.get('source_spec_sha256') == digest(SPEC) and manifest.get('source_lock_sha256') == digest(LOCK),
            'Changed RGA source specification/lock')
    require(manifest.get('source') == json.loads(SPEC.read_text()), 'RGA declared source differs from authority')
    require(type(manifest.get('jobs')) is int and 1 <= manifest['jobs'] <= 6 and
            type(manifest.get('link_jobs')) is int and manifest['link_jobs'] == 1, 'Invalid RGA build parallelism')
    verify_file_map(manifest.get('files'))
    require(isinstance(manifest.get('workspace'), str) and
            isinstance(manifest.get('configuration'), dict) and
            isinstance(manifest.get('input_fingerprint'), str) and
            re.fullmatch(r'[0-9a-f]{64}', manifest['input_fingerprint']) and
            isinstance(manifest.get('inputs'), dict) and 0 < len(manifest['inputs']) <= 4096,
            'Invalid RGA build metadata')
    for field in ('compile_commands_sha256', 'build_log_sha256'):
        require(isinstance(manifest.get(field), str) and re.fullmatch(r'[0-9a-f]{64}', manifest[field]),
                'Invalid RGA build digest')
    workspace = Path(manifest['workspace'])
    require(workspace.is_absolute() and workspace.is_dir() and not workspace.is_symlink() and
            workspace.parent == directory.parent.parent and workspace.name.startswith('rga-work-'),
            'Invalid RGA build workspace')
    require(digest(source_path(workspace, 'objects/compile_commands.json')) == manifest['compile_commands_sha256'],
            'Changed RGA compiler commands')
    require(digest(source_path(workspace, 'build.log')) == manifest['build_log_sha256'], 'Changed RGA build log')
    source = json.loads(LOCK.read_text())['files']
    require(candidate_fingerprint(manifest['inputs'], manifest['workspace'], manifest['configuration'], source) ==
            manifest['input_fingerprint'], 'Changed RGA build fingerprint')
    require(directory.parent.name == 'rga-source-' + manifest['input_fingerprint'][:16], 'Unbound RGA candidate path')
    for name, value in manifest['inputs'].items():
        require(isinstance(name, str) and '\x00' not in name and isinstance(value, str) and
                re.fullmatch(r'[0-9a-f]{64}', value), 'Invalid RGA build input identity')
        path = Path(name)
        require(path.is_absolute() and path.is_file() and not path.is_symlink(), 'Missing/special RGA build input')
        require(digest(path) == value, 'Changed RGA source/SDK build input')
    files = manifest['files']
    require({'lib/librga.so.2', 'share/sources/librga-source.tar.gz', 'licenses/rga/COPYING'} <= files.keys(),
            'Missing RGA candidate source/library/notices')
    actual = set()
    for path in directory.rglob('*'):
        mode = path.lstat().st_mode
        require((stat.S_ISDIR(mode) or stat.S_ISREG(mode)) and not mode & 0o7022, 'Unsafe RGA candidate entry')
        if stat.S_ISREG(mode): actual.add(path.relative_to(directory).as_posix())
    require(actual == set(files) | {'rga-manifest.json'}, 'Unexpected RGA candidate payload')
    for name, value in files.items():
        item = source_path(directory, name)
        require(not item.stat().st_mode & 0o7022 and digest(item) == value, 'Changed/unsafe RGA candidate output')
    verify_source_archive(directory / 'share/sources/librga-source.tar.gz', source)
    return manifest


def import_sdk(source):
    source = Path(source).resolve(strict=True)
    spec = json.loads(SPEC.read_text())
    repo = Path(subprocess.check_output(['git', '-C', str(source), 'rev-parse', '--show-toplevel'], text=True).strip())
    prefix = source.relative_to(repo).as_posix()
    require(prefix == spec['sdk_subdirectory'], 'Unexpected RGA SDK component')
    require(subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip() ==
            spec['sdk_revision'], 'Unexpected RGA SDK revision')
    require(subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD:' + prefix], text=True).strip() ==
            spec['component_tree'], 'Unexpected RGA source tree')
    require(not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain', '--untracked-files=all',
                                        '--', prefix], text=True).strip(), 'Dirty RGA SDK component')
    result = dict(kind='locked_rga_linux_inputs_v1', spec_sha256=digest(SPEC), files=source_files(source, spec))
    with LOCK.open('x') as stream:
        json.dump(result, stream, indent=2); stream.write('\n')
    print('Locked RGA Linux source files:', len(result['files']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--import-from-sdk', type=Path, required=True,
                        help='One-time lock generation from the exact reviewed SDK component tree')
    import_sdk(parser.parse_args().import_from_sdk)
