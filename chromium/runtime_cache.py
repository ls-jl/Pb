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
"""Content reuse after validation; build events never rewrite sealed runtimes."""
import copy
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time
import uuid

SCHEMA = 'verified-runtime-content-v1'
NOTICE = 'share/licenses/chromium-engine/notice-manifest.json'
RESERVE = 20 * 1024**3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def stable_engine(value):
    require(isinstance(value, dict) and value.get('kind') == 'completed_engine_build_v1' and
        all(isinstance(value.get(key), dict) and value[key] for key in ('inputs', 'outputs', 'stage_status', 'producer_inputs')),
        'Missing completed engine identity')
    return {key: item for key, item in value.items() if key not in (
        'started_ns', 'completed_ns', 'primary_relinked', 'previous_receipt_sha256', 'stage_status')}


def snapshot(root):
    root = Path(root)
    require(stat.S_ISDIR(root.lstat().st_mode), 'Runtime root is not a regular directory')
    result = {}
    for path in (root, *sorted(root.rglob('*'))):
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode), 'Linked or special runtime entry: ' + str(path))
        require(not stat.S_ISREG(info.st_mode) or info.st_nlink == 1, 'Shared mutable runtime file: ' + str(path))
        require(info.st_uid == os.getuid(), 'Foreign runtime owner: ' + str(path))
        result[path.relative_to(root).as_posix()] = (info.st_dev, info.st_ino, info.st_mode,
            info.st_size, info.st_mtime_ns, info.st_nlink)
        require(len(result) <= 20000, 'Oversized runtime tree')
    return result


