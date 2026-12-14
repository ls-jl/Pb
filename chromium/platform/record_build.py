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
"""Bind the external backend to source headers and the exact libweston ABI."""
import hashlib
import json
import os
import shutil
import shlex
import subprocess
import sys
from pathlib import Path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compiler_dependencies(command):
    units = [arg for arg in command if arg.endswith('.c')]
    assert units and len(set(units)) == len(units), 'Missing or duplicate compiler sources'
    assert all(Path(unit).is_absolute() for unit in units), 'Compiler source paths must be absolute'
    first = min(command.index(unit) for unit in units)
    prefix = [arg for arg in command[:first]
              if arg != '-shared' and not arg.startswith(('-Wl,', '-fuse-ld='))]
    assert '-o' not in prefix and not any('@' in arg for arg in command), \
        'Unsupported dependency command; do not silently omit response-file inputs'
    assert command[-2] == '-o' and Path(command[-1]).is_absolute(), 'Missing absolute compiler output'
    assert all(arg in units or arg.startswith(('-L', '-l', '-Wl,')) for arg in command[first:-2]), \
        'Move post-source compiler flags before the first source to bind them'
    result = {}
    for unit in units:
        dependency = subprocess.check_output([*prefix, '-M', '-MT', 'pen-inputs', unit],
                                             text=True, timeout=30)
        assert dependency.startswith('pen-inputs:'), 'Unexpected compiler dependency output'
        names = shlex.split(dependency[len('pen-inputs:'):].replace('\\\n', ' '))
        assert names and Path(unit).resolve(strict=True) in [Path(name).resolve(strict=True) for name in names], \
            'Compiler omitted the translation unit'
        for name in names:
            path = Path(name).resolve(strict=True)
            result[str(path)] = digest(path)
    return result


def verify_backend_dependencies(build):
    actual = compiler_dependencies(build['compile_command'])
    assert actual == build.get('backend_dependency_inputs'), 'Stale or incomplete backend compiler inputs'
    return actual


