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
"""Produce a private, offline review set for a normal Pb build. Never publish it."""
import argparse
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import package_source_delivery as modules
import verify_source_delivery as delivery
from verify_source_delivery import PROJECT, require
import package_launch as launch
from package_inputs import read

sys.path.insert(0, str(PROJECT/'scripts'))
import verify_source_material_set as materials

EXTRAS = {
    'AGENTS.md', 'COPYRIGHT', 'CLA.md', 'CONTRIBUTING.md', 'README.md', 'README.en.md',
    'TRADEMARKS.md', 'SERVICES.md', 'REUSE.toml', 'tools/CHROMIUM_SDK_INPUTS.md',
}
ALTERNATIVE = 'LicenseRef-Pb-Alternative'
ENGINE = delivery.RUNTIME + 'share/licenses/chromium-engine/'
BLOCKERS = [
    'Verify contribution rights and review ambiguous BSD headers against upstream.',
    'Falcon/HaasUI SDK redistribution and platform linking remain unconfirmed.',
    'Check Mali driver terms and third-party rights independently of the limited Pb AGPL linking permission.',
    'Supply exact external sources, build and relink materials as applicable, including FFmpeg and LGPL libraries.',
    'Distribution, sandbox and device acceptance remain separate. This directory is private evidence only.',
]


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=PROJECT)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True,
                               allow_nan=False) + '\n', encoding='utf-8')


def archive_inputs(contract):
    require(not git('status', '--porcelain', '--untracked-files=no'), 'Commit tracked edits before export')
    tracked = {}
    for item in git('ls-files', '--stage', '-z').split(b'\0'):
        if not item:
            continue
        header, raw = item.split(b'\t', 1)
        mode, blob, stage = header.split()
        require(mode in (b'100644', b'100755') and stage == b'0', 'Unsupported Git entry')
        tracked[raw.decode()] = (int(mode, 8) & 0o777, blob.decode())
    selected = set(contract) | EXTRAS | {n for n in tracked if n.startswith('docs/licensing/')}
    require(selected <= tracked.keys(), 'Missing or untracked source input')
    contents = {}
    for name in sorted(selected):
        mode, blob = tracked[name]
        data = read(PROJECT, name)
        validate_member(name, data)
        header = f'blob {len(data)}\0'.encode()
        require(hashlib.sha1(header + data).hexdigest() == blob, 'Uncommitted source: ' + name)
        if name in contract:
            require(delivery.digest(data) == contract[name], 'Unpaired launch input: ' + name)
        contents[name] = mode, data
    return contents


def validate_member(name, data):
    leaf = Path(name).name.lower()
    require(delivery.safe_relative(name) and not name.startswith(('extensions/', '.git/')) and
            not leaf.startswith('.env') and leaf not in ('package-receipt.json', 'browser-log-upload.json') and
            not leaf.endswith(('.key', '.pfx', '.p12', '.amr', '.ko', '.so', '.log')) and
            not data.startswith(b'\x7fELF') and
            not re.search(rb'(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----', data),
            'Excluded file in source selection: ' + name)


def write_tar(path, files):
    with tempfile.TemporaryFile() as raw:
        with tarfile.open(fileobj=raw, mode='w', format=tarfile.PAX_FORMAT) as tar:
            for name, (mode, data) in sorted(files.items()):
                item = tarfile.TarInfo(name)
                item.mode, item.size = mode, len(data)
                tar.addfile(item, io.BytesIO(data))
        raw.seek(0)
        with path.open('xb') as out:
            subprocess.run(['zstd', '-q', '-T1', '-c'], stdin=raw, stdout=out, check=True)
    delivery.verify_source_tar(path, {n: delivery.digest(t[1]) for n, t in files.items()}, exact=True)


def package(name, key, **fields):
    return dict(name=name, SPDXID='SPDXRef-'+key, downloadLocation='NOASSERTION',
                filesAnalyzed=False, licenseDeclared='NOASSERTION', licenseConcluded='NOASSERTION',
                copyrightText='NOASSERTION', **fields)


