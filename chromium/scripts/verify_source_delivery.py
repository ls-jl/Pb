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
"""Read-only checks for the normal Mali source index, AMR and source assets.

Never downloads, extracts, builds, installs or approves a kernel module.
Historical artifacts are checked against their index unless --check-current is set.
"""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import zlib

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
import system_heap_inputs as heap
import legacy_heap_inputs as legacy
import gpu_owner_inputs as gpu

STOCK_MODULES = {'bifrost_kbase.ko', 'pen_gpu_power.ko', 'pen_gpu_platform.ko'}
ALL_MODULES = STOCK_MODULES | {'pen_system_heap.ko'}
LEGACY_MODULE = 'pen_system_heap419.ko'
V1 = 'pb-development-test-source-index-v1'
V2 = 'pb-development-test-source-index-v2'
INDEX_113_SHA256 = '1d5854ba593c738aa068018110814279261111cdb0c6bf8e27f1bf7670da472b'
RUNTIME = 'assets/browser-runtime/'
APP_ID = '8001237796221269'
CONTRACT = 'assets/browser-launch-contract.json'
MAX_METADATA = 1024 * 1024
STOCK_FILE = 'stock-gpu-source.tar.gz'
CONTROL_FILE = 'module-controls.tar.gz'
KERNEL419_FILE = 'kernel-' + legacy.KERNEL['revision'] + '.tar.gz'

# Historical inspection only. Select the original inventory by the exact
# published SOURCE.tar.gz bytes, never by a claimed version or a missing file.
HEAP_113_SHA256 = 'fa91e8f5a647dfe12ece0049c1a074c36dee60f01d38a7dad865c602108f6249'
HEAP_113_NAMES = ('Makefile', 'pen_heap_limits.h', 'pen_system_heap.c', 'README.md', 'UPSTREAM_NOTICE.txt')


def require(value, message):
    if not value:
        raise ValueError(message)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def json_data(data, maximum=MAX_METADATA):
    require(len(data) <= maximum, 'Oversized JSON metadata')
    result = json.loads(data, object_pairs_hook=pairs)
    require(isinstance(result, dict), 'Expected JSON object')
    return result


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hash_stream(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def sha_field(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value),
            'Invalid SHA256 field')


def load_index(path):
    with heap.regular(path).open('rb') as stream:
        raw = stream.read(MAX_METADATA + 1)
    row = json_data(raw)
    require(row.get('schema') in (V1, V2), 'Unknown index schema')
    check_version(row)
    if row['schema'] == V2:
        validate_assets(row)
    else:
        validate_v1(row)
        require(digest(raw) == INDEX_113_SHA256, 'Immutable 1.1.3 index SHA256 mismatch')
    return row


def check_version(row):
    require(isinstance(row.get('version'), str) and
            re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', row['version']),
            'Invalid release version')


def validate_v1(row):
    require(isinstance(row['modules'], dict) and set(row['modules']) == ALL_MODULES,
            'Unindexed or missing kernel module')
    stock = row['stock_source']
    require(isinstance(stock, dict) and isinstance(stock['scope'], list) and
            all(isinstance(name, str) for name in stock['scope']) and
            set(stock['scope']) == STOCK_MODULES and len(stock['scope']) == 3,
            'Stock source module scope mismatch')
    require(stock['file'] == 'stock-gpu-source.tar.gz' and
            type(stock['bytes']) is int and stock['bytes'] > 0, 'Invalid source archive identity')
    require(isinstance(row['allocator'], dict) and
            row['allocator']['source_path_in_amr'] == RUNTIME + heap.SOURCE_ARCHIVE and
            row['allocator']['kernel_reference'] == stock['file'] + '/reference.git' and
            row['allocator']['build_instructions'] == 'SOURCE.tar.gz/README.md',
            'Invalid allocator source location')
    require(isinstance(row['kernel_upstream'], dict) and
            re.fullmatch('[0-9a-f]{40}', row['kernel_upstream']['revision']) and
            re.fullmatch('[0-9a-f]{40}', row['kernel_upstream']['tree']), 'Invalid kernel identity')
    for value in (row['amr_sha256'], *row['modules'].values(), stock['sha256'],
                  stock['source_manifest_sha256'], row['allocator']['sha256']):
        sha_field(value)


