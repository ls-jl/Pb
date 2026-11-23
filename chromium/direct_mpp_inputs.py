"""Validate the isolated direct adapter before adding it to a private runtime."""
import hashlib
import json
from pathlib import Path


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
    from media_source import MPP_DRM_PATCH
    expected_sources.add(MPP_DRM_PATCH)
    assert set(manifest['inputs']['sources']) == expected_sources, 'Incomplete direct MPP source fingerprint'
    for relative, expected in manifest['inputs']['sources'].items():
        assert digest(project / relative) == expected, 'Stale direct MPP source: ' + relative
    expected_files = {'direct-mpp-probe', 'lib/libpen_mpp.so', 'lib/libpen_mpp.so.1', 'lib/libpen_mpp.so.1.0.0',
                      'lib/librockchip_mpp.so.1', 'licenses/mpp/Apache-2.0', 'licenses/mpp/MIT', 'licenses/project-LICENSE'}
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
    return manifest