def sbom(archive, facts, notices, created):
    digest = facts['amr_sha256']
    artifact = package('Pb AMR', 'AMR', versionInfo=facts['version'],
                       checksums=[dict(algorithm='SHA256', checksumValue=digest)])
    pb = package('Eligible Pb original code only', 'PbOriginal')
    pb['licenseDeclared'] = 'AGPL-3.0-only OR ' + ALTERNATIVE
    packages = [artifact, pb]
    files, links, sha1s = [], [], []

    def contains(key):
        links.append(dict(spdxElementId=artifact['SPDXID'], relationshipType='CONTAINS',
                          relatedSpdxElement=key))

    contains(pb['SPDXID'])
    for i, row in enumerate(notices['components']):
        part = package(row['name'], 'Engine-' + str(i), sourceInfo='Chromium: ' + row['directory'],
                       licenseComments=row['license'] + ': ' + ', '.join(row['files']))
        packages.append(part)
        contains(part['SPDXID'])
    for item in sorted(archive.infolist(), key=lambda x: x.filename):
        if item.is_dir():
            continue
        key = 'SPDXRef-File-' + str(len(files))
        sha1, sha256 = hashlib.sha1(), hashlib.sha256()
        with archive.open(item) as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                sha1.update(chunk)
                sha256.update(chunk)
        sha1s.append(sha1.hexdigest())
        checks = [dict(algorithm='SHA1', checksumValue=sha1.hexdigest()),
                  dict(algorithm='SHA256', checksumValue=sha256.hexdigest())]
        files.append(dict(SPDXID=key, fileName='./'+item.filename, checksums=checks,
                          licenseConcluded='NOASSERTION', licenseInfoInFiles=['NOASSERTION'],
                          copyrightText='NOASSERTION'))
        contains(key)
    verification = hashlib.sha1(''.join(sorted(sha1s)).encode()).hexdigest()
    artifact.update(filesAnalyzed=True, packageVerificationCode=dict(packageVerificationCodeValue=verification),
                    licenseInfoFromFiles=['NOASSERTION'])
    return dict(spdxVersion='SPDX-2.3', SPDXID='SPDXRef-DOCUMENT', name='Pb-'+facts['version'],
                documentNamespace='https://github.com/ls-jl/Pb/spdx/'+digest,
                dataLicense='CC0-1.0', creationInfo=dict(created=created, creators=['Tool: Pb-companion-1']),
                documentDescribes=[artifact['SPDXID']], packages=packages, files=files, relationships=links,
                hasExtractedLicensingInfos=[dict(licenseId=ALTERNATIVE,
                    extractedText=read(PROJECT, 'LICENSES/'+ALTERNATIVE+'.txt').decode())])