def projection(root, manifest):
    """Strip only identified event metadata; all actual payload and modes bind."""
    root = Path(root)
    before = snapshot(root)
    result = copy.deepcopy(manifest)
    result.pop('content_identity', None)
    stage = Path(result.pop('assembly_stage'))
    require(stage.is_absolute() and '..' not in stage.parts and stage.name.endswith('.staging'), 'Invalid recorded staging path')
    require(re.fullmatch(r'[0-9a-f]{64}', result['unstripped_content_sha256']), 'Invalid engine hash')
    prefix = 'pen-cpu-m150-' if result['distribution_variant'] == 'cpu-clean' else 'pen-m150-' if result['engine'] == 'pen_browser' else 'm150-'
    require(stage.name.startswith(prefix + result['unstripped_content_sha256'][:12] + '-'), 'Staging path belongs to another engine')
    require(result['build']['state'] == 'completed' and result['build']['exit_code'] == 0, 'Incomplete assembly input')
    for key in ('elapsed_seconds', 'free_bytes', 'pid'):
        result['build'].pop(key, None)
    engine = stable_engine(result['engine_build'])
    raw_engine = result['engine_build']
    require(result['launcher_inputs']['engine_build'] == hashlib.sha256(
        json.dumps(raw_engine, indent=2).encode() + b'\n').hexdigest(), 'Build receipt hash is not bound')
    result['engine_build'] = engine
    result['launcher_inputs']['engine_build'] = hashlib.sha256(encoded(engine)).hexdigest()
    commands = result['helper_toolchain']['commands']
    for command in commands:
        require(command.count('-o') == 1, 'Ambiguous helper output')
        require(command[command.index('-o') + 1].startswith(str(stage) + '/'), 'Unbound helper output')
        for index, argument in enumerate(command):
            for option in ('', '-L'):
                if argument.startswith(option + str(stage) + '/'):
                    command[index] = option + '<STAGING>/' + argument[len(option + str(stage) + '/'):]
                    break
    raw_notices = None
    if result.get('engine_notices') is not None:
        raw_notices = (root / NOTICE).read_bytes()
        notices = json.loads(raw_notices)
        require(notices['engine_build'] == raw_engine and
            notices['gn_tool']['stage_sha256'] == raw_engine['stage_status']['gn'], 'Notice event/build binding differs')
        require(result['engine_notices']['manifest_sha256'] == hashlib.sha256(raw_notices).hexdigest() and
            result['launcher_inputs']['engine_notices'] == result['engine_notices'], 'Notice hash is not bound')
        notices['engine_build'] = engine
        notices['gn_tool'].pop('stage_sha256')
        normalized = encoded(notices)
        normalized_sha = hashlib.sha256(normalized).hexdigest()
        result['engine_notices']['manifest_sha256'] = normalized_sha
        result['launcher_inputs']['engine_notices']['manifest_sha256'] = normalized_sha
    declared = set()
    for entry in result['files']:
        relative = Path(entry['path'])
        require(not relative.is_absolute() and '..' not in relative.parts and relative.as_posix() == entry['path'], 'Invalid payload path')
        require(entry['path'] not in declared, 'Duplicate payload path')
        declared.add(entry['path'])
        path = root / relative
        require(path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256'], 'Runtime payload differs: ' + str(relative))
        if raw_notices is not None and entry['path'] == NOTICE:
            entry.update(sha256=normalized_sha, bytes=len(normalized))
    actual = {name for name, info in before.items() if stat.S_ISREG(info[2])}
    require(actual - {'runtime-manifest.json'} == declared, 'Runtime inventory differs')
    require(raw_notices is None or NOTICE in declared, 'Unlisted notice manifest')
    result['entry_modes'] = {name: stat.S_IMODE(info[2]) for name, info in before.items()}
    require(snapshot(root) == before, 'Runtime changed during content scan')
    return result


def content_identity(root, manifest):
    return dict(schema=SCHEMA, sha256=hashlib.sha256(encoded(projection(root, manifest))).hexdigest())


def verify_identity(root, manifest):
    marker = manifest.get('content_identity')
    require(isinstance(marker, dict) and set(marker) == {'schema', 'sha256'} and marker['schema'] == SCHEMA,
        'Unknown runtime content identity')
    require(content_identity(root, manifest) == marker, 'Runtime content identity differs')
    return marker['sha256']


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_record(directory, name, value, existing=False):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
        'Unsafe assembly metadata directory')
    target = directory / name
    payload = encoded(value) + b'\n'
    def matching_record():
        info = target.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
            stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 16384,
            'Unsafe existing assembly seal')
        require(target.read_bytes() == payload, 'Assembly seal differs')
    if existing and (target.exists() or target.is_symlink()):
        matching_record()
        return target
    fd, name = tempfile.mkstemp(prefix='.event-', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            rename_new(name, target)
        except FileExistsError:
            if not existing:
                raise
            matching_record()
        sync_directory(directory)
    finally:
        if Path(name).exists():
            Path(name).unlink()
    return target


def write_event(root, value):
    return write_record(Path(root) / 'assembly-events', uuid.uuid4().hex + '.json', value)


def seal_value(target, manifest):
    return dict(kind='validated_runtime_candidate_seal_v1', content_identity=manifest['content_identity'],
        target=target.name, manifest_sha256=digest(target / 'runtime-manifest.json'))


def verify_seal(root, target, manifest):
    value = seal_value(target, manifest)
    path = Path(root) / 'runtime-seals' / (value['manifest_sha256'] + '.json')
    directory = path.parent.lstat()
    require(stat.S_ISDIR(directory.st_mode) and directory.st_uid == os.getuid() and
        not directory.st_mode & 0o077, 'Unsafe runtime seal directory')
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
        stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 16384, 'Unsafe runtime seal')
    require(path.read_bytes() == encoded(value) + b'\n', 'Runtime provenance seal differs')
    return path


def rename_new(source, target):
    # Both SDK and native build host are Linux. Never replace even an empty dir.
    function = getattr(ctypes.CDLL(None, use_errno=True), 'renameat2', None)
    require(function is not None, 'Atomic no-replace directory publication requires renameat2')
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(-100, os.fsencode(source), -100, os.fsencode(target), 1):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def sync_tree(root):
    directories = [root]
    for path in root.rglob('*'):
        if path.is_file():
            with path.open('rb') as stream:
                os.fsync(stream.fileno())
        else:
            directories.append(path)
    for path in reversed(directories):
        sync_directory(path)