def verify_stock_source(path, index, *, payload=None):
    stock = index['stock_source']
    path = heap.regular(path)
    require(path.stat().st_size == stock['bytes'], 'Source archive size mismatch')
    with path.open('rb') as raw:
        require(hash_stream(raw) == stock['sha256'], 'Source archive SHA256 mismatch')
        raw.seek(0)
        data = None
        remaining = dict(payload) if payload is not None else None
        # Stream the fixed archive, including its large Git pack, without extracting it.
        with tarfile.open(fileobj=raw, mode='r|gz') as archive:
            for item in archive:
                if item.name == 'SOURCE-MANIFEST.json':
                    require(data is None and item.isfile() and item.size <= MAX_METADATA,
                            'Duplicate or invalid source manifest member')
                    with archive.extractfile(item) as content:
                        data = content.read(MAX_METADATA + 1)
                elif remaining is not None:
                    expected = remaining.pop(item.name, None)
                    require(safe_relative(item.name) and expected and item.mode == expected['mode'],
                            'Unexpected stock archive member')
                    if item.isdir():
                        require(expected['kind'] == 'directory', 'Expected stock file, got directory')
                    else:
                        require(item.isfile() and expected['kind'] == 'file' and
                                item.size == expected['bytes'], 'Invalid stock source member')
                        with archive.extractfile(item) as content:
                            require(hash_stream(content) == expected['sha256'], 'Stock payload SHA256 mismatch')
        require(data is not None and not remaining, 'Incomplete stock archive')
    require(digest(data) == stock['source_manifest_sha256'], 'Source manifest SHA256 mismatch')
    manifest = json_data(data)
    require(manifest.get('kind') == 'stock-gpu-matching-source-kit-v2' and
            manifest.get('target') == 'g17-reset-refs' and manifest.get('diagnostic_only') is False,
            'Not the normal stock source cohort')
    modules = index['modules']
    require(manifest['upstream'] == index['kernel_upstream'] and
            manifest['module_hashes'] == {name: modules[name]['sha256'] if index['schema'] == V2
                                          else modules[name] for name in STOCK_MODULES},
            'Source manifest kernel/module binding mismatch')


def zip_bytes(archive, name, maximum=MAX_METADATA):
    item = archive.getinfo(name)
    require(0 < item.file_size <= maximum, 'Empty or oversized source metadata: ' + name)
    return archive.read(item)


def heap_sources(data, names=None):
    if names is None:
        names = HEAP_113_NAMES if digest(data) == HEAP_113_SHA256 else heap.SOURCE_NAMES
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for item in archive:
            require(item.name in names and item.name not in result and
                    item.isfile() and 0 < item.size <= MAX_METADATA, 'Invalid allocator source member')
            with archive.extractfile(item) as content:
                result[item.name] = content.read(MAX_METADATA + 1)
    require(set(result) == set(names), 'Incomplete allocator preferred source')
    return result


def verify_amr(path, index, *, check_current=False):
    with heap.regular(path).open('rb') as raw:
        require(hash_stream(raw) == index['amr_sha256'], 'AMR SHA256 mismatch')
        raw.seek(0)
        with zipfile.ZipFile(raw) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)), 'Duplicate AMR member')
            expected = {RUNTIME + 'gpu/modules/5.10.160/' + name: value
                        for name, value in index['modules'].items()}
            require({name for name in names if name.endswith('.ko')} == set(expected),
                    'Unindexed or missing AMR kernel module')
            for name, value in expected.items():
                with archive.open(name) as content:
                    require(hash_stream(content) == value, 'Module SHA256 mismatch: ' + name)
            data = zip_bytes(archive, index['allocator']['source_path_in_amr'])
            require(digest(data) == index['allocator']['sha256'], 'Allocator source SHA256 mismatch')
            sources = heap_sources(data)
            receipt = json_data(zip_bytes(archive, RUNTIME + heap.LICENSE_ROOT + '/BUILD-RECEIPT.json'))
            require(receipt['kernel_revision'] == index['kernel_upstream']['revision'] and
                    receipt['binary_sha256'] == index['modules']['pen_system_heap.ko'] and
                    receipt['kind'] == 'pen-cached-system-heap-compile-only' and
                    receipt['outcome'] == 'compiled-not-load-approved', 'Allocator receipt binding mismatch')
            require(receipt['sources'] == {heap.SOURCE_ROOT + name: digest(value)
                                         for name, value in sources.items()},
                    'Allocator receipt preferred-source mismatch')
            for name, value in heap.LICENSES.items():
                require(digest(zip_bytes(archive, RUNTIME + heap.LICENSE_ROOT + '/' + Path(name).name)) == value,
                        'Allocator GPL notice mismatch')
    if check_current:
        require(data == heap.source_archive(), 'Current allocator sources differ from this release')
        require(receipt['builder_sha256'] == heap.sha(PROJECT / 'chromium/scripts/build_system_heap.py'),
                'Current allocator builder differs from this release')