def build(args):
    require(sys.flags.optimize == 0, 'Run without -O')
    receipt = json.loads(args.package_receipt.read_bytes(), object_pairs_hook=launch.unique_object)
    contract = launch.verify_launch_archive(args.amr, receipt)
    require(not receipt['diagnostics'] and not receipt['diagnostic_capture'], 'Normal AMR required')
    head = git('rev-parse', 'HEAD').decode().strip()
    epoch = int(git('show', '-s', '--format=%ct', head))
    date = dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with zipfile.ZipFile(args.amr) as archive:
        runtime = json.loads(archive.read(launch.RUNTIME_MANIFEST_PATH))
    omitted = materials.exclusions(materials.reviewed_files(PROJECT), contract, runtime)
    files = archive_inputs(materials.selected_inputs(contract, runtime))
    require(all(name not in omitted and delivery.digest(data) not in omitted.values()
                for name, (_, data) in files.items()), 'Excluded material in module source')
    inspected = delivery.inspect_amr(args.amr, check_current=True, expected_sha=receipt['archive_sha256'])
    facts = inspected[0]
    digest = facts['amr_sha256']
    output = args.output_root.absolute()
    require(output.resolve() == output and not output.is_relative_to(PROJECT), 'Use a separate real directory')
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = output / digest
    require(not os.path.lexists(dest), 'Output already exists: '+str(dest))
    with tempfile.TemporaryDirectory(dir=output, prefix='.build-') as work:
        root = Path(work)
        args.output_dir = root / 'ready'
        args.app_source = root / 'pb-source.tar.zst'
        args.sbom = root / 'sbom.spdx.json'
        write_tar(args.app_source, files)
        patches = {k: v for k, v in files.items() if k.startswith(
            ('chromium/patches/', 'chromium/dependency-patches/'))}
        write_tar(root/'chromium-patches.tar.zst', patches)
        pins = json.loads(files['chromium/sources.json'][1])
        with zipfile.ZipFile(args.amr) as archive:
            rt = json.loads(archive.read(launch.RUNTIME_MANIFEST_PATH))
            engine = json.loads(archive.read(ENGINE+'notice-manifest.json'))
            require(engine['source_revision'] == pins['chromium']['revision'], 'Wrong engine revision')
            for name, info in engine['license_files'].items():
                require(delivery.digest(archive.read(ENGINE+'original-notices/'+name)) == info['sha256'],
                        'Engine notice mismatch: ' + name)
            write_json(args.sbom, sbom(archive, facts, engine, date))
        metadata = dict(amr_sha256=digest, version=facts['version'], appid=facts['appid'], revision=head)
        write_json(root/'chromium-source-index.json', dict(metadata, chromium=pins['chromium'],
            patched_dependencies=pins['patched_dependencies'], meta_rockchip=pins['meta_rockchip'],
            patches={n: delivery.digest(row[1]) for n, row in patches.items()},
            overlays={n: delivery.digest(row[1]) for n, row in files.items() if n.endswith('/overlay.json')},
            gn_inputs=rt['engine_build']['inputs'], target=rt['production_dependencies']['target'],
            dependencies=rt['production_dependencies']['dependencies']))
        write_json(root/'third-party-source-index.json', dict(metadata, components=engine['components'],
            notices=engine['license_files'], source_pins=pins,
            review=json.loads(files['docs/licensing/third-party-components.json'][1]),
            runtime_licenses={r['path']: r['sha256'] for r in rt['files']
                              if r['path'].startswith(('licenses/', 'share/licenses/'))},
            review_required=BLOCKERS, public_release_approved=False))
        write_json(root/'kernel-source-index.json', dict(metadata, modules=facts['modules'],
            kernel_upstream=facts['kernel_upstream'], allocators=facts['allocators'],
            controls=delivery.CONTROL_FILE, stock_archive=delivery.STOCK_FILE,
            legacy_kernel=delivery.KERNEL419_FILE if args.kernel419_source else None))
        (root/'build-instructions.md').write_text(
            '# Pb ' + facts['version'] + ' / private source review\n\n'
            'AMR SHA256: ' + digest + '\n\nLocal Pb revision: ' + head + '\n\n'
            'Verify SHA256SUMS and the AMR against a trusted record first. The checksums are not signatures. '
            'Extract pb-source.tar.zst in an empty directory. It contains all launch-contract inputs, '
            'the applied and historical patch sets (use the series files), and selected legal and build '
            'documentation. It is not a complete Git checkout. See chromium/source-delivery/README.md '
            'for the module verifier. The stock archive and embedded heap sources are both needed.\n\n'
            'Use README.md, tools/CHROMIUM_SDK_INPUTS.md and chromium/README.md to provision '
            'the external ARM64 toolchain, pinned upstream sources, GN dependencies, GPU stage, '
            'MPP inputs and host tools. Run npm ci, npm run build:engine, npm run build:platform and '
            'the documented native builds. Assemble the matching private runtime, then run '
            'chromium/build_miniapp.py with the matched JSAPI. Supply no production secrets. '
            'External inputs are not all included; this is not proof of a reproducible build.\n\n'
            '## Outstanding review\n\n' + ''.join('- '+item+'\n' for item in BLOCKERS), encoding='utf-8')
        args.third_party_source = [p for p in root.iterdir() if p not in (args.app_source, args.sbom)]
        report = modules.package(args)
        index = delivery.load_index(args.output_dir/'source-index.json')
        delivery.verify_assets(args.output_dir, index, inspected)
        require(git('rev-parse', 'HEAD').decode().strip() == head and
                launch.digest(args.amr) == digest, 'Input changed during packaging')
        sums = ''.join(launch.digest(p)+'  '+p.name+'\n' for p in sorted(args.output_dir.iterdir()))
        (args.output_dir/'SHA256SUMS').write_text(sums, encoding='ascii')
        args.output_dir.rename(dest)
        return dict(report, index=str(dest/'source-index.json'), revision=head, public_release_approved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('amr', 'heap-inputs', 'stock-kit', 'output-root'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--package-receipt', type=Path)
    parser.add_argument('--kernel419-source', type=Path)
    args = parser.parse_args()
    if not args.package_receipt:
        args.package_receipt = args.amr.parent / 'package-receipt.json'
    try:
        print(json.dumps(build(args), indent=2))
    except delivery.CHECK_ERRORS + (subprocess.SubprocessError,) as exc:
        sys.exit('Companion rejected: ' + str(exc))


if __name__ == '__main__':
    main()
