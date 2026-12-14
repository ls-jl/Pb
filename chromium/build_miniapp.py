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
"""Build the isolated Chromium integration AMR; never replace foreign apps."""
import argparse
import hashlib
import json
import ipaddress
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from urllib.parse import urlparse
from build_paths import isolated_path, verify_provenance
from sdk_config import SDKConfig


def export_runtime_manifest(source, copied):
    """Cache layout is host-local; portable packages retain all build evidence."""
    assert not source.samefile(copied), 'Package metadata must not share the source inode'
    original = source.read_bytes()
    assert copied.read_bytes() == original, 'Copied runtime manifest differs before export'
    metadata = json.loads(original)
    assert isinstance(metadata, dict), 'Runtime manifest must be an object'
    removed = []
    if 'content_identity' in metadata:
        metadata.pop('content_identity')
        removed.append('content_identity')
        copied.write_text(json.dumps(metadata, indent=2))
    return dict(kind='runtime_package_source_binding_v1', source_manifest_text=original.decode('utf-8'),
        source_manifest_sha256=hashlib.sha256(original).hexdigest(),
        packaged_manifest_sha256=hashlib.sha256(copied.read_bytes()).hexdigest(), removed_host_fields=removed)


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'chromium'))
VALIDATION_SOURCES = ('chromium/build_miniapp.py','chromium/diagnostic_gpu_policy.py',
    'chromium/runtime_policy.py','chromium/gpu_owner_inputs.py','chromium/verify_runtime.py',
    'chromium/frame_clock_policy.py','chromium/repaint_policy.py','chromium/kms_completion_policy.py','chromium/parent_surface_policy.py','chromium/tile_raster_policy.py',
    'chromium/gbm_allocation_trace.py','chromium/rga_output_policy.py','chromium/browser_pm_inputs.py',
    'chromium/package_launch.py','chromium/package_inputs.py','chromium/pinyin_inputs.py','chromium/pb_legal.py',
    'chromium/linked_notices.py','licenses/chromium-linked/review.json',
    'chromium/build_paths.py','chromium/media_inputs.py',
    'chromium/webgl_sync_policy.py','chromium/mali_experiment.py','chromium/system_heap_inputs.py')
validation_inputs = {name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest() for name in VALIDATION_SOURCES}
from package_launch import (CONTRACT_PATH, JSAPI_RECEIPT_PATH, current_source_inputs,
    make_launch_contract, unique_object, verify_launch_archive, package_metadata,
    package_assets, read_upload_token, archive_filename, reject_credentials)
from package_inputs import verify_builds
from pb_legal import stage_legal, verify_legal
import runtime_assets
launch_source_inputs = current_source_inputs()
APP_ID = '8001237796221269'
parser = argparse.ArgumentParser()
parser.add_argument('--runtime', required=True, type=Path)
parser.add_argument('--jsapi', default=SDKConfig().root / 'stage/jsapi/libjsapi_browser.so', type=Path)
parser.add_argument('--package-root', type=Path, default=SDKConfig().root / 'packages',
                    help='Explicit staging/output directory; tmpfs avoids duplicate build-disk copies')
parser.add_argument('--gpu-mode', choices=('off', 'auto', 'required'),
                    help='Launch default: auto for GPU runtime, off for CPU-only; saved settings retain priority')
parser.add_argument('--gpu-startup-override', choices=('off','auto','required'), default='', help='Explicit diagnostic first-generation override; normal starts use saved GPU preference')
parser.add_argument('--capture', action='store_true', help='Enable owned-plane capture lease; no remote debugging port')
input_group = parser.add_mutually_exclusive_group()
input_group.add_argument('--touch', dest='touch', action='store_true', default=None,
                         help='Enable the configured touch seat (ordinary package default)')
input_group.add_argument('--no-touch', dest='touch', action='store_false',
                         help='Output-only diagnostic package; requires --capture or --diagnostics')
parser.add_argument('--diagnostics', action='store_true', help='Explicit private CDP test endpoint')
parser.add_argument('--webgl-sync-timing', action='store_true', help='Bounded GPU diagnostics only: per-context ANGLE draw/state/barrier timing')
parser.add_argument('--webgl-sync-experiment', choices=('baseline','driver-default','candidate'), default='',
                    help='Bounded GPU diagnostics; driver-default requires the fixed g29 cohort, candidate remains reserved')