def verify_current(index):
    require({name: row['sha256'] for name, row in gpu.pins().items()} ==
            {name: index['modules'][name] for name in STOCK_MODULES}, 'Current stock module pins differ')
    pins = gpu.source_pins()
    require(pins['archive_sha256'] == index['stock_source']['sha256'] and
            pins['manifest_sha256'] == index['stock_source']['source_manifest_sha256'],
            'Current stock source pins differ')
    require(heap.pins()['sha256'] == index['modules']['pen_system_heap.ko'] and
            digest(heap.source_archive()) == index['allocator']['sha256'], 'Current allocator pins differ')


def safe_relative(name):
    return (isinstance(name, str) and name and '\\' not in name and '\0' not in name and
            not set(name.split('/')) & {'', '.', '..'})


def module_paths(with_419):
    paths = {name: 'gpu/modules/5.10.160/' + name for name in STOCK_MODULES}
    paths[Path(heap.MODULE).name] = heap.MODULE
    if with_419:
        paths[LEGACY_MODULE] = legacy.MODULE
    return paths


def check_runtime_member(archive, inventory, name, sha256, size):
    item = inventory[name]
    require(item['sha256'] == sha256 and type(item['bytes']) is int and item['bytes'] == size > 0 and
            archive.getinfo(RUNTIME + name).file_size == size, 'Runtime manifest mismatch: ' + name)


