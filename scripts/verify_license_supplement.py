#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Read-only verification of the 07dbb437 private source supplement."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

RECORD = Path(__file__).resolve().parents[1]/'docs/licensing/linked-source.json'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root, evidence):
    sums = root/'SHA256SUMS'
    require(sha(sums) == evidence['supplement_sha256sums'], 'Changed supplement checksum file')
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
            record = json.load(stream)
        else:
            require(name not in files, 'Duplicate kit member')
            files[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    require(record is not None and record['files'] == files, 'Kit inventory mismatch')
    require(record['amr_sha256'] == expected['amr_sha256'] and
            all(record[k] == v for k, v in expected['ffmpeg'].items()), 'Kit identity mismatch')
    require(len(record['commands']) == len(record['ffmpeg_objects']) == expected['tests']['original']['objects'],
            'Missing FFmpeg compile actions')
    prefix = 'source/third_party/ffmpeg/'
    sources = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)}
    require(len(sources) == record['ffmpeg_source_files'], 'Missing FFmpeg source inputs')
    for name, stream in read_tar(root/'engine/ffmpeg-ad41607c6189.tar.zst', 'ffmpeg/'):
        require(sources.pop(name, None) == hashlib.file_digest(stream, 'sha256').hexdigest(),
                'FFmpeg source differs from kit: '+name)
    require(not sources, 'Incomplete standalone FFmpeg source')
    return len(files)


def check(root, amr, companion):
    evidence = json.loads(RECORD.read_text())
    require(sha(amr) == evidence['amr_sha256'], 'Different AMR')
    index = companion/'source-index.json'
    require(sha(index) == evidence['source_index_sha256'] and
            json.loads(index.read_bytes())['amr_sha256'] == evidence['amr_sha256'], 'Different v2 index')
    files = inventory(root, evidence)
    for path, key in [('debian/manifest.json', 'debian_manifest'), ('linked/manifest.json', 'linked_manifest'),
                      ('engine/ffmpeg-kit.tar.zst', 'kit'), ('engine/ffmpeg-ad41607c6189.tar.zst', 'ffmpeg_source')]:
        require(files[path] == evidence[key], 'Mismatched '+key)
    deb = json.loads((root/'debian/manifest.json').read_bytes())
    other = json.loads((root/'linked/manifest.json').read_bytes())
    require(deb['amr_sha256'] == other['amr_sha256'] == evidence['amr_sha256'], 'Different source binding')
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
    require(all(files['linked/'+k] == v for k, v in other['files'].items()), 'Mismatched linked source')
    with zipfile.ZipFile(amr) as z:
        prefix = 'assets/browser-runtime/'
        actual = {n[len(prefix):] for n in z.namelist() if n.startswith(prefix+'lib/') and not n.endswith('/')}
        require(actual == {k for k in payload if k.startswith('lib/')}, 'Incomplete runtime lib/ coverage')
        for name, expected in {**payload, 'pen_browser': evidence['ffmpeg']['pen_browser_sha256']}.items():
            with z.open(prefix+name) as data:
                require(hashlib.file_digest(data, 'sha256').hexdigest() == expected, 'ELF mismatch: '+name)
    return dict(files=len(files), kit_files=check_archives(root, evidence), runtime_lib_files=len(actual),
                debian_sources=len(packages), public_release_approved=False, relink_rerun=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('root', 'amr', 'companion'):
        parser.add_argument('--'+option, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.amr, args.companion)))
