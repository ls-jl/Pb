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
"""Check archive integrity and declared release gates, not legal/security approval."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'chromium'))
from mali_inputs import HELPER_RECEIPT, collect_mali_inputs, collect_vendor_mali_inputs
from package_launch import UPLOAD_PATH, archive_filename, package_metadata
from pb_legal import verify_legal

PREFIX = 'assets/browser-runtime/'
MANIFEST = PREFIX + 'runtime-manifest.json'
APP_MANIFEST = 'manifest.json'
MALI_LIB = 'gpu/mali/lib/'
MALI_NOTICES = 'share/licenses/mali/'
ENGINE_NOTICES = PREFIX + 'share/licenses/chromium-engine/'
GPU = re.compile(r'(?:^|/)gpu/(?:mali|modules)(?:/|$)', re.I)
MALI = re.compile(r'(?:^|/)libmali[^/]*\.so(?:\.|$)', re.I)
KERNEL = re.compile(r'\.ko(?:\.(?:gz|xz|zst))?$', re.I)
DISPUTED = re.compile(r'(?:^|/)libv4l-rkmpp\.so(?:\.|$)', re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, 'Duplicate runtime JSON key: ' + name)
        result[name] = value
    return result


def valid_path(name, directory=False):
    value = name[:-1] if directory and name.endswith('/') else name
    require(value and value != '.' and not value.startswith('/') and '\\' not in value and
            not any(ord(c) < 32 or ord(c) == 127 for c in value) and
            '..' not in value.split('/') and PurePosixPath(value).as_posix() == value,
            'Unsafe or ambiguous archive path: ' + repr(name))
    return value


def inventory(archive):
    entries = archive.infolist()
    require(0 < len(entries) <= 20000, 'Empty or oversized archive inventory')
    seen, files, total = set(), {}, 0
    for entry in entries:
        require(entry.orig_filename == entry.filename, 'Truncated archive filename')
        name = valid_path(entry.filename, entry.is_dir())
        require(name not in seen, 'Duplicate archive path: ' + name)
        seen.add(name)
        mode = stat.S_IFMT(entry.external_attr >> 16)
        require(mode in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),
                'Link or special archive entry: ' + name)
        require(not entry.flag_bits & 1, 'Encrypted archive entry: ' + name)
        require(0 <= entry.file_size <= 512 * 1024**2, 'Oversized archive entry: ' + name)
        total += entry.file_size
        require(total <= 2 * 1024**3, 'Oversized expanded archive')
        if not entry.is_dir():
            files[name] = entry
    for name in files:
        require(not any(p.as_posix() in files for p in PurePosixPath(name).parents),
                'File shadows an archive directory: ' + name)
    return files


def verify_external_boundaries(archive, files):
    """Reject direct inclusion, including renamed copies; not a source similarity test."""
    project = Path(__file__).resolve().parents[1]
    review = json.loads((project/'docs/licensing/project-scope.json').read_bytes(),
                        object_pairs_hook=unique_object)
    excluded = {n:r['before'] for n,r in review['files'].items() if r['scope']=='external'}
    require(len(excluded)==17, 'Review external source exclusions before changing the set')
    # Reclassification changes the source grant, not the AMR payload policy.
    tool='tools/diagnostics/drm_fb_dump.c'
    record=review['files'][tool]
    require(record['decision']=='full' and record['scope']=='original','Unexpected DRM tool scope')
    blocked={**excluded,tool:record['after']}
    hashes=set(blocked.values()) | {record['before']}
    sizes = {4285}  # Original file before the bilingual header.
    for name,reference in blocked.items():
        path = project/valid_path(name)
        require(path.resolve()==path and path.is_file(), 'Missing excluded source: '+name)
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==reference, 'Recheck changed external source: '+name)
        sizes.add(len(raw))
    contract = 'assets/browser-launch-contract.json'
    if contract in files:
        require(files[contract].file_size <= 8*1024**2, 'Oversized launch contract')
        body = json.loads(archive.read(contract),object_pairs_hook=unique_object)
        inputs = body.get('source_inputs') if isinstance(body,dict) else None
        require(isinstance(inputs,dict) and all(isinstance(pin,str) for pin in inputs.values()) and
                not blocked.keys() & inputs.keys() and
                hashes.isdisjoint(inputs.values()), 'External source in launch inputs')
    for name,info in files.items():
        require(not any(name==p or name.endswith('/'+p) for p in blocked),
                'External fixture path: '+name)
        if info.file_size in sizes:
            require(hashlib.sha256(archive.read(info)).hexdigest() not in hashes,
                    'External fixture bytes: '+name)
    return len(excluded)


def verify_runtime_inventory(archive, files, manifest):
    require(isinstance(manifest, dict) and isinstance(manifest.get('files'), list),
            'Missing Chromium runtime file inventory')
    declared = {}
    for item in manifest['files']:
        require(isinstance(item, dict) and isinstance(item.get('path'), str),
                'Invalid runtime file record')
        name = valid_path(item['path'])
        require(name not in declared and isinstance(item.get('sha256'), str) and
                re.fullmatch(r'[0-9a-f]{64}', item['sha256']) and
                type(item.get('bytes')) is int and item['bytes'] >= 0,
                'Duplicate or invalid runtime file metadata: ' + name)
        declared[name] = item
    actual = {n.removeprefix(PREFIX) for n in files if n.startswith(PREFIX)}
    require(actual - {'runtime-manifest.json', 'elf-verification.json'} == declared.keys(),
            'Runtime archive inventory differs from manifest')
    for name, item in declared.items():
        entry = files[PREFIX + name]
        require(entry.file_size == item['bytes'], 'Runtime file size mismatch: ' + name)
        with archive.open(entry) as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(digest == item['sha256'], 'Runtime file hash mismatch: ' + name)


def verify_archive_mali(archive, files, manifest, mali_stage):
    require(mali_stage is not None, 'An independent local Mali build stage is required')
    selected = {name.removeprefix(PREFIX): entry for name, entry in files.items()
                if name.startswith(PREFIX + MALI_LIB) or name.startswith(PREFIX + MALI_NOTICES)
                or name in (PREFIX + 'mali-driver-profile', PREFIX + HELPER_RECEIPT,
                            PREFIX + 'libexec/pen-gpu-probe')}
    require(sum(p.file_size for p in selected.values()) <= 128 * 1024**2,
            'Oversized Mali verification input')
    with tempfile.TemporaryDirectory(prefix='pen-public-mali-') as directory:
        root = Path(directory)
        # Never extract arbitrary archive members or preserve ZIP permissions.
        for relative, entry in selected.items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output)
        vendor = collect_vendor_mali_inputs(root)
        # Use compiler paths from local build evidence only, never from the ZIP.
        record = collect_mali_inputs(mali_stage)
        require({k: record[k] for k in vendor if k != 'files'} ==
                {k: v for k, v in vendor.items() if k != 'files'} and
                set(selected) == record['files'].keys(), 'Mali stage or archive inventory mismatch')
        for name, digest in record['files'].items():
            with (root / name).open('rb') as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == digest,
                        'Mali build evidence differs from archive: ' + name)
    require(manifest.get('mali_redistribution') == record,
            'Archive Mali authorization record differs from actual driver/notices')
    return record


def verify_engine_notices(archive, files, manifest):
    name = ENGINE_NOTICES + 'notice-manifest.json'
    if name not in files:
        return None
    require(files[name].file_size <= 8 * 1024**2, 'Oversized engine notice manifest')
    raw = archive.read(files[name])
    record = json.loads(raw, object_pairs_hook=unique_object)
    require(isinstance(record, dict) and record.get('kind') == 'chromium-engine-license-audit-v1' and
            record.get('discovery_complete') is True and record.get('upstream_had_errors') is False and
            record.get('target') == '//pen_browser' and record.get('shipped_only') is True,
            'Engine notice discovery is incomplete')
    source = manifest.get('source', {})
    engine = manifest.get('engine_build')
    require(isinstance(source, dict) and isinstance(engine, dict) and
            engine.get('kind') == 'completed_engine_build_v1' and
            isinstance(source.get('revision'), str) and re.fullmatch(r'[0-9a-f]{40}', source['revision']) and
            record.get('source_revision') == source['revision'] and record.get('engine_build') == engine,
            'Engine notices belong to another source/build')
    binary = manifest.get('unstripped_content_sha256')
    require(isinstance(binary, str) and re.fullmatch(r'[0-9a-f]{64}', binary) and
            isinstance(engine.get('outputs'), dict) and engine['outputs'].get('pen_browser') == binary,
            'Engine notices lack actual engine binding')
    profile = record.get('metadata_profile')
    if profile is not None:
        require(isinstance(profile, dict) and profile.get('kind') == 'pen-engine-license-profile-v1' and
                profile.get('source_revision') == source['revision'] and
                isinstance(profile.get('profile_sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', profile['profile_sha256']),
                'Unbound supplemental engine metadata')
        scope = record.get('resource_scope')
        require(isinstance(scope, dict) and scope.get('kind') == 'pen-shipped-resource-scope-v1' and
                scope.get('complete') is True and isinstance(scope.get('shipping_paks'), dict),
                'Missing supplemental resource scope')
        actual_paks = {path.removeprefix(PREFIX) for path in files if path.startswith(PREFIX) and path.endswith('.pak')}
        require(scope['shipping_paks'].keys() == actual_paks, 'Shipped resource scope differs from archive')
        for path, expected in scope['shipping_paks'].items():
            valid_path(path)
            require(isinstance(expected, str) and re.fullmatch(r'[0-9a-f]{64}', expected), 'Invalid shipped resource hash')
            with archive.open(files[PREFIX + path]) as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == expected, 'Supplemental resource binding changed')
    originals, components, outputs = (record.get(key) for key in ('license_files', 'components', 'outputs'))
    require(isinstance(originals, dict) and originals and len(originals) <= 4096 and
            isinstance(components, list) and 1 < len(components) <= 4096 and isinstance(outputs, dict),
            'Missing engine license component inventory')
    referenced = set()
    for component in components:
        require(isinstance(component, dict) and all(isinstance(component.get(key), str) and component[key]
                for key in ('name', 'url', 'license')) and isinstance(component.get('files'), list) and component['files'],
                'Malformed engine license component')
        for path in component['files']:
            require(isinstance(path, str), 'Invalid component notice path')
            referenced.add(valid_path(path))
    require(referenced == originals.keys(), 'Engine component/license file coverage differs')
    from linked_notices import verify_review
    verify_review(record)
    expected = {'THIRD_PARTY_LICENSES.txt'}
    total = 0
    for path, item in originals.items():
        valid_path(path)
        require(isinstance(item, dict) and type(item.get('bytes')) is int and
                0 < item['bytes'] <= 4 * 1024**2 and isinstance(item.get('sha256'), str) and
                re.fullmatch(r'[0-9a-f]{64}', item['sha256']), 'Invalid original notice metadata')
        target = 'original-notices/' + path
        expected.add(target)
        require(outputs.get(target) == item['sha256'] and ENGINE_NOTICES + target in files and
                files[ENGINE_NOTICES + target].file_size == item['bytes'], 'Missing or mismatched original notice')
        total += item['bytes']
    require(total <= 128 * 1024**2 and outputs.keys() == expected and
            {key.removeprefix(ENGINE_NOTICES) for key in files if key.startswith(ENGINE_NOTICES)} ==
            expected | {'notice-manifest.json'}, 'Engine notice bundle inventory differs')
    for path, digest in outputs.items():
        require(isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest), 'Invalid engine notice digest')
        entry = files[ENGINE_NOTICES + path]
        require(0 < entry.file_size <= 128 * 1024**2, 'Empty or oversized engine notice')
        with archive.open(entry) as stream:
            require(hashlib.file_digest(stream, 'sha256').hexdigest() == digest, 'Engine notice bytes differ')
    result = dict(manifest_sha256=hashlib.sha256(raw).hexdigest(), components=len(components),
                  original_notice_files=len(originals), scope='bound-GN-notices-not-legal-approval')
    if 'engine_notices' in manifest:
        require(manifest['engine_notices'] == result, 'Engine notice binding differs from runtime manifest')
    return result


def verify_startup_configuration(archive, files):
    require(APP_MANIFEST in files, 'Missing packaged MiniApp startup manifest')
    entry = files[APP_MANIFEST]
    require(0 < entry.file_size <= 8 * 1024**2, 'Empty or oversized MiniApp startup manifest')
    raw = archive.read(entry)
    config = json.loads(raw, object_pairs_hook=unique_object)
    require(isinstance(config, dict) and isinstance(config.get('props'), dict),
            'Missing MiniApp startup properties')
    props = config['props']
    require(props.get('browser_engine') == 'chromium', 'MiniApp startup does not select Chromium')
    rules = (
        ('browser_diagnostics', bool, False, 'MiniApp enables browser diagnostics'),
        ('browser_diagnostic_capture', bool, False, 'MiniApp enables diagnostic DRM capture'),
        ('browser_test_url', str, '', 'MiniApp configures a diagnostic startup URL'),
        ('browser_diagnostic_timeout_seconds', int, 0, 'MiniApp enables a diagnostic lifetime deadline'),
        ('browser_gpu_startup_override', str, '', 'MiniApp enables a diagnostic GPU startup override'),
    )
    require(type(props.get('development_no_sandbox')) is bool,
            'Missing or invalid MiniApp startup property: development_no_sandbox')
    blockers = []
    for name, expected_type, expected, message in rules:
        require(type(props.get(name)) is expected_type, 'Missing or invalid MiniApp startup property: ' + name)
        if props[name] != expected:
            blockers.append(message)
    # Never copy fixture/authentication URLs into the release report.
    return dict(kind='miniapp-startup-policy-v1', manifest_sha256=hashlib.sha256(raw).hexdigest(),
                development_no_sandbox=props['development_no_sandbox'],
                diagnostics=props['browser_diagnostics'], diagnostic_capture=props['browser_diagnostic_capture'],
                test_url_configured=bool(props['browser_test_url']),
                diagnostic_timeout_seconds=props['browser_diagnostic_timeout_seconds'],
                gpu_startup_override_configured=bool(props['browser_gpu_startup_override']),
                distribution_target=props.get('browser_distribution_target'),
                safe_configuration=not blockers and not props['development_no_sandbox'],
                scope='launch-configuration-not-sandbox-approval'), blockers


def check_disclosure(archive, files, manifest, startup, result):
    # A project release is not sandbox certification. Keep inconsistent or
    # missing declarations separate from an explicitly disclosed limitation.
    disabled = startup['development_no_sandbox']
    accepted = manifest.get('sandbox_accepted')
    require(type(accepted) is bool, 'Missing or invalid runtime sandbox status')
    result['sandbox_accepted'] = accepted
    if disabled and accepted:
        result['blockers'].append('MiniApp enables development no-sandbox launch but claims sandbox acceptance')
    if disabled or not accepted:
        result['warnings'].append('Chromium sandbox disabled' if disabled else 'Sandbox acceptance unverified')
    mali = manifest['runtime_features']['packaged_mali']
    require(startup['distribution_target'] == ('mali-only' if mali else 'generic'),
            'MiniApp distribution target does not match packaged driver')
    if mali:
        result['warnings'].append('Mali devices only, including CPU fallback')
    entry = files.get('frame.js')
    require(entry is not None and 0 < entry.file_size <= 8 * 1024**2,
            'Missing or oversized first-run entry')
    bundle = archive.read(entry)
    markers = [b'browserTermsV1', b'decideTerms']
    markers.extend(text.encode() for text in (
        '滑到底部', '不同意仍可使用离线元素周期表', '条款版本 1.1 · 重点摘要',
        '自动上传诊断默认关闭，需另行同意', '默认在本机保留最近最多 2 MiB', '停止记录或清空日志',
        '公告、自动检查更新、更新服务器异常报告和网络登录检测默认开启', '各有独立开关',
        '总开关暂停自动联网', '服务器可见来源 IP', '启动页诊断上传不跟随浏览器代理',
        '设置了手动代理时，检测默认关闭', '跟随代理或绕过代理直连'))
    if disabled:
        markers.append('未启用 Chromium 沙箱，网页进程缺少这层隔离'.encode())
    if mali:
        markers.extend((b'mali-only', '仅适用于采用 Arm 授权 Mali GPU 的设备'.encode(),
                        '使用 CPU 渲染或自动回退不改变适用范围'.encode()))
    require(all(m in bundle for m in markers), 'Missing first-run disclosure in packaged entry')


def inspect_archive(path, *, mali_stage=None):
    result = dict(kind='public-archive-policy-v4', public_policy_passed=False,
                  scope='archive-integrity-and-declared-release-gates',
                  mali_redistribution=None, engine_notices=None, miniapp_startup=None, blockers=[], warnings=[])
    with Path(path).open('rb') as stream, zipfile.ZipFile(stream) as archive:
        before = os.fstat(stream.fileno())
        files = inventory(archive)
        result['external_files_checked'] = verify_external_boundaries(archive,files)
        if UPLOAD_PATH in files:
            require(files[UPLOAD_PATH].file_size <= 8192, 'Oversized diagnostic upload configuration')
            upload = json.loads(archive.read(files[UPLOAD_PATH]), object_pairs_hook=unique_object)
            require(isinstance(upload, dict) and 'startup_policy' not in upload,
                    'Automatic startup upload is restricted to invited beta packages')
        for name in files:
            require(not KERNEL.search(name) and '/gpu/modules/' not in '/' + name.lower() + '/',
                    'Kernel payload needs a verified corresponding-source release path: ' + name)
            require(not DISPUTED.search(name), 'Disputed media plugin: ' + name)
        gpu = [name for name in files if GPU.search(name) or MALI.search(name)]
        require(not any(name.startswith(PREFIX) for name in files) or MANIFEST in files,
                'Chromium payload lacks its release manifest')
        require(not gpu or MANIFEST in files,
                'GPU payload lacks a reviewed Chromium runtime manifest')
        require(all(name.startswith(PREFIX + MALI_LIB) or name == PREFIX + HELPER_RECEIPT for name in gpu),
                'Unreviewed GPU payload outside canonical Mali runtime')
        if MANIFEST in files:
            require(files[MANIFEST].file_size <= 8 * 1024**2, 'Oversized runtime manifest')
            manifest = json.loads(archive.read(files[MANIFEST]), object_pairs_hook=unique_object)
            verify_runtime_inventory(archive, files, manifest)
            startup, startup_blockers = verify_startup_configuration(archive, files)
            result['miniapp_startup'] = startup
            result['blockers'].extend(startup_blockers)
            require(manifest.get('engine') == 'pen_browser' and
                    manifest.get('launcher') == 'native_supervisor',
                    'Public Chromium runtime must use the production native launcher')
            for entry in ('pen_browser', 'pen-update-verify', 'browser-supervisor', 'libexec/browser-spawn'):
                require(PREFIX + entry in files, 'Missing production runtime entry: ' + entry)
            variant = manifest.get('distribution_variant')
            require(variant in ('gpu-private', 'cpu-clean'), 'Unknown runtime capabilities')
            require(PREFIX + 'runtime-capabilities' in files and
                    archive.read(files[PREFIX + 'runtime-capabilities']) == (variant + '\n').encode(),
                    'Archive capability marker mismatch')
            features = manifest.get('runtime_features')
            require(isinstance(features, dict) and features.get('packaged_mali') is bool(gpu)
                    and bool(gpu) == (variant == 'gpu-private'), 'Mali capability mismatch')
            if gpu:
                require(manifest.get('gpu_kernel_policy') == 'existing-device-only',
                        'Unreviewed GPU kernel policy')
                result['mali_redistribution'] = verify_archive_mali(archive, files, manifest, mali_stage)
                scope = manifest.get('gpu_library_scope', {})
                if not (isinstance(scope, dict) and scope.get('default') == 'scoped' and
                        scope.get('scoped_accepted') is True):
                    result['blockers'].append('Scoped GPU library loading is not accepted')
            else:
                require(manifest.get('mali_redistribution') is None,
                        'CPU archive claims packaged Mali authorization')
            result['engine_notices'] = verify_engine_notices(archive, files, manifest)
            if result['engine_notices'] is None:
                result['blockers'].append('GN engine third-party notices incomplete')
            platform = manifest.get('platform', {})
            if manifest.get('generated_code_cache_trial') is not None or PREFIX+'generated-code-cache-policy' in files:
                result['blockers'].append('Generated code-cache trial is not public-release accepted')
            if manifest.get('tile_raster_trial') is not None or PREFIX+'tile-raster-policy' in files:
                result['blockers'].append('Experimental tile raster policy is not public-release accepted')
            if (manifest.get('gbm_allocation_trace') is not None or PREFIX+'gbm-allocation-trace' in files or
                    PREFIX+'libexec/libpen-gbm-allocation-trace.so' in files):
                result['blockers'].append('GPU allocation diagnostics must not enter a public release')
            if manifest.get('visibility_gpu') is not None or PREFIX+'libexec/pen-gpu-reader.so' in files or PREFIX+'visibility-gpu' in files:
                result['blockers'].append('Experimental GPU visibility reader is not public-release accepted')
            if manifest.get('visibility_reader') is not None or PREFIX+'libexec/pen-alpha-reader' in files:
                result['blockers'].append('Experimental CPU alpha reader is not public-release accepted')
            if (manifest.get('visibility_transfer') is not None or PREFIX+'libexec/pen-vis-copy' in files or
                    PREFIX+'visibility-transfer' in files or PREFIX+'libexec/visibility/librga.so.2' in files):
                result['blockers'].append('Experimental visibility copy is not public-release accepted')
            build=platform.get('build',{}) if isinstance(platform,dict) else {}
            from repaint_policy import command_window
            command=build.get('compile_command',[]) if isinstance(build,dict) else None
            if type(command) is not list or any(type(arg) is not str for arg in command):
                repaint_define='invalid'
            else:
                try:repaint_define=command_window(command)
                except (AssertionError,ValueError,IndexError):repaint_define='invalid'
            if repaint_define is not None or manifest.get('repaint_window_trial_ms') is not None or isinstance(build,dict) and build.get('repaint_window_trial_ms') is not None:
                result['blockers'].append('Experimental repaint window is not public-release accepted')
            if not (isinstance(platform, dict) and platform.get('available') == 'cooperative' and
                    platform.get('hardware_accepted') is True and
                    platform.get('input_integrity_accepted') is True):
                result['blockers'].append('Cooperative platform/input acceptance incomplete')
            if manifest.get('public_delivery_blocked') or manifest.get('release_accepted') is not True:
                result['blockers'].append('Source/license and full release acceptance incomplete')
            check_disclosure(archive, files, manifest, startup, result)
            result['license_index_sha256'] = verify_legal(archive, Path(__file__).resolve().parents[1], manifest)
        # Runtime members above were consumed for hashes/JSON. Read everything
        # else too: a valid central directory alone does not check payload CRCs.
        for name, entry in files.items():
            if MANIFEST not in files or not name.startswith(PREFIX) or name == PREFIX + 'elf-verification.json':
                with archive.open(entry) as member:
                    hashlib.file_digest(member, 'sha256')
        stream.seek(0)
        result['archive_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        after = os.fstat(stream.fileno())
        current_path = Path(path).stat()
        require((after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) ==
                (current_path.st_dev, current_path.st_ino, current_path.st_size,
                 current_path.st_mtime_ns, current_path.st_ctime_ns),
                'Archive path replaced during verification')
        require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'Archive changed during verification')
    result['public_policy_passed'] = not result['blockers']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', nargs='?', default=archive_filename(package_metadata()['version']), type=Path)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--mali-stage', type=Path, help='Trusted local GPU stage for packaged Mali verification')
    args = parser.parse_args()
    try:
        result = inspect_archive(args.archive, mali_stage=args.mali_stage)
        if args.json:
            print(json.dumps(result, indent=2))
        elif result['public_policy_passed']:
            print(f'Public archive policy passed: {args.archive}')
        if not args.json:
            for warning in result['warnings']:
                print('Release warning: ' + warning, file=sys.stderr)
        if result['blockers']:
            print('Public release blocked: ' + '; '.join(result['blockers']), file=sys.stderr)
        return 0 if result['public_policy_passed'] else 1
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError,
            subprocess.SubprocessError) as error:
        print(f'Public release blocked: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