def check_allocator(archive, runtime, inventory, inputs, profile, module, payload):
    is_419 = profile is legacy
    key = 'gpu_system_heap_legacy419' if is_419 else 'gpu_system_heap_owner'
    meta = runtime[key]
    require(meta == runtime['launcher_inputs'][key] and meta['kind'] == profile.PROFILE and
            meta['public_release_accepted'] is False and meta['normal_package_allowed'] is True and
            meta['target']['kernel'] == Path(profile.MODULE).parent.name,
            'Allocator descriptor mismatch')
    root = profile.LICENSE_ROOT + '/'
    files = {'BUILD-RECEIPT.json', 'SOURCE.tar.gz'} | {Path(n).name for n in profile.LICENSES}
    if is_419:
        files.update(('reference.config', 'KERNEL-SOURCE.json'))
    require(set(meta['files']) == {root + n for n in files} | {profile.MODULE, profile.MARKER} and
            meta['files'][profile.MODULE] == module['sha256'], 'Allocator payload scope mismatch')

    def read(name):
        data = zip_bytes(archive, RUNTIME + name)
        check_runtime_member(archive, inventory, name, digest(data), len(data))
        require(digest(data) == meta['files'][name], 'Allocator file SHA256 mismatch: ' + name)
        return data

    require(read(profile.MARKER) == (legacy.MARKER_BYTES if is_419 else b'native-experiment-v1\n'),
            'Allocator marker mismatch')
    data = {name: read(root + name) for name in files}
    for name, expected in profile.LICENSES.items():
        require(digest(data[Path(name).name]) == expected, 'Allocator GPL notice mismatch')
    sources = {profile.SOURCE_ROOT + name: digest(content) for name, content in
               heap_sources(data['SOURCE.tar.gz'], profile.SOURCE_NAMES).items()}
    record = json_data(data['BUILD-RECEIPT.json'])
    builder = 'chromium/scripts/build_system_heap.py'
    for field in ('command_record_sha256', 'kernel_abi_audit_sha256', 'module_note_sha256'):
        sha_field(record[field])
    require(record['outcome'] == 'compiled-not-load-approved' and record['loading_allowed'] is False and
            record['missing_exports'] == [] and record['generated_config_sha256'] == profile.CONFIG_SHA and
            record['kernel_abi_audit_sha256'] == meta['host_audit_sha256'] and
            record['module_note_sha256'] == meta['module_note_sha256'], 'Invalid allocator build outcome')
    if is_419:
        revision = legacy.KERNEL['revision']
        patch = legacy.SOURCE_ROOT + 'legacy419/source-abi.patch'
        require(data['KERNEL-SOURCE.json'] == legacy.kernel_reference() and
                meta['kernel_source'] == legacy.KERNEL and record['source_revision'] == revision and
                record['source_url'] == legacy.KERNEL['repository'] and
                record['source_archive_sha256'] == legacy.KERNEL['snapshot_sha256'] and
                record['reference_config_sha256'] == digest(data['reference.config']) == legacy.CONFIG_SHA,
                '4.19 kernel source/config mismatch')
        require(record['kind'] == 'cherry-legacy419-cached-heap-development' and
                record['module_sha256'] == module['sha256'] and record['preferred_source_inventory'] == sources and
                record['source_patch_sha256'] == sources[patch] and
                record['common_builder_sha256'] == inputs[builder] and
                record['no_kernel_image_built'] is True and all(record[k] is False for k in
                    ('normal_package_enabled', 'automatic_loading_enabled', 'firmware_written',
                     'module_metadata_rewritten')), '4.19 receipt binding mismatch')
        require(digest(record['command_record'].encode()) == record['command_record_sha256'],
                '4.19 command record mismatch')
        # Absolute paths in historical receipts are evidence, never paths to open.
        stage = legacy_stage_hashes(record)
        require(stage['kernel-out/.config'] == legacy.CONFIG_SHA and
                all(stage[stage_source(legacy, n)] == sources[legacy.SOURCE_ROOT + n]
                    for n in legacy.COMPILED_NAMES), '4.19 compiled source mismatch')
        builder = 'chromium/scripts/build_legacy_heap.py'
    else:
        revision = heap.KERNEL_REVISION
        require(record['kind'] == 'pen-cached-system-heap-compile-only' and
                record['binary_sha256'] == module['sha256'] and record['sources'] == sources and
                record['normal_package_allowed'] is False and
                record['kernel_revision'] == meta['kernel_revision'] == revision and
                record['original_config_sha256'] == payload['config/original.config']['sha256'] == heap.CONFIG_SHA and
                record['reference_symvers_sha256'] == payload['build-inputs/reference.symvers']['sha256'] and
                meta['source_files'] == {n: sources[heap.SOURCE_ROOT + n] for n in heap.SOURCE_NAMES},
                '5.10 receipt binding mismatch')
    require(record['builder_sha256'] == inputs[builder] == meta['sources'][builder] and
            all(meta['sources'][n] == v for n, v in sources.items()), 'Allocator preferred source/builder mismatch')
    for name, value in meta['sources'].items():
        require(inputs[name] == runtime['launcher_inputs'][name] == runtime['helper_inputs'][name] == value,
                'Allocator launch source mismatch: ' + name)
    return dict(kernel_revision=revision, license_root=RUNTIME + root, builder_sha256=inputs[builder],
                files={name: digest(content) for name, content in data.items()})


def stage_source(profile, name):
    directory = '' if profile is legacy and name in heap.SHARED_HEADERS else 'module/'
    return directory + Path(name).name


def legacy_stage_hashes(record):
    # Bind the recorded stage as a unit, but permit a byte-identical relocated copy.
    suffix = '/kernel-out/.config'
    inputs = record['source_input_sha256']
    roots = [path[:-len(suffix)] for path in inputs if path.endswith(suffix)]
    require(len(roots) == 1, 'Ambiguous legacy build stage')
    names = {'kernel-out/.config', 'kernel-out/include/generated/autoconf.h',
             'kernel-out/include/generated/utsrelease.h'}
    names.update(stage_source(legacy, n) for n in legacy.COMPILED_NAMES)
    hashes = {name: inputs[roots[0] + '/' + name] for name in names}
    for value in hashes.values():
        sha_field(value)
    return hashes


