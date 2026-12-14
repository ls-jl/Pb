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
"""Assemble a versioned private trial only after a verified successful build."""
import argparse
import hashlib
import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from build_paths import isolated_path, verify_provenance
from media_inputs import default_stage, verify_stage
from memory_policy_payload import BASELINE, NAME as MEMORY_POLICY_FILE, payload as memory_policy_payload
from sdk_config import SDKConfig
import runtime_assets

parser = argparse.ArgumentParser()
parser.add_argument('--private', action='store_true')
parser.add_argument('--variant', choices=('gpu-private','cpu-clean'), default='gpu-private')
parser.add_argument('--engine', choices=('content_shell', 'pen_browser'), default='content_shell')
parser.add_argument('--platform', choices=('exclusive', 'cooperative'), default='exclusive')
parser.add_argument('--gpu-stage', type=Path, help='Explicit verified standalone Mali staging root; required for GPU, forbidden for CPU')
parser.add_argument('--glibc229-libraries',type=Path,help='Verified source-built packaged-library compatibility stage')
parser.add_argument('--firmware-abi-sysroot',type=Path,help='Read-only actual target providers for the glibc 2.29 compatibility check')
parser.add_argument('--mali-experiment',action='store_true',help='Explicit fixed g29 browser experiment; bounded diagnostic packaging only')
parser.add_argument('--native-system-heap',type=Path,help='Explicit reviewed Y02 allocator build for source-bound g29 native ownership')
parser.add_argument('--native-system-heap419',type=Path,help='Reviewed removable 4.19 allocator stage; requires normal native heap ownership')
parser.add_argument('--direct-mpp', type=Path, help='Explicit isolated official-API adapter candidate; private native tests only')
parser.add_argument('--media-stage', type=Path, help='Override the current sealed standalone media build')
parser.add_argument('--mpp-encoder', type=Path, help='Explicit sealed official-API H264 encoder; requires direct MPP')
parser.add_argument('--mpp-hevc', action='store_true', help='Explicit direct MPP HEVC Main8 decoder experiment; no HEVC encoding')
parser.add_argument('--mpp-cpu-output', action='store_true', help='Explicit direct MPP shared-memory experiment when GPU composition is off')
parser.add_argument('--mpp-cpu-cacheable', action='store_true', help='Explicit cacheable decoder-output experiment, CPU shared-memory only')
parser.add_argument('--wayland-sync-file', action='store_true', help='Private GPU A/B: explicitly enable legacy sync-file acquire/release protocol')
parser.add_argument('--rga-output',type=Path,help='Explicit source-built RGA browser-output candidate; requires sync-file')
parser.add_argument('--wayland-frame-clock', choices=('monotonic-v1',), help='Explicit bounded trial of the rebuilt duplicate-slot clock repair')
parser.add_argument('--visibility-copy',type=Path,help='Explicit sealed RGA visibility worker candidate; default remains direct')
parser.add_argument('--visibility-reader',type=Path,help='Explicit sealed CPU alpha-reader candidate; default remains direct')
parser.add_argument('--visibility-gpu',action='store_true',help='Explicit source-bound GPU alpha module; default remains direct')
parser.add_argument('--cpu-tile-raster-trial',action='store_true',help='Bounded experiment: CPU tiles, unchanged Mali composition/WebGL; never ordinary default')
parser.add_argument('--generated-code-cache-trial',action='store_true',help='Isolated bounded trial of per-Profile JS/Wasm disk code cache; ordinary baseline stays disabled')
parser.add_argument('--gpu-upload-reclaim-trial',action='store_true',help='Isolated bounded GPU upload-buffer pressure trial; ordinary default stays off')
parser.add_argument('--gbm-allocation-trace',action='store_true',help='Explicit bounded GPU allocation observer; diagnostic packages only')
parser.add_argument('--repaint-window-trial',type=int,choices=(7,11,13),help='Explicit bounded cooperative GPU repaint-window A/B; ordinary runtime stays upstream')
parser.add_argument('--capture-policy', choices=('deny', 'system-ask'), help='Pen Browser defaults to discovered sources with native per-document consent; deny retains old diagnostics')
parser.add_argument('--engine-notices', type=Path, help='Explicit source/build-bound GN notice bundle for Pen Browser')
parser.add_argument('--emoji-font-deb', type=Path, help='Pinned Debian Noto Color Emoji package (defaults to CHROMIUM_WORK_ROOT/downloads)')
parser.add_argument('--stock-gpu-link', type=Path, help='Explicit measured stock Mali link receipt directory; development admission only')
parser.add_argument('--stock-gpu-helper', type=Path, help='Paired stock GPU helper receipt directory; requires --stock-gpu-link')
parser.add_argument('--stock-gpu-source', type=Path, help='Matching reset-cohort source-kit directory beside its verified archive')
parser.add_argument('--diagnostic-gpu-owner', type=Path, help='Explicit sealed diagnostic owner; requires its separate fault-cohort link/helper/source')
parser.add_argument('--browser-pm-diagnostic', type=Path, metavar='BUILD_DIR', help='Explicit current-source PM actor build; normal stock-owned development only')
parser.add_argument('--staging-root', type=Path, help='Explicit scratch filesystem; canonical runtimes stay under CHROMIUM_PEN_ROOT')
args = parser.parse_args()
for path in vars(args).values():
    if isinstance(path, Path):
        isolated_path(path)
if args.staging_root is not None and not args.staging_root.is_absolute():
    parser.error('staging root must be absolute')
if not args.private:
    raise SystemExit('Public delivery blocked pending source/license and full hardware acceptance')
from runtime_policy import features, verify_distribution
from browser_pm_inputs import verify_assembly as verify_pm_assembly, supervisor_flags as pm_supervisor_flags
verify_pm_assembly(args)
capture_policy = args.capture_policy or ('system-ask' if args.engine == 'pen_browser' and not args.diagnostic_gpu_owner else 'deny')
assert capture_policy == 'deny' or (args.engine == 'pen_browser' and args.platform == 'cooperative'), 'Native capture needs the cooperative production embedder'
cpu_clean = args.variant == 'cpu-clean'
assert not args.gpu_upload_reclaim_trial or (not cpu_clean and args.engine=='pen_browser' and
    args.platform=='cooperative' and not any((args.generated_code_cache_trial,args.mali_experiment,
    args.diagnostic_gpu_owner,args.browser_pm_diagnostic,args.wayland_sync_file,args.wayland_frame_clock,
    args.rga_output,args.visibility_copy,args.visibility_reader,args.visibility_gpu,args.cpu_tile_raster_trial,
    args.gbm_allocation_trace,args.repaint_window_trial))), 'GPU upload reclamation trial must remain isolated'
from system_heap_inputs import verify_assembly as verify_heap_assembly
verify_heap_assembly(args)
import legacy_heap_inputs as legacy_heap
legacy_heap.verify_assembly(args)
heap_inputs = None
if args.native_system_heap is not None:
    from system_heap_inputs import candidate as heap_candidate
    heap_inputs = heap_candidate(args.native_system_heap)
legacy_heap_inputs = legacy_heap.candidate(args.native_system_heap419) if args.native_system_heap419 else None
assert not args.generated_code_cache_trial or (args.engine=='pen_browser' and args.platform=='cooperative' and not any((
    args.mali_experiment,args.diagnostic_gpu_owner,args.browser_pm_diagnostic,args.wayland_sync_file,
    args.wayland_frame_clock,args.rga_output,args.visibility_copy,args.visibility_reader,args.visibility_gpu,
    args.cpu_tile_raster_trial,args.gbm_allocation_trace,args.repaint_window_trial))), 'Code-cache trial must remain isolated'
if args.mali_experiment:
    assert not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative' and not any((
        args.diagnostic_gpu_owner,args.browser_pm_diagnostic,args.wayland_sync_file,args.wayland_frame_clock,
        args.rga_output,args.visibility_copy,args.visibility_reader,args.visibility_gpu,args.cpu_tile_raster_trial,
        args.gbm_allocation_trace,args.repaint_window_trial)), 'Mali driver experiment must remain isolated'
