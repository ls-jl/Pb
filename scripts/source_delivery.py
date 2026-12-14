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
"""Seal or verify a private, offline source delivery; never publish or deploy."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'chromium/scripts'))
import verify_source_delivery as delivery
from verify_source_delivery import require

SCHEMA = 'pb-offline-source-delivery-v1'
INDEX = 'offline-source-index.json'
SOURCE_INDEX = 'source-index.json'
# These limits are part of the format, not assertions supplied by a producer.
LIMITS = dict(whole_product_source_verified=False, third_party_correspondence_verified=False,
              rights_confirmed=False, public_release_approved=False,
              rebuild_performed=False, hardware_tested=False)


def real_directory(path):
    root = Path(path).absolute()
    require(root.resolve(strict=True) == root and root.is_dir(), 'Expected a real delivery directory')
    return root


def describe(path):
    path = delivery.heap.regular(path)
    require(path.stat().st_nlink == 1, 'Hard-linked delivery asset: ' + path.name)
    return dict(bytes=path.stat().st_size, sha256=delivery.heap.sha(path))


def inventory(root):
    """A flat, exact inventory; never follow directories, links or special files."""
    files = {}
    for path in sorted(root.iterdir()):
        if path.name == INDEX:
            continue
        if path.name != SOURCE_INDEX:
            delivery.asset_name(path.name)
        files[path.name] = describe(path)
    require(SOURCE_INDEX in files, 'Missing source-index.json')
    return files


def check_sums(root, files):
    # Preserve and check the companion's existing manifest; it predates this envelope.
    if 'SHA256SUMS' in files:
        expected = ''.join(row['sha256'] + '  ' + name + '\n'
                           for name, row in sorted(files.items()) if name != 'SHA256SUMS').encode('ascii')
        with delivery.heap.regular(root / 'SHA256SUMS').open('rb') as stream:
            require(stream.read(len(expected) + 1) == expected, 'Companion SHA256SUMS mismatch')


def check_sources(root, amr, expected_amr_sha256, check_current):
    delivery.sha_field(expected_amr_sha256)
    index = delivery.load_index(root / SOURCE_INDEX)
    require(index['schema'] == delivery.V2, 'Only v2 source deliveries can be sealed')
    require(index['amr_sha256'] == expected_amr_sha256, 'Source index targets another AMR SHA256')
    inspected = delivery.inspect_amr(amr, check_current=check_current, expected_sha=expected_amr_sha256)
    delivery.verify_assets(root, index, inspected)
    return index


def components(index):
    return dict(module_source_evidence=dict(status='verified', modules=sorted(index['modules'])),
                app_launch_inputs=dict(status='verified' if 'app_source' in index else 'incomplete'),
                sbom_amr_checksum=dict(status='verified' if 'sbom' in index else 'incomplete'),
                third_party_correspondence=dict(status='incomplete',
                                                assets_hashed=len(index.get('third_party_sources', []))),
                external_build_and_relink_materials=dict(status='incomplete'),
                rights_review=dict(status='incomplete'), whole_product_source=dict(status='incomplete'))


def envelope(index, files):
    return dict(schema=SCHEMA, amr_sha256=index['amr_sha256'], appid=index['appid'],
                version=index['version'], source_index=SOURCE_INDEX, files=files, limits=dict(LIMITS),
                delivery_status='incomplete', components=components(index))


def encode(row):
    data = (json.dumps(row, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('ascii')
    require(len(data) <= delivery.MAX_METADATA, 'Oversized offline source index')
    return data


def result(root, index, raw, files, check_current):
    report = delivery.report(index, check_current)
    # Do not trust affirmative claims about correspondence in an attached index.
    report.update(LIMITS)
    report.update(offline_inventory_verified=True, assets_hashed=len(files),
                  index=str(root / INDEX), index_sha256=delivery.digest(raw),
                  sha256sums_verified='SHA256SUMS' in files, delivery_status='incomplete',
                  components=components(index),
                  incomplete_components=[name for name, row in components(index).items()
                                         if row['status'] == 'incomplete'])
    return report


def seal(root, amr, expected_amr_sha256, *, check_current=False):
    root = real_directory(root)
    target = root / INDEX
    require(not target.exists() and not target.is_symlink(), 'Offline source index already exists')
    files = inventory(root)
    check_sums(root, files)
    index = check_sources(root, amr, expected_amr_sha256, check_current)
    require(inventory(root) == files, 'Delivery changed during sealing')
    raw = encode(envelope(index, files))
    # Exclusive creation also rejects a competing sealer; no existing file is overwritten.
    with target.open('xb') as stream:
        stream.write(raw)
    return result(root, index, raw, files, check_current)


def load_envelope(path, expected_index_sha256):
    delivery.sha_field(expected_index_sha256)
    delivery.heap.regular(path)
    require(path.stat().st_nlink == 1, 'Hard-linked offline source index')
    with path.open('rb') as stream:
        raw = stream.read(delivery.MAX_METADATA + 1)
    require(delivery.digest(raw) == expected_index_sha256, 'Offline source index SHA256 mismatch')
    row = delivery.json_data(raw)
    require(set(row) == {'schema', 'amr_sha256', 'appid', 'version', 'source_index', 'files', 'limits',
                        'delivery_status', 'components'}
            and row['schema'] == SCHEMA and row['source_index'] == SOURCE_INDEX,
            'Unknown offline source index format')
    require(row['delivery_status'] == 'incomplete', 'Unsupported complete-delivery claim')
    require(encode(row['limits']) == encode(LIMITS), 'Unsupported offline source assurance claims')
    delivery.sha_field(row['amr_sha256'])
    require(isinstance(row['files'], dict) and SOURCE_INDEX in row['files'], 'Missing source index inventory')
    for name, info in row['files'].items():
        require(name != INDEX, 'Self-referential offline inventory')
        if name != SOURCE_INDEX:
            delivery.asset_name(name)
        require(isinstance(info, dict) and set(info) == {'bytes', 'sha256'} and
                type(info['bytes']) is int and info['bytes'] >= 0, 'Invalid offline asset descriptor')
        delivery.sha_field(info['sha256'])
    return row, raw


def verify(root, amr, expected_amr_sha256, expected_index_sha256, *, check_current=False):
    root = real_directory(root)
    delivery.sha_field(expected_amr_sha256)
    row, raw = load_envelope(root / INDEX, expected_index_sha256)
    require(row['amr_sha256'] == expected_amr_sha256, 'Offline source index targets another AMR SHA256')
    files = inventory(root)
    require(files == row['files'], 'Offline inventory mismatch: missing, extra or changed asset')
    check_sums(root, files)
    index = check_sources(root, amr, expected_amr_sha256, check_current)
    require(encode(row) == encode(envelope(index, files)), 'Offline source index does not match AMR evidence')
    require(inventory(root) == files and delivery.heap.sha(root / INDEX) == expected_index_sha256,
            'Delivery changed during verification')
    return result(root, index, raw, files, check_current)


def build(args):
    # Keep the existing builder's receipt, committed-source and pin gates intact.
    import build_source_companion as companion
    delivery.sha_field(args.expected_amr_sha256)
    require(delivery.heap.sha(delivery.heap.regular(args.amr)) == args.expected_amr_sha256,
            'AMR SHA256 mismatch before companion build')
    built = companion.build(args)
    root = Path(built['index']).parent
    sealed = seal(root, args.amr, args.expected_amr_sha256, check_current=True)
    checked = verify(root, args.amr, args.expected_amr_sha256, sealed['index_sha256'], check_current=True)
    return dict(checked, companion_built=True, post_build_verified=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('seal', 'verify', 'build'):
        sub = commands.add_parser(command)
        sub.add_argument('--amr', type=Path, required=True)
        sub.add_argument('--expected-amr-sha256', required=True)
        if command == 'build':
            for name in ('heap-inputs', 'stock-kit', 'output-root'):
                sub.add_argument('--' + name, type=Path, required=True)
            sub.add_argument('--package-receipt', type=Path)
            sub.add_argument('--kernel419-source', type=Path)
        else:
            sub.add_argument('--directory', type=Path, required=True)
            sub.add_argument('--check-current', action='store_true')
        if command == 'verify':
            sub.add_argument('--expected-index-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        require(sys.flags.optimize == 0, 'Run without -O')
        if args.command == 'build':
            if args.package_receipt is None:
                args.package_receipt = args.amr.parent / 'package-receipt.json'
            report = build(args)
        elif args.command == 'seal':
            report = seal(args.directory, args.amr, args.expected_amr_sha256, check_current=args.check_current)
        else:
            report = verify(args.directory, args.amr, args.expected_amr_sha256, args.expected_index_sha256,
                            check_current=args.check_current)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except delivery.CHECK_ERRORS + (subprocess.SubprocessError, UnicodeError) as error:
        print('Offline source delivery failed: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