def check_gpu(archive, runtime, inventory, modules, inputs, check_current):
    metadata = runtime['stock_gpu_inputs']
    binding = metadata['source_delivery']
    require(runtime['gpu_kernel_policy'] == metadata['kind'] == gpu.STOCK_POLICY and
            runtime['gpu_owner_protocol'] == gpu.PROTOCOL and not runtime.get('diagnostic_gpu_owner') and
            metadata == runtime['launcher_inputs']['stock_gpu_inputs'] and
            metadata['hardware_fault_paths_accepted'] is metadata['public_release_accepted'] is False and
            binding['path'] == gpu.SOURCE_MANIFEST, 'Not normal stock GPU ownership')
    raw = zip_bytes(archive, RUNTIME + gpu.SOURCE_MANIFEST)
    check_runtime_member(archive, inventory, gpu.SOURCE_MANIFEST, digest(raw), len(raw))
    manifest = json_data(raw)
    upstream = manifest['upstream']
    require(set(upstream) == {'revision', 'tree'} and digest(raw) == binding['manifest_sha256'] and
            upstream['revision'] == heap.KERNEL_REVISION and
            re.fullmatch('[0-9a-f]{40}', upstream['tree']) and set(metadata['modules']) == STOCK_MODULES and
            sorted(metadata['receipts'].values()) == sorted(manifest['original_receipts'][k]
                                                          for k in ('link', 'helper')),
            'GPU manifest or build receipts mismatch')
    for name in STOCK_MODULES:
        require(metadata['modules'][name]['sha256'] == modules[name]['sha256'] == manifest['module_hashes'][name],
                'Stock module SHA256 mismatch: ' + name)
    payload = manifest['payload']
    require(any(n.startswith('reference.git/objects/pack/') and n.endswith('.pack') and v['bytes'] > 0
                for n, v in payload.items()) and
            all(payload[n]['sha256'] == inputs[n] for n in gpu.STOCK_SOURCE_FILES) and
            all(payload['notices/' + n]['sha256'] == v for n, v in heap.LICENSES.items()),
            'Missing stock reference or mismatched preferred source')
    if check_current:
        require(binding == dict(gpu.source_pins(), path=gpu.SOURCE_MANIFEST) and
                all(metadata['modules'][n][k] == v for n, pin in gpu.pins().items() for k, v in pin.items()) and
                all(heap.sha(heap.regular(PROJECT / n)) == inputs[n] for n in gpu.STOCK_SOURCE_FILES),
                'Current GPU source/module pins differ')
    return manifest, dict(file=STOCK_FILE, scope=sorted(STOCK_MODULES), sha256=binding['archive_sha256'],
                          source_manifest_sha256=digest(raw))


CONTROL_SOURCES = {
    'LICENSE', 'chromium/gpu_owner_inputs.py', 'chromium/system_heap_inputs.py',
    'chromium/scripts/build_system_heap.py', 'chromium/scripts/build_native_gpu_owner.py',
    'chromium/assemble_runtime.py', 'chromium/runtime/pen-supervisor.cc',
    'chromium/runtime/gpu-launcher.sh', 'chromium/embedder/pen_exit.cc',
    'chromium/embedder/pen_exit.h', 'chromium/sdk_config.py', 'chromium/build_paths.py',
    'scripts/verify_elf_abi.mjs',
} | set(gpu.SOURCES) | {'chromium/scripts/' + name for name in heap.AUDIT_TOOLS}


def control_names(profiles):
    names = CONTROL_SOURCES.copy()
    for profile in profiles:
        names.update(profile.SOURCE_ROOT + name for name in profile.SOURCE_NAMES)
    if legacy in profiles:
        names.update(('chromium/legacy_heap_inputs.py', 'chromium/scripts/build_legacy_heap.py'))
    return names


def inspect_amr(path, *, check_current, expected_sha=None):
    with heap.regular(path).open('rb') as raw:
        sha = hash_stream(raw)
        require(expected_sha is None or sha == expected_sha, 'AMR SHA256 mismatch')
        raw.seek(0)
        with zipfile.ZipFile(raw) as archive:
            facts, inputs, controls, payload = inspect_members(archive, check_current)
    facts['amr_sha256'] = sha
    return facts, inputs, controls, payload


