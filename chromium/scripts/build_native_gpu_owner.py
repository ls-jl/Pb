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
"""Build the native GPU owner in a new directory; never stages or loads a KO."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
from sdk_config import SDKConfig


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    config = SDKConfig()
    parser.add_argument('--build-root', type=Path, default=config.root/'native-gpu-owner')
    parser.add_argument('--diagnostic-fault', action='store_true')
    for name in ('mali-link','helper-build','source-kit'):
        parser.add_argument('--'+name,type=Path)
    args = parser.parse_args()
    matched=all((args.mali_link,args.helper_build,args.source_kit))
    if args.diagnostic_fault and not matched:
        parser.error('Diagnostic owner requires matching link/helper/source inputs')
    if not args.diagnostic_fault and any((args.mali_link,args.helper_build,args.source_kit)):
        parser.error('Diagnostic source options require --diagnostic-fault')
    sys.path.insert(0,str(PROJECT/'chromium'))
    from gpu_owner_inputs import candidate,DIAGNOSTIC_POLICY,STOCK_POLICY
    stock=candidate(args.mali_link,args.helper_build,args.source_kit,diagnostic=True) if args.diagnostic_fault else None
    root = args.build_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < 256*1024**2:
        raise ValueError('Need at least256MiB free for isolated native helper build')
    sdk = config.sysroot
    gcc = config.gcc
    compiler = Path(config.compiler(cxx=True))
    toolchain = config.record(cxx=True)
    source = PROJECT/'chromium/runtime/pen-gpu-owner.cc'
    inputs = {str(p.relative_to(PROJECT)): sha(p) for p in (source,
        source.with_name('pen-gpu-owner-state.h'), source.with_name('pen-gpu-diagnostic-profile.h' if args.diagnostic_fault else 'pen-gpu-stock-profile.h'),
        source.with_name('pen-system-heap-profile.h'),source.with_name('pen-mali-profile.h'),
        source.with_name('pen-firmware-mali.h'),
        source.with_name('pen-kernel-admission.h'),source.with_name('pen-kernel-features.h'),
        source.with_name('pen-kernel-sync-features.inc'),
        PROJECT/'chromium/shared/pen-gpu-diagnostics.h', PROJECT/'chromium/shared/pen-drm-device.h',
        PROJECT/'chromium/gpu_owner_inputs.py', PROJECT/'chromium/sdk_config.py',
        PROJECT/'chromium/embedder/pen_exit.h', PROJECT/'chromium/embedder/pen_exit.cc', Path(__file__))}
    output = Path(tempfile.mkdtemp(prefix='owner-', dir=root))
    binary = output/'pen-gpu-owner'
    command = [str(compiler), '--driver-mode=g++', '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain='+str(gcc),
        '--sysroot='+str(sdk), '-mcpu=cortex-a53', '-fuse-ld=lld-18', '-Os', '-std=c++17',
        '-fPIE', '-pie', '-D_FORTIFY_SOURCE=2', '-fstack-protector-strong', '-Wl,-z,relro,-z,now',
        '-Wall', '-Wextra', '-Werror', '-I'+str(PROJECT/'chromium/embedder'),
        '-I'+str(sdk/'usr/include/glib-2.0'), '-I'+str(sdk/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
        str(source), str(PROJECT/'chromium/embedder/pen_exit.cc'), '-lglib-2.0', '-pthread', '-o', str(binary)]
    if args.diagnostic_fault:command.insert(1,'-DPEN_GPU_DIAGNOSTIC_OWNER=1')
    report = dict(kind='native-gpu-owner-build-v1', outcome='building', sources=inputs, command=command,
        sdk_inputs=toolchain,
        profile=DIAGNOSTIC_POLICY if args.diagnostic_fault else STOCK_POLICY,stock_inputs=stock,
        compiler=dict(path=str(compiler), sha256=sha(compiler),
            version=subprocess.check_output([str(compiler), '--version'],text=True).strip()),
        hardware_accepted=False, supervisor_integration_accepted=False, public_release_accepted=False)
    print(output, flush=True)
    try:
        with (output/'build.log').open('w') as log:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(['node', str(PROJECT/'scripts/verify_elf_abi.mjs'), str(binary)], check=True,
                           stdout=log, stderr=subprocess.STDOUT)
        if any(sha(PROJECT/path) != digest for path, digest in inputs.items()):
            raise ValueError('Native helper inputs changed while building')
        if config.record(cxx=True) != toolchain:
            raise ValueError('Native helper toolchain changed while building')
        binary.chmod(0o755)
        report.update(outcome='built', output=str(output), outputs={'pen-gpu-owner': sha(binary)}, sources_unchanged=True)
    finally:
        (output/'build-manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()
