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
"""Current-source admission of completed builds, separate from historical inspection."""
import hashlib
import json
import os
from pathlib import Path

from pinyin_inputs import collect as collect_pinyin
import ffmpeg_policy
from mpp_license import MPP_CONTROLS, MPP_NOTICES, verify_notices

PROJECT = Path(__file__).resolve().parents[1]
# Source ownership boundaries, not a list of security-sensitive filenames. Include
# build recipes and data as well as translation units; additions/deletions matter.
TREES = ('src', 'jsapi', 'chromium', 'scripts', 'licenses', 'LICENSES', 'assets/certs', 'assets/licenses')
ROOT_FILES = ('package.json', 'package-lock.json', 'icon.png', 'LICENSE', 'jsapi/CMakeLists.txt',
              'LICENSING.md', 'LICENSING.zh-CN.md', 'COPYRIGHT', 'THIRD_PARTY_LICENSES.md')
# Exact source inventories emitted by the independent native build producers.
# Probe sources are build dependencies even though they live under tests/.
DIRECT_MPP_SOURCES = frozenset(('media/CMakeLists.txt', 'media/exports.map',
    'media/pen_mpp.cc', 'media/pen_mpp.h', 'media/pen_mpp_allocator.c',
    'media-toolchain.cmake', 'toolchain.cmake', 'sdk_config.py', *MPP_CONTROLS,
    'media_source.py', 'tests/direct_mpp_probe.cc', 'build_direct_mpp.py'))
ENCODER_SOURCES = frozenset(('encoder/CMakeLists.txt', 'encoder/exports.map',
    'encoder/pen_mpp_encoder.cc', 'encoder/pen_mpp_encoder.h',
    'encoder/pen_mpp_encoder_limits.h', 'encoder/pen_mpp_encoder_annexb.h',
    'build_mpp_encoder.py', 'encoder_inputs.py', 'media-toolchain.cmake', 'toolchain.cmake', 'sdk_config.py',
    'tests/mpp_encoder_probe.cc', 'media/pen_mpp.h'))


