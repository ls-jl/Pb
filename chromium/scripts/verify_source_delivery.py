#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Read-only checks for the normal Mali source index, AMR and source archive.

Never downloads, extracts, builds, installs or approves a kernel module.
Historical artifacts are checked against their index, not today's source pins.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
import system_heap_inputs as heap

STOCK_MODULES = {'bifrost_kbase.ko', 'pen_gpu_power.ko', 'pen_gpu_platform.ko'}
ALL_MODULES = STOCK_MODULES | {'pen_system_heap.ko'}
RUNTIME = 'assets/browser-runtime/'
MAX_METADATA = 1024 * 1024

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
        require(key not in result, 'Duplicate JSON key: ' + key)
        result[key] = value
    return result


def json_data(data):
    require(len(data) <= MAX_METADATA, 'Oversized JSON metadata')
    return json.loads(data, object_pairs_hook=pairs)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hash_stream(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def sha_field(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value),
            'Invalid SHA256 field')


def load_index(path):
    with Path(path).open('rb') as stream:
        row = json_data(stream.read(MAX_METADATA + 1))
    require(isinstance(row, dict) and row.get('schema') == 'pb-development-test-source-index-v1',
            'Unknown index schema')
    require(isinstance(row.get('version'), str) and
            re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', row['version']),
            'Invalid release version')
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
    return row


def verify_stock_source(path, index):
    stock = index['stock_source']
    require(Path(path).stat().st_size == stock['bytes'], 'Source archive size mismatch')
    with Path(path).open('rb') as raw:
        require(hash_stream(raw) == stock['sha256'], 'Source archive SHA256 mismatch')
        raw.seek(0)
        manifests = []
        # Stream the fixed archive, including its large Git pack, without extracting it.
        with tarfile.open(fileobj=raw, mode='r|gz') as archive:
            for item in archive:
                if item.name == 'SOURCE-MANIFEST.json':
                    require(item.isfile() and item.size <= MAX_METADATA, 'Invalid source manifest member')
                    with archive.extractfile(item) as content:
                        manifests.append(content.read(MAX_METADATA + 1))
        require(len(manifests) == 1, 'Missing or duplicate source manifest')
    data = manifests[0]
    require(digest(data) == stock['source_manifest_sha256'], 'Source manifest SHA256 mismatch')
    manifest = json_data(data)
    require(manifest.get('kind') == 'stock-gpu-matching-source-kit-v2' and
            manifest.get('target') == 'g17-reset-refs' and manifest.get('diagnostic_only') is False,
            'Not the normal stock source cohort')
    require(manifest['upstream'] == index['kernel_upstream'] and
            manifest['module_hashes'] == {name: index['modules'][name] for name in STOCK_MODULES},
            'Source manifest kernel/module binding mismatch')


def zip_bytes(archive, name):
    item = archive.getinfo(name)
    require(item.file_size <= MAX_METADATA, 'Oversized source metadata: ' + name)
    return archive.read(item)


def heap_sources(data):
    names = HEAP_113_NAMES if digest(data) == HEAP_113_SHA256 else heap.SOURCE_NAMES
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for item in archive:
            require(item.name in names and item.name not in result and
                    item.isfile() and item.size <= MAX_METADATA, 'Invalid allocator source member')
            with archive.extractfile(item) as content:
                result[item.name] = content.read(MAX_METADATA + 1)
    require(set(result) == set(names), 'Incomplete allocator preferred source')
    return result


def verify_amr(path, index, *, check_current=False):
    with Path(path).open('rb') as raw:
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
    import gpu_owner_inputs as gpu
    require({name: row['sha256'] for name, row in gpu.pins().items()} ==
            {name: index['modules'][name] for name in STOCK_MODULES}, 'Current stock module pins differ')
    pins = gpu.source_pins()
    require(pins['archive_sha256'] == index['stock_source']['sha256'] and
            pins['manifest_sha256'] == index['stock_source']['source_manifest_sha256'],
            'Current stock source pins differ')
    require(heap.pins()['sha256'] == index['modules']['pen_system_heap.ko'] and
            digest(heap.source_archive()) == index['allocator']['sha256'], 'Current allocator pins differ')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', type=Path, required=True)
    parser.add_argument('--amr', type=Path)
    parser.add_argument('--stock-source', type=Path)
    parser.add_argument('--check-current', action='store_true')
    args = parser.parse_args()
    try:
        index = load_index(args.index)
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
    except (ValueError, KeyError, TypeError, OSError, tarfile.TarError, zipfile.BadZipFile) as error:
        print('Source delivery check failed: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