parser.add_argument('--diagnostic-data-tag', default='', help='Bounded diagnostics only: lab-* tag selects isolated app-owned test data')
parser.add_argument('--diagnostic-gpu', action='store_true', help='Explicit separately bound GPU fault-cohort AMR; fresh current-app tests only')
parser.add_argument('--diagnostic-timeout-seconds', type=int, help='0 disables the deadline; otherwise 15..3600, diagnostics/capture only')
parser.add_argument('--mali-experiment',action='store_true',help='Explicit fixed g29 diagnostic package; never ordinary')
parser.add_argument('--test-url', default='', help='Temporary LAN fixture; no diagnostic HTML is packaged')
parser.add_argument('--update-download-trial', default='', help='Diagnostics only: same-origin AMR transport/verifier trial; never installs')
parser.add_argument('--update-connections', type=int, choices=(8,12), default=12,
                    help='Diagnostic total asynchronous HTTP task cap; at most 8 per server and 12 overall')
parser.add_argument('--update-install-trial', default='', help='Diagnostics only: verify a local private trial/candidate.amr and exercise native self-install to this target version')
parser.add_argument('--keyboard-backend', choices=('auto','textarea','global'), default='auto', help='Legacy data compatibility only; renderer is always Chromium Views')
upload_group = parser.add_mutually_exclusive_group()
upload_group.add_argument('--log-upload-token-file', type=Path,
                    help='External absolute owner-only 0600 bearer-token file required for upload-capable packages')
upload_group.add_argument('--without-log-upload', action='store_true',
                    help='Explicitly build an offline package without diagnostic upload')
parser.add_argument('--beta-auto-upload', action='store_true',
                    help=argparse.SUPPRESS)
args = parser.parse_args()
for value in vars(args).values():
    if isinstance(value, Path):
        isolated_path(value)
if not args.package_root.is_absolute():
    parser.error('package root must be an absolute path')
package = package_metadata()
if args.log_upload_token_file is None and not args.without_log_upload:
    parser.error('Log upload credentials are required: provide --log-upload-token-file, or explicitly select --without-log-upload for an offline package')
if args.beta_auto_upload:
    parser.error('--beta-auto-upload is retired; device uploads require explicit user consent')
upload_token = read_upload_token(args.log_upload_token_file, excluded=(args.runtime, args.package_root))
generated_assets = package_assets(upload_token, beta_auto_upload=args.beta_auto_upload)
if args.without_log_upload:
    print('WARNING: OFFLINE PACKAGE: diagnostic upload is disabled; do not distribute as a log-collecting beta.', file=sys.stderr)
instrumented = args.capture or args.diagnostics
if args.update_install_trial:
    import re
    if not args.diagnostics or not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',args.update_install_trial) or args.update_download_trial:
        parser.error('Native update trial requires diagnostics, one canonical target version and no transport trial')
if args.update_download_trial:
    from urllib.parse import urlsplit
    trial = urlsplit(args.update_download_trial)
    if not args.diagnostics or trial.scheme != 'https' or trial.netloc != 'cdn.ls-jl.cn' or \
            not trial.path.startswith('/chromium/') or not trial.path.endswith('.amr') or trial.query or trial.fragment:
        parser.error('update transport trial requires diagnostics and the exact HTTPS update-origin AMR URL')
if args.touch is None:
    # Diagnostics keep their explicit seat opt-in; ordinary delivery is usable
    # without remembering a bring-up flag. Host/scene arbitration is unchanged.
    args.touch = not (instrumented or args.diagnostic_gpu)
if not args.touch and not (instrumented or args.diagnostic_gpu):
    parser.error('ordinary packages require touch; --no-touch is diagnostic only')
timeout = args.diagnostic_timeout_seconds
if timeout is None: timeout = 600 if instrumented else 0
if timeout != 0 and (not instrumented or not 15 <= timeout <= 3600):
    parser.error('diagnostic timeout requires --capture/--diagnostics and 0 or 15..3600 seconds')
assert not args.gpu_startup_override or args.diagnostics, 'GPU startup override requires explicit diagnostics'
if args.test_url:
    fixture = urlparse(args.test_url)
    assert fixture.scheme == 'http' and fixture.hostname and not fixture.username and not fixture.password
    assert ipaddress.ip_address(fixture.hostname).is_private, 'Fixture must use an explicit private LAN IP'