if __name__ == '__main__':
    output, source, baseline, headers = map(Path, sys.argv[1:5])
    assert sys.argv[5] == '--'
    project = Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(project/'chromium'))
    from repaint_policy import command_window
    from kms_completion_policy import command_enabled
    from parent_surface_policy import platform_enabled as parent_enabled
    from protocol_inputs import verify as verify_protocol
    from feedback_inputs import verify as verify_feedback
    protocol = verify_protocol(output / 'protocol')
    feedback = verify_feedback(output / 'feedback')
    arguments=sys.argv[6:]
    separator=arguments.index('--gpu-command')
    command,gpu_command=arguments[:separator],arguments[separator+1:]
    sdk_inputs = compiler_dependencies(gpu_command)
    backend_inputs = compiler_dependencies(command)
    inputs = {}
    for path in sorted((project / 'chromium/platform').rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            inputs[str(path.relative_to(project))] = digest(path)
    inputs['scripts/build_chromium_platform.sh'] = digest(project / 'scripts/build_chromium_platform.sh')
    inputs['chromium/repaint_policy.py'] = digest(project / 'chromium/repaint_policy.py')
    inputs['chromium/kms_completion_policy.py'] = digest(project / 'chromium/kms_completion_policy.py')
    inputs['chromium/parent_surface_policy.py'] = digest(project / 'chromium/parent_surface_policy.py')
    inputs['chromium/shared/pen-parent-wire.h'] = digest(project / 'chromium/shared/pen-parent-wire.h')
    inputs['chromium/shared/pen-host-scene.h'] = digest(project / 'chromium/shared/pen-host-scene.h')
    inputs['chromium/shared/pen-launch-input.h'] = digest(project / 'chromium/shared/pen-launch-input.h')
    inputs['chromium/shared/pen-touch-lease.h'] = digest(project / 'chromium/shared/pen-touch-lease.h')
    inputs['chromium/shared/pen-keyboard-region.h'] = digest(project / 'chromium/shared/pen-keyboard-region.h')
    inputs['chromium/shared/pen-display-lease.h'] = digest(project / 'chromium/shared/pen-display-lease.h')
    inputs['chromium/shared/pen-drm-device.h'] = digest(project / 'chromium/shared/pen-drm-device.h')
    inputs['chromium/shared/pen-plane-release.h'] = digest(project / 'chromium/shared/pen-plane-release.h')
    inputs['chromium/shared/pen-host-scene-wire.h'] = digest(project / 'chromium/shared/pen-host-scene-wire.h')
    inputs['chromium/runtime/pen-shell.c'] = digest(project / 'chromium/runtime/pen-shell.c')
    for name in ('chromium/shared/pen-orientation.h','chromium/shared/pen-orientation-io.h',
                 'chromium/shared/pen-web-sensor.h',
                 'chromium/shared/pen-orientation-sensor-protocol.h',
                 'chromium/runtime/pen-orientation-sensor.c'):
        inputs[name] = digest(project / name)
    for name in ('chromium/platform/browser-touch-gesture.c', 'chromium/platform/browser-touch-gesture.h'):
        inputs[name]=digest(project/name)
    inputs['tools/diagnostics/pen_drm_capture.c'] = digest(project / 'tools/diagnostics/pen_drm_capture.c')
    inputs['tools/diagnostics/drm_fb_dump.c'] = digest(project / 'tools/diagnostics/drm_fb_dump.c')
    upstream = {str(path.relative_to(source)): digest(path) for path in sorted((source / 'libweston').rglob('*.h'))}
    installed = {str(path.relative_to(headers)): digest(path) for path in sorted(headers.rglob('*.h'))}
    receipt = {
        'kind': 'cooperative_backend_build', 'hardware_accepted': False,
        'input_integrity_accepted': False, 'weston_version': '10.0.1',
        'inputs': inputs, 'upstream_headers': upstream, 'installed_headers': installed,
        'libweston_sha256': digest(baseline / 'lib/libweston-10.so.0'),
        'libweston_desktop_sha256': digest(baseline / 'lib/libweston-desktop-10.so.0'),
        'backend_sha256': digest(output / 'pen-backend.so'),
        'shell_sha256': digest(output / 'pen-shell.so'),
        'capture_sha256': digest(output / 'pen-drm-capture'),
        'static_fb_dump_sha256': digest(output / 'drm-fb-dump'),
        'compile_command': command,
        'backend_dependency_inputs': backend_inputs,
        'protocol_generation': protocol,
        'feedback_generation': feedback,
        'gpu_reader': {'version':'gpu-v1','sha256':digest(output/'pen-gpu-reader.so'),
                       'compile_command':gpu_command,'dependency_inputs':sdk_inputs},
        'repaint_window_trial_ms': command_window(command),
        'kms_flip_completion_trial': command_enabled(command),
        'parent_surface_trial': '-DPEN_PARENT_SURFACE_TRIAL=1' in command,
        'compiler_sha256': digest(Path(shutil.which('clang-18')).resolve()),
        'compiler': subprocess.check_output(['clang-18', '--version'], text=True),
        'limits': ['Configured touch is explicit file-gated diagnostics only; no IME or MiniApp arbitration acceptance.',
                   'No physical hole or rotation acceptance without ARM64 hardware.'],
    }
    parent_enabled(receipt)
    if '-DPEN_RGA_OUTPUT_TRIAL' in command:
        from rga_source import verify_candidate
        candidate=Path(os.environ['CHROMIUM_RGA_OUTPUT_CANDIDATE']).resolve(strict=True)
        manifest=verify_candidate(candidate)
        receipt['rga_output']=dict(version='rga-copy-v1',manifest_sha256=digest(candidate/'rga-manifest.json'),
            input_fingerprint=manifest['input_fingerprint'],library_sha256=manifest['files']['lib/librga.so.2'])
    target = output / 'platform-inputs.json'
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(receipt, indent=2) + '\n')
    temporary.replace(target)