assert len({bool(args.stock_gpu_link),bool(args.stock_gpu_helper),bool(args.stock_gpu_source)})==1, 'Stock GPU needs paired link/helper receipts and matching sources'
stock_gpu_inputs = None
diagnostic_owner_inputs = None
browser_pm_inputs = None
if args.diagnostic_gpu_owner:
    assert all((args.stock_gpu_link,args.stock_gpu_helper,args.stock_gpu_source)), 'Diagnostic GPU needs the exact link/helper/source cohort'
    assert not cpu_clean and args.engine == 'pen_browser' and args.platform == 'cooperative', 'Diagnostic GPU requires cooperative GPU Pen Browser'
    assert capture_policy == 'deny' and not any((args.wayland_sync_file,args.wayland_frame_clock,
        args.rga_output,args.visibility_copy,args.visibility_reader,args.visibility_gpu,
        args.cpu_tile_raster_trial,args.gbm_allocation_trace,args.repaint_window_trial)), 'Keep diagnostic GPU faults isolated from rendering experiments'
if args.stock_gpu_link:
    assert not cpu_clean and args.engine == 'pen_browser' and args.platform == 'cooperative', 'Stock GPU modules require cooperative GPU Pen Browser'
    from gpu_owner_inputs import candidate
    stock_gpu_inputs = candidate(args.stock_gpu_link, args.stock_gpu_helper, args.stock_gpu_source,
        diagnostic=bool(args.diagnostic_gpu_owner))
    if args.diagnostic_gpu_owner:
        from gpu_owner_inputs import diagnostic_owner_candidate
        diagnostic_owner_inputs = diagnostic_owner_candidate(args.diagnostic_gpu_owner,stock_gpu_inputs)
if args.browser_pm_diagnostic:
    from browser_pm_inputs import candidate as pm_candidate
    browser_pm_inputs = pm_candidate(args.browser_pm_diagnostic, stock_gpu_inputs)
assert not args.rga_output or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative'
    and args.wayland_sync_file and not any((args.visibility_copy,args.visibility_reader,args.visibility_gpu,
        args.cpu_tile_raster_trial,args.gbm_allocation_trace,args.wayland_frame_clock,args.repaint_window_trial))), 'RGA output requires isolated cooperative GPU/sync-file configuration'
assert not args.gbm_allocation_trace or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative'
    and not args.cpu_tile_raster_trial and not args.wayland_sync_file and not args.wayland_frame_clock
    and args.repaint_window_trial is None and not args.visibility_copy and not args.visibility_reader
    and not args.visibility_gpu), 'GBM allocation trace requires an isolated standard GPU configuration'
assert not args.cpu_tile_raster_trial or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative'
    and not args.wayland_sync_file and not args.wayland_frame_clock and args.repaint_window_trial is None), 'CPU tile trial requires isolated Mali composition'
assert args.repaint_window_trial is None or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative' and not args.wayland_sync_file and not args.wayland_frame_clock), 'Repaint trial requires isolated cooperative GPU configuration'
visibility_inputs=None
reader_inputs=None
assert sum(bool(v) for v in (args.visibility_copy,args.visibility_reader,args.visibility_gpu))<=1,'Select exactly one visibility experiment'
assert not args.visibility_gpu or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative')
if args.visibility_reader:
    assert not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative'
    from visibility_reader_policy import verify_candidate
    reader_inputs=verify_candidate(args.visibility_reader)
if args.visibility_copy:
    assert not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative'
    from visibility_copy_policy import verify_candidate
    visibility_inputs=verify_candidate(args.visibility_copy)
assert not args.wayland_sync_file or (not cpu_clean and args.engine == 'pen_browser' and args.platform == 'cooperative'), 'Sync-file experiment requires private cooperative GPU Pen Browser'
assert not args.wayland_frame_clock or (not cpu_clean and args.engine=='pen_browser' and args.platform=='cooperative' and not args.wayland_sync_file), 'Clock trial requires isolated cooperative GPU Pen Browser'
direct_mpp = None
if args.direct_mpp:
    assert args.engine == 'pen_browser' and args.platform == 'cooperative'
    from direct_mpp_inputs import verify_candidate
    direct_mpp = verify_candidate(args.direct_mpp)
mpp_backend = 'direct' if direct_mpp else 'legacy'
assert not args.mpp_hevc or direct_mpp, 'HEVC requires the independent direct MPP backend'
if args.mpp_hevc:
    from elftools.elf.elffile import ELFFile
    with (args.direct_mpp/'lib/libpen_mpp.so.1').open('rb') as library:
        symbols=ELFFile(library).get_section_by_name('.dynsym')
        assert symbols and symbols.get_symbol_by_name('pen_mpp_create_codec'), 'Candidate lacks the HEVC decoder entry'
encoder_inputs=None
if args.mpp_encoder:
    assert direct_mpp, 'Native encoding requires the independent direct MPP runtime'
    from encoder_inputs import verify_encoder
    encoder_inputs=verify_encoder(args.mpp_encoder)
    for name in ('lib/librockchip_mpp.so.1','lib/libpen_mpp.so.1'):
        assert encoder_inputs['files'][name]==direct_mpp['files'][name], 'Encoder/decoder SDK mismatch'
assert not args.mpp_cpu_output or direct_mpp, 'CPU/VPU output requires the independent direct MPP candidate'
assert not (cpu_clean and direct_mpp) or args.mpp_cpu_output, 'Clean CPU direct MPP requires explicit shared-memory output'
assert not args.mpp_cpu_cacheable or args.mpp_cpu_output, 'Cacheable output requires CPU/VPU shared memory'
if args.mpp_cpu_cacheable:
    from elftools.elf.elffile import ELFFile
    with (args.direct_mpp/'lib/libpen_mpp.so.1').open('rb') as library:
        symbols=ELFFile(library).get_section_by_name('.dynsym')
        assert symbols and symbols.get_symbol_by_name('pen_mpp_set_output_cacheable'), 'Candidate lacks the optional output-cache API'
assert not cpu_clean or (args.engine=='pen_browser' and args.platform=='cooperative'), 'Clean CPU uses the native cooperative Pen Browser only'
if cpu_clean and args.gpu_stage is not None:
    parser.error('CPU assembly must not read GPU staging')
if not cpu_clean and args.gpu_stage is None:
    parser.error('GPU assembly requires --gpu-stage; no implicit installed-runtime fallback')
gpu_stage = None
gpu_stage_inputs = None
if args.gpu_stage is not None:
    if not args.gpu_stage.is_absolute() or args.gpu_stage.is_symlink():
        parser.error('GPU staging must be an absolute unlinked directory')
    gpu_stage = args.gpu_stage.resolve(strict=True)
    if args.mali_experiment:
        from mali_experiment import collect
        gpu_stage_inputs=collect(gpu_stage)
    else:
        from mali_inputs import collect_mali_inputs
        gpu_stage_inputs = collect_mali_inputs(gpu_stage)
project = Path(__file__).resolve().parents[1]
sdk_config = SDKConfig()
emoji_payload = None
if args.engine == 'pen_browser':
    import emoji_font
    emoji_payload = emoji_font.read_package(isolated_path(args.emoji_font_deb or
        sdk_config.downloads / emoji_font.PACKAGE))
