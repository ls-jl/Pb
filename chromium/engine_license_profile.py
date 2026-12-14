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
"""Source-bound corrections for the pinned Pen Browser GN notice buckets."""
import hashlib
import importlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile

from engine_build import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)

DIRECTORIES = {
    'third_party/catapult', 'third_party/crashpad/crashpad/third_party/lss',
    'third_party/crashpad/crashpad/third_party/zlib', 'third_party/rust',
    *('third_party/perfetto/protos/third_party/' + name for name in ('android', 'chromium', 'pprof')),
}
TARGETS = {
    'trace': '//third_party/catapult/tracing:generate_about_tracing',
    'lss': '//third_party/crashpad/crashpad/third_party/lss:lss',
    'zlib': '//third_party/crashpad/crashpad/third_party/zlib:zlib',
    'rust': '//third_party/rust/temporal_capi:temporal_capi',
}
COUNTERPARTS = dict(license_files=['third_party/lss/LICENSE', 'third_party/zlib/LICENSE'],
                    component_directories=['third_party/rust/temporal_capi/v0_2'])


def verify_counterparts(correction, components, files):
    required = correction['required_counterparts']
    require(required == COUNTERPARTS, 'Unreviewed counterpart requirements')
    require(set(required['license_files']) <= set(files) and
            set(required['component_directories']) <= {row['directory'] for row in components},
            'External dependency/crate notices are missing')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate license profile key')
        result[key] = value
    return result


def relative_path(value):
    require(isinstance(value, str) and value and not value.startswith('/') and
            '\\' not in value and '..' not in value.split('/') and
            not any(ord(c) < 32 for c in value) and PurePosixPath(value).as_posix() == value,
            'Noncanonical source profile path')
    return value


def validate_routes(routes):
    require(set(routes) == set(TARGETS), 'Incomplete GN route evidence')
    lss = routes['lss']
    require(lss['type'] == 'source_set' and 'CRASHPAD_LSS_SOURCE_EXTERNAL' in lss.get('defines', []) and
            not any(name in lss.get('defines', []) for name in ('CRASHPAD_LSS_SOURCE_EMBEDDED', 'CRASHPAD_LSS_SOURCE_FUCHSIA')) and
            lss.get('sources') == ['//third_party/crashpad/crashpad/third_party/lss/lss.h'], 'Unreviewed Crashpad lss routing')
    for key, dependency in (('zlib', '//third_party/zlib:zlib'), ('rust', '//third_party/rust/temporal_capi/v0_2:lib')):
        row = routes[key]
        require(row['type'] == 'group' and row.get('deps') == [dependency] and not row.get('sources'),
                'Unreviewed external/wrapper route: ' + key)
    require(routes['trace']['type'] == 'action' and
            routes['trace']['script'] == '//third_party/catapult/tracing/bin/generate_about_tracing_contents',
            'Unreviewed trace resource producer')


def describe_routes(source, gn):
    routes = {}
    with tempfile.TemporaryDirectory(prefix='license-routes-', dir=source / 'out') as directory:
        output = Path(directory)
        shutil.copy2(source / 'out/dictpen-arm64/args.gn', output / 'args.gn')
        (output / 'build.ninja').touch()
        for key, target in TARGETS.items():
            raw = subprocess.check_output([gn, 'desc', '--root=' + str(source), str(output), target,
                                           '--format=json'], text=True, timeout=60)
            result = json.loads(raw, object_pairs_hook=unique_object)
            require(len(result) == 1, 'Ambiguous GN target')
            row = next(iter(result.values()))
            routes[key] = {field: row[field] for field in ('type', 'deps', 'sources', 'defines', 'script') if field in row}
    validate_routes(routes)
    return routes


