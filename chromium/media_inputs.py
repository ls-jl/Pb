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
"""Admission of the isolated V4L build and its exact packaged payloads."""

import hashlib
import json
from pathlib import Path

from build_paths import isolated_path, verify_provenance
from mpp_license import MPP_CONTROLS


PROJECT = Path(__file__).resolve().parent
SOURCE_ARCHIVE = 'v4l-utils_1.22.1.orig.tar.bz2'
SOURCE_SHA256 = '65c6fbe830a44ca105c443b027182c1b2c9053a91d1e72ad849dfab388b94e31'
RECEIPT = 'media-build.json'
KIND = 'standalone-media-build-v1'
V4L_FILES = ('lib/libv4l2.so.0', 'lib/libv4lconvert.so.0')
LEGACY_FILES = ('lib/librockchip_mpp.so.1', 'lib/libv4l/plugins/libv4l-rkmpp.so')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_hashes(project=PROJECT):
    names = ('build_media.sh', 'prepare_media.py', 'media_inputs.py', 'build_paths.py',
             'media_source.py', 'sdk_config.py', 'sources.json', 'media-cross.ini',
             'media-toolchain.cmake', 'toolchain.cmake', *sorted(MPP_CONTROLS))
    paths = [project / name for name in names] + sorted((project / 'dependency-patches').glob('*.patch'))
    return {path.relative_to(project).as_posix(): digest(path) for path in paths}


def files_for(legacy):
    return V4L_FILES + (LEGACY_FILES if legacy else ())


def default_stage(root, legacy):
    key = hashlib.sha256(json.dumps(source_hashes(), sort_keys=True).encode()).hexdigest()[:16]
    return root / 'media-stage' / (('legacy-rkmpp-' if legacy else 'v4l-') + key)


def verify_receipt(receipt, *, legacy, project=PROJECT):
    verify_provenance(receipt, 'media_inputs')
    if not isinstance(receipt, dict) or receipt.get('kind') != KIND:
        raise ValueError('Missing sealed standalone media build; run npm run build:media')
    inputs = receipt['inputs']
    pins = json.loads((project / 'sources.json').read_text())
    revisions = {name: pins[name]['revision'] for name in ('mpp', 'libv4l_rkmpp')} if legacy else {}
    if (inputs.get('sources') != source_hashes(project) or inputs.get('archive_sha256') != SOURCE_SHA256 or
            inputs.get('legacy') is not legacy or inputs.get('revisions') != revisions):
        raise ValueError('Stale or wrong media build; run npm run build:media' + (' -- --legacy-rkmpp' if legacy else ''))
    if set(receipt['files']) != set(files_for(legacy)):
        raise ValueError('Incomplete or unexpected media output inventory')
    return receipt


def verify_stage(stage, *, legacy):
    if stage.absolute() != isolated_path(stage):
        raise ValueError(f'Media stage must not be linked: {stage}')
    path = stage / RECEIPT
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'Missing sealed media stage: {stage}; run npm run build:media' +
                         (' -- --legacy-rkmpp' if legacy else ''))
    receipt = verify_receipt(json.loads(path.read_text()), legacy=legacy)
    expected = set(receipt['files']) | {RECEIPT}
    found = set()
    for member in stage.rglob('*'):
        if member.is_symlink():
            raise ValueError(f'Linked media stage member: {member}')
        if member.is_file():
            found.add(member.relative_to(stage).as_posix())
        elif not member.is_dir():
            raise ValueError(f'Special media stage member: {member}')
    if expected != found or any(digest(stage / name) != sha for name, sha in receipt['files'].items()):
        raise ValueError(f'Media stage differs from its build receipt: {stage}')
    return receipt


def verify_runtime_media(manifest):
    legacy = manifest.get('distribution_variant') != 'cpu-clean' and manifest.get('mpp_backend') != 'direct'
    files = {entry['path']: entry['sha256'] for entry in manifest['files']}
    receipt = verify_receipt(manifest.get('media_inputs'), legacy=legacy)
    if any(files.get(name) != sha for name, sha in receipt['files'].items()):
        raise ValueError('Runtime media bytes are not bound to the standalone media build')
