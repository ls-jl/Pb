#!/usr/bin/env python3
"""Build the isolated, private 8450 integration AMR; never replace WPE outputs."""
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
    'chromium/frame_clock_policy.py','chromium/repaint_policy.py','chromium/tile_raster_policy.py',
    'chromium/gbm_allocation_trace.py','chromium/rga_output_policy.py','chromium/browser_pm_inputs.py')
validation_inputs = {name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest() for name in VALIDATION_SOURCES}
APP_ID = '8001779591038450'
parser = argparse.ArgumentParser()
parser.add_argument('--runtime', required=True, type=Path)
parser.add_argument('--jsapi', default='/srv/wpe-build/build/stage/jsapi/libjsapi_browser.so', type=Path)
parser.add_argument('--package-root', type=Path, default=Path('/srv/wpe-build/chromium-pen/packages'),
                    help='Explicit staging/output directory; tmpfs avoids duplicate build-disk copies')
parser.add_argument('--gpu-mode', choices=('off', 'auto', 'required'),
                    help='Launch default: auto for GPU runtime, off for CPU-only; saved settings retain priority')
parser.add_argument('--gpu-startup-override', choices=('off','auto','required'), default='', help='Explicit diagnostic first-generation override; normal starts use saved GPU preference')
parser.add_argument('--capture', action='store_true', help='Enable owned-plane capture lease; no remote debugging port')
parser.add_argument('--touch', action='store_true', help='Explicit configured-seat integration trial')
parser.add_argument('--diagnostics', action='store_true', help='Explicit private CDP test endpoint')
parser.add_argument('--diagnostic-gpu', action='store_true', help='Explicit separately bound GPU fault-cohort AMR; fresh8450 tests only')
parser.add_argument('--diagnostic-timeout-seconds', type=int, help='0 disables the deadline; otherwise 15..3600, diagnostics/capture only')
parser.add_argument('--test-url', default='', help='Temporary LAN fixture; no diagnostic HTML is packaged')
parser.add_argument('--keyboard-backend', choices=('auto','textarea','global'), default='auto', help='Diagnostic capability-path A/B only')
parser.add_argument('--import-wpe-data', action='store_true', help='Fork existing WPE browser metadata on first startup; never import cookies or site storage')
args = parser.parse_args()
if not args.package_root.is_absolute():
    parser.error('package root must be an absolute path')
instrumented = args.capture or args.diagnostics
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
assert manifest.get('session_policy') == 'lifetime-v1' and (runtime/'session-policy').read_text() == 'lifetime-v1\n', 'Rebuild runtime for the native session lifetime policy'
variant = manifest.get('distribution_variant')
assert variant in ('gpu-private', 'cpu-clean'), 'Runtime must declare an explicit distribution variant'
from browser_pm_inputs import verify_launch as verify_pm_launch
browser_pm_enabled = verify_pm_launch(manifest,
    gpu_mode=args.gpu_mode if args.gpu_mode is not None else ('auto' if variant == 'gpu-private' else 'off'),
    diagnostics=args.diagnostics, timeout=timeout, import_wpe=args.import_wpe_data,
    startup_override=args.gpu_startup_override)
assert args.gpu_mode != 'required' or browser_pm_enabled, 'GPU required default is reserved for explicit Browser PM diagnostics'
if variant == 'gpu-private':
    allowed=('stock-owned-diagnostic-fault-v1',) if args.diagnostic_gpu else ('existing-device-only','stock-owned-development-v1')
    assert manifest.get('gpu_kernel_policy') in allowed, \
        'Reassemble GPU runtime with the validated existing-device-only or explicit native stock development policy' \
        if not args.diagnostic_gpu else 'Diagnostic GPU needs its separately validated fault cohort'
    if manifest.get('gpu_kernel_policy')=='stock-owned-development-v1':
        assert args.diagnostics and timeout > 0, 'Stock GPU ownership requires bounded development diagnostics'
args.gpu_mode_source = 'explicit' if args.gpu_mode is not None else 'runtime-default'
if args.gpu_mode is None:
    args.gpu_mode = 'auto' if variant == 'gpu-private' else 'off'
from diagnostic_gpu_policy import verify_launch as verify_diagnostic_launch
verify_diagnostic_launch(manifest,enabled=args.diagnostic_gpu,gpu_mode=args.gpu_mode,
    diagnostics=args.diagnostics,capture=args.capture,touch=args.touch,timeout=timeout,
    import_wpe=args.import_wpe_data,startup_override=args.gpu_startup_override,test_url=args.test_url)
