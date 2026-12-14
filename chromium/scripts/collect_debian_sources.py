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
"""Collect exact Debian source packages for a historical Pb Bullseye AMR."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import threading
import urllib.request
import zipfile

import apt_pkg

ROOT = Path(__file__).resolve().parents[2]
PREFIX = 'assets/browser-runtime/'
BASE = 'https://deb.debian.org/debian/'
DIST = 'dists/bullseye/main/source/Sources.xz'
LIST = 'deb.debian.org_debian_dists_bullseye_'
EXCLUDED = {
    'libexec_weston.so.0', 'libweston-10.so.0', 'libweston-desktop-10.so.0',
    'libpen_mpp.so.1', 'libpen_mpp_encoder.so.2', 'librockchip_mpp.so.1',
    'libv4l2.so.0', 'libv4lconvert.so.0',
}
COMPAT = {
    'libnspr4.so': 'nspr', 'libplc4.so': 'nspr', 'libplds4.so': 'nspr',
    'libsystemd.so.0': 'systemd', 'libudev.so.1': 'systemd',
}
RECIPE = ('chromium/glibc229_libraries.py', 'chromium/glibc229_sources.json',
          'chromium/library-patches/systemd-247-glibc229-gettid.patch')
MIB = 1 << 20
WRITE_LOCK = threading.Lock()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_budget(out, additional):
    total = sum(p.lstat().st_size for p in out.iterdir()) + additional
    require(total <= 450 * MIB, 'Source budget exceeded')
    if additional:
        require(shutil.disk_usage(out).free > 1032 * MIB + additional,
                'Insufficient free space')


def put(path, data):
    require(not path.is_symlink(), f'Symlink: {path}')
    if path.exists():
        require(sha(path) == digest(data), f'Conflicting file: {path}')
        return
    # Recheck the reserve after each network transfer, including concurrent ones.
    with WRITE_LOCK:
        check_budget(path.parent, len(data))
        with path.open('xb') as out:
            out.write(data)


def checksums(section):
    result = {}
    for line in section['Checksums-Sha256'].splitlines():
        checksum, size, name = line.split()
        require(re.fullmatch(r'[a-f0-9]{64}', checksum) and
                re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.+~-]*', name) and
                name not in result and int(size) > 0, f'Bad source record: {line}')
        result[name] = (checksum, int(size))
    return result


def source_id(binary):
    # Source: name (version) overrides Version, notably for binary-only NMUs.
    match = re.fullmatch(r'([a-z0-9][a-z0-9+.-]*)(?: \(([^() ]+)\))?',
                         binary.get('Source', binary['Package']))
    require(match, f'Invalid Source for {binary["Package"]}')
    return match[1], match[2] or binary['Version']


def verify_dsc(data, identity, files):
    if data.startswith(b'-----BEGIN PGP SIGNED MESSAGE-----'):
        data = data.split(b'\n\n', 1)[1].split(b'\n-----BEGIN PGP SIGNATURE-----', 1)[0]
    dsc = apt_pkg.TagSection(data.decode() + '\n')
    require((dsc['Source'], dsc['Version']) == identity, f'Wrong .dsc: {identity}')
    require(checksums(dsc) == {n: v for n, v in files.items() if not n.endswith('.dsc')},
            f'Incomplete .dsc file set: {identity}')


def fetch(out, remote, expected, cache=None, offline=False):
    name = remote.split('/')[-1]
    path = out / name
    checksum, size = expected
    require(not path.is_symlink(), f'Symlink: {path}')
    if path.exists():
        require(path.stat().st_size == size and sha(path) == checksum, f'Corrupt: {name}')
        return
    if cache and (cache / name).is_file():
        data = (cache / name).read_bytes()
    else:
        require(not offline, f'Not cached: {name}')
        with urllib.request.urlopen(BASE + remote, timeout=45) as response:
            data = response.read(size + 1)
    require(len(data) == size and digest(data) == checksum, f'Bad archive data: {name}')
    put(path, data)


def indices(args):
    lists = args.sdk / 'apt/lists'
    signed = lists / (LIST + 'InRelease')
    cmd = ['gpgv', '--keyring', '/usr/share/keyrings/debian-archive-keyring.gpg']
    for key in args.keyring:
        cmd.extend(['--keyring', str(key.resolve())])
    result = subprocess.run(cmd + ['--status-fd', '2', '--output', '-', signed],
                            capture_output=True, check=True)
    require(b'[GNUPG:] VALIDSIG A7236886F3CCCAAD148A27F80E98404D386FA1D9 ' in result.stderr,
            'Missing Bullseye archive signature')
    release = apt_pkg.TagSection(result.stdout.decode())
    require(release['Codename'] == 'bullseye', 'Not Bullseye')
    hashes = {}
    for line in release['SHA256'].splitlines():
        checksum, size, name = line.split()
        hashes[name] = (checksum, int(size))
    binary = lists / (LIST + 'main_binary-arm64_Packages')
    require((sha(binary), binary.stat().st_size) == hashes['main/binary-arm64/Packages'],
            'Packages does not match InRelease')
    put(args.output / 'InRelease', signed.read_bytes())
    fetch(args.output, DIST, hashes['main/source/Sources.xz'], args.cache, args.offline)
    return binary


def payload(args):
    require(sha(args.amr) == args.sha256, 'AMR digest mismatch')
    manifest = json.loads((args.runtime / 'runtime-manifest.json').read_bytes())
    manifest.pop('content_identity', None)  # Not exported by the historical packager.
    stage = manifest['glibc229_libraries']
    require(stage['kind'] == 'packaged-glibc229-gettid-v1', 'Unknown compatibility stage')
    receipt = (json.dumps(stage, indent=2) + '\n').encode()
    require(digest(receipt) == manifest['launcher_inputs']['glibc229_libraries'],
            'Compatibility receipt hash mismatch')
    notices = 'share/licenses/glibc229-libraries/'
    expected = {'lib/' + name for name in COMPAT} | {
        notices + n for n in ('nspr-copyright', 'sources.json', 'systemd-copyright',
                              'systemd-gettid.patch')}
    require(stage['files'].keys() == expected and stage['files'][notices + 'sources.json']
            == stage['inputs'][RECIPE[1]] and stage['files'][notices + 'systemd-gettid.patch']
            == stage['inputs'][RECIPE[2]], 'Unbound compatibility payload')
    lock = args.sdk / 'debian-packages.sha256'
    require(sha(lock) == stage['sdk_archive_list_sha256'] ==
            manifest['weston_supervised']['build_inputs']['sdk_archive_sha256'], 'Wrong SDK lock')
    put(args.output / lock.name, lock.read_bytes())
    files = {row['path']: row['sha256'] for row in manifest['files']}
    require(len(files) == len(manifest['files']), 'Duplicate manifest path')
    libs = {k for k in files if k.startswith('lib/')}
    require({'lib/' + name for name in COMPAT} <= libs, 'Missing compatibility outputs')
    with zipfile.ZipFile(args.amr) as archive:
        require(len(set(archive.namelist())) == len(archive.namelist()), 'Duplicate AMR entry')
        require(json.loads(archive.read(PREFIX + 'runtime-manifest.json')) == manifest,
                'Different runtime manifest')
        shipped = {n[len(PREFIX):] for n in archive.namelist()
                   if n.startswith(PREFIX + 'lib/') and not n.endswith('/')}
        require(shipped == libs, 'Different AMR library set')
        for name in sorted(libs | set(stage['files'])):
            require(re.fullmatch(r'(lib/|share/licenses/glibc229-libraries/)[\w.+~-]+', name)
                    and digest(archive.read(PREFIX + name)) == sha(args.runtime / name)
                    == files[name] == stage['files'].get(name, files[name]), f'Mismatch: {name}')
        require(json.loads(archive.read(PREFIX + notices + 'sources.json')) == stage['source_pins'],
                'Different compatibility pins')
    for name in RECIPE:
        data = subprocess.check_output(['git', 'show', f'{args.revision}:{name}'], cwd=ROOT)
        require(digest(data) == stage['inputs'][name], f'Wrong build recipe: {name}')
        put(args.output / Path(name).name, data)
    return {n[4:]: files[n] for n in sorted(libs)}, stage


def match_binaries(args, binary, libs):
    wanted = {h: n for n, h in libs.items() if n not in COMPAT and n not in EXCLUDED}
    require(len(wanted) == len(libs.keys() - COMPAT.keys() - EXCLUDED),
            'Ambiguous library digest')
    locked = {}
    for line in (args.sdk / 'debian-packages.sha256').read_text().splitlines():
        checksum, filename = line.split()
        if filename.endswith('_arm64.deb'):
            require(re.fullmatch(r'apt/archives/[\w.+%~-]+\.deb', filename), filename)
            locked[checksum] = args.sdk / filename
    matches = {}
    sizes = {(args.runtime / 'lib' / name).stat().st_size for name in wanted.values()}
    with binary.open('rb') as stream:
        for row in apt_pkg.TagFile(stream):
            checksum = row.get('SHA256')
            if checksum not in locked or row['Architecture'] != 'arm64':
                continue
            deb = locked[checksum]
            require(sha(deb) == checksum, f'Wrong locked .deb: {deb.name}')
            with subprocess.Popen(['dpkg-deb', '--fsys-tarfile', deb],
                                  stdout=subprocess.PIPE) as process:
                with tarfile.open(fileobj=process.stdout, mode='r|') as archive:
                    for member in archive:
                        if not member.isfile() or member.size not in sizes:
                            continue
                        name = wanted.get(digest(archive.extractfile(member).read()))
                        if not name:
                            continue
                        require(name not in matches, f'Ambiguous .deb: {name}')
                        matches[name] = dict(binary=row['Package'], version=row['Version'],
                                             deb=row['Filename'], sha256=checksum,
                                             member=member.name, source=source_id(row))
                process.stdout.read()
                require(process.wait() == 0, f'Cannot read {deb.name}')
    missing = set(libs) - COMPAT.keys() - EXCLUDED - matches.keys()
    require(not missing, f'No exact Bullseye .deb match: {sorted(missing)}')
    return matches


def stanzas(stream):
    lines = []
    for line in stream:
        if line.strip():
            lines.append(line)
        elif lines:
            yield apt_pkg.TagSection(b''.join(lines).decode())
            lines.clear()
    if lines:
        yield apt_pkg.TagSection(b''.join(lines).decode() + '\n')


def source_records(path, matches, pins):
    wanted = {item['source'] for item in matches.values()}
    records = {}
    with lzma.open(path, 'rb') as stream:
        for row in stanzas(stream):
            identity = row['Package'], row['Version']
            if identity not in wanted and identity[0] not in COMPAT.values():
                continue
            files = checksums(row)
            if identity[0] in COMPAT.values():
                locked = {n: h for n, h in pins.items() if n.startswith(identity[0] + '_')}
                require(any('.orig.tar.' in n for n in locked)
                        and any('.debian.tar.' in n for n in locked)
                        and all(files.get(n, (None,))[0] == h for n, h in locked.items()),
                        f'Compatibility lock does not match Debian: {identity}')
            directory = row['Directory']
            require(re.fullmatch(r'pool/main/[\w+.-]+/[\w+.-]+', directory)
                    and '..' not in directory and identity not in records, directory)
            records[identity] = (directory, files)
    require(not wanted - records.keys(), f'Missing Sources: {wanted - records.keys()}')
    for name, package in COMPAT.items():
        identity, = [key for key in records if key[0] == package]
        matches[name] = dict(source=identity, stage='glibc229_libraries')
    return records


def collect(args):
    apt_pkg.init_system()
    os.umask(0o077)
    out = args.output
    require(out.is_absolute() and out.resolve() == out, 'Use an absolute unlinked output')
    out.mkdir(parents=True, exist_ok=True)
    require(out.stat().st_mode & 0o077 == 0 and out.stat().st_uid == os.getuid(),
            'Use a private output directory')
    require(all(p.is_file() and not p.is_symlink() for p in out.iterdir()), 'Unexpected output')
    check_budget(out, 0)
    args.revision = subprocess.check_output(
        ['git', 'rev-parse', '--verify', '--end-of-options', args.revision + '^{commit}'],
        cwd=ROOT, text=True).strip()
    libs, stage = payload(args)
    binary = indices(args)
    matches = match_binaries(args, binary, libs)
    records = source_records(out / 'Sources.xz', matches, stage['source_pins']['sources'])
    sizes = {n: size for _, files in records.values() for n, (_, size) in files.items()}
    metadata = {'manifest.json', 'Sources.xz', 'InRelease', 'debian-packages.sha256'}
    metadata.update(Path(n).name for n in RECIPE)
    require(not {p.name for p in out.iterdir()} - metadata - sizes.keys(), 'Unrelated output files')
    check_budget(out, sum(size for n, size in sizes.items() if not (out / n).exists()))
    print(f'{len(matches)} libraries, {len(records)} sources', flush=True)

    def download(identity):
        directory, files = records[identity]
        errors = []
        for name, expected in files.items():
            try:
                fetch(out, directory + '/' + name, expected, args.cache, args.offline)
            except (OSError, ValueError, http.client.HTTPException) as exc:
                errors.append(f'{name}: {exc}')
        if not errors:
            dsc, = [name for name in files if name.endswith('.dsc')]
            verify_dsc((out / dsc).read_bytes(), identity, files)
        else:
            print(*errors, sep='\n', flush=True)
        return dict(package=identity[0], version=identity[1], directory=BASE + directory + '/',
                    files={n: dict(sha256=h, bytes=s) for n, (h, s) in files.items()},
                    errors=errors)

    with ThreadPoolExecutor(max_workers=4) as pool:
        packages = list(pool.map(download, sorted(records)))
    report = dict(amr_sha256=args.sha256, revision=args.revision, sdk_lock=stage['sdk_archive_list_sha256'],
                  indices={'Packages': sha(binary), 'InRelease': sha(out / 'InRelease'),
                           'Sources.xz': sha(out / 'Sources.xz')},
                  libraries={n: dict(sha256=libs[n], origin=origin)
                             for n, origin in sorted(matches.items())},
                  excluded=sorted(libs.keys() & EXCLUDED), compatibility=stage, packages=packages)
    failed = sum(bool(item['errors']) for item in packages)
    if not failed:
        put(out / 'manifest.json', (json.dumps(report, indent=2, sort_keys=True) + '\n').encode())
    print(f'{len(packages) - failed} complete, {failed} incomplete')
    return int(bool(failed))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('amr', 'runtime', 'sdk', 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--keyring', type=Path, action='append', default=[])
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--offline', action='store_true')
    raise SystemExit(collect(parser.parse_args()))