def require(condition, message):
    if not condition:
        raise ValueError('Browser build admission: ' + message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    require(type(name) is str and name and '\\' not in name and
        not Path(name).is_absolute() and Path(name).as_posix() == name and
        not set(name.split('/')) & {'', '.', '..'}, 'unsafe input path')
    return name


def read(project, name):
    path = Path(project)/relative(name)
    require(path.resolve(strict=True) == path.absolute() and path.is_file(), 'linked/non-file input: '+name)
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        data = stream.read()
        after = path.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
        (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'input changed while reading: '+name)
    return data


def tree_names(project, directory):
    root = Path(project)/directory
    require(root.is_dir() and not root.is_symlink(), 'missing/linked source tree: '+directory)
    result = set()
    for path in root.rglob('*'):
        name = path.relative_to(project)
        if '__pycache__' in name.parts or name.parts[:2] in (
                ('chromium', 'tests'), ('jsapi', 'tests')) or (
                name.parts[0] == 'scripts' and path.name.startswith('test_')):
            continue
        require(not path.is_symlink(), 'linked source tree entry: '+str(path))
        if path.is_file():
            result.add(name.as_posix())
    return result


def source_names(project):
    names = set(ROOT_FILES)
    names.update('chromium/'+name for name in DIRECT_MPP_SOURCES | ENCODER_SOURCES)
    for directory in TREES:
        names.update(tree_names(project, directory))
    return names


def source_inputs(project=None):
    project = Path(project or PROJECT)
    names = source_names(project)
    result = {name:sha(read(project, name)) for name in sorted(names)}
    require(source_names(project) == names, 'source inventory changed while collecting')
    return result


def jsapi_inputs(project):
    names = {'scripts/jsapi_manifest.mjs',
        'scripts/build_jsapi_remote.sh', 'chromium/package_inputs.py', 'chromium/pinyin_inputs.py'}
    for directory in ('jsapi', 'chromium/shared'):
        names.update(tree_names(project, directory))
    return {name:sha(read(project, name)) for name in sorted(names)}


def upstream_inputs(project):
    spec = json.loads(read(project, 'chromium/sources.json'))

    def patches(series):
        names = read(project, series).decode().splitlines()
        require(names and len(names) == len(set(names)), 'empty/duplicate patch series')
        return [dict(file=relative(name), sha256=sha(read(project,
            (Path(series).parent/name).as_posix()))) for name in names]

    result = dict(revision=spec['chromium']['revision'], patches=patches('chromium/patches/series'),
        args_sha256=sha(read(project, 'chromium/args.gn')))
    if spec.get('patched_dependencies'):
        result['patched_dependencies'] = {name:dict(revision=row['revision'],
            patches=patches('chromium/'+relative(row['patch_series'])))
            for name, row in spec['patched_dependencies'].items()}
    return result


def verify_engine(manifest, *, project=None):
    project = Path(project or PROJECT)
    require(manifest.get('engine') == 'pen_browser', 'not the production engine')
    from mali_inputs import verify_current_helper_manifest
    verify_current_helper_manifest(manifest, project=project)
    descriptor = collect_pinyin(project)
    recorded = manifest.get('local_keyboard', {})
    require(all(recorded.get(key) == value for key, value in descriptor.items()),
        'stale engine source/overlay inputs; rebuild the engine and reassemble')
    overlay = manifest.get('embedder_inputs')
    raw = recorded.get('engine_embedder_inputs_text', '').encode()
    engine = manifest.get('engine_build', {})
    require(engine.get('kind') == 'completed_engine_build_v1' and engine.get('engine') == 'pen_browser',
        'missing completed engine build receipt')
    require(json.loads(raw) == overlay == descriptor['overlay_inputs'] and
        engine.get('inputs', {}).get('embedder_inputs') == sha(raw), 'engine overlay receipt mismatch')
    source = upstream_inputs(project)
    require(manifest.get('source') == source and engine['inputs'].get('source_inputs') ==
        sha(json.dumps(source, indent=2).encode()), 'stale engine patch/config build receipt')
    args = read(project, 'chromium/args.gn').decode()
    args = ''.join(line for line in args.splitlines(keepends=True) if not line.startswith(
        ('content_shell_product_name = ', 'content_shell_version = ', 'content_shell_major_version = ')))
    require(engine['inputs'].get('args_gn') == sha((args+'\npen_production_embedder = true\n').encode()),
        'stale production GN arguments')
    dependencies = manifest.get('production_dependencies')
    require(isinstance(dependencies, dict) and dependencies.get('target') == '//pen_browser:pen_browser' and
        engine['inputs'].get('production_dependencies') == sha((json.dumps(dependencies, indent=2)+'\n').encode()),
        'engine production dependency receipt mismatch')
    require(engine.get('outputs', {}).get('pen_browser') == manifest.get('unstripped_content_sha256') and
        isinstance(manifest.get('unstripped_content_sha256'), str), 'engine output receipt mismatch')
    require(engine['inputs'].get('ffmpeg_inputs') == sha(ffmpeg_policy.expected_report(project)),
        'missing or changed FFmpeg license audit')
    producers = ffmpeg_policy.PRODUCERS
    require(engine.get('producer_inputs') == {name:sha(read(project, name)) for name in producers},
        'stale engine build producer')
    inputs = manifest.get('helper_inputs')
    require(isinstance(inputs, dict) and inputs, 'missing runtime build inputs')
    require(all(sha(read(project, name)) == value for name, value in inputs.items()),
        'stale runtime build inputs')
    platform = manifest.get('platform', {}).get('build', {})
    inputs = platform.get('inputs', {})
    require(inputs and tree_names(project, 'chromium/platform') <= set(inputs),
        'incomplete platform build inputs')
    require(all(sha(read(project, name)) == value for name, value in inputs.items()), 'stale platform build inputs')
    verify_native_sources(manifest, project=project)


def verify_native_sources(manifest, *, project=None):
    """Bind separately compiled implementations, which are absent from overlays."""
    project = Path(project or PROJECT)
    paths = {row.get('path', '') for row in manifest.get('files', [])}
    launcher = manifest.get('launcher_inputs', {})
    features = manifest.get('runtime_features', {})
    direct = manifest.get('direct_mpp_inputs')
    encoder = manifest.get('mpp_encoder_inputs')
    direct_required = (manifest.get('mpp_backend') == 'direct' or direct is not None or
        launcher.get('direct_mpp') is not None or features.get('direct_mpp') is True or
        any(name.startswith('lib/libpen_mpp.so') for name in paths))
    encoder_required = (encoder is not None or launcher.get('mpp_encoder') is not None or
        features.get('direct_mpp_encoder') is True or 'mpp-encoder' in paths or
        any(name.startswith('lib/libpen_mpp_encoder.so') for name in paths))
    require(not encoder_required or direct_required, 'encoder requires direct MPP build receipt')

    def verify(receipt, key, expected, label):
        require(isinstance(receipt, dict) and receipt, 'missing '+label+' build receipt')
        recorded = receipt.get('inputs')
        require(isinstance(recorded, dict), 'missing '+label+' build inputs')
        sources = recorded.get(key)
        require(isinstance(sources, dict) and set(sources) == expected,
            'incomplete '+label+' source receipt')
        for name, value in sources.items():
            require(sha(read(project, 'chromium/'+name)) == value, 'stale '+label+' source: '+name)
        spec = json.loads(read(project, 'chromium/sources.json'))
        require(recorded.get('mpp_revision') == spec['mpp']['revision'], 'stale '+label+' MPP revision')
        verify_notices(receipt.get('files', {}), project/'chromium')
        require(recorded.get('project_license_sha256') == sha(read(project, 'LICENSE')),
            'stale '+label+' project license')
        return recorded

    if direct_required:
        verify(direct, 'sources', DIRECT_MPP_SOURCES, 'direct MPP')
        runtime_files = {row['path']: row['sha256'] for row in manifest['files']}
        for name, source in MPP_NOTICES.items():
            require(runtime_files.get('share/licenses/direct-mpp/'+name.removeprefix('licenses/')) ==
                    direct['files'][name], 'missing or altered packaged MPP notice: '+source)
        require(manifest.get('mpp_backend') == 'direct' and direct.get('kind') == 'direct-mpp-native-candidate',
            'invalid direct MPP capability/build receipt')
    if encoder_required:
        recorded = verify(encoder, 'source', ENCODER_SOURCES, 'encoder')
        require(recorded.get('kind') == 'native-production-mpp-encoder', 'invalid encoder build receipt')


def verify_jsapi(receipt, binary_sha256, *, project=None):
    project = Path(project or PROJECT)
    require(isinstance(receipt, dict) and receipt.get('schema') == 2 and
        receipt.get('sha256') == binary_sha256, 'JSAPI output/build receipt mismatch')
    require(receipt.get('source_inputs') == jsapi_inputs(project),
        'stale/incomplete JSAPI build inputs; rebuild JSAPI')


def verify_builds(manifest, jsapi_receipt, binary_sha256, *, project=None):
    verify_engine(manifest, project=project)
    verify_jsapi(jsapi_receipt, binary_sha256, project=project)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jsapi-inputs', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(jsapi_inputs(args.jsapi_inputs.resolve(strict=True)), sort_keys=True))