root = sdk_config.root
build_lock = (root / 'build.lock').open('a')
try:
    fcntl.flock(build_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit('A Chromium build/assembly owns the shared output')
asset_inputs = runtime_assets.collect(args.engine, project=project)
sc_font = runtime_assets.read_font(sdk_config)
source = sdk_config.source
baseline = sdk_config.weston_runtime
glibc231 = None
glibc229 = None
if (baseline.parent/'weston-glibc231.json').is_file():
    from glibc231_weston import verify as verify_bullseye_weston
    assert baseline == baseline.parent/'runtime' and sdk_config.sysroot == baseline.parent.parent/'sysroot'
    assert sdk_config.weston_headers == baseline.parent/'headers'
    glibc231 = verify_bullseye_weston(baseline.parent)
if args.glibc229_libraries:
    from glibc229_libraries import verify as verify_compat_libraries
    assert glibc231 and args.firmware_abi_sysroot, 'Compatibility libraries need the sealed baseline and actual ABI providers'
    glibc229 = verify_compat_libraries(args.glibc229_libraries)
elif args.firmware_abi_sysroot:
    raise ValueError('Target ABI providers require the explicit compatibility stage')
for path in baseline.rglob('*'):
    if path.is_symlink():
        resolved = isolated_path(path)
        if not resolved.is_relative_to(baseline):
            raise ValueError(f'Weston baseline symlink escapes its root: {path}')
legacy_media = not cpu_clean and not direct_mpp
media = (args.media_stage or default_stage(root, legacy_media)).absolute()
media_inputs = verify_stage(media, legacy=legacy_media)
output = source / 'out/dictpen-arm64'
status = json.loads((root / 'logs/ninja.json').read_text())
assert status['state'] == 'completed' and status['exit_code'] == 0, status
gn = json.loads((root / 'logs/gn.json').read_text())
assert gn['state'] == 'completed' and gn['exit_code'] == 0, gn
engine = args.engine
assert args.platform != 'cooperative' or engine == 'pen_browser', 'Cooperative backend requires Pen Browser'
assert engine in status['command'], 'Build receipt belongs to another engine'
before = (root / 'logs/source-inputs.json').read_bytes()
subprocess.run(['python3', str(project / 'chromium/verify_source.py'), str(source)], check=True)
assert before == (root / 'logs/source-inputs.json').read_bytes(), 'Source/config changed since build started'
from engine_build import validate_engine_build
engine_build = validate_engine_build(root, source, engine)
verify_provenance(engine_build, 'engine build receipt')
expected_args = (project / 'chromium/args.gn').read_text()
embedder_inputs = None
local_keyboard = None
dependencies = None
if engine == 'pen_browser':
    expected_args = ''.join(line for line in expected_args.splitlines(keepends=True)
                            if not line.startswith(('content_shell_product_name = ',
                                                    'content_shell_version = ',
                                                    'content_shell_major_version = ')))
    expected_args += '\npen_production_embedder = true\n'
    subprocess.run(['python3', str(project / 'chromium/stage_embedder.py'), str(source), '--verify'], check=True)
    embedder_inputs = json.loads((source / 'pen_browser/.overlay-inputs.json').read_text())
    assert embedder_inputs == json.loads((root / 'embedder-inputs.json').read_text())
    from pinyin_inputs import verify_build as verify_pinyin_build
    local_keyboard = verify_pinyin_build(embedder_inputs, engine_build,
        (root / 'embedder-inputs.json').read_bytes(), project=project)
    dependencies = json.loads((root / 'logs/pen-browser-deps.json').read_text())
assert (output / 'args.gn').read_text() == expected_args

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

binary_hash = digest(output / engine)
engine_notices = None
if engine == 'pen_browser' and not args.engine_notices:
    parser.error('Pen Browser requires --engine-notices with reviewed link inputs')
if args.engine_notices:
    if engine != 'pen_browser':
        raise ValueError('Engine notice bundle requires the production Pen Browser')
    from engine_notice_bundle import inspect_bundle
    engine_notices = inspect_bundle(args.engine_notices,
        dict(source=json.loads(before), engine_build=engine_build, unstripped_content_sha256=binary_hash),
        {'pen_browser.pak': output / 'pen_browser.pak'})
if args.wayland_frame_clock:
    from frame_clock_policy import verify_clock_manifest
    verify_clock_manifest(dict(wayland_frame_clock=args.wayland_frame_clock,engine=engine,
        platform=dict(available=args.platform),distribution_variant=args.variant,
        wayland_sync_file=args.wayland_sync_file,source=json.loads(before),engine_build=engine_build,
        unstripped_content_sha256=binary_hash))
launcher_names = ('run.sh','watch-session.sh','keep-screen.sh','gpu-launcher.sh','cooperative-output.sh')
if engine == 'pen_browser': launcher_names = ('pen-supervisor.cc', 'gpu-launcher.sh')
launcher_inputs = {name:digest(project/'chromium/runtime'/name) for name in launcher_names}
weston_supervised = None
weston_supervised_stage = None
if engine == 'pen_browser' and args.platform == 'cooperative':
    from weston_supervised import build as build_supervised_weston, verify as verify_supervised_weston
    assert glibc231, 'Production cooperative output needs the source-bound Weston baseline'
    weston_supervised_stage = build_supervised_weston(sdk_config)
    weston_supervised = verify_supervised_weston(weston_supervised_stage)
    launcher_inputs['weston-supervised'] = digest(weston_supervised_stage/'weston-supervised.json')
if glibc229:
    from glibc229_libraries import RECEIPT as compatibility_receipt
    launcher_inputs['glibc229_libraries']=digest(args.glibc229_libraries/compatibility_receipt)
launcher_inputs['distribution_variant'] = args.variant
launcher_inputs['assembly_source'] = digest(Path(__file__))
launcher_inputs['content_policy'] = digest(project / 'chromium/runtime_cache.py')
launcher_inputs['engine_build'] = digest(root/'logs/engine-build.json')
launcher_inputs['runtime_policy'] = digest(project/'chromium/runtime_policy.py')
launcher_inputs['mali_inputs'] = digest(project/'chromium/mali_inputs.py')
launcher_inputs['engine_notices'] = engine_notices
launcher_inputs.update(asset_inputs['inputs'])
launcher_inputs['runtime_assets'] = asset_inputs
launcher_inputs['stock_gpu_inputs'] = stock_gpu_inputs
if heap_inputs:
    launcher_inputs['gpu_system_heap_owner']=heap_inputs['descriptor']
    launcher_inputs.update(heap_inputs['descriptor']['sources'])
if legacy_heap_inputs:
    launcher_inputs['gpu_system_heap_legacy419']=legacy_heap_inputs['descriptor']
    launcher_inputs.update(legacy_heap_inputs['descriptor']['sources'])
launcher_inputs['gpu_stage_inputs'] = gpu_stage_inputs
if not cpu_clean and not args.mali_experiment:
    from mali_inputs import PROFILE
    launcher_inputs['mali_driver_profile']=PROFILE
if args.mali_experiment:
    from mali_experiment import PROFILE
    launcher_inputs['mali_driver_experiment']=PROFILE
if local_keyboard:
    launcher_inputs.update(local_keyboard['inputs'])
    launcher_inputs['local_keyboard'] = local_keyboard
if diagnostic_owner_inputs:launcher_inputs['diagnostic_gpu_owner'] = diagnostic_owner_inputs
if browser_pm_inputs:
    from browser_pm_inputs import binding_inputs as pm_binding_inputs
    launcher_inputs.update(pm_binding_inputs())
    launcher_inputs['browser_pm_diagnostic'] = browser_pm_inputs
launcher_inputs['engine_notice_policy'] = digest(project/'chromium/engine_notice_bundle.py')
if engine == 'pen_browser':
    launcher_inputs['linked_notice_policy'] = digest(project/'chromium/linked_notices.py')
    launcher_inputs['linked_notice_review'] = digest(project/'licenses/chromium-linked/review.json')
launcher_inputs['public_archive_policy'] = digest(project/'scripts/verify_public_archive.py')
if not cpu_clean:
    launcher_inputs['mali_verifier'] = digest(project/('chromium/mali_experiment.py' if args.mali_experiment else 'scripts/verify_mali_runtime.mjs'))
    launcher_inputs['mali_provenance'] = digest(project/('licenses/mali/candidates/g29p1-gles/source.json' if args.mali_experiment else 'licenses/mali/source.json'))
launcher_inputs['mpp_cpu_output'] = args.mpp_cpu_output
launcher_inputs['mpp_cpu_cacheable'] = args.mpp_cpu_cacheable
launcher_inputs['mpp_hevc'] = args.mpp_hevc
launcher_inputs['wayland_sync_file'] = args.wayland_sync_file
launcher_inputs['rga_output'] = digest(args.rga_output/'rga-manifest.json') if args.rga_output else None
launcher_inputs['wayland_frame_clock'] = args.wayland_frame_clock
launcher_inputs['frame_clock_policy'] = digest(project/'chromium/frame_clock_policy.py')
launcher_inputs['repaint_policy'] = digest(project/'chromium/repaint_policy.py')
launcher_inputs['repaint_window_trial_ms'] = args.repaint_window_trial
launcher_inputs['capture_policy'] = capture_policy
launcher_inputs['visibility_transfer']=digest(args.visibility_copy/'manifest.json') if visibility_inputs else None
launcher_inputs['visibility_policy']=digest(project/'chromium/visibility_copy_policy.py')
launcher_inputs['visibility_reader']=digest(args.visibility_reader/'manifest.json') if reader_inputs else None
launcher_inputs['visibility_reader_policy']=digest(project/'chromium/visibility_reader_policy.py')
launcher_inputs['visibility_gpu_policy']=digest(project/'chromium/visibility_gpu_policy.py')
launcher_inputs['visibility_gpu']=args.visibility_gpu
launcher_inputs['tile_raster_trial']='cpu-tiles-v1' if args.cpu_tile_raster_trial else None
launcher_inputs['generated_code_cache_trial']='profile-v1' if args.generated_code_cache_trial else None
launcher_inputs['generated_code_cache_policy']=digest(project/'chromium/generated_code_cache_policy.py')
launcher_inputs['gpu_upload_reclaim_trial']='completed-tokens-v1' if args.gpu_upload_reclaim_trial else None
launcher_inputs['gpu_upload_reclaim_policy']=digest(project/'chromium/gpu_upload_reclaim_policy.py')
launcher_inputs['gbm_allocation_trace']='bounded-v1' if args.gbm_allocation_trace else None
if direct_mpp:
    launcher_inputs['direct_mpp'] = digest(args.direct_mpp / 'adapter-manifest.json')
if encoder_inputs:
    if encoder_inputs['inputs']['decoder_manifest_sha256'] != launcher_inputs['direct_mpp']:
        raise ValueError('Encoder requires its reviewed MPP decoder candidate')
    launcher_inputs['mpp_encoder']=digest(args.mpp_encoder/'encoder-manifest.json')
if engine == 'pen_browser':
    launcher_inputs['shared-memory-policy'] = digest(project / 'chromium/runtime/pen-shared-memory.h')
    launcher_inputs['memory-safety'] = digest(project / 'chromium/runtime/pen-memory-safety.h')
    launcher_inputs['session-swap'] = digest(project / 'chromium/runtime/pen-session-swap.h')
    launcher_inputs['gpu-upload-reclaim-native'] = digest(project / 'chromium/shared/pen-gpu-upload-reclaim-policy.h')
    launcher_inputs['diagnostic-profile'] = digest(project / 'chromium/shared/pen-diagnostic-profile.h')
    launcher_inputs['code-cache-native'] = digest(project / 'chromium/shared/pen-code-cache-policy.h')
    launcher_inputs['capture-route-owner'] = digest(project / 'chromium/shared/pen-capture-route.h')
    launcher_inputs['session-policy'] = digest(project / 'jsapi/src/jsapi_browser/BrowserSessionPolicy.h')
    launcher_inputs['browser-spawn'] = digest(project / 'jsapi/tools/browser-spawn.c')
    launcher_inputs['gpu-elf-page'] = digest(project / 'chromium/runtime/pen-elf-page.h')
    launcher_inputs['firmware-mali-policy'] = digest(project / 'chromium/runtime/pen-firmware-mali.h')
    launcher_inputs['kernel-feature-policy'] = digest(project / 'chromium/runtime/pen-kernel-features.h')
    launcher_inputs['control-protocol'] = digest(project / 'chromium/embedder/pen_control.h')
    launcher_inputs['control-implementation'] = digest(project / 'chromium/embedder/pen_control.cc')
    launcher_inputs['capture-audio-policy'] = digest(project / 'chromium/embedder/pen_capture_audio_config.h')
    launcher_inputs['capture-discovery'] = digest(project / 'chromium/platform/media/pen-capture-discovery.h')
    launcher_inputs['media-launch'] = digest(project / 'chromium/platform/media/pen-media-launch.h')
    if not cpu_clean:
        from gpu_owner_inputs import SOURCES,profile_source
        owner_sources=(*SOURCES[:2],str(profile_source(bool(args.diagnostic_gpu_owner)).relative_to(project)),*SOURCES[3:])
        for name in (*owner_sources, 'chromium/gpu_owner_inputs.py'):
            launcher_inputs[name] = digest(project/name)
platform = None
if args.platform == 'cooperative':
    stage = isolated_path(os.environ.get('CHROMIUM_PLATFORM_OUTPUT') or root / 'platform-stage')
    platform = json.loads((stage / 'platform-inputs.json').read_text())
    verify_provenance(platform, 'platform build receipt')
    assert platform['kind'] == 'cooperative_backend_build'
    sys.path.insert(0, str(project / 'chromium/platform'))
    from protocol_inputs import verify as verify_protocol_inputs
    assert verify_protocol_inputs(stage / 'protocol') == platform['protocol_generation'], 'Protocol header provenance changed'
    from repaint_policy import platform_window
    assert platform_window(platform)==args.repaint_window_trial,'Explicit repaint request must match the backend build'
    from kms_completion_policy import platform_enabled
    platform_enabled(platform)
    from parent_surface_policy import platform_enabled as parent_enabled
    parent_enabled(platform)
    assert digest(stage / 'pen-backend.so') == platform['backend_sha256']
    assert digest(baseline / 'lib/libweston-10.so.0') == platform['libweston_sha256']
    for name, expected in platform['inputs'].items():
        assert digest(project / name) == expected, f'Stale platform build input: {name}'
    from record_build import verify_backend_dependencies
    verify_backend_dependencies(platform)
    if args.rga_output:
        from rga_output_policy import verify_build as verify_rga_build
        rga_inputs=verify_rga_build(platform,args.rga_output)
    else:
        assert not platform.get('rga_output'),'RGA backend requires explicit assembly selection'
    launcher_inputs['platform-backend'] = platform['backend_sha256']
    if args.visibility_gpu:
        from visibility_gpu_policy import verify_build
        gpu_reader=verify_build(platform)
        assert digest(stage/'pen-gpu-reader.so')==gpu_reader['sha256']
        for name,value in gpu_reader['dependency_inputs'].items():assert digest(Path(name))==value,'Stale GPU reader compile input'
helper_sources = ['chromium/runtime/pen-shell.c','chromium/runtime_policy.py','chromium/mali_inputs.py','chromium/frame_clock_policy.py','chromium/repaint_policy.py','chromium/kms_completion_policy.py','chromium/parent_surface_policy.py',
    'chromium/rga_output_policy.py','chromium/rga_source.py','licenses/rga/source.json','licenses/rga/source-files.json',
    'chromium/gbm_allocation_trace.py',
    'chromium/visibility_copy_policy.py','chromium/visibility_reader_policy.py','chromium/visibility_gpu_policy.py','chromium/tile_raster_policy.py','chromium/runtime_cache.py','chromium/verify_runtime.py',
    'chromium/engine_notice_bundle.py','scripts/verify_public_archive.py','chromium/assemble_runtime.py',
    'chromium/build_paths.py','chromium/media_inputs.py','chromium/memory_policy_payload.py',
    'chromium/engine_build.py','chromium/verify_source.py','chromium/source_patches.py','chromium/sdk_config.py']
helper_sources += ['chromium/mali_experiment.py']
if glibc229:
    from glibc229_libraries import INPUTS as compatibility_sources
    helper_sources += list(compatibility_sources)
helper_sources += ['chromium/gpu_upload_reclaim_policy.py']
if weston_supervised:
    from weston_supervised import INPUTS as weston_supervised_sources
    helper_sources += list(weston_supervised_sources)
helper_sources += ['chromium/system_heap_inputs.py','chromium/legacy_heap_inputs.py',
    'chromium/runtime/pen-system-heap-profile.h','chromium/runtime/pen-system-heap419-profile.h',
    'chromium/runtime/pen-kernel-419-features.inc','chromium/runtime/pen-mali-profile.h']
if heap_inputs:helper_sources += list(heap_inputs['descriptor']['sources'])
if legacy_heap_inputs:helper_sources += list(legacy_heap_inputs['descriptor']['sources'])
if not cpu_clean:
    helper_sources += ['chromium/gpu/mali-gbm-compat.c','chromium/runtime/pen-gpu-probe.c',
        'chromium/shared/pen-gpu-diagnostics.h','chromium/shared/pen-launch-input.h',
        'scripts/verify_mali_runtime.mjs','licenses/mali/source.json']
    if engine == 'pen_browser':
        helper_sources += [*owner_sources, 'chromium/gpu_owner_inputs.py', 'chromium/embedder/pen_exit.h']
if args.gbm_allocation_trace:
    helper_sources.append('chromium/runtime/pen-gbm-allocation-trace.c')
if engine == 'pen_browser':
    helper_sources += ['jsapi/tools/browser-spawn.c','jsapi/src/jsapi_browser/BrowserSessionPolicy.h',
        'chromium/runtime/pen-orientation-sensor.c','chromium/shared/pen-orientation.h',
        'chromium/shared/pen-orientation-io.h',
        'chromium/shared/pen-orientation-sensor-protocol.h',
        'chromium/runtime/pen-launch-diag.cc','chromium/shared/pen-launch-input.h',
        'chromium/shared/pen-gpu-diagnostics.h','chromium/runtime/pen-boot-readback.h',
        'chromium/shared/pen-launch-budget.h','chromium/shared/pen-renderer-state.h',
        'chromium/shared/pen-drm-device.h','chromium/shared/pen-update-job.h','chromium/shared/pen-update-bridge.h',
        'chromium/runtime/pen-supervisor.cc','chromium/runtime/pen-memory-safety.h','chromium/runtime/pen-session-swap.h','chromium/runtime/pen-platform-startup.h','chromium/runtime/pen-firmware-mali.h',
        'chromium/platform/media/pen-capture-discovery.h','chromium/platform/media/pen-media-launch.h',
        'chromium/platform/pen-display-profile.h',
        'chromium/licenses/PenChat-UI-NOTICE','chromium/licenses/PenChat-UI-source.json',
        'chromium/licenses/PenChat-platform-NOTICE','chromium/licenses/PenChat-platform-source.json',
        'chromium/shared/pen-device-tree.h',
        'chromium/licenses/PenChat-Update-NOTICE',
        'chromium/licenses/PenChat-Update-source.json',
        'chromium/shared/pen-run-evidence.h',
        'chromium/shared/pen-private-state.h','chromium/shared/pen-device-consent.h','chromium/shared/pen-run-log.h',
        'chromium/shared/pen-code-cache-policy.h','chromium/shared/pen-diagnostic-profile.h',
        'chromium/shared/pen-gpu-upload-reclaim-policy.h',
        'chromium/embedder/pen_exit.cc','chromium/embedder/pen_control.h','chromium/embedder/pen_control.cc']
if encoder_inputs:helper_sources += ['chromium/encoder_inputs.py']
helper_inputs = {name: digest(project / name) for name in helper_sources}
helper_inputs.update(asset_inputs['inputs'])
launcher_inputs['media'] = digest(media / 'media-build.json')
if local_keyboard:helper_inputs.update(local_keyboard['inputs'])
if browser_pm_inputs:helper_inputs.update(pm_binding_inputs())
launcher_hash = hashlib.sha256(json.dumps(launcher_inputs,sort_keys=True).encode()).hexdigest()
target = root / 'runtimes' / (('pen-cpu-m150-' if cpu_clean else 'pen-m150-' if engine == 'pen_browser' else 'm150-') + binary_hash[:12] + '-' + launcher_hash[:8])
scratch = args.staging_root or target.parent
scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
assert not scratch.is_symlink(), 'Linked assembly scratch directory'
scratch = scratch.resolve()
from runtime_cache import RESERVE
staging_budget = 512 * 1024**2
required_reserve = RESERVE if scratch.stat().st_dev == root.stat().st_dev else 0
assert shutil.disk_usage(root).free >= RESERVE, 'Build-disk reserve is already exhausted'
assert shutil.disk_usage(scratch).free >= required_reserve + staging_budget, \
    'Insufficient conservative scratch allowance; use --staging-root on another filesystem'
temporary = scratch / (target.name + '.staging')
assert not temporary.exists(), f'Inspect incomplete stage first: {temporary}'
temporary.mkdir(mode=0o700)
runtime_assets.copy_baseline(baseline, temporary)
if glibc229:
    from glibc229_libraries import LIBRARIES as compatibility_libraries
    for name in compatibility_libraries:
        shutil.copy2(args.glibc229_libraries/'lib'/name,temporary/'lib'/name)
    shutil.copytree(args.glibc229_libraries/'share/licenses/glibc229-libraries',
                    temporary/'share/licenses/glibc229-libraries')
runtime_assets.install(temporary, asset_inputs, sc_font, emoji_payload, project=project)
if local_keyboard:
    from pinyin_inputs import install as install_pinyin
    install_pinyin(temporary, local_keyboard, project=project)
for name in ('weston',):
    shutil.copy2(baseline / name, temporary / name)
if weston_supervised_stage:
    from weston_supervised import BINARIES as weston_frontend_binaries, NOTICE as weston_frontend_notice
    for name in weston_frontend_binaries:
        shutil.copy2(weston_supervised_stage/name,temporary/name)
    shutil.copytree(weston_supervised_stage/weston_frontend_notice,temporary/weston_frontend_notice)
patchelf = isolated_path(sdk_config.gcc / 'bin/patchelf')
subprocess.run([str(patchelf), '--remove-rpath', str(temporary/'weston')], check=True)
(temporary / 'modules').mkdir()
for name in ('drm-backend.so', 'gl-renderer.so'):
    shutil.copy2(baseline / 'modules' / name, temporary / 'modules' / name)
if platform:
    shutil.copy2(stage / 'pen-backend.so', temporary / 'modules/pen-backend.so')
strip = source / 'third_party/llvm-build/Release+Asserts/bin/llvm-strip'
executables = [engine, 'libEGL.so', 'libGLESv2.so']
if engine == 'pen_browser': executables.extend(('pen_state','pen-update-verify'))
if engine == 'content_shell': executables.append('chrome_crashpad_handler')
for name in executables:
    subprocess.run([str(strip), '--strip-all', '-o', str(temporary / name), str(output / name)], check=True)
for name in (engine + '.pak', 'icudtl.dat', 'snapshot_blob.bin'):
    shutil.copy2(output / name, temporary / name)
for name in media_inputs['files']:
    (temporary / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(media / name, temporary / name)
if direct_mpp:
    for name in ('libpen_mpp.so.1', 'librockchip_mpp.so.1'):
        subprocess.run([str(strip), '--strip-all', '-o', str(temporary / 'lib' / name),
                        str(args.direct_mpp / 'lib' / name)], check=True)
    shutil.copytree(args.direct_mpp / 'licenses', temporary / 'share/licenses/direct-mpp')
    (temporary / 'mpp-backend').write_text('direct\n')
    (temporary / 'mpp-backend').chmod(0o644)
    if args.mpp_hevc:
        (temporary/'mpp-hevc').write_text('main8\n')
        (temporary/'mpp-hevc').chmod(0o644)
    if encoder_inputs:
        subprocess.run([str(strip),'--strip-all','-o',str(temporary/'lib/libpen_mpp_encoder.so.2'),
            str(args.mpp_encoder/'lib/libpen_mpp_encoder.so.2')],check=True)
        (temporary/'mpp-encoder').write_text('h264\n')
        (temporary/'mpp-encoder').chmod(0o644)
    if args.mpp_cpu_output:
        (temporary / 'mpp-cpu-output').write_text('shm\n')
        (temporary / 'mpp-cpu-output').chmod(0o644)
    if args.mpp_cpu_cacheable:
        (temporary / 'mpp-cpu-cacheable').write_text('cached\n')
        (temporary / 'mpp-cpu-cacheable').chmod(0o644)
if not cpu_clean:
    plugin = temporary / 'lib/libv4l/plugins'
    plugin.mkdir(parents=True, exist_ok=True)
    shutil.copytree(gpu_stage / 'gpu/mali', temporary / 'gpu/mali')
    if stock_gpu_inputs:
        modules = temporary/'gpu/modules/5.10.160'
        modules.mkdir(parents=True)
        for name, item in stock_gpu_inputs['modules'].items():
            shutil.copyfile(item['path'], modules/name)
            (modules/name).chmod(0o644)
        from gpu_owner_inputs import SOURCE_MANIFEST
        source_manifest=temporary/SOURCE_MANIFEST
        source_manifest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(Path(stock_gpu_inputs['source_root'])/'SOURCE-MANIFEST.json',source_manifest)
        source_manifest.chmod(0o644)
        (temporary/'gpu-kernel-policy').write_text(stock_gpu_inputs['kind']+'\n')
        (temporary/'gpu-kernel-policy').chmod(0o644)
    shutil.copytree(gpu_stage / 'share/licenses/mali', temporary / 'share/licenses/mali')
    if args.mali_experiment:
        shutil.copy2(gpu_stage/'mali-driver-experiment',temporary/'mali-driver-experiment')
    else:
        shutil.copy2(gpu_stage/'mali-driver-profile',temporary/'mali-driver-profile')
    if heap_inputs:
        from system_heap_inputs import stage as stage_heap
        stage_heap(temporary,heap_inputs)
    if legacy_heap_inputs:
        legacy_heap.stage(temporary,legacy_heap_inputs)
(temporary / 'libexec').mkdir()
if reader_inputs:
    shutil.copy2(args.visibility_reader/'reader',temporary/'libexec/pen-alpha-reader')
    (temporary/'libexec/pen-alpha-reader').chmod(0o755)
    (temporary/'visibility-reader').write_text('alpha-v2\n')
    (temporary/'visibility-reader').chmod(0o644)
if visibility_inputs:
    from visibility_copy_policy import payload,VERSION
    for name,destination in payload(visibility_inputs).items():
        path=temporary/destination;path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(args.visibility_copy/name,path)
        path.chmod(0o755 if name=='root/libexec/pen-vis-copy' else 0o644)
    (temporary/'visibility-transfer').write_text(VERSION+'\n')
    (temporary/'visibility-transfer').chmod(0o644)
if args.visibility_gpu:
    (temporary/'libexec').mkdir(exist_ok=True)
    shutil.copy2(stage/'pen-gpu-reader.so',temporary/'libexec/pen-gpu-reader.so')
    (temporary/'libexec/pen-gpu-reader.so').chmod(0o644)
    (temporary/'visibility-gpu').write_text('gpu-v1\n')
    (temporary/'visibility-gpu').chmod(0o644)
(temporary / 'runtime').mkdir()
if args.cpu_tile_raster_trial:
    (temporary/'tile-raster-policy').write_text('cpu-tiles-v1\n')
    (temporary/'tile-raster-policy').chmod(0o644)
if args.generated_code_cache_trial:
    (temporary/'generated-code-cache-policy').write_text('profile-v1\n')
    (temporary/'generated-code-cache-policy').chmod(0o644)
if args.gpu_upload_reclaim_trial:
    (temporary/'gpu-upload-reclaim-policy').write_text('completed-tokens-v1\n')
    (temporary/'gpu-upload-reclaim-policy').chmod(0o644)
if not cpu_clean:
    shutil.copy2(project / 'chromium/runtime/gpu-launcher.sh', temporary / 'runtime/gpu-launcher.sh')
if engine == 'content_shell':
    for name in ('watch-session.sh', 'keep-screen.sh', 'cooperative-output.sh'):
        shutil.copy2(project / 'chromium/runtime' / name, temporary / 'runtime' / name)
    shutil.copy2(project / 'chromium/runtime/run.sh', temporary / 'run.sh')
if not cpu_clean and not direct_mpp:
    shutil.copy2(project / 'chromium/runtime/decoder.conf', temporary / 'decoder.conf')
shutil.copy2(baseline / 'weston.ini', temporary / 'weston.ini')
shutil.copytree(project / 'chromium/licenses', temporary / 'share/licenses/chromium-pen',
                ignore=shutil.ignore_patterns('libv4l-rkmpp-COPYING.txt','mpp-*.txt','meta-rockchip-MIT.txt') if cpu_clean else
                       shutil.ignore_patterns('libv4l-rkmpp-COPYING.txt') if direct_mpp else None)
shutil.copy2(project / 'chromium/embedder/LICENSE', temporary / 'share/licenses/chromium-pen/Chromium-LICENSE')
shutil.copy2(project / 'chromium/sources.json', temporary / 'share/licenses/chromium-pen/sources.json')
if args.engine_notices:
    shutil.copytree(args.engine_notices, temporary / 'share/licenses/chromium-engine')
sdk = sdk_config.sysroot
br = sdk_config.gcc
clang = sdk_config.compiler()
clangxx = sdk_config.compiler(cxx=True)
helper_toolchain = sdk_config.record()
helper_cxx_toolchain = sdk_config.record(cxx=True)
weston_headers = sdk_config.weston_headers
weston_header_inputs = {str(path): digest(path) for path in sorted(weston_headers.rglob('*.h'))}
assert weston_header_inputs, 'Missing configured Weston headers'
cc = [clang, '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain=' + str(br),
      '--sysroot=' + str(sdk), '-mcpu=cortex-a53', '-fuse-ld=lld-18', '-Os']
helper_commands = []
def run_helper(command):
    helper_commands.append(command)
    subprocess.run(command,check=True)
if not cpu_clean:
    # The shim and receipt arrived with gpu/mali above. Preserve the exact
    # stage outputs: recompiling here would invalidate their build provenance.
    shutil.copy2(gpu_stage / 'libexec/pen-gpu-probe', temporary / 'libexec/pen-gpu-probe')
if args.gbm_allocation_trace:
    run_helper([*cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
        str(project / 'chromium/runtime/pen-gbm-allocation-trace.c'), '-ldl', '-pthread',
        '-o', str(temporary / 'libexec/libpen-gbm-allocation-trace.so')])
    (temporary/'gbm-allocation-trace').write_text('bounded-v1\n')
    (temporary/'gbm-allocation-trace').chmod(0o644)
if args.rga_output:
    from rga_output_policy import payload as rga_payload
    for name,target in rga_payload(json.loads((project/'licenses/rga/source.json').read_text())).items():
        p=temporary/target;p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.rga_output/name,p);p.chmod(0o644)
    (temporary/'rga-output').write_text('rga-copy-v1\n');(temporary/'rga-output').chmod(0o644)
if engine == 'pen_browser':
    curl_headers = source / 'build/linux/debian_bullseye_arm64-sysroot/usr/include/aarch64-linux-gnu'
    run_helper([*cc, '-std=c11', '-Wall', '-Wextra', '-Werror',
        str(project / 'chromium/runtime/pen-orientation-sensor.c'), '-lm',
        '-o', str(temporary / 'pen-orientation-sensor')])
    (temporary / 'pen-orientation-sensor').chmod(0o755)
    run_helper([clangxx, '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain=' + str(br),
        '--sysroot=' + str(sdk), '-idirafter', str(curl_headers), '-mcpu=cortex-a53', '-fuse-ld=lld-18',
        '-Os', '-std=c++17', '-Wall', '-Wextra', '-Werror', str(project/'chromium/runtime/pen-launch-diag.cc'),
        '-pthread', '-ldl', '-lsqlite3', '-lz', '-o', str(temporary/'libexec/pen-launch-diag')])
    run_helper([*cc, '-std=c11', '-Wall', '-Wextra', '-Werror',
        str(project / 'jsapi/tools/browser-spawn.c'),
        '-o', str(temporary / 'libexec/browser-spawn')])
    run_helper([clangxx, '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain=' + str(br),
        '--sysroot=' + str(sdk), '-mcpu=cortex-a53', '-fuse-ld=lld-18', '-Os', '-std=c++17', '-Wall', '-Wextra', '-Werror',
        *(['-DPEN_WAYLAND_SYNC_FILE_EXPERIMENT'] if args.wayland_sync_file else []),
        *(['-DPEN_MONOTONIC_WAYLAND_CLOCK_TRIAL'] if args.wayland_frame_clock else []),
        *pm_supervisor_flags(bool(browser_pm_inputs)),
        '-I' + str(project / 'chromium/embedder'), str(project / 'chromium/runtime/pen-supervisor.cc'),
        str(project / 'chromium/embedder/pen_exit.cc'), str(project / 'chromium/embedder/pen_control.cc'), '-L' + str(temporary / 'lib'),
        '-pthread', '-lsqlite3', '-o', str(temporary / 'browser-supervisor')])
    if diagnostic_owner_inputs:
        shutil.copyfile(args.diagnostic_gpu_owner/'pen-gpu-owner',temporary/'libexec/pen-gpu-owner')
        owner_manifest=temporary/diagnostic_owner_inputs['path']
        owner_manifest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.diagnostic_gpu_owner/'build-manifest.json',owner_manifest)
        owner_manifest.chmod(0o644)
    elif not cpu_clean:
        run_helper([clangxx, '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain=' + str(br),
            '--sysroot=' + str(sdk), '-mcpu=cortex-a53', '-fuse-ld=lld-18', '-Os', '-std=c++17',
            '-fPIE', '-pie', '-D_FORTIFY_SOURCE=2', '-fstack-protector-strong', '-Wl,-z,relro,-z,now',
            '-Wall', '-Wextra', '-Werror', '-I'+str(project/'chromium/embedder'),
            '-I'+str(sdk/'usr/include/glib-2.0'), '-I'+str(sdk/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
            str(project/'chromium/runtime/pen-gpu-owner.cc'), str(project/'chromium/embedder/pen_exit.cc'),
            '-lglib-2.0', '-pthread', '-o', str(temporary/'libexec/pen-gpu-owner')])
    if not cpu_clean:
        (temporary/'libexec/pen-gpu-owner').chmod(0o755)
        (temporary/'gpu-owner-protocol').write_text('native-v1\n')
        (temporary/'gpu-owner-protocol').chmod(0o644)
    if browser_pm_inputs:
        from browser_pm_inputs import install as install_pm_actor
        install_pm_actor(args.browser_pm_diagnostic, temporary, browser_pm_inputs)
run_helper([clang, '--target=aarch64-buildroot-linux-gnu', '--sysroot=' + str(sdk), '--gcc-toolchain=' + str(br),
    '-fuse-ld=lld-18', '-O2', '-fPIC', '-shared', '-Wall', '-Wextra', '-Wno-unused-parameter',
    '-I' + str(project / 'chromium/platform'),
    '-I' + str(weston_headers),
    '-I' + str(sdk / 'usr/include/pixman-1'), str(project / 'chromium/runtime/pen-shell.c'),
    '-L' + str(temporary / 'lib'), '-Wl,--no-undefined',
    '-l:libweston-10.so.0', '-l:libweston-desktop-10.so.0', '-lwayland-server', '-lm',
    '-o', str(temporary / 'modules/pen-shell.so')])
for name in ((engine,'weston') if cpu_clean else (engine,'weston','libexec/pen-gpu-probe')):
    (temporary / name).chmod(0o755)
if engine == 'content_shell': (temporary / 'run.sh').chmod(0o755)
if engine == 'pen_browser':
    (temporary / 'pen_state').chmod(0o755)
    (temporary / 'pen-update-verify').chmod(0o755)
if engine == 'pen_browser': (temporary / 'libexec/browser-spawn').chmod(0o755)
if engine == 'pen_browser':
    (temporary / 'browser-supervisor').chmod(0o755)
if args.mali_experiment:
    from mali_experiment import collect as collect_runtime_mali
else:
    from mali_inputs import collect_mali_inputs as collect_runtime_mali
mali_redistribution = None if cpu_clean else collect_runtime_mali(temporary)
(temporary/'runtime-capabilities').write_text(args.variant+'\n')
if platform and parent_enabled(platform):
    (temporary/'parent-surface-policy').write_text('trial-v3\n')
    (temporary/'parent-surface-policy').chmod(0o644)
if engine == 'pen_browser':
    (temporary/'session-policy').write_text('lifetime-v1\n')
    (temporary/'session-swap-policy').write_text('private-1g-v1\n')
if capture_policy == 'system-ask':
    (temporary/'capture-policy').write_text('system-ask-v1\n')
    (temporary/'capture-policy').chmod(0o644)
(temporary/MEMORY_POLICY_FILE).write_bytes(memory_policy_payload(BASELINE))
files = []
for path in sorted(temporary.rglob('*')):
    if path.is_file():
        files.append({'path': path.relative_to(temporary).as_posix(),
                      'sha256': digest(path), 'bytes': path.stat().st_size})
manifest = {'kind': 'private_experimental_runtime', 'build': status,
    'glibc229_libraries':glibc229,
    'weston_supervised':weston_supervised,
    'assembly_stage': str(temporary.resolve()),
    'engine_notices': engine_notices,
    'runtime_assets': asset_inputs,
    'mali_redistribution': mali_redistribution,
    'gpu_stage_inputs': gpu_stage_inputs,
    'gpu_kernel_policy': 'not-packaged' if cpu_clean else stock_gpu_inputs['kind'] if stock_gpu_inputs else 'existing-device-only',
    'gpu_owner_protocol': 'native-v1' if engine == 'pen_browser' and not cpu_clean else None,
    'stock_gpu_inputs': stock_gpu_inputs,
    'audio_mixer_policy': 'single' if engine == 'pen_browser' else 'upstream',
    'distribution_variant':args.variant, 'runtime_features':features(args.variant, mpp_backend,bool(encoder_inputs),args.mpp_hevc,capture_policy=='system-ask'),
    'capture_policy':capture_policy,
    'mpp_encoder_inputs':encoder_inputs,
    'mpp_backend': mpp_backend, 'direct_mpp_inputs': direct_mpp, 'mpp_cpu_output': args.mpp_cpu_output,
    'shared_memory_backend': 'tmpfs' if engine == 'pen_browser' else 'diagnostic',
    'mpp_cpu_cacheable': args.mpp_cpu_cacheable,
    'mpp_hevc': args.mpp_hevc,
    'release_accepted':False, 'sandbox_accepted':False, 'wayland_sync_file':args.wayland_sync_file,
    'rga_output':'rga-copy-v1' if args.rga_output else None,
    'rga_output_inputs':rga_inputs if args.rga_output else None,
    'wayland_frame_clock':args.wayland_frame_clock,
    'repaint_window_trial_ms':args.repaint_window_trial,
    'gbm_allocation_trace':'bounded-v1' if args.gbm_allocation_trace else None,
    'engine': engine, 'embedder_inputs': embedder_inputs, 'production_dependencies': dependencies,
    'launcher_inputs':launcher_inputs,
    'platform': {'available': args.platform, 'build': platform, 'hardware_accepted': False,
                 'input_integrity_accepted': False},
    'gpu_library_scope': {'default': 'scoped' if engine == 'pen_browser' else 'global', 'scoped_accepted': False},
    'memory_policy': BASELINE,
    'source': json.loads(before), 'unstripped_content_sha256': binary_hash,
    'engine_build': engine_build,
    'media_inputs': media_inputs,
    'files': files, 'public_delivery_blocked': 'source-license/full acceptance incomplete' if cpu_clean or direct_mpp else
        'libv4l-rkmpp mixed license notices; source-license/full acceptance incomplete',
    'limits': ['Requires ELF/ABI/closure validation before deployment.',
               'Cooperative integration remains experimental; input and full lifecycle acceptance are separate.',
               'ALSA hardware plugin is supplied by device firmware, not redistributed.']}
manifest['launcher'] = 'native_supervisor' if engine == 'pen_browser' else 'diagnostic_shell'
manifest['visibility_transfer']='worker-v1' if visibility_inputs else None
manifest['visibility_transfer_inputs']=visibility_inputs
manifest['visibility_reader']='alpha-v2' if reader_inputs else None
manifest['visibility_reader_inputs']=reader_inputs
manifest['visibility_gpu']='gpu-v1' if args.visibility_gpu else None
manifest['tile_raster_trial']='cpu-tiles-v1' if args.cpu_tile_raster_trial else None
manifest['generated_code_cache_trial']='profile-v1' if args.generated_code_cache_trial else None
manifest['gpu_upload_reclaim_trial']='completed-tokens-v1' if args.gpu_upload_reclaim_trial else None
if engine == 'pen_browser': manifest['session_policy'] = 'lifetime-v1'
manifest['helper_inputs'] = helper_inputs
if args.mali_experiment:
    manifest['mali_driver_experiment']=PROFILE
elif not cpu_clean:
    from mali_inputs import PROFILE
    manifest['mali_driver_profile']=PROFILE
if heap_inputs:manifest['gpu_system_heap_owner']=heap_inputs['descriptor']
if legacy_heap_inputs:manifest['gpu_system_heap_legacy419']=legacy_heap_inputs['descriptor']
if local_keyboard:manifest['local_keyboard'] = local_keyboard
if diagnostic_owner_inputs:manifest['diagnostic_gpu_owner'] = diagnostic_owner_inputs
if browser_pm_inputs:manifest['browser_pm_diagnostic'] = browser_pm_inputs
manifest['helper_toolchain'] = {'commands':helper_commands,'target_sysroot':str(sdk),
    'sdk_inputs':helper_toolchain, 'cxx_inputs':helper_cxx_toolchain,
    'gcc_toolchain':str(br), 'weston_runtime':str(baseline),
    'weston_headers':str(weston_headers), 'weston_header_inputs':weston_header_inputs,
    'clang_sha256':helper_toolchain['compiler']['sha256'], 'weston_rpath_tool_sha256':digest(patchelf),
    'lld_sha256':digest(Path(shutil.which('ld.lld-18')).resolve()),
    'version':helper_toolchain['compiler']['version']}
manifest['engine_toolchain'] = {
    'clang_sha256': digest(source / 'third_party/llvm-build/Release+Asserts/bin/clang'),
    'lld_sha256': digest(source / 'third_party/llvm-build/Release+Asserts/bin/ld.lld'),
    'args_gn': (output / 'args.gn').read_text(),
    'version': subprocess.check_output([
        str(source / 'third_party/llvm-build/Release+Asserts/bin/clang'), '--version'], text=True),
}
if glibc231:
    from check_firmware_abi import compare, firmware_dirs
    problems = compare([(row['path'], temporary/row['path']) for row in files],
                       firmware_dirs(sdk), runtime=temporary)
    if problems:
        raise ValueError('Bullseye dependency or ABI mismatch: ' + json.dumps(problems, sort_keys=True))
    manifest['firmware_abi'] = {'minimum_glibc': '2.31', 'architecture': 'aarch64',
        'test_kind': 'version-nodes-and-symbols', 'sdk_packages_sha256': glibc231['sdk_archive_list_sha256'],
        'weston_receipt_sha256': digest(baseline.parent/'weston-glibc231.json')}
    if glibc229:
        providers=firmware_dirs(isolated_path(args.firmware_abi_sysroot))
        from check_firmware_abi import interface
        libc=next((p/'libc.so.6' for p in providers if (p/'libc.so.6').is_file()),None)
        if libc is None or 'GLIBC_2.29' not in interface(libc).versions or 'GLIBC_2.30' in interface(libc).versions:
            raise ValueError('Need actual glibc 2.29 target providers, not newer SDK substitutes')
        problems=compare([(row['path'],temporary/row['path']) for row in files],providers,runtime=temporary)
        if problems:raise ValueError('Target 2.29 dependency or ABI mismatch: '+json.dumps(problems,sort_keys=True))
        manifest['firmware_abi'].update(minimum_glibc='2.29',
            target_providers={path.name:digest(path) for folder in providers if folder.is_dir()
                for path in sorted(folder.iterdir()) if path.is_file()})
verify_provenance(manifest)
runtime_assets.verify_runtime(temporary, manifest, project=project)
(temporary / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2))
verify_distribution(temporary,manifest,diagnostic_gpu=bool(diagnostic_owner_inputs),mali_experiment=args.mali_experiment)
from runtime_cache import content_identity, publish
manifest['content_identity'] = content_identity(temporary, manifest)
(temporary / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2))
subprocess.run([sys.executable, str(project / 'chromium/verify_source.py'), str(source)], check=True)
assert before == (root / 'logs/source-inputs.json').read_bytes(), 'Source/config changed during assembly'
assert validate_engine_build(root, source, engine) == engine_build, 'Engine changed during assembly'
if local_keyboard:
    assert verify_pinyin_build(embedder_inputs, engine_build,
        (root / 'embedder-inputs.json').read_bytes(), project=project) == local_keyboard, 'Pinyin inputs changed during assembly'