def publish(root, stage, verify, reserve=RESERVE):
    """Caller holds build.lock; verify is the full read-only runtime verifier."""
    root, stage = Path(root), Path(stage)
    stage_before = snapshot(stage)
    manifest_text = (stage / 'runtime-manifest.json').read_bytes().decode('utf-8')
    manifest = json.loads(manifest_text)
    require(str(stage.resolve()) == manifest['assembly_stage'] and stage.name.endswith('.staging'), 'Not an owned assembly stage')
    verify(stage)
    key = verify_identity(stage, manifest)
    require(snapshot(stage) == stage_before, 'Verifier changed staging')
    require(shutil.disk_usage(root).free - 65536 >= reserve, 'Build-disk metadata reserve exhausted')
    prefix = 'pen-cpu-m150-' if manifest['distribution_variant'] == 'cpu-clean' else 'pen-m150-' if manifest['engine'] == 'pen_browser' else 'm150-'
    parent = root / 'runtimes'
    parent.mkdir(exist_ok=True)
    require(not parent.is_symlink(), 'Linked runtime store')
    target = parent / (prefix + manifest['unstripped_content_sha256'][:12] + '-' + key[:16])
    reused = target.exists() or target.is_symlink()
    if reused:
        previous = snapshot(target)
        cached = json.loads((target / 'runtime-manifest.json').read_bytes())
        seal = verify_seal(root, target, cached)
        verify(target)
        require(verify_identity(target, cached) == key, 'Existing target content differs')
        require(projection(target, cached) == projection(stage, manifest), 'Runtime content-key collision')
        require(snapshot(target) == previous, 'Cached runtime changed during verification')
    else:
        sync_tree(stage)
        require(snapshot(stage) == stage_before, 'Staging changed before publication')
        sealed = dict(kind='validated_runtime_candidate_seal_v1', content_identity=manifest['content_identity'],
            target=target.name, manifest_sha256=hashlib.sha256(manifest_text.encode()).hexdigest())
        seal = write_record(root / 'runtime-seals', sealed['manifest_sha256'] + '.json', sealed, existing=True)
        if stage.stat().st_dev == parent.stat().st_dev:
            require(shutil.disk_usage(parent).free >= reserve, 'Build-disk reserve exhausted')
            rename_new(stage, target)
        else:
            needed = sum(info[3] for info in stage_before.values() if stat.S_ISREG(info[2])) + 16 * 1024**2
            require(shutil.disk_usage(parent).free - needed >= reserve, 'Insufficient build-disk reserve for publication')
            copying = parent / ('.publishing-' + uuid.uuid4().hex)
            try:
                shutil.copytree(stage, copying)
                verify(copying)
                require(verify_identity(copying, json.loads((copying / 'runtime-manifest.json').read_text())) == key,
                    'Publication copy differs')
                sync_tree(copying)
                require(snapshot(stage) == stage_before, 'Staging changed during publication')
                require(shutil.disk_usage(parent).free >= reserve, 'Build-disk reserve exhausted during publication')
                rename_new(copying, target)
            except BaseException:
                if copying.exists():
                    shutil.rmtree(copying)
                raise
        sync_directory(parent)
    event = dict(kind='verified_runtime_assembly_event_v1', action='reused' if reused else 'published',
        completed_ns=time.time_ns(), content_identity=manifest['content_identity'], target=target.name,
        current_manifest_text=manifest_text, current_manifest_sha256=hashlib.sha256(manifest_text.encode()).hexdigest(),
        retained_manifest_sha256=digest(target / 'runtime-manifest.json'),
        retained_seal_sha256=digest(seal),
        current_notice_manifest_text=(stage / NOTICE).read_text() if reused and (stage / NOTICE).exists() else
            (target / NOTICE).read_text() if (target / NOTICE).exists() else None)
    require(shutil.disk_usage(root).free - len(encoded(event)) - 4096 >= reserve, 'Build-disk reserve exhausted before event publication')
    receipt = write_event(root, event)
    if stage.exists():
        require(snapshot(stage) == stage_before, 'Staging changed before retirement')
        shutil.rmtree(stage)
    return target, receipt, reused