def inspect_members(archive, check_current):
    names = set()
    require(len(set(archive.namelist())) == len(archive.infolist()), 'Duplicate AMR member')
    for entry in archive.infolist():
        name = entry.filename
        require(name == entry.orig_filename and safe_relative(name.removesuffix('/')) and
                stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),
                'Duplicate, linked or unsafe AMR member')
        if not entry.is_dir():
            names.add(name)
    app = json_data(zip_bytes(archive, 'manifest.json', 4 * MAX_METADATA), 4 * MAX_METADATA)
    check_version(app)
    require(app['appid'] == APP_ID and app['version'] != '1.1.3', 'Wrong app ID or reserved 1.1.3 version')
    contract_data = zip_bytes(archive, CONTRACT, 4 * MAX_METADATA)
    contract = json_data(contract_data, 4 * MAX_METADATA)
    inputs = contract['source_inputs']
    require(isinstance(inputs, dict) and all(safe_relative(n) for n in inputs), 'Bad launch source inventory')
    for value in inputs.values():
        sha_field(value)
    data = zip_bytes(archive, RUNTIME + 'runtime-manifest.json', 16 * MAX_METADATA)
    require(contract['version'] == 'chromium-standalone-v3' and contract['runtime_manifest_sha256'] == digest(data),
            'Runtime manifest not bound to launch contract')
    runtime = json_data(data, 16 * MAX_METADATA)
    inventory = pairs((r['path'], r) for r in runtime['files'])
    with_419 = RUNTIME + legacy.MODULE in names
    profiles = (heap, legacy) if with_419 else (heap,)
    paths = module_paths(with_419)
    module_pattern = re.compile(r'\.ko(?:\.(?:gz|xz|zst))?$', re.IGNORECASE)
    require({n for n in names if module_pattern.search(n)} == {RUNTIME + n for n in paths.values()} and
            {n for n in inventory if module_pattern.search(n)} == set(paths.values()),
            'Unindexed, missing or misplaced AMR kernel module')
    expected = {gpu.SOURCE_MANIFEST, *paths.values()}
    for profile, key in ((heap, 'gpu_system_heap_owner'), (legacy, 'gpu_system_heap_legacy419')):
        if profile in profiles:
            expected.update(runtime[key]['files'])
        else:
            require(runtime.get(key) is runtime['launcher_inputs'].get(key) is None, 'Orphan allocator descriptor')
    roots = (heap.LICENSE_ROOT + '/', legacy.LICENSE_ROOT + '/', str(Path(gpu.SOURCE_MANIFEST).parent) + '/')

    def in_scope(n):
        return n.startswith(roots) or n in (heap.MARKER, legacy.MARKER) or module_pattern.search(n)

    require({n for n in inventory if in_scope(n)} == expected ==
            {n[len(RUNTIME):] for n in names if n.startswith(RUNTIME) and in_scope(n[len(RUNTIME):])},
            'Missing or extra module source asset')
    modules = {}
    for name, rel in paths.items():
        item = archive.getinfo(RUNTIME + rel)
        require(0 < item.file_size <= 64 * MAX_METADATA, 'Invalid module size')
        with archive.open(item) as content:
            sha = hash_stream(content)
        check_runtime_member(archive, inventory, rel, sha, item.file_size)
        modules[name] = dict(path=item.filename, bytes=item.file_size, sha256=sha)
    manifest, stock = check_gpu(archive, runtime, inventory, modules, inputs, check_current)
    allocators = {}
    for profile in profiles:
        name = Path(profile.MODULE).name
        allocators[name] = check_allocator(archive, runtime, inventory, inputs, profile, modules[name],
                                           manifest['payload'])
    require(all(runtime['launcher_inputs'][n] == runtime['helper_inputs'][n] == inputs[n]
                for n in gpu.SOURCES), 'GPU owner source mismatch')
    controls = {n: inputs[n] for n in control_names(profiles)}
    if check_current:
        require(heap.verify_manifest(runtime) and legacy.verify_manifest(runtime) == with_419,
                'Current heap descriptors differ')
        for name, sha in controls.items():
            require(heap.sha(heap.regular(PROJECT / name)) == sha, 'Current module control differs: ' + name)
    facts = dict(schema=V2, appid=APP_ID, version=app['version'], launch_contract_sha256=digest(contract_data),
                 runtime_manifest_sha256=digest(data), modules=modules, kernel_upstream=manifest['upstream'],
                 stock_source=stock, allocators=allocators)
    return facts, inputs, controls, manifest['payload']