assert all(digest(project / name) == value for name, value in manifest['helper_inputs'].items()), 'Helper input changed during assembly'
assert sdk_config.record() == helper_toolchain and sdk_config.record(cxx=True) == helper_cxx_toolchain, 'Helper toolchain changed during assembly'
assert all(digest(Path(name)) == value for name, value in weston_header_inputs.items()), 'Weston headers changed during assembly'
assert verify_stage(media, legacy=legacy_media) == media_inputs, 'Media stage changed during assembly'
if gpu_stage is not None:
    assert collect_runtime_mali(gpu_stage) == gpu_stage_inputs, 'GPU staging changed during assembly'
if heap_inputs:
    assert heap_candidate(args.native_system_heap)==heap_inputs, 'Native allocator inputs changed during assembly'
if stock_gpu_inputs:
    assert candidate(args.stock_gpu_link, args.stock_gpu_helper, args.stock_gpu_source,
        diagnostic=bool(diagnostic_owner_inputs)) == stock_gpu_inputs, 'Stock GPU inputs changed during assembly'
if diagnostic_owner_inputs:
    assert diagnostic_owner_candidate(args.diagnostic_gpu_owner,stock_gpu_inputs) == diagnostic_owner_inputs, 'Diagnostic owner changed during assembly'
if browser_pm_inputs:
    assert pm_candidate(args.browser_pm_diagnostic, stock_gpu_inputs) == browser_pm_inputs, 'Browser PM actor changed during assembly'
def verify_read_only(path):
    subprocess.run([sys.executable, str(project / 'chromium/verify_runtime.py'), str(path), '--read-only',
        *(['--diagnostic-gpu'] if diagnostic_owner_inputs else []),
        *(['--mali-experiment'] if args.mali_experiment else [])], check=True)
target, event, reused = publish(root, temporary, verify_read_only)
print(f'Runtime content cache: reused={int(reused)} event={event}')
print(target)
