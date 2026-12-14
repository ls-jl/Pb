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
"""Distribution capabilities, independent of a user's GPU preference."""
from pathlib import Path

VARIANTS = ('gpu-private', 'cpu-clean')
REJECTED_WIDE_SCAN_BACKEND='dcce6549ca8d439883f3d68b7dad129769d23ee328986233199cc6d323f658c6'


def verify_platform_package(manifest):
    """Keep rejected artifacts inspectable, but refuse to issue a new AMR."""
    from encoder_inputs import runtime_encoder_library
    runtime_encoder_library(manifest,current=True)
    build=manifest.get('platform',{}).get('build',{})
    assert type(build) is dict,'Invalid platform build metadata'
    command=build.get('compile_command',[])
    assert type(command) is list and all(type(v) is str for v in command),'Invalid backend compiler arguments'
    for index,arg in enumerate(command):
        define=command[index+1] if arg=='-D' and index+1<len(command) else arg[2:] if arg.startswith('-D') else ''
        assert define.split('=',1)[0]!='PEN_VISIBILITY_WIDE_SCAN','Rejected wide alpha scan regressed uncached framebuffer performance'
    hashes=[build.get('backend_sha256')]+[row.get('sha256') for row in manifest.get('files',[])
        if row.get('path')=='modules/pen-backend.so']
    assert REJECTED_WIDE_SCAN_BACKEND not in hashes,'Rejected wide alpha scan backend cannot be repackaged'


def features(variant, mpp_backend='legacy',encoder=False,hevc=False,capture=False):
    assert variant in VARIANTS, 'Unknown runtime distribution variant'
    assert mpp_backend in ('legacy', 'direct')
    assert isinstance(capture,bool)
    if mpp_backend == 'direct':
        result={'packaged_mali': variant=='gpu-private', 'experimental_mpp_plugin': False, 'direct_mpp': True}
        if encoder:result['direct_mpp_encoder']=True
        if hevc:result['direct_mpp_hevc_main8']=True
    else:
        assert not encoder,'Native encoder cannot use the legacy plugin'
        assert not hevc,'HEVC cannot use the legacy plugin'
        result={'packaged_mali':variant=='gpu-private', 'experimental_mpp_plugin':variant=='gpu-private'}
    if capture:result['native_capture_consent']=True
    return result


