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
"""Compile the independent allocator in new output directories, never load it.

The receipt records the actual build; reviewing/pinning it remains a separate
source change. Reference symvers permit linking, not target ABI admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
from system_heap_inputs import SOURCE_ROOT, SOURCE_NAMES, KERNEL_REVISION, CONFIG_SHA
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_stock_kernel_exports import parse_imports


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run_audit(root, module, baseline, exports):
    script = Path(__file__).with_name('audit_system_heap.py')
    command = [sys.executable, '-B', str(script), '--module', str(module),
               '--baseline', str(baseline.resolve(strict=True)), '--kernel-exports', str(exports)]
    result = subprocess.check_output(command, timeout=180)
    audit = json.loads(result)
    if (audit['module']['sha256'] != sha(module) or
            audit['export_inspection_sha256'] != sha(exports) or audit['loading_allowed'] is not False):
        raise ValueError('Invalid independent host audit')
    path = root/'kernel-abi.json'
    with path.open('xb') as stream:
        stream.write(result)
    return dict(kernel_abi_audit_sha256=sha(path), audit_command=command,
                module_note_sha256=audit['module']['build_note_sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('kernel', 'source-kit', 'kernel-exports', 'build-root', 'baseline'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--jobs', type=int, choices=range(1, 7), default=6)
    parser.add_argument('--cross-compile', required=True)
    parser.add_argument('--hostcc', default='/usr/bin/x86_64-linux-gnu-gcc-12')
    args = parser.parse_args()
    kernel = args.kernel.resolve(strict=True)
    kit = args.source_kit.resolve(strict=True)
    if subprocess.check_output(['git', '-C', str(kernel), 'rev-parse', 'HEAD'], text=True).strip() != KERNEL_REVISION:
        raise ValueError('Kernel source revision mismatch')
    if subprocess.check_output(['git', '-C', str(kernel), 'status', '--porcelain'], text=True).strip():
        raise ValueError('Use a clean corresponding-source checkout')
    config, symvers = kit/'config/original.config', kit/'build-inputs/reference.symvers'
    if sha(config) != CONFIG_SHA:
        raise ValueError('Original config mismatch')
    exports = json.loads(args.kernel_exports.read_bytes())
    if not isinstance(exports.get('exports'), dict) or exports.get('anchor_count', 0) < 16:
        raise ValueError('A bounded stock export inspection is required')
    args.build_root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(args.build_root).free < 512*1024**2:
        raise ValueError('Need 512MiB free for isolated allocator compilation')
    root = Path(tempfile.mkdtemp(prefix='heap-', dir=args.build_root.resolve()))
    out, module = root/'kernel-out', root/'module'
    out.mkdir(); module.mkdir()
    sources = {SOURCE_ROOT+name: sha(PROJECT/(SOURCE_ROOT+name)) for name in SOURCE_NAMES}
    compiled = [n for n in SOURCE_NAMES if n.endswith(('.c', '.h')) or n == 'Makefile']
    for name in compiled:
        shutil.copy2(PROJECT/(SOURCE_ROOT+name), module/name)
    shutil.copy2(config, out/'.config')
    compiler = args.cross_compile+'gcc'
    toolchain = dict(path=compiler, sha256=sha(compiler),
                     version=subprocess.check_output([compiler, '--version'], text=True).strip())
    common = ['make', '-C', str(kernel), 'O='+str(out), 'ARCH=arm64',
              'CROSS_COMPILE='+args.cross_compile, 'CC='+compiler, 'HOSTCC='+args.hostcc, '-j'+str(args.jobs)]
    commands = [common+['olddefconfig', 'modules_prepare'],
                common+['M='+str(module), 'KBUILD_EXTRA_SYMBOLS='+str(symvers), 'modules']]
    report = dict(kind='pen-cached-system-heap-compile-only', outcome='building',
                  normal_package_allowed=False, loading_allowed=False, kernel_revision=KERNEL_REVISION,
                  original_config_sha256=sha(config), sources=sources, commands=commands,
                  compiler=toolchain, reference_symvers_sha256=sha(symvers),
                  export_inspection_sha256=sha(args.kernel_exports),
                  hostcc_sha256=sha(args.hostcc), builder_sha256=sha(Path(__file__)))
    print(root, flush=True)
    try:
        with (root/'build.log').open('x') as log:
            for command in commands:
                subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=300)
        actual = module/'pen_system_heap.ko'
        imports = parse_imports(subprocess.check_output(['readelf', '-Ws', str(actual)], text=True))
        missing = sorted(imports-exports['exports'].keys())
        if missing or sha(out/'.config') != CONFIG_SHA:
            raise ValueError('Missing actual exports or changed generated config')
        report.update(run_audit(root, actual, args.baseline, args.kernel_exports))
        if (sources != {name: sha(PROJECT/name) for name in sources} or
                any(sha(module/name) != sources[SOURCE_ROOT+name] for name in compiled) or
                sha(compiler) != toolchain['sha256'] or sha(args.hostcc) != report['hostcc_sha256'] or
                sha(args.kernel_exports) != report['export_inspection_sha256'] or
                sha(symvers) != report['reference_symvers_sha256'] or
                sha(Path(__file__)) != report['builder_sha256']):
            raise ValueError('Allocator sources changed while building')
        report.update(outcome='compiled-not-load-approved', binary_sha256=sha(actual),
                      command_record_sha256=sha(module/'.pen_system_heap.o.cmd'),
                      generated_config_sha256=sha(out/'.config'), missing_exports=missing)
    finally:
        (root/'receipt.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print('receipt_sha256='+sha(root/'receipt.json'))
    print('module_sha256='+sha(root/'module/pen_system_heap.ko'))


if __name__ == '__main__': main()