runtime = args.runtime.resolve(strict=True)
manifest = json.loads((runtime/'runtime-manifest.json').read_text())
verify_provenance(manifest)
reject_credentials(manifest, token=upload_token)
assert manifest.get('session_policy') == 'lifetime-v1' and (runtime/'session-policy').read_text() == 'lifetime-v1\n', 'Rebuild runtime for the native session lifetime policy'
variant = manifest.get('distribution_variant')
assert variant in ('gpu-private', 'cpu-clean'), 'Runtime must declare an explicit distribution variant'
from browser_pm_inputs import verify_launch as verify_pm_launch
browser_pm_enabled = verify_pm_launch(manifest,
    gpu_mode=args.gpu_mode if args.gpu_mode is not None else ('auto' if variant == 'gpu-private' else 'off'),
    diagnostics=args.diagnostics, timeout=timeout,
    startup_override=args.gpu_startup_override)
assert args.gpu_mode != 'required' or browser_pm_enabled, 'GPU required default is reserved for explicit Browser PM diagnostics'
if variant == 'gpu-private':
    allowed=('stock-owned-diagnostic-fault-v1',) if args.diagnostic_gpu else ('existing-device-only','stock-owned-development-v1')
    assert manifest.get('gpu_kernel_policy') in allowed, \
        'Reassemble GPU runtime with the validated existing-device-only or explicit native stock development policy' \
        if not args.diagnostic_gpu else 'Diagnostic GPU needs its separately validated fault cohort'
    # Normal stock ownership is private development, not a diagnostic experiment.
    # Fault cohorts and rendering/PM experiments retain their own bounded gates.
args.gpu_mode_source = 'explicit' if args.gpu_mode is not None else 'runtime-default'
if args.gpu_mode is None:
    args.gpu_mode = 'auto' if variant == 'gpu-private' else 'off'
from webgl_sync_policy import verify_launch as verify_webgl_sync_launch
from webgl_sync_policy import verify_data_tag
verify_data_tag(args.diagnostic_data_tag, diagnostics=args.diagnostics, capture=args.capture,
    touch=args.touch, timeout=timeout)
from generated_code_cache_policy import verify_launch as verify_code_cache_launch
verify_code_cache_launch(manifest,diagnostics=args.diagnostics,capture=args.capture,touch=args.touch,
    timeout=timeout,data_tag=args.diagnostic_data_tag,timing=args.webgl_sync_timing,experiment=args.webgl_sync_experiment)
from gpu_upload_reclaim_policy import verify_launch as verify_upload_reclaim_launch
verify_upload_reclaim_launch(manifest,diagnostics=args.diagnostics,capture=args.capture,touch=args.touch,
    timeout=timeout,data_tag=args.diagnostic_data_tag,gpu_mode=args.gpu_mode,
    startup_override=args.gpu_startup_override,timing=args.webgl_sync_timing,experiment=args.webgl_sync_experiment)
verify_webgl_sync_launch(enabled=args.webgl_sync_timing, diagnostics=args.diagnostics,
    capture=args.capture, touch=args.touch, timeout=timeout, gpu_mode=args.gpu_mode,
    startup_override=args.gpu_startup_override, experiment=args.webgl_sync_experiment)
from mali_experiment import verify_launch as verify_mali_launch
verify_mali_launch(manifest,enabled=args.mali_experiment,diagnostics=args.diagnostics,capture=args.capture,
    touch=args.touch,timeout=timeout,gpu_mode=args.gpu_mode,startup_override=args.gpu_startup_override,
    experiment=args.webgl_sync_experiment,data_tag=args.diagnostic_data_tag)
from diagnostic_gpu_policy import verify_launch as verify_diagnostic_launch
verify_diagnostic_launch(manifest,enabled=args.diagnostic_gpu,gpu_mode=args.gpu_mode,
    diagnostics=args.diagnostics,capture=args.capture,touch=args.touch,timeout=timeout,
    startup_override=args.gpu_startup_override,test_url=args.test_url)
