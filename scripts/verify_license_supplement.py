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
"""Read-only verification of private source supplements selected by AMR digest."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

RECORD = Path(__file__).resolve().parents[1]/'docs/licensing/linked-source.json'
CURRENT = RECORD.with_name('linked-source-3c1a49d7.json')
RECORDS = {
    '3e75a9279b2f9be755ef9782a174eacc7baebe905d985883d52d55a0f55fd748':
        (RECORD.with_name('linked-source-3e75a927.json'),
         '65e35a8319abdb0d9ca53fdf7b0f05050ffe17b0629be95823e57be3c78668c1'),
    '87d057a5e485bab97bf9451a7979d40b1c5803c4c3d6c9c77ce7f700961ccc25':
        (RECORD, '753e2558725b76826cbb12c1d5064666c47b697b5d281357de22d112aea0203e'),
    '3c1a49d7712557e803c3f8166bfd371db79dbeedf0eb84c6a9c2e8f6561fa051':
        (CURRENT, 'c1887a4380e568d7b79ffac56329966259282a7b35549ba6b004b0abedaa6172'),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def select_record(amr_hash):
    require(amr_hash in RECORDS, 'Unreviewed AMR digest')
    path, pin = RECORDS[amr_hash]
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == pin, 'Changed source record')
    record = json.loads(data)
    require(record['amr_sha256'] == amr_hash and not record['limits']['public_release_approved'],
            'Different AMR or distribution scope')
    return record


def inventory(root, evidence):
    sums = root/'SHA256SUMS'
    require(not sums.is_symlink() and sha(sums) == evidence['supplement_sha256sums'],
            'Changed supplement checksum file')
    actual = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'Unexpected link in supplement')
        if path != sums and not path.is_dir():
            require(path.is_file(), 'Expected a regular file')
            actual[path.relative_to(root).as_posix()] = sha(path)
    expected = ''.join(h+'  '+name+'\n' for name, h in actual.items())
    require(len(actual) == evidence['files'] and sums.read_bytes() == expected.encode(),
            'Missing, extra or changed supplement files')
    return actual


def check_archives(root, expected):
    def read_tar(path, prefix):
        with subprocess.Popen(['zstd', '-qdc', '--', path], stdout=subprocess.PIPE) as p:
            with tarfile.open(fileobj=p.stdout, mode='r|') as archive:
                for member in archive:
                    if member.isdir() and member.name == prefix.rstrip('/'):
                        continue
                    require(member.name.startswith(prefix) and '..' not in member.name.split('/'),
                            'Unexpected path in authenticated archive')
                    if member.isdir():
                        continue
                    require(member.isfile(), 'Unexpected linked tar input')
                    with archive.extractfile(member) as stream:
                        yield member.name[len(prefix):], stream
            while p.stdout.read(1024*1024):
                pass
            require(p.wait() == 0, 'Incomplete compressed stream')

    files = {}
    record = None
    for name, stream in read_tar(root/'engine/ffmpeg-kit.tar.zst', 'ffmpeg-kit/'):
        if name == 'relink.json':
            require(record is None, 'Duplicate kit manifest')
            raw = stream.read()
            record_sha = hashlib.sha256(raw).hexdigest()
            record = json.loads(raw)
        else:
            require(name not in files, 'Duplicate kit member')
            files[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    require(record is not None and record['files'] == files, 'Kit inventory mismatch')
    require(record['amr_sha256'] == expected['amr_sha256'] and
            all(record[k] == v for k, v in expected['ffmpeg'].items()), 'Kit identity mismatch')
    require(len(record['commands']) == len(record['ffmpeg_objects']) == expected['tests']['original']['objects'],
            'Missing FFmpeg compile actions')
    require(not any('/obj/third_party/ffmpeg/' in k for k in files), 'Prebuilt FFmpeg in kit')
    prefix = 'source/third_party/ffmpeg/'
    sources = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)}
    require(len(sources) == record['ffmpeg_source_files'], 'Missing FFmpeg source inputs')
    if 'ffmpeg_marker' in expected['tests']:
        inputs = json.loads((root/'review/ffmpeg-inputs.json').read_bytes())
        require(inputs['dependencies'].items() <= sources.items() and
                inputs['compile_members'] == len(record['commands']) and
                inputs['config'] == record['config'] and
                inputs['crc_sha256'] == sources['libavutil/aarch64/crc.S'],
                'Different reviewed FFmpeg inputs')
    if 'review' in expected:
        crc = expected['review']['ffmpeg_crc']
        require(sources.get(crc['path']) == crc['original'] and
                record['ffmpeg_objects']['crc.o'] == crc['object_sha256'] and
                any('../../third_party/ffmpeg/'+crc['path'] in cmd and cmd[-1].endswith('/crc.o')
                    for cmd in record['commands']), 'Missing CRC source or compile action')
        details = json.loads((root/'review/origin-details.json').read_bytes())
        require(details['amr_sha256'] == expected['amr_sha256'] and
                details['ffmpeg']['dependencies'].items() <= sources.items(), 'Unmatched selected FFmpeg source')
    for name, stream in read_tar(root/'engine/ffmpeg-ad41607c6189.tar.zst', 'ffmpeg/'):
        require(sources.pop(name, None) == hashlib.file_digest(stream, 'sha256').hexdigest(),
                'FFmpeg source differs from kit: '+name)
    require(not sources, 'Incomplete standalone FFmpeg source')
    if 'native' in expected:
        native, hashes = None, {}
        for name, stream in read_tar(root/'engine/lgpl-objects.tar.zst', 'lgpl-objects/'):
            if name == 'objects.json':
                raw = stream.read()
                require(native is None and hashlib.sha256(raw).hexdigest() == expected['native']['manifest'],
                        'Unexpected native replacement manifest')
                native = json.loads(raw)
            else:
                require(name not in hashes, 'Duplicate replacement member')
                hashes[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(native is not None and native['files'] == hashes, 'Incomplete native replacement kit')
        check_native(expected, files, record_sha, native)
    return len(files)


def check_native(expected, files, record_sha, native):
    schema = expected['native'].get('schema', 'pb-native-replacement-v1')
    require(schema in ('pb-native-replacement-v1', 'pb-native-replacement-v2') and
            native['schema'] == schema and
            native['kit_manifest_sha256'] == record_sha == expected['native']['kit_manifest'] and
            native['amr_sha256'] == expected['amr_sha256'],
            'Replacement kit targets another engine')
    prefix = 'source/out/dictpen-arm64/'
    roots = tuple(prefix+'obj/third_party/'+p+'/' for p in ('blink', 'wayland-protocols', 'speech-dispatcher'))
    if schema == 'pb-native-replacement-v2':
        roots += (prefix+'obj/v8/libm/',)
        require(any(k.startswith(roots[-1]) and k.endswith('.o') for k in files), 'Missing V8 libm')
    selected = {k[len(prefix):]: v for k, v in files.items() if k.startswith(roots) and k.endswith('.o')}
    require(len(selected) == expected['native']['objects'] and native['objects'] == selected and
            native['compile'].keys() == selected.keys() | {'obj/build/modules/system/module.pcm'},
            'Missing or different native object')


def verify_notices(z, prefix):
    base = prefix+'share/licenses/chromium-engine/'
    report = json.loads(z.read(base+'notice-manifest.json'))
    require(report['discovery_complete'] and not report['upstream_had_errors'],
            'Incomplete engine notices')
    files = report['license_files']
    components = report['components']
    require(components and all(c['files'] for c in components) and
            {f for c in components for f in c['files']} == files.keys(),
            'Unmatched engine component notices')
    expected = {'original-notices/'+name: row['sha256'] for name, row in files.items()}
    require(expected.items() <= report['outputs'].items(), 'Missing original notices')
    for name, pin in report['outputs'].items():
        with z.open(base+name) as data:
            require(hashlib.file_digest(data, 'sha256').hexdigest() == pin, 'Changed notice: '+name)
    return dict(components=len(components), original_notices=len(files))


def check(root, amr, companion):
    evidence = select_record(sha(amr))
    index = companion/'source-index.json'
    require(sha(index) == evidence['source_index_sha256'] and
            json.loads(index.read_bytes())['amr_sha256'] == evidence['amr_sha256'], 'Different v2 index')
    files = inventory(root, evidence)
    if 'native' in evidence:
        require(files['engine/lgpl-objects.tar.zst'] == evidence['native']['archive'], 'Wrong replay kit')
    if 'ffmpeg_marker' in evidence['tests']:
        require(json.loads((root/'review/replays.json').read_bytes()) == evidence['tests'],
                'Different engine or MPP replay report')
    elif 'native' in evidence:
        require(files['review/origin-details.json'] == evidence['review']['details'] and
                files['review/upstream-crc-2f2d6f2.S'] == evidence['review']['ffmpeg_crc']['corrected'],
                'Changed upstream correction evidence')
    for path, key in [('debian/manifest.json', 'debian_manifest'), ('linked/manifest.json', 'linked_manifest'),
                      ('engine/ffmpeg-kit.tar.zst', 'kit'), ('engine/ffmpeg-ad41607c6189.tar.zst', 'ffmpeg_source')]:
        require(files[path] == evidence[key], 'Mismatched '+key)
    deb = json.loads((root/'debian/manifest.json').read_bytes())
    other = json.loads((root/'linked/manifest.json').read_bytes())
    require(deb['amr_sha256'] == other['amr_sha256'] == evidence['amr_sha256'] and
            deb['revision'] == evidence['revision'], 'Different source binding')
    packages = set()
    for package in deb['packages']:
        require(not package['errors'], 'Incomplete Debian package')
        packages.add((package['package'], package['version']))
        for name, info in package['files'].items():
            require(files['debian/'+name] == info['sha256'], 'Mismatched Debian file')
    payload = {}
    for name, row in deb['libraries'].items():
        require(tuple(row['origin']['source']) in packages, 'Missing Debian source for '+name)
        payload['lib/'+name] = row['sha256']
    for name, row in other['libraries'].items():
        require(name not in payload, 'Duplicate library attribution')
        payload[name] = row['sha256']
    if 'native' in evidence:
        require(evidence['tests']['mpp_original']['output'] ==
                {name: row['sha256'] for name, row in other['libraries'].items() if row['source'] == 'mpp'},
                'Wrong MPP replay outputs')
    require(all(files['linked/'+k] == v for k, v in other['files'].items()), 'Mismatched linked source')
    with zipfile.ZipFile(amr) as z:
        prefix = 'assets/browser-runtime/'
        notices = verify_notices(z, prefix) if 'ffmpeg_marker' in evidence['tests'] else None
        actual = {n[len(prefix):] for n in z.namelist() if n.startswith(prefix+'lib/') and not n.endswith('/')}
        require(actual == {k for k in payload if k.startswith('lib/')}, 'Incomplete runtime lib/ coverage')
        for name, expected in {**payload, 'pen_browser': evidence['ffmpeg']['pen_browser_sha256']}.items():
            with z.open(prefix+name) as data:
                require(hashlib.file_digest(data, 'sha256').hexdigest() == expected, 'ELF mismatch: '+name)
    return dict(files=len(files), kit_files=check_archives(root, evidence), runtime_lib_files=len(actual),
                engine_notices=notices,
                debian_sources=len(packages), native_replacement_objects=evidence.get('native', {}).get('objects'),
                public_release_approved=False, relink_rerun=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('root', 'amr', 'companion'):
        parser.add_argument('--'+option, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.amr, args.companion)))