def asset_name(name):
    require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,199}', name) and
            name != 'source-index.json', 'Unsafe source asset filename')
    return name


def validate_assets(index):
    modules = index['modules']
    require(isinstance(modules, dict) and set(modules) in (ALL_MODULES, ALL_MODULES | {LEGACY_MODULE}),
            'Unindexed or missing kernel module')
    require(index['appid'] == APP_ID and index['version'] != '1.1.3', 'Wrong app ID or reserved version')
    for name, rel in module_paths(LEGACY_MODULE in modules).items():
        item = modules[name]
        require(set(item) == {'path', 'sha256', 'bytes'} and item['path'] == RUNTIME + rel and
                type(item['bytes']) is int and item['bytes'] > 0, 'Module identity does not match AMR evidence')
        sha_field(item['sha256'])
    require(set(index['allocators']) == set(modules) - STOCK_MODULES, 'Wrong allocator index scope')
    required = {'module_controls': CONTROL_FILE, 'stock_source': STOCK_FILE}
    if LEGACY_MODULE in modules:
        required['kernel419_source'] = KERNEL419_FILE
    fields = {'schema', 'appid', 'version', 'amr_sha256', 'launch_contract_sha256', 'runtime_manifest_sha256',
              'modules', 'kernel_upstream', 'allocators'} | set(required)
    require(fields <= index.keys() <= fields | {'app_source', 'sbom', 'third_party_sources'},
            'Unexpected or missing v2 index section')
    for key in ('amr_sha256', 'launch_contract_sha256', 'runtime_manifest_sha256'):
        sha_field(index[key])
    assets = []
    for key, name in required.items():
        require(index[key]['file'] == name, 'Wrong asset name: ' + key)
        assets.append(index[key])
    assets.extend(index[k] for k in ('app_source', 'sbom') if k in index)
    if 'third_party_sources' in index:
        third = index['third_party_sources']
        require(isinstance(third, list) and third, 'Empty third-party source list')
        assets.extend(third)
    seen = set()
    for item in assets:
        keys = {'file', 'bytes', 'sha256'}
        if item is index['stock_source']:
            keys.update(('scope', 'source_manifest_sha256'))
        require(isinstance(item, dict) and set(item) == keys and type(item['bytes']) is int and item['bytes'] > 0,
                'Invalid source asset descriptor')
        sha_field(item['sha256'])
        name = asset_name(item['file'])
        require(name not in seen, 'Duplicate source asset name')
        seen.add(name)
    return assets


