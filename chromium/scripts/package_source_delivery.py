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
"""Package existing normal Pb module sources in a new local directory. No builds."""
import argparse
import gzip
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile

import verify_source_delivery as delivery
from verify_source_delivery import heap, legacy, require


def metadata(path):
    with heap.regular(path).open('rb') as stream:
        return delivery.json_data(stream.read(delivery.MAX_METADATA + 1))


def check_stage(build, profile, facts, inputs):
    name = Path(profile.MODULE).name
    files = facts['allocators'][name]['files']
    record = metadata(build / 'receipt.json')
    checks = {'receipt.json': files['BUILD-RECEIPT.json'], 'module/' + name: facts['modules'][name]['sha256'],
              'kernel-out/.config': profile.CONFIG_SHA,
              'module/.' + Path(name).stem + '.o.cmd': record['command_record_sha256']}
    if profile is legacy:
        checks.update({n: files[n] for n in (*legacy.LICENSES, 'reference.config')})
        checks.update(delivery.legacy_stage_hashes(record))
        compiled = legacy.COMPILED_NAMES
    else:
        compiled = [n for n in heap.SOURCE_NAMES if n.endswith(('.h', '.c')) or n == 'Makefile']
    for source in compiled:
        checks[delivery.stage_source(profile, source)] = inputs[profile.SOURCE_ROOT + source]
    for rel, sha in checks.items():
        require(heap.sha(heap.regular(build / rel)) == sha, 'Changed heap input: ' + name + '/' + rel)
    heap.verify_host_audit(build, record, profile.pins(), legacy=profile is legacy)


def check_kit(kit, stock, payload):
    require(heap.sha(heap.regular(kit / 'SOURCE-MANIFEST.json')) == stock['source_manifest_sha256'],
            'Wrong GPU source kit')
    require({p.relative_to(kit).as_posix() for p in kit.rglob('*')} == set(payload) | {'SOURCE-MANIFEST.json'},
            'GPU source kit inventory mismatch')
    for name, entry in payload.items():
        path = kit / name
        if entry['kind'] == 'directory':
            require(path.is_dir() and not path.is_symlink(), 'Invalid GPU source kit directory')
        else:
            require(heap.sha(heap.regular(path)) == entry['sha256'], 'GPU source kit input mismatch: ' + name)


def write_controls(path, controls):
    with path.open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.USTAR_FORMAT) as archive:
            for name, sha in sorted(controls.items()):
                data = heap.regular(delivery.PROJECT / name).read_bytes()
                require(delivery.digest(data) == sha, 'Changed source control: ' + name)
                item = tarfile.TarInfo(name)
                item.size = len(data)
                item.mode = 0o755 if name.endswith(('.py', '.sh')) else 0o644
                archive.addfile(item, io.BytesIO(data))


def describe(path):
    return dict(file=path.name, bytes=path.stat().st_size, sha256=heap.sha(path))


def copy_asset(root, source, name=None):
    source = heap.regular(source)
    target = root / delivery.asset_name(name or source.name)
    with source.open('rb') as raw, target.open('xb') as output:
        shutil.copyfileobj(raw, output)
    return describe(target)


def package(args):
    receipt = metadata(args.package_receipt or args.amr.parent / 'package-receipt.json')
    require(receipt['appid'] == delivery.APP_ID and receipt['diagnostics'] is False and
            receipt['diagnostic_capture'] is False, 'Expected normal Pb package receipt')
    delivery.sha_field(receipt['archive_sha256'])
    inspected = delivery.inspect_amr(args.amr, check_current=True, expected_sha=receipt['archive_sha256'])
    facts, inputs, controls, payload = inspected
    require(receipt['launch_contract_sha256'] == facts['launch_contract_sha256'] and
            receipt['runtime_manifest_sha256'] == facts['runtime_manifest_sha256'] and
            receipt['source_inputs'] == inputs, 'Unpaired AMR package receipt')
    with_419 = delivery.LEGACY_MODULE in facts['modules']
    require(with_419 == bool(args.kernel419_source), 'Supply --kernel419-source exactly for five modules')
    stages = metadata(args.heap_inputs)
    require(set(stages) == ({'510', '419'} if with_419 else {'510'}), 'Heap input scope mismatch')
    for key, path in stages.items():
        require(Path(path).is_absolute(), 'Expected absolute heap input directory')
        check_stage(Path(path), legacy if key == '419' else heap, facts, inputs)
    check_kit(args.stock_kit, facts['stock_source'], payload)
    stock = heap.regular(args.stock_kit.parent / delivery.STOCK_FILE)
    index = dict(facts, stock_source=dict(facts['stock_source'], bytes=stock.stat().st_size))
    root = args.output_dir.absolute()
    require(root.parent.resolve(strict=True) == root.parent, 'Linked output parent')
    root.mkdir(mode=0o700)
    try:
        copy_asset(root, stock)
        write_controls(root / delivery.CONTROL_FILE, controls)
        index['module_controls'] = describe(root / delivery.CONTROL_FILE)
        if with_419:
            index['kernel419_source'] = copy_asset(root, args.kernel419_source, delivery.KERNEL419_FILE)
        for field in ('app_source', 'sbom'):
            if getattr(args, field):
                index[field] = copy_asset(root, getattr(args, field))
        if args.third_party_source:
            index['third_party_sources'] = [copy_asset(root, p) for p in sorted(args.third_party_source)]
        delivery.verify_assets(root, index, inspected)
        data = (json.dumps(index, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
        require(len(data) <= delivery.MAX_METADATA, 'Oversized source index')
        with (root / 'source-index.json').open('xb') as output:
            output.write(data)
    except BaseException:
        shutil.rmtree(root)
        raise
    return dict(delivery.report(index, True), index=str(root / 'source-index.json'),
                index_sha256=delivery.digest(data), build_inputs_checked=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--amr', required=True, type=Path)
    parser.add_argument('--package-receipt', type=Path, help='Defaults to package-receipt.json beside AMR')
    parser.add_argument('--heap-inputs', required=True, type=Path, help='JSON mapping 510 and, if present, 419 to stages')
    parser.add_argument('--stock-kit', required=True, type=Path, help='source-kit directory beside stock-gpu-source.tar.gz')
    parser.add_argument('--kernel419-source', type=Path, help='Exact upstream .tar.gz, required for five modules')
    parser.add_argument('--output-dir', required=True, type=Path, help='New directory under an existing parent')
    parser.add_argument('--app-source', type=Path, help='Tar archive containing every launch source input')
    parser.add_argument('--sbom', type=Path, help='SPDX 2 JSON with AMR SHA256 checksum')
    parser.add_argument('--third-party-source', type=Path, action='append', help='Repeatable; file integrity only')
    args = parser.parse_args()
    try:
        print(json.dumps(package(args), indent=2))
    except delivery.CHECK_ERRORS as error:
        print('Source packaging failed: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
