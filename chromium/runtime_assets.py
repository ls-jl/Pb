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
"""Pinned runtime fonts, Mozilla trust bundle and notices. Only fetch uses the network."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat

from build_paths import isolated_path
import emoji_font
from sdk_config import SDKConfig

PROJECT = Path(__file__).resolve().parents[1]
LICENSES = 'licenses/runtime-assets/'
LOCK = LICENSES + 'source.json'
LOCK_SHA256 = 'dc8e0b93982b4cf6ffb87b5489dd14475daac3ec1d764c6ea3e6df0f8fc92b6b'
FONT = 'fonts/NotoSansSC-Regular.otf'
CACHE = 'Pb-fonts/NotoSansSC-Regular-725d8b52.otf'
EMOJI = 'fonts/NotoColorEmoji.ttf'
EMOJI_NOTICE = 'licenses/NotoColorEmoji.copyright'
CA = 'etc/ssl/certs/ca-certificates.crt'
SOURCES = {CA: 'assets/certs/ca-certificates.crt', 'fonts.conf': 'chromium/runtime/fonts.conf'}
POLICIES = ('chromium/runtime_assets.py', 'chromium/emoji_font.py', 'chromium/sdk_config.py',
            'chromium/build_paths.py', 'chromium/assemble_runtime.py', 'chromium/verify_runtime.py')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(project, name):
    path = project / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError('Linked or invalid runtime asset source: ' + name)
    return path.read_bytes()


def load_lock(project):
    data = source(project, LOCK)
    if sha(data) != LOCK_SHA256:
        raise ValueError('Runtime asset source lock changed')
    return json.loads(data)


def checked(data, pin, name):
    if len(data) != pin['bytes'] or sha(data) != pin['sha256']:
        raise ValueError('Runtime asset size or SHA256 mismatch: ' + name)
    return data


def font_path(config):
    path = config.downloads / CACHE
    if isolated_path(path) != path:
        raise ValueError(f'Linked font cache: {path}')
    return path


def read_font(config):
    pin = load_lock(PROJECT)['font']
    path = font_path(config)
    if not path.is_file():
        raise FileNotFoundError(f'Missing {path}; run python3 chromium/runtime_assets.py fetch')
    with path.open('rb') as stream:
        return checked(stream.read(pin['bytes'] + 1), pin, FONT)


def fetch(config):
    from urllib.request import urlopen
    pin = load_lock(PROJECT)['font']
    path = font_path(config)
    if path.exists():
        read_font(config)
        return path
    with urlopen(pin['url'], timeout=60) as response:
        data = checked(response.read(pin['bytes'] + 1), pin, FONT)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
    return path


def collect(engine, *, project=PROJECT):
    """Bind reviewed bytes, not paths or timestamps from a particular SDK cache."""
    lock = load_lock(project)
    inputs = {name: sha(source(project, name)) for name in POLICIES}
    pins = {'share/' + LOCK: LOCK_SHA256, CA: lock['ca']['sha256'],
            'fonts.conf': lock['fontconfig_sha256']}
    pins.update({'share/' + LICENSES + name: row['sha256'] for name, row in lock['notices'].items()})
    payload = {FONT: {key: lock['font'][key] for key in ('bytes', 'sha256')}}
    for target, expected in pins.items():
        name = SOURCES.get(target, target.removeprefix('share/'))
        data = source(project, name)
        if sha(data) != expected:
            raise ValueError('Runtime asset source changed: ' + name)
        inputs[name] = expected
        payload[target] = dict(bytes=len(data), sha256=expected)
    emoji = lock['emoji']
    if (emoji['package'], emoji['sha256'], emoji['font']['sha256'], emoji['notice']['sha256']) != (
            emoji_font.PACKAGE, emoji_font.PACKAGE_SHA256, emoji_font.FONT_SHA256, emoji_font.NOTICE_SHA256):
        raise ValueError('Debian emoji package pins disagree')
    if engine == 'pen_browser':
        payload.update({EMOJI: emoji['font'], EMOJI_NOTICE: emoji['notice']})
    elif engine != 'content_shell':
        raise ValueError('Unknown runtime engine')
    return dict(kind='runtime-assets-v1', inputs=inputs, payload=payload)


def reserved(name, head):
    """Check bytes as well as paths: font files need not have an extension."""
    name = name.lower()
    return ('harmonyos' in name or 'fonts' in name.split('/') or
            name.startswith(('etc/ssl/', 'share/' + LICENSES)) or
            Path(name).name in ('fonts.conf', 'notocoloremoji.copyright') or
            name.endswith(('.ttf', '.otf', '.ttc', '.otc', '.woff', '.woff2', '.eot', '.pfa', '.pfb',
                           '.bdf', '.pcf', '.pcf.gz', '.fon', '.pfr', '.pem', '.crt', '.cer', '.der')) or
            head.startswith((b'OTTO', b'ttcf', b'true\x00', b'typ1\x00', b'wOFF', b'wOF2', b'\x01fcp',
                             b'STARTFONT ', b'%!PS-AdobeFont', b'%!FontType1')) or
            head.startswith(b'\x00\x01\x00\x00') or b'-----BEGIN CERTIFICATE-----' in head)


def copy_baseline(baseline, root):
    def exclude(directory, names):
        ignored = set()
        for leaf in names:
            path = Path(directory) / leaf
            name = path.relative_to(baseline).as_posix()
            if path.is_dir():
                if name == 'etc/ssl' or reserved(name + '/', b''):
                    ignored.add(leaf)
            else:
                with path.open('rb') as stream:
                    if reserved(name, stream.read(512)):
                        ignored.add(leaf)
        return ignored

    for name in ('lib', 'etc', 'share', 'licenses'):
        shutil.copytree(baseline / name, root / name, ignore=exclude)


def install(root, descriptor, font, emoji_payload, *, project=PROJECT):
    payload = descriptor['payload']
    if (EMOJI in payload) != (emoji_payload is not None):
        raise ValueError('Unexpected or missing Noto Color Emoji')
    for name, pin in payload.items():
        if name in (EMOJI, EMOJI_NOTICE):
            continue
        data = font if name == FONT else source(project, SOURCES.get(name, name.removeprefix('share/')))
        checked(data, pin, name)
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(data)
        dest.chmod(0o644)
    if emoji_payload is not None:
        checked(emoji_payload[0], payload[EMOJI], EMOJI)
        checked(emoji_payload[1], payload[EMOJI_NOTICE], EMOJI_NOTICE)
        (root / 'licenses').mkdir(exist_ok=True)
        emoji_font.install(root, emoji_payload)
        for name in (EMOJI, EMOJI_NOTICE):
            (root / name).chmod(0o644)


def verify_manifest(manifest, *, project=PROJECT):
    descriptor = collect(manifest.get('engine'), project=project)
    if manifest.get('runtime_assets') != descriptor or manifest.get('launcher_inputs', {}).get(
            'runtime_assets') != descriptor:
        raise ValueError('Missing or stale runtime asset binding')
    for section in ('helper_inputs', 'launcher_inputs'):
        if not descriptor['inputs'].items() <= manifest.get(section, {}).items():
            raise ValueError('Incomplete runtime asset binding: ' + section)
    payload = descriptor['payload']
    seen = set()
    for row in manifest['files']:
        name = row['path']
        if name in seen or name.startswith('/') or '..' in Path(name).parts or Path(name).as_posix() != name:
            raise ValueError('Duplicate or invalid runtime path: ' + name)
        seen.add(name)
        if name in payload:
            if row != dict(path=name, **payload[name]):
                raise ValueError('Unpinned runtime asset: ' + name)
        elif reserved(name, b''):
            raise ValueError('Unexpected runtime asset: ' + name)
    if not payload.keys() <= seen:
        raise ValueError('Missing runtime asset inventory')
    return payload


def verify_member(name, stream, pending):
    pin = pending.pop(name, None)
    if pin:
        checked(stream.read(pin['bytes'] + 1), pin, name)
    elif reserved(name, stream.read(512)):
        raise ValueError('Unreviewed font, certificate or notice: ' + name)


def verify_runtime(root, manifest, *, project=PROJECT):
    pending = verify_manifest(manifest, project=project).copy()
    for path in root.rglob('*'):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f'Linked or special runtime entry: {path}')
        with path.open('rb') as stream:
            verify_member(path.relative_to(root).as_posix(), stream, pending)
    if pending:
        raise ValueError('Missing runtime assets: ' + ', '.join(pending))


def verify_archive(package, manifest, *, project=PROJECT):
    """Launch admission: include unlisted archive members, even outside the runtime."""
    pending = verify_manifest(manifest, project=project).copy()
    for item in package.infolist():
        if item.is_dir():
            continue
        if stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG):
            raise ValueError('Linked or special archive entry: ' + item.filename)
        name = item.filename.removeprefix('assets/browser-runtime/')
        if name == item.filename:
            name = 'archive/' + name
        with package.open(item) as stream:
            verify_member(name, stream, pending)
    if pending:
        raise ValueError('Missing archived runtime assets: ' + ', '.join(pending))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch'], help='Populate the pinned Noto Sans SC cache')
    parser.parse_args()
    print(fetch(SDKConfig()))