from frame_clock_policy import verify_clock_launch
verify_clock_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from repaint_policy import verify_repaint_launch
verify_repaint_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from tile_raster_policy import verify_launch as verify_tile_raster_launch
verify_tile_raster_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from gbm_allocation_trace import verify_launch as verify_gbm_trace_launch
verify_gbm_trace_launch(manifest,args.gpu_mode,args.diagnostics,timeout,args.gpu_startup_override)
from rga_output_policy import verify_launch as verify_rga_output_launch
verify_rga_output_launch(manifest,args.gpu_mode,args.diagnostics,timeout)
from runtime_policy import verify_platform_package
verify_platform_package(manifest)
jsapi = args.jsapi.resolve(strict=True)
assert (runtime / 'libexec/browser-spawn').is_file()
assert (runtime / 'browser-supervisor').is_file() and not (runtime / 'run.sh').exists()
assert not (runtime / 'wpe-drm-minimal').exists()
subprocess.run([os.sys.executable, str(PROJECT / 'chromium/verify_runtime.py'), str(runtime), '--read-only',
                *(['--diagnostic-gpu'] if args.diagnostic_gpu else [])], check=True)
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
(stage / 'libs/libjsapi_browser_12345.so').chmod(0o755)
shutil.copy2(PROJECT / 'icon.png', stage / 'icon.png')
icon_notices = Path('assets/licenses/chromium-icon')
shutil.copytree(PROJECT / icon_notices, stage / icon_notices)
shutil.copy2(PROJECT / 'LICENSE', stage / 'LICENSE')
(stage / 'node_modules').symlink_to(PROJECT / 'node_modules', target_is_directory=True)
package = json.loads((PROJECT / 'package.json').read_text())
package.update(name='pen-browser-integration-test', appid=APP_ID,
               description='Private Chromium MiniApp integration test; WPE retained')
package.pop('scripts', None)
(stage / 'package.json').write_text(json.dumps(package, indent=2) + '\n')
config_path = stage / 'src/app.json'
config = json.loads(config_path.read_text())
config['props'].update(browser_engine='chromium', development_no_sandbox=True,
                       browser_gpu_mode=args.gpu_mode, browser_diagnostic_capture=args.capture,
                       browser_input_enabled=args.touch, browser_diagnostics=args.diagnostics,
                       browser_test_url=args.test_url, keyboard_backend=args.keyboard_backend)
config['props']['browser_import_wpe_data'] = args.import_wpe_data
config['props']['browser_gpu_startup_override'] = args.gpu_startup_override
config['props']['browser_diagnostic_timeout_seconds'] = timeout
config_path.write_text(json.dumps(config, indent=2) + '\n')
inputs = {}
for directory in ('src',):
    for path in sorted((PROJECT / directory).rglob('*')):
        if path.is_file(): inputs[str(path.relative_to(PROJECT))] = hashlib.sha256(path.read_bytes()).hexdigest()
inputs.update(validation_inputs)
for name in ('icon.png', str(icon_notices / 'LICENSE'), str(icon_notices / 'README.md')):
    inputs[name] = hashlib.sha256((PROJECT / name).read_bytes()).hexdigest()
subprocess.run([str(PROJECT / 'node_modules/.bin/aiot-cli'), '-p'], cwd=stage, check=True)
archive = stage / f'{APP_ID}.1_0_0.amr'
with zipfile.ZipFile(archive) as package_zip:
    names = package_zip.namelist()
    assert len(names) == len(set(names)), 'Duplicate archive paths'
    assert 'assets/browser-runtime/pen_browser' in names
    assert 'assets/browser-runtime/browser-supervisor' in names
    assert 'assets/browser-runtime/run.sh' not in names
    for name in ('icon.png', str(icon_notices / 'LICENSE'), str(icon_notices / 'README.md')):
        assert hashlib.sha256(package_zip.read(name)).hexdigest() == inputs[name], name
    assert not any('wpe-runtime' in name or 'content_shell' in name or 'WPEWebKit' in name for name in names)
    assert not any('pen_audio_mixer_tests' in name for name in names), 'Diagnostic audio tests must not be packaged'
    assert hashlib.sha256(package_zip.read('assets/browser-runtime/runtime-manifest.json')).hexdigest() == runtime_binding['packaged_manifest_sha256']
    runtime_manifest = json.loads((runtime / 'runtime-manifest.json').read_text())
    for item in runtime_manifest['files']:
        name = 'assets/browser-runtime/' + item['path']
        assert package_zip.getinfo(name).file_size == item['bytes'], name
        with package_zip.open(name) as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == item['sha256'], name
    with package_zip.open('libs/libjsapi_browser_12345.so') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == hashlib.sha256(jsapi.read_bytes()).hexdigest()
assert all(hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()==value for name,value in inputs.items()), 'MiniApp source/validation policy changed during packaging'
receipt = {'kind': 'private_miniapp_integration_test', 'appid': APP_ID,
    'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
    'runtime_manifest_sha256': runtime_binding['packaged_manifest_sha256'],
    'jsapi_sha256': hashlib.sha256(jsapi.read_bytes()).hexdigest(), 'source_inputs': inputs,
    'gpu_mode': args.gpu_mode, 'gpu_mode_source': args.gpu_mode_source,
    'diagnostic_capture': args.capture, 'touch_trial':args.touch,
    'diagnostics':args.diagnostics, 'test_url':args.test_url, 'input_accepted': False, 'sandbox_accepted': False,
    'session_policy':'lifetime-v1', 'diagnostic_timeout_seconds':timeout,
    'keyboard_backend':args.keyboard_backend,
    'import_wpe_data':args.import_wpe_data,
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
if browser_pm_enabled:
    receipt['browser_pm_diagnostic'] = manifest['browser_pm_diagnostic']
(stage / 'package-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
(stage / 'runtime-package-source.json').write_text(json.dumps(runtime_binding, indent=2) + '\n')
print('CHROMIUM_MINIAPP=' + str(archive))