@contextmanager
def source_tar(path):
    if Path(path).suffix != '.zst':
        with tarfile.open(path, 'r|*') as archive:
            yield archive
        return
    # Python 3.11 tarfile lacks zstd. Bound both the decoder window and total
    # expanded size, and check the complete stream, including its checksum.
    with tempfile.TemporaryFile() as stream:
        with subprocess.Popen(['zstd', '-qdc', '-M64MB', '--', path],
                              stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
            try:
                for chunk in iter(lambda: child.stdout.read(1024 * 1024), b''):
                    require(stream.tell() + len(chunk) <= 256 * 1024**2, 'Oversized source tar')
                    stream.write(chunk)
                require(child.wait() == 0, 'Invalid zstd source archive')
            finally:
                if child.poll() is None:
                    child.kill()
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r|') as archive:
            yield archive


def verify_source_tar(path, expected, *, exact):
    # A git archive may have one enclosing directory. Never extract it. Only
    # hash the source paths identified by the launch contract.
    files = set()
    matched = {}
    prefix = None
    with source_tar(path) as archive:
        for item in archive:
            name = item.name.removeprefix('./')
            if item.isdir() and name == '.':
                continue
            require(safe_relative(name) and name not in files and (item.isfile() or item.isdir()),
                    'Unsafe, duplicate or linked source member')
            files.add(name)
            if item.isdir():
                continue
            parent, sep, suffix = name.partition('/')
            if name in expected:
                root, rel = '', name
            elif not exact and sep and suffix in expected:
                root, rel = parent, suffix
            else:
                require(not exact, 'Unexpected module control file')
                continue
            require(prefix in (None, root) and rel not in matched, 'Ambiguous source archive root')
            prefix = root
            with archive.extractfile(item) as content:
                matched[rel] = hash_stream(content)
            require(matched[rel] == expected[rel], 'Source archive input mismatch: ' + rel)
    require(matched == expected, 'Incomplete source archive inputs')


def verify_sbom(path, amr_sha):
    maximum = 64 * MAX_METADATA
    with path.open('rb') as stream:
        sbom = json_data(stream.read(maximum + 1), maximum)
    require(re.fullmatch(r'SPDX-2\.[0-9]+', sbom['spdxVersion']) and
            any(check['algorithm'] == 'SHA256' and check['checksumValue'].lower() == amr_sha
                for section in ('packages', 'files') for row in sbom.get(section, [])
                for check in row.get('checksums', [])), 'SPDX JSON lacks the AMR SHA256')


def verify_assets(root, index, inspected):
    facts, inputs, controls, payload = inspected
    assets = validate_assets(index)
    facts = dict(facts, stock_source=dict(facts['stock_source'], bytes=index['stock_source']['bytes']))
    for key in ('module_controls', 'kernel419_source', 'app_source', 'sbom', 'third_party_sources'):
        if key in index:
            facts[key] = index[key]
    # Reconstruct every AMR-derived field, including types and exact scope.
    require(json.dumps(facts, sort_keys=True, allow_nan=False) == json.dumps(index, sort_keys=True, allow_nan=False),
            'Source index does not match AMR evidence')
    for item in assets:
        path = heap.regular(root / item['file'])
        require(path.stat().st_size == item['bytes'], 'Asset size mismatch: ' + path.name)
        if item is index['stock_source']:
            verify_stock_source(path, index, payload=payload)
            continue
        require(heap.sha(path) == item['sha256'], 'Asset SHA256 mismatch: ' + path.name)
        if item is index.get('kernel419_source'):
            require(item['sha256'] == legacy.KERNEL['snapshot_sha256'], 'Wrong 4.19 upstream source snapshot')
        elif item is index['module_controls']:
            verify_source_tar(path, controls, exact=True)
        elif item is index.get('app_source'):
            verify_source_tar(path, inputs, exact=False)
        elif item is index.get('sbom'):
            verify_sbom(path, index['amr_sha256'])


def report(index, check_current):
    return dict(version=index['version'], index_valid=True, amr_verified=True, amr_sha256=index['amr_sha256'],
                modules_verified=sorted(index['modules']), stock_archive_verified=True,
                kernel419_snapshot_verified='kernel419_source' in index, current_pins_checked=check_current,
                app_source_inputs_verified='app_source' in index, sbom_amr_checksum_verified='sbom' in index,
                third_party_assets_hashed=len(index.get('third_party_sources', [])),
                third_party_correspondence_verified=False, whole_product_source_verified=False,
                rebuild_performed=False, hardware_tested=False)


CHECK_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError, AssertionError, OSError,
                EOFError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, zlib.error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', type=Path, required=True)
    parser.add_argument('--amr', type=Path, help='Required for v2; all source assets must be beside the index')
    parser.add_argument('--stock-source', type=Path, help='Separate stock archive for historical v1 only')
    parser.add_argument('--check-current', action='store_true')
    args = parser.parse_args()
    try:
        index = load_index(args.index)
        if index['schema'] == V2:
            require(args.amr and not args.stock_source, 'v2 requires --amr and assets beside --index')
            inspected = inspect_amr(args.amr, check_current=args.check_current, expected_sha=index['amr_sha256'])
            verify_assets(args.index.parent, index, inspected)
            print(json.dumps(report(index, args.check_current), indent=2))
            return 0
        if args.check_current:
            verify_current(index)
        if args.stock_source:
            verify_stock_source(args.stock_source, index)
        if args.amr:
            verify_amr(args.amr, index, check_current=args.check_current)
        print(json.dumps(dict(version=index['version'], index_valid=True,
                              amr_verified=args.amr is not None,
                              stock_archive_verified=args.stock_source is not None,
                              current_pins_checked=args.check_current,
                              rebuild_performed=False, hardware_tested=False), indent=2))
    except CHECK_ERRORS as error:
        print('Source delivery check failed: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