def verify_distribution(root, manifest, *, diagnostic_gpu=False, mali_experiment=False):
    from glibc229_libraries import verify_runtime as verify_compat_libraries
    verify_compat_libraries(root,manifest)
    assert type(diagnostic_gpu) is bool, 'Diagnostic GPU admission must be explicit'
    from system_heap_inputs import verify_runtime as verify_heap
    verify_heap(root,manifest)
    from mali_experiment import verify_runtime as verify_mali_experiment
    experimental_mali=verify_mali_experiment(root,manifest,enabled=mali_experiment)
    assert not (experimental_mali and diagnostic_gpu), 'Keep driver and kernel-fault experiments separate'
    from pinyin_inputs import verify_runtime as verify_pinyin
    verify_pinyin(root, manifest)
    from browser_pm_inputs import verify_runtime as verify_browser_pm
    verify_browser_pm(root, manifest, diagnostic_gpu=diagnostic_gpu)
    if diagnostic_gpu:
        from gpu_owner_inputs import verify_diagnostic_runtime as verify_gpu_owner
    else:
        from gpu_owner_inputs import verify_runtime as verify_gpu_owner
    verify_gpu_owner(root, manifest)
    from rga_output_policy import verify_runtime as verify_rga_output
    verify_rga_output(root,manifest)
    from gbm_allocation_trace import verify_runtime as verify_allocation_trace
    verify_allocation_trace(root, manifest)
    from repaint_policy import verify_repaint_manifest
    verify_repaint_manifest(manifest)
    from kms_completion_policy import verify_manifest as verify_kms_completion
    verify_kms_completion(manifest)
    from parent_surface_policy import verify_runtime as verify_parent
    verify_parent(root, manifest)
    from engine_notice_bundle import verify_runtime_notices
    verify_runtime_notices(root, manifest)
    from frame_clock_policy import verify_clock_manifest
    # Immutable rejected archives remain readable; never newly package them.
    if manifest.get('wayland_frame_clock') is not None:verify_clock_manifest(manifest)
    root = Path(root)
    from tile_raster_policy import verify_runtime as verify_tile_raster
    verify_tile_raster(root,manifest)
    from generated_code_cache_policy import verify_runtime as verify_code_cache
    verify_code_cache(root,manifest)
    from gpu_upload_reclaim_policy import verify_runtime as verify_upload_reclaim
    verify_upload_reclaim(root,manifest)
    from visibility_copy_policy import verify_runtime
    verify_runtime(root,manifest)
    from visibility_reader_policy import verify_runtime as verify_reader
    verify_reader(root,manifest)
    from visibility_gpu_policy import verify_runtime as verify_gpu_reader
    verify_gpu_reader(root,manifest)
    variant = manifest.get('distribution_variant','gpu-private')
    direct = manifest.get('mpp_backend', 'legacy') == 'direct'
    capture=manifest.get('capture_policy','deny')
    assert capture in ('deny','system-ask'),'Invalid native capture policy'
    capture_marker=root/'capture-policy'
    assert not capture_marker.is_symlink() and capture_marker.exists()==(capture=='system-ask'),'Capture policy marker mismatch'
    if capture=='system-ask':
        assert manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative','Native capture requires cooperative Pen Browser'
        assert capture_marker.read_text()=='system-ask-v1\n' and not (capture_marker.stat().st_mode&0o022),'Invalid native capture marker'
    encoder=manifest.get('mpp_encoder_inputs')
    assert encoder is None or (isinstance(encoder,dict) and encoder and direct),'Invalid native encoder capability'
    assert (root/'mpp-encoder').exists()==bool(encoder),'Encoder marker mismatch'
    from encoder_inputs import runtime_encoder_library
    encoder_library=runtime_encoder_library(manifest)
    actual_encoder={p.name for p in (root/'lib').glob('libpen_mpp_encoder.so*')}
    assert actual_encoder==({encoder_library} if encoder_library else set()),'Encoder library mismatch'
    if encoder:
        assert (root/'mpp-encoder').read_text()=='h264\n','Invalid encoder marker'
    hevc=manifest.get('mpp_hevc',False)
    assert isinstance(hevc,bool) and (not hevc or direct),'Invalid HEVC decoder capability'
    assert (root/'mpp-hevc').exists()==hevc,'HEVC marker mismatch'
    if hevc:assert (root/'mpp-hevc').read_text()=='main8\n','Invalid HEVC marker'
    cpu_output = manifest.get('mpp_cpu_output',False)
    assert isinstance(cpu_output,bool) and (not cpu_output or direct), 'Invalid CPU/VPU output capability'
    marker = root/'mpp-cpu-output'
    assert marker.exists()==cpu_output, 'CPU/VPU output marker mismatch'
    if cpu_output:assert marker.read_text()=='shm\n', 'Invalid CPU/VPU output marker'
    cached=manifest.get('mpp_cpu_cacheable',False)
    assert isinstance(cached,bool) and (not cached or cpu_output), 'Invalid CPU/VPU cache capability'
    cached_marker=root/'mpp-cpu-cacheable'
    assert cached_marker.exists()==cached, 'CPU/VPU cache marker mismatch'
    if cached:assert cached_marker.read_text()=='cached\n','Invalid CPU/VPU cache marker'
    expected = features(variant, manifest.get('mpp_backend', 'legacy'),bool(encoder),hevc,capture=='system-ask')
    if 'gpu_kernel_policy' in manifest:
        policy=manifest['gpu_kernel_policy']
        if variant=='cpu-clean':
            assert policy=='not-packaged', 'CPU kernel policy mismatch'
        elif manifest.get('engine')=='pen_browser':
            allowed=('stock-owned-diagnostic-fault-v1',) if diagnostic_gpu else ('existing-device-only','stock-owned-development-v1')
            assert policy in allowed, 'Unvalidated native GPU module policy'
            if policy in ('stock-owned-development-v1','stock-owned-diagnostic-fault-v1'):
                assert manifest.get('gpu_owner_protocol')=='native-v1', 'Stock modules require the native GPU owner'
            else:
                assert not any(path.is_file() and path.suffix=='.ko' for path in root.rglob('*')), 'Kernel module in existing-device-only runtime'
            assert not (root/'runtime/gpu-runtime.sh').exists(), 'Module loader in existing-device-only runtime'
        else:
            assert manifest.get('engine')=='content_shell' and policy=='existing-device-only', 'Unknown GPU kernel policy'
            assert not list(root.rglob('*.ko')), 'Content Shell diagnostics do not own kernel modules'
            assert not (root/'runtime/gpu-runtime.sh').exists(), 'Removed legacy module loader'
    if 'distribution_variant' in manifest:
        assert manifest.get('runtime_features') == expected, 'Runtime capability metadata mismatch'
        assert (root/'runtime-capabilities').read_text() == variant+'\n', 'Runtime capability file mismatch'
    if direct:
        assert manifest.get('engine') == 'pen_browser' and manifest['platform']['available'] == 'cooperative'
        assert manifest.get('direct_mpp_inputs'), 'Missing direct MPP build inputs'
        assert (root/'mpp-backend').read_text() == 'direct\n'
        assert (root/'lib/libpen_mpp.so.1').is_file() and (root/'lib/librockchip_mpp.so.1').is_file()
        assert not (root/'decoder.conf').exists(), 'Direct MPP must not publish a V4L2 decoder marker'
        assert not list(root.rglob('libv4l-rkmpp.so*')), 'Disputed plugin in direct MPP runtime'
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        declared = {item['path'] for item in manifest['files']}
        assert actual - {'runtime-manifest.json','elf-verification.json'} == declared, 'Unlisted direct MPP runtime payload'
    if variant == 'cpu-clean':
        assert not direct or cpu_output, 'CPU direct MPP requires shared-memory output'
        assert manifest.get('engine') == 'pen_browser' and manifest['platform']['available'] == 'cooperative'
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        forbidden = [name for name in actual if name.startswith('gpu/') or name.endswith('.ko') or
            Path(name).name.startswith('libmali') or Path(name).name.startswith('libv4l-rkmpp.so') or
            (Path(name).name.startswith(('librockchip_mpp.so','libpen_mpp.so')) and
             (not direct or name not in ('lib/libpen_mpp.so.1','lib/librockchip_mpp.so.1'))) or name in ('decoder.conf','libexec/pen-gpu-probe',
                'runtime/gpu-session.sh','runtime/gpu-runtime.sh','runtime/gpu-launcher.sh',
                'libexec/pen-gpu-owner','gpu-owner-protocol','gpu-kernel-policy','mali-driver-profile')]
        assert not forbidden, 'CPU runtime contains private GPU or undeclared MPP payload: '+str(forbidden)
        declared = {item['path'] for item in manifest['files']}
        assert actual - {'runtime-manifest.json','elf-verification.json'} == declared, 'Unlisted or missing CPU runtime files'
    # Older sealed receipts remain readable, but new assemblies bind and recheck
    # the actual licensed driver and notices, not a private/public variant label.
    if 'chromium/mali_inputs.py' in manifest.get('helper_inputs', {}):
        assert 'mali_redistribution' in manifest, 'Missing bound Mali redistribution inputs'
    if 'mali_redistribution' in manifest and not experimental_mali:
        from mali_inputs import verify_mali_inputs
        verify_mali_inputs(root, manifest['mali_redistribution'], expected['packaged_mali'])
    return variant