from frame_clock_policy import verify_clock_launch
verify_clock_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from repaint_policy import verify_repaint_launch
verify_repaint_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from kms_completion_policy import verify_launch as verify_kms_completion_launch
verify_kms_completion_launch(manifest,args.diagnostics,timeout,args.gpu_startup_override)
from parent_surface_policy import verify_launch as verify_parent_launch
verify_parent_launch(manifest,args.diagnostics,timeout)
from tile_raster_policy import verify_launch as verify_tile_raster_launch
verify_tile_raster_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from gbm_allocation_trace import verify_launch as verify_gbm_trace_launch
verify_gbm_trace_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from rga_output_policy import verify_launch as verify_rga_output_launch
verify_rga_output_launch(manifest,args.gpu_mode,args.diagnostics,timeout)
from runtime_policy import verify_platform_package
verify_platform_package(manifest)
from pinyin_inputs import verify_package as verify_pinyin_package
verify_pinyin_package(runtime, manifest)
jsapi = args.jsapi.resolve(strict=True)
if 'firmware_abi' in manifest:
    from check_firmware_abi import compare, firmware_dirs
    sysroot = isolated_path(manifest['helper_toolchain']['target_sysroot'])
    packages = sysroot.parent/'debian-packages.sha256'
    assert hashlib.sha256(packages.read_bytes()).hexdigest() == manifest['firmware_abi']['sdk_packages_sha256'], \
        'Firmware ABI provider inventory changed'
    mismatches = compare([('JSAPI', jsapi)], firmware_dirs(sysroot), runtime=runtime)
    if mismatches:
        raise ValueError('JSAPI/firmware ABI mismatch: ' + json.dumps(mismatches, sort_keys=True))
assert (runtime / 'libexec/browser-spawn').is_file()
assert (runtime / 'browser-supervisor').is_file() and not (runtime / 'run.sh').exists()
assert not (runtime / 'wpe-drm-minimal').exists()
subprocess.run([os.sys.executable, str(PROJECT / 'chromium/verify_runtime.py'), str(runtime), '--read-only',
                *(['--diagnostic-gpu'] if args.diagnostic_gpu else []),
                *(['--mali-experiment'] if args.mali_experiment else [])], check=True)
if current_source_inputs() != launch_source_inputs:
    raise ValueError('Critical launch source changed during runtime/JSAPI validation')
jsapi_build_text = (jsapi.parent / 'build-manifest.json').read_bytes()
jsapi_inputs = json.loads(jsapi_build_text, object_pairs_hook=unique_object)
verify_provenance(jsapi_inputs, 'JSAPI manifest')
reject_credentials(jsapi_inputs, token=upload_token)
jsapi_sha256 = hashlib.sha256(jsapi.read_bytes()).hexdigest()
verify_builds(manifest, jsapi_inputs, jsapi_sha256, project=PROJECT)
subprocess.run(['node', str(PROJECT / 'scripts/jsapi_manifest.mjs'), 'check', str(jsapi),
                str(jsapi.parent / 'build-manifest.json')], cwd=PROJECT, check=True)
