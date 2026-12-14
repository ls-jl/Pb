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
"""Validate the isolated direct adapter before adding it to a private runtime."""
import hashlib
import json
from pathlib import Path
from mpp_license import MPP_CONTROLS, MPP_NOTICES, verify_mpp, verify_notices


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_candidate(directory, project=None):
    directory = Path(directory).resolve()
    project = Path(project) if project else Path(__file__).resolve().parent
    manifest = json.loads((directory / 'adapter-manifest.json').read_text())
    assert manifest['kind'] == 'direct-mpp-native-candidate'
    project_license_sha256 = digest(project.parent / 'LICENSE')
    assert manifest['inputs'].get('project_license_sha256') == project_license_sha256, 'Missing or stale direct MPP project license identity'
    assert manifest['inputs']['mpp_revision'] == json.loads((project / 'sources.json').read_text())['mpp']['revision']
    expected_sources = {'media/' + name for name in ('CMakeLists.txt', 'exports.map', 'pen_mpp.cc', 'pen_mpp.h', 'pen_mpp_allocator.c')}
    expected_sources.update(('media-toolchain.cmake', 'toolchain.cmake', 'sdk_config.py', 'media_source.py', 'tests/direct_mpp_probe.cc', 'build_direct_mpp.py'))
    expected_sources.update(MPP_CONTROLS)
    assert set(manifest['inputs']['sources']) == expected_sources, 'Incomplete direct MPP source fingerprint'
    for relative, expected in manifest['inputs']['sources'].items():
        assert digest(project / relative) == expected, 'Stale direct MPP source: ' + relative
    expected_files = {'direct-mpp-probe', 'lib/libpen_mpp.so', 'lib/libpen_mpp.so.1', 'lib/libpen_mpp.so.1.0.0',
                      'lib/librockchip_mpp.so.1', *MPP_NOTICES, 'licenses/project-LICENSE'}
    verify_notices(manifest['files'], project)
    assert set(manifest['files']) == expected_files, 'Unexpected direct MPP payload'
    assert manifest['files']['licenses/project-LICENSE'] == project_license_sha256, 'Direct MPP project license payload differs from current LICENSE'
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}
    assert actual == expected_files | {'adapter-manifest.json'}, 'Unlisted direct MPP payload'
    for relative, expected in manifest['files'].items():
        path = directory / relative
        assert path.resolve().is_relative_to(directory), 'Escaping direct MPP link'
        assert digest(path) == expected, 'Modified direct MPP artifact: ' + relative
    for name in ('mpp', 'adapter'):
        assert digest(directory.parent / name / 'compile_commands.json') == manifest['compile_commands_sha256'][name]
    verify_mpp(directory.parent/'mpp-source', directory.parent/'mpp/compile_commands.json', project=project)
    return manifest