def verify_resource_scope(source, profile, read_pack):
    scope = profile['resource_scope']
    require(set(scope) == {'excluded_pack', 'excluded_sha256', 'excluded_ids', 'shipping_paks'}, 'Unknown resource scope')
    output = source / 'out/dictpen-arm64'
    require(scope['excluded_pack'] == 'out/dictpen-arm64/gen/content/browser/tracing/tracing_resources.pak',
            'Unreviewed resource exclusion')
    excluded_path = source / relative_path(scope['excluded_pack'])
    require(digest(excluded_path) == scope['excluded_sha256'], 'Excluded resource pack changed')
    excluded = read_pack(str(excluded_path)).resources
    require(sorted(excluded) == scope['excluded_ids'] and len(excluded) == 2, 'Excluded trace IDs changed')
    require(set(scope['shipping_paks']) == {'pen_browser.pak'}, 'Unreviewed shipped resource inventory')
    raw_hashes = {hashlib.sha256(data).hexdigest() for data in excluded.values()}
    counts = {}
    for name, expected in scope['shipping_paks'].items():
        path = output / relative_path(name)
        require(digest(path) == expected, 'Shipped resource pack changed; review scope again')
        resources = read_pack(str(path)).resources
        require(resources and not set(resources).intersection(excluded), 'Trace resources are now shipped')
        require(not any(hashlib.sha256(data).hexdigest() in raw_hashes for data in resources.values()),
                'Excluded content is shipped under different resource IDs')
        counts[name] = len(resources)
    return dict(kind='pen-shipped-resource-scope-v1', complete=True,
        shipping_paks=scope['shipping_paks'], shipping_resource_counts=counts,
        excluded=dict(path=scope['excluded_pack'], sha256=scope['excluded_sha256'], ids=scope['excluded_ids']),
        limits=['Build-time trace assets are not in the declared shipping pack; this is not complete runtime legal approval.'])


def prepare_profile(source, path, gn, revision):
    require(path.is_file() and not path.is_symlink(), 'Regular explicit metadata profile required')
    raw = path.read_bytes()
    profile_sha = hashlib.sha256(raw).hexdigest()
    profile = json.loads(raw, object_pairs_hook=unique_object)
    require(profile['kind'] == 'pen-engine-license-profile-v1' and profile['source_revision'] == revision,
            'License profile is for another source revision')
    require(set(profile['resolutions']) == DIRECTORIES, 'Unreviewed metadata override set')
    require(profile['required_counterparts'] == COUNTERPARTS, 'Missing real external/crate coverage requirement')
    files = profile['source_files']
    require(isinstance(files, dict) and files, 'Missing profile source identities')
    for name, expected in files.items():
        candidate = source / relative_path(name)
        require(candidate.resolve(strict=True).is_relative_to(source) and digest(candidate) == expected,
                'Profile source changed: ' + name)
    for directory, revision_id in profile['subrepositories'].items():
        checkout = source / relative_path(directory)
        actual_root = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', '--show-toplevel'], text=True).strip()
        actual_revision = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
        require(Path(actual_root).resolve() == checkout.resolve() and actual_revision == revision_id,
                'Profile subrepository revision differs')
        subprocess.run(['git', '-C', str(checkout), 'diff', '--quiet', 'HEAD', '--'], check=True, timeout=60)
    overrides = {}
    for directory, resolution in profile['resolutions'].items():
        require(resolution.get('reason') and isinstance(resolution.get('metadata'), dict), 'Missing resolution rationale')
        metadata = resolution['metadata']
        for name in metadata['License File']:
            require(name.startswith('//') and name[2:] in files, 'Unbound supplemental notice')
        if directory.startswith('third_party/perfetto/protos/third_party/'):
            actual = {p.relative_to(source).as_posix() for p in (source / directory).rglob('*.proto')}
            declared = {p[2:] for p in metadata['License File'] if p.endswith('.proto')}
            require(actual == declared and actual, 'New or omitted protocol source needs notice review')
        overrides[directory] = metadata
    # Both non-shipping buckets need specific output/routing evidence below.
    require({name for name, row in overrides.items() if row.get('Shipped') == 'no'} ==
            {'third_party/catapult', 'third_party/rust'}, 'Unreviewed non-shipping claim')
    routes = describe_routes(source, gn)
    sys.path.insert(0, str(source / 'tools/grit'))
    parser = importlib.import_module('grit.format.data_pack')
    require(Path(parser.__file__).resolve() == (source / 'tools/grit/grit/format/data_pack.py').resolve(), 'Foreign resource parser')
    scope = verify_resource_scope(source, profile, parser.ReadDataPack)
    require(digest(path) == profile_sha, 'Profile changed during audit')
    return overrides, dict(kind=profile['kind'], profile_sha256=profile_sha,
        source_revision=revision, source_file_hashes=files, subrepositories=profile['subrepositories'],
        required_counterparts=profile['required_counterparts'],
        applied_directories=sorted(overrides), gn_routes=routes, resource_scope=scope,
        producer_sha256=digest(Path(__file__))), scope