subprocess.run(['node', str(PROJECT / 'scripts/verify_elf_abi.mjs'), str(jsapi)], cwd=PROJECT, check=True)
root = args.package_root
root.mkdir(parents=True, exist_ok=True)
assert shutil.disk_usage(root).free > 2 * 1024**3, 'Insufficient build disk space'
stage = Path(tempfile.mkdtemp(prefix='miniapp-', dir=root))
shutil.copytree(PROJECT / 'src', stage / 'src')
shutil.copytree(runtime, stage / 'assets/browser-runtime')
packaged_manifest = stage / 'assets/browser-runtime/runtime-manifest.json'
runtime_binding = export_runtime_manifest(runtime / 'runtime-manifest.json', packaged_manifest)
(stage / 'libs').mkdir()
shutil.copy2(jsapi, stage / 'libs/libjsapi_browser_12345.so')
(stage / JSAPI_RECEIPT_PATH).write_bytes(jsapi_build_text)
for name, raw in generated_assets.items():
    # Exclusive mode-0600 creation avoids even a temporary world-readable token.
    with os.fdopen(os.open(stage / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(raw)
(stage / 'libs/libjsapi_browser_12345.so').chmod(0o755)
shutil.copy2(PROJECT / 'icon.png', stage / 'icon.png')
icon_notices = Path('assets/licenses/pb-icon')
shutil.copytree(PROJECT / icon_notices, stage / icon_notices)
subprocess.run([sys.executable, PROJECT / 'scripts/generate_falcon_legal.py', '--check'], check=True)
stage_legal(PROJECT, stage, manifest)
(stage / 'node_modules').symlink_to(PROJECT / 'node_modules', target_is_directory=True)
package.update(appid=APP_ID)
package.pop('scripts', None)
(stage / 'package.json').write_text(json.dumps(package, indent=2) + '\n')
config_path = stage / 'src/app.json'
config = json.loads(config_path.read_text())
config['props'].update(browser_engine='chromium', development_no_sandbox=True,
                       browser_distribution_target='mali-only' if variant == 'gpu-private' else 'generic',
                       browser_keyboard_renderer='chromium',
                       browser_gpu_mode=args.gpu_mode, browser_diagnostic_capture=args.capture,
                       browser_input_enabled=args.touch, browser_diagnostics=args.diagnostics,
                       browser_test_url=args.test_url, keyboard_backend=args.keyboard_backend)
config['props']['browser_gpu_startup_override'] = args.gpu_startup_override
config['props']['browser_diagnostic_timeout_seconds'] = timeout
config['props']['browser_webgl_sync_timing'] = args.webgl_sync_timing
config['props']['browser_webgl_sync_experiment'] = args.webgl_sync_experiment
config['props']['browser_diagnostic_data_tag'] = args.diagnostic_data_tag
if args.update_download_trial:
    config['props']['browser_update_download_trial'] = args.update_download_trial
    config['props']['browser_update_connections'] = args.update_connections
if args.update_install_trial:
    config['props']['browser_update_install_trial'] = args.update_install_trial
config_path.write_text(json.dumps(config, indent=2) + '\n')
launch_contract = make_launch_contract(jsapi_sha256,
    runtime_binding['packaged_manifest_sha256'], runtime=manifest, jsapi_build_text=jsapi_build_text,
    assets=generated_assets)
if launch_contract['source_inputs'] != launch_source_inputs:
    raise ValueError('Critical launch source changed during runtime/JSAPI validation')
launch_contract_path = stage / CONTRACT_PATH
launch_contract_path.write_text(json.dumps(launch_contract, indent=2) + '\n')
launch_contract_sha256 = hashlib.sha256(launch_contract_path.read_bytes()).hexdigest()
inputs = {}
for directory in ('src',):
    for path in sorted((PROJECT / directory).rglob('*')):
        if path.is_file(): inputs[str(path.relative_to(PROJECT))] = hashlib.sha256(path.read_bytes()).hexdigest()
inputs.update(validation_inputs)
inputs.update(launch_contract['source_inputs'])
for name in ('icon.png', str(icon_notices / 'LICENSE'), str(icon_notices / 'README.md')):
    inputs[name] = hashlib.sha256((PROJECT / name).read_bytes()).hexdigest()
try:
    # Observe this invocation's Rollup write, not a second approximation of the build.
    preload = json.dumps(str(PROJECT / 'scripts/audit_frontend.cjs'), ensure_ascii=False)
    subprocess.run([str(PROJECT / 'node_modules/.bin/aiot-cli'), '--silent', 'build', '-p'], cwd=stage,
        env={'PATH': os.environ['PATH'], 'HOME': str(stage), 'TMPDIR': str(stage),
             'NODE_OPTIONS': '--require=' + preload}, check=True, capture_output=True)
except subprocess.CalledProcessError:
    raise ValueError('MiniApp packager failed; output withheld to protect package credentials') from None
archive = stage / archive_filename(package['version'])
archive.chmod(0o600)
try:
    subprocess.run([sys.executable, '-B', PROJECT / 'scripts/audit_frontend.py', '--archive', archive],
                   cwd=stage, check=True, capture_output=True)
except subprocess.CalledProcessError:
    raise ValueError('Falcon frontend provenance or archive verification failed; output withheld') from None
with zipfile.ZipFile(archive) as package_zip:
    names = package_zip.namelist()
    assert len(names) == len(set(names)), 'Duplicate archive paths'
    assert json.loads(package_zip.read('manifest.json'))['appName'] == package['appName'], 'MiniApp display name differs from project metadata'
    assert json.loads(package_zip.read('manifest.json'))['props']['browser_distribution_target'] == config['props']['browser_distribution_target']
    assert 'assets/browser-runtime/pen_browser' in names
    assert 'assets/browser-runtime/browser-supervisor' in names
    assert 'assets/browser-runtime/run.sh' not in names
    assert hashlib.sha256(package_zip.read(CONTRACT_PATH)).hexdigest() == launch_contract_sha256
    for name in ('icon.png', str(icon_notices / 'LICENSE'), str(icon_notices / 'README.md')):
        assert hashlib.sha256(package_zip.read(name)).hexdigest() == inputs[name], name
    assert not any('wpe-runtime' in name or 'content_shell' in name or 'WPEWebKit' in name for name in names)
    assert not any('pen_audio_mixer_tests' in name for name in names), 'Diagnostic audio tests must not be packaged'
    assert hashlib.sha256(package_zip.read('assets/browser-runtime/runtime-manifest.json')).hexdigest() == runtime_binding['packaged_manifest_sha256']
    runtime_manifest = json.loads((runtime / 'runtime-manifest.json').read_text())
    license_index = verify_legal(package_zip, PROJECT, runtime_manifest)
    runtime_assets.verify_archive(package_zip, runtime_manifest, project=PROJECT)
    for item in runtime_manifest['files']:
        name = 'assets/browser-runtime/' + item['path']
        assert package_zip.getinfo(name).file_size == item['bytes'], name
        with package_zip.open(name) as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == item['sha256'], name
    with package_zip.open('libs/libjsapi_browser_12345.so') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == hashlib.sha256(jsapi.read_bytes()).hexdigest()
assert all(hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()==value for name,value in inputs.items()), 'MiniApp source/validation policy changed during packaging'
receipt = {'kind': 'private_miniapp_integration_test', 'appid': APP_ID,
    'license_index_sha256': license_index,
    'log_upload_configured': upload_token is not None,
    'startup_diagnostics_policy': 'consent',
    'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
    'runtime_manifest_sha256': runtime_binding['packaged_manifest_sha256'],
    'launch_contract_sha256': launch_contract_sha256,
    'jsapi_sha256': hashlib.sha256(jsapi.read_bytes()).hexdigest(), 'source_inputs': inputs,
    'jsapi_build_sha256': launch_contract['jsapi_build_sha256'],
    'gpu_mode': args.gpu_mode, 'gpu_mode_source': args.gpu_mode_source,
    'diagnostic_capture': args.capture, 'touch_trial':args.touch,
    'diagnostics':args.diagnostics, 'test_url':args.test_url, 'input_accepted': False, 'sandbox_accepted': False,
    'session_policy':'lifetime-v1', 'diagnostic_timeout_seconds':timeout,
    'keyboard_backend':args.keyboard_backend,
    'browser_keyboard_renderer':'chromium',
    'local_keyboard':manifest['local_keyboard'],
    'gpu_startup_override':args.gpu_startup_override,
    'distribution_variant':variant, 'mpp_backend':manifest.get('mpp_backend','legacy'),
    'mpp_encoder':bool(manifest.get('mpp_encoder_inputs')),
    'mpp_hevc':manifest.get('mpp_hevc',False),
    'capture_policy':manifest.get('capture_policy','deny'),
    'mpp_cpu_output':manifest.get('mpp_cpu_output',False),
    'shared_memory_backend':manifest.get('shared_memory_backend','legacy'),
    'audio_mixer_policy':manifest.get('audio_mixer_policy','upstream'),
    'mpp_cpu_cacheable':manifest.get('mpp_cpu_cacheable',False),
    'wayland_frame_clock':manifest.get('wayland_frame_clock'),
    'repaint_window_trial_ms':manifest.get('repaint_window_trial_ms'),
    'tile_raster_trial':manifest.get('tile_raster_trial'),
    'rga_output':manifest.get('rga_output'),
    'limits': ['Configured input is an explicit integration trial, not automatic acceptance.',
               'CPU clean direct MPP candidate; license/security acceptance pending.' if variant=='cpu-clean' and manifest.get('mpp_backend')=='direct' else
               'CPU clean software-video candidate; license/security acceptance pending.' if variant=='cpu-clean' else
               'Private direct MPP candidate excludes the disputed plugin; license/security acceptance pending.' if manifest.get('mpp_backend')=='direct' else
               'Private package includes disputed media plugin; not for public redistribution.',
               f'Diagnostic session expires after {timeout} seconds.' if timeout else
               'No session lifetime deadline; native parent-death and orderly shutdown guards remain active.']}
if args.diagnostic_gpu:
    receipt.update(diagnostic_gpu=True,gpu_kernel_policy=manifest['gpu_kernel_policy'],
                   diagnostic_gpu_owner=manifest['diagnostic_gpu_owner'])
receipt['mali_experiment']=args.mali_experiment
if browser_pm_enabled:
    receipt['browser_pm_diagnostic'] = manifest['browser_pm_diagnostic']
assert current_source_inputs() == launch_contract['source_inputs'], 'Critical launch source changed during packaging'
verify_launch_archive(archive, receipt)
(stage / 'package-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
(stage / 'runtime-package-source.json').write_text(json.dumps(runtime_binding, indent=2) + '\n')
print('CHROMIUM_MINIAPP=' + str(archive))
