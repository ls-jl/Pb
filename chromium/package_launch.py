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
"""Current-source artifact admission for hardware launch, not historical inspection."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zipfile
from build_paths import verify_provenance
from media_inputs import verify_runtime_media
from memory_policy_payload import check_inventory as verify_memory_policy
from pb_legal import verify_legal
from package_inputs import read, relative, source_inputs, source_names, verify_builds

PROJECT = Path(__file__).resolve().parents[1]
APP_ID = '8001237796221269'
VERSION = 'chromium-standalone-v3'
APP_PATH = 'assets/browser-app.json'
UPLOAD_PATH = 'assets/browser-log-upload.json'
UPLOAD_ENDPOINT = 'https://cdn.ls-jl.cn/api/logs'
TOKEN_MAXIMUM = 4096
CONTRACT_PATH = 'assets/browser-launch-contract.json'
JSAPI_PATH = 'libs/libjsapi_browser_12345.so'
JSAPI_RECEIPT_PATH = 'assets/browser-jsapi-build.json'
RUNTIME_MANIFEST_PATH = 'assets/browser-runtime/runtime-manifest.json'
# Compatibility for fixture callers enumerating the source closure. Admission
# never trusts this import-time inventory; current_source_inputs rescans it.
CRITICAL_SOURCES = tuple(sorted(source_names(PROJECT)))
OBSOLETE_OPTIONS = frozenset((
    'importWpeData', 'browser_import_wpe_data', 'import_wpe_data',
    'CHROMIUM_WPE_IMPORT_MODE', 'WPE_IMPORT_MODE',
))


def require(condition, message):
    if not condition:
        raise ValueError('Browser launch admission: ' + message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def current_source_inputs():
    # Generated configuration must never become a source/rebuild input. Inspect
    # only the production source inventory, not private documents or host files.
    for name in source_names(PROJECT) | {APP_PATH, UPLOAD_PATH}:
        if Path(name).name in (Path(APP_PATH).name, Path(UPLOAD_PATH).name):
            require(not os.path.lexists(PROJECT / name), 'generated package assets are forbidden in source')
    for name in ('package.json', 'src/app.json'):
        reject_credentials(json.loads(read(PROJECT, name), object_pairs_hook=unique_object))
    return source_inputs(PROJECT)


def package_metadata():
    package = json.loads(read(PROJECT, 'package.json'), object_pairs_hook=unique_object)
    reject_credentials(package)
    require(isinstance(package, dict) and package.get('appid') == APP_ID, 'wrong source app ID')
    version = package.get('version')
    require(type(version) is str and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', version)
        is not None, 'package.json version must be three canonical integers')
    return package


def archive_filename(version):
    return APP_ID + '.' + version.replace('.', '_') + '.amr'


def validate_token(token):
    require(type(token) is str and 32 <= len(token) <= TOKEN_MAXIMUM and
        re.fullmatch(r'[A-Za-z0-9._~+/-]+={0,2}', token) is not None and
        len(set(token.rstrip('='))) >= 8 and
        not any(token == token[:width] * (len(token) // width) for width in range(1, 17)),
        'invalid or weak log upload bearer token')


def read_upload_token(path, *, excluded=()):
    """Only an external, owner-only, non-linked file can supply a credential."""
    if path is None:
        return None
    message = 'log upload token file must be external, absolute, owned, regular, unlinked and mode 0600'
    path = Path(path)
    require(path.is_absolute(), message)
    try:
        require(path.resolve(strict=True) == path, message)
        require(all(not path.is_relative_to(Path(root).resolve()) for root in (PROJECT, *excluded)), message)
        directory = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for component in path.parts[1:-1]:
                child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                os.close(directory)
                directory = child
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        finally:
            os.close(directory)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and stat.S_IMODE(before.st_mode) == 0o600 and
                before.st_uid == os.geteuid() and before.st_nlink == 1 and before.st_size <= TOKEN_MAXIMUM, message)
            raw = stream.read(TOKEN_MAXIMUM + 1)
            after = path.stat(follow_symlinks=False)
            def identity(info):
                return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
                    info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            require(identity(before) == identity(os.fstat(stream.fileno())) == identity(after) and
                path.resolve(strict=True) == path, 'log upload token file changed while reading')
        token = raw.decode('ascii')
        validate_token(token)
        for name in source_names(PROJECT):
            require(raw not in read(PROJECT, name), 'log upload credential is forbidden in production source')
        return token
    except (OSError, UnicodeError):
        raise ValueError('Browser launch admission: ' + message) from None


def package_assets(token=None, *, beta_auto_upload=False):
    require(type(beta_auto_upload) is bool and not beta_auto_upload,
        'automatic diagnostic grants are retired; explicit consent is required')
    version = package_metadata()['version']
    values = {APP_PATH: dict(schema_version=1, appid=APP_ID, version=version)}
    if token is not None:
        validate_token(token)
        values[UPLOAD_PATH] = dict(endpoint=UPLOAD_ENDPOINT, token=token)
    return {name: (json.dumps(value, indent=2) + '\n').encode() for name, value in values.items()}


def validate_package_assets(assets):
    require(isinstance(assets, dict) and set(assets) in ({APP_PATH}, {APP_PATH, UPLOAD_PATH}),
        'invalid package asset closure')
    for name, raw in assets.items():
        require(type(raw) is bytes and len(raw) <= 8192, 'invalid package asset bytes')
        value = json.loads(raw, object_pairs_hook=unique_object)
        if name == APP_PATH:
            require(value == dict(schema_version=1, appid=APP_ID, version=package_metadata()['version']) and
                type(value.get('schema_version')) is int, 'invalid browser app version sidecar')
        else:
            require(isinstance(value, dict) and set(value) == {'endpoint', 'token'} and
                value['endpoint'] == UPLOAD_ENDPOINT, 'invalid log upload sidecar')
            validate_token(value['token'])


def reject_credentials(value, *, token=None):
    if token is not None:
        require(token not in json.dumps(value, ensure_ascii=False), 'credential outside the log upload sidecar')
    if isinstance(value, dict):
        require(not {'token', 'authorization', 'log_upload_token', 'bearer_token'}.intersection(
            key.lower() for key in value), 'credentials are forbidden in source or package metadata')
        for child in value.values():
            reject_credentials(child)
    elif isinstance(value, list):
        for child in value:
            reject_credentials(child)


def make_launch_contract(jsapi_sha256, runtime_manifest_sha256, *, runtime, jsapi_build_text,
        assets=None):
    jsapi_build = json.loads(jsapi_build_text, object_pairs_hook=unique_object)
    verify_provenance(runtime)
    verify_provenance(jsapi_build, 'JSAPI manifest')
    verify_runtime_media(runtime)
    verify_memory_policy(runtime)
    verify_builds(runtime, jsapi_build, jsapi_sha256, project=PROJECT)
    assets = package_assets() if assets is None else assets
    validate_package_assets(assets)
    token = json.loads(assets[UPLOAD_PATH])['token'] if UPLOAD_PATH in assets else None
    reject_credentials(runtime, token=token)
    reject_credentials(jsapi_build, token=token)
    return dict(version=VERSION, jsapi_sha256=jsapi_sha256,
        jsapi_build_sha256=hashlib.sha256(jsapi_build_text).hexdigest(),
        runtime_manifest_sha256=runtime_manifest_sha256, source_inputs=current_source_inputs(),
        package_assets={name: hashlib.sha256(raw).hexdigest() for name, raw in assets.items()})


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def reject_obsolete_options(value):
    if isinstance(value, dict):
        require(not OBSOLETE_OPTIONS.intersection(value), 'obsolete import options; rebuild the package')
        for child in value.values():
            reject_obsolete_options(child)
    elif isinstance(value, list):
        for child in value:
            reject_obsolete_options(child)


def read_json(package, name, maximum):
    require(package.getinfo(name).file_size <= maximum, 'oversized metadata: ' + name)
    return json.loads(package.read(name), object_pairs_hook=unique_object)


def verify_launch_archive(archive, receipt):
    """Recompute launch bindings before any device operation. No environment bypass."""
    require(isinstance(receipt, dict) and receipt.get('appid') == APP_ID, 'wrong test app ID')
    reject_obsolete_options(receipt)
    reject_credentials(receipt)
    require(digest(archive) == receipt.get('archive_sha256'), 'archive differs from its receipt')
    try:
        with zipfile.ZipFile(archive) as package:
            names = package.namelist()
            require(len(names) == len(set(names)), 'duplicate archive paths')
            require(all(name in (APP_PATH, UPLOAD_PATH) for name in names
                if Path(name).name in (Path(APP_PATH).name, Path(UPLOAD_PATH).name)),
                'package assets must be outside the runtime at their canonical paths')
            require(CONTRACT_PATH in names, 'missing standalone launch contract; rebuild the package')
            raw = package.read(CONTRACT_PATH) if package.getinfo(CONTRACT_PATH).file_size <= 4 * 1024**2 else b''
            require(raw and hashlib.sha256(raw).hexdigest() == receipt.get('launch_contract_sha256'),
                'launch contract differs from its receipt')
            contract = json.loads(raw, object_pairs_hook=unique_object)
            reject_credentials(contract)
            require(isinstance(contract, dict) and set(contract) == {
                'version', 'jsapi_sha256', 'jsapi_build_sha256', 'runtime_manifest_sha256', 'source_inputs',
                'package_assets'}, 'invalid launch contract')
            require(contract['version'] == VERSION, 'unsupported launch contract; rebuild the package')
            require(contract['source_inputs'] == current_source_inputs(),
                'stale production launch sources; rebuild the package')
            manifest = read_json(package, 'manifest.json', 4 * 1024**2)
            reject_credentials(manifest)
            require(isinstance(manifest, dict) and manifest.get('appid') == APP_ID, 'wrong archived app ID')
            require(manifest.get('version') == package_metadata()['version'], 'wrong archived app version')
            bindings = contract['package_assets']
            present = {name for name in (APP_PATH, UPLOAD_PATH) if name in names}
            require(isinstance(bindings, dict) and set(bindings) == present and APP_PATH in present,
                'invalid package asset closure')
            assets = {}
            for name in present:
                info = package.getinfo(name)
                require(info.file_size <= 8192 and stat.S_ISREG(info.external_attr >> 16),
                    'invalid package asset entry')
                if name == UPLOAD_PATH:
                    require(stat.S_IMODE(info.external_attr >> 16) == 0o600, 'log upload sidecar must be mode 0600')
                assets[name] = package.read(name)
                require(hashlib.sha256(assets[name]).hexdigest() == bindings[name], 'unbound package asset: ' + name)
            validate_package_assets(assets)
            require(type(receipt.get('log_upload_configured')) is bool and
                receipt['log_upload_configured'] == (UPLOAD_PATH in present), 'wrong log upload configured flag')
            startup_policy = 'consent'
            require(receipt.get('startup_diagnostics_policy', 'consent') == startup_policy,
                'wrong startup diagnostics policy flag')
            props = manifest.get('props')
            require(isinstance(props, dict) and props.get('browser_engine') == 'chromium', 'not a Chromium package')
            require(props.get('browser_keyboard_renderer') == 'chromium',
                'not a local Chromium keyboard package; rebuild the package')
            reject_obsolete_options(manifest)
            from webgl_sync_policy import verify_launch as verify_webgl_sync_launch
            from webgl_sync_policy import verify_data_tag
            verify_data_tag(props.get('browser_diagnostic_data_tag', ''),
                diagnostics=props.get('browser_diagnostics'), capture=props.get('browser_diagnostic_capture'),
                touch=props.get('browser_input_enabled'), timeout=props.get('browser_diagnostic_timeout_seconds'))
            verify_webgl_sync_launch(enabled=props.get('browser_webgl_sync_timing', False),
                diagnostics=props.get('browser_diagnostics'), capture=props.get('browser_diagnostic_capture'),
                touch=props.get('browser_input_enabled'), timeout=props.get('browser_diagnostic_timeout_seconds'),
                gpu_mode=props.get('browser_gpu_mode'), startup_override=props.get('browser_gpu_startup_override'),
                experiment=props.get('browser_webgl_sync_experiment', ''))
            for name, key in ((JSAPI_PATH, 'jsapi_sha256'), (RUNTIME_MANIFEST_PATH, 'runtime_manifest_sha256'),
                    (JSAPI_RECEIPT_PATH, 'jsapi_build_sha256')):
                with package.open(name) as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                require(actual == contract[key] == receipt.get(key), 'unbound archived payload: ' + name)
            runtime = read_json(package, RUNTIME_MANIFEST_PATH, 16 * 1024**2)
            reject_credentials(runtime)
            verify_provenance(runtime)
            require(isinstance(runtime, dict) and runtime.get('engine') == 'pen_browser', 'not the standalone Chromium engine')
            target = 'mali-only' if runtime.get('distribution_variant') == 'gpu-private' else 'generic'
            require(props.get('browser_distribution_target') == target, 'incorrect MiniApp distribution target')
            require(props.get('development_no_sandbox') is True, 'current native launcher requires a no-sandbox disclosure')
            verify_runtime_media(runtime)
            verify_memory_policy(runtime)
            from parent_surface_policy import verify_launch as verify_parent_launch, verify_manifest as parent_enabled
            verify_parent_launch(runtime,props.get('browser_diagnostics'),props.get('browser_diagnostic_timeout_seconds'))
            parent_marker='assets/browser-runtime/parent-surface-policy'
            require((parent_marker in package.namelist())==parent_enabled(runtime),'Parent compositor marker mismatch')
            if parent_enabled(runtime):require(package.read(parent_marker)==b'trial-v3\n','Invalid parent compositor marker')
            from generated_code_cache_policy import verify_launch as verify_code_cache_launch,verify_archive_marker as verify_code_cache_marker
            verify_code_cache_launch(runtime,diagnostics=props.get('browser_diagnostics'),capture=props.get('browser_diagnostic_capture'),
                touch=props.get('browser_input_enabled'),timeout=props.get('browser_diagnostic_timeout_seconds'),
                data_tag=props.get('browser_diagnostic_data_tag',''),timing=props.get('browser_webgl_sync_timing',False),
                experiment=props.get('browser_webgl_sync_experiment',''))
            verify_code_cache_marker(package,runtime)
            from gpu_upload_reclaim_policy import verify_launch as verify_upload_launch,verify_archive_marker as verify_upload_marker
            verify_upload_launch(runtime,diagnostics=props.get('browser_diagnostics'),capture=props.get('browser_diagnostic_capture'),
                touch=props.get('browser_input_enabled'),timeout=props.get('browser_diagnostic_timeout_seconds'),
                data_tag=props.get('browser_diagnostic_data_tag',''),gpu_mode=props.get('browser_gpu_mode'),
                startup_override=props.get('browser_gpu_startup_override'),timing=props.get('browser_webgl_sync_timing',False),
                experiment=props.get('browser_webgl_sync_experiment',''))
            verify_upload_marker(package,runtime)
            from mali_experiment import verify_launch as verify_mali_launch
            verify_mali_launch(runtime,enabled=receipt.get('mali_experiment',False),
                diagnostics=props.get('browser_diagnostics'),capture=props.get('browser_diagnostic_capture'),
                touch=props.get('browser_input_enabled'),timeout=props.get('browser_diagnostic_timeout_seconds'),
                gpu_mode=props.get('browser_gpu_mode'),startup_override=props.get('browser_gpu_startup_override'),
                experiment=props.get('browser_webgl_sync_experiment',''),data_tag=props.get('browser_diagnostic_data_tag',''))
            token = json.loads(assets[UPLOAD_PATH])['token'] if UPLOAD_PATH in assets else None
            jsapi_build = read_json(package, JSAPI_RECEIPT_PATH, 4 * 1024**2)
            verify_provenance(jsapi_build, 'JSAPI manifest')
            for metadata in (receipt, contract, manifest, runtime, jsapi_build):
                reject_credentials(metadata, token=token)
            verify_builds(runtime, jsapi_build, contract['jsapi_sha256'], project=PROJECT)
            paths = set()
            for row in runtime['files']:
                name = relative(row['path'])
                require(name not in paths, 'duplicate runtime inventory path')
                paths.add(name)
                target = 'assets/browser-runtime/' + name
                require(package.getinfo(target).file_size == row['bytes'], 'runtime payload size mismatch: '+name)
                with package.open(target) as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == row['sha256'],
                        'runtime payload fingerprint mismatch: '+name)
            require({'pen_browser', 'pen_state', 'pen-update-verify', 'browser-supervisor', 'libexec/browser-spawn', 'libexec/pen-launch-diag'} <= paths,
                'missing production runtime payloads')
            require(verify_legal(package, PROJECT, runtime) == receipt.get('license_index_sha256'),
                    'unbound offline license index')
            # Audit the entire ZIP, including files outside the runtime inventory.
            if 'runtime_assets' in runtime or 'chromium/assemble_runtime.py' in runtime['helper_inputs']:
                from runtime_assets import verify_archive
                verify_archive(package, runtime, project=PROJECT)
            require(not any(Path(name).name in {
                'pen_seed', 'renderer_uid_bridge', 'renderer-uid-bridge', 'renderer_uid_launch.sh',
                'renderer_uid_fixture', 'renderer_uid_gpu_probe', 'role_isolation_probe'
            } for name in names), 'isolation research payload in browser package')
            require(contract['source_inputs'] == current_source_inputs(), 'production sources changed during launch admission')
            return contract
    except (KeyError, zipfile.BadZipFile, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Browser launch admission: invalid or incomplete package metadata') from error
