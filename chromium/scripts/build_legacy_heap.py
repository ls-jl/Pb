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
"""Compile only the external 4.19 heap from a verified, already patched checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from build_system_heap import PROJECT, run_audit, sha
import legacy_heap_inputs as heap
from inspect_stock_kernel_exports import parse_imports

PATCH = 'd26d32ba0c28e9d5233d175eed0268113b871c665142c20f495abb5241fb2e38'
HEADER = '42392fc99240e25cc95922d588738d126ff0175dc1cb2bca9c870ca59425ca73'
EXPORTS = '8cc9cee7aa21b4e3b410cc816a095a402e1313a744c9183ddaf6a63a8c50677d'
LICENSE_PATHS = ('COPYING', 'LICENSES/preferred/GPL-2.0', 'LICENSES/exceptions/Linux-syscall-note')


def verify_snapshot(snapshot, kernel):
    """Stream the pinned archive instead of writing a second kernel tree."""
    heap.require(sha(snapshot) == heap.KERNEL['snapshot_sha256'], 'wrong source snapshot')
    prefix = 'kernel-' + heap.KERNEL['revision']
    expected = set()
    with tarfile.open(snapshot, 'r|gz') as archive:
        for item in archive:
            rel = Path(item.name).relative_to(prefix)
            if item.isdir():
                continue
            path = kernel/rel
            expected.add(rel)
            if item.issym():
                heap.require(path.is_symlink() and str(path.readlink()) == str(Path(item.linkname)),
                             'kernel symlink changed: ' + item.name)
                continue
            heap.require(item.isfile() and path.is_file() and not path.is_symlink(), item.name)
            with archive.extractfile(item) as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if rel == Path('include/linux/dma-buf.h'):
                # GNU patch can retain the unmodified header after an offset match.
                backup = path.with_suffix('.h.orig')
                if backup.exists():
                    heap.require(sha(heap.regular(backup)) == digest, 'unexpected patch backup')
                    expected.add(backup.relative_to(kernel))
                digest = HEADER
            heap.require(sha(path) == digest, 'changed kernel file: ' + item.name)
    actual = {path.relative_to(kernel) for path in kernel.rglob('*')
              if path.is_symlink() or not path.is_dir()}
    heap.require(actual == expected, 'unexpected files in patched source tree')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('kernel', 'snapshot', 'config', 'kernel-exports', 'baseline', 'build-root'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--cross-compile', required=True)
    parser.add_argument('--hostcc', default='/usr/bin/x86_64-linux-gnu-gcc-12')
    parser.add_argument('--jobs', type=int, choices=range(1, 7), default=2)
    args = parser.parse_args()
    kernel = args.kernel.resolve(strict=True)
    config, snapshot, exports = map(heap.regular, (args.config, args.snapshot, args.kernel_exports))
    sources = {heap.SOURCE_ROOT+n: sha(PROJECT/(heap.SOURCE_ROOT+n)) for n in heap.SOURCE_NAMES}
    heap.require(sources[heap.SOURCE_ROOT+'legacy419/source-abi.patch'] == PATCH, 'ABI patch mismatch')
    heap.require(sha(config) == heap.CONFIG_SHA and sha(exports) == EXPORTS, 'wrong config/exports')
    verify_snapshot(snapshot, kernel)
    compiler = Path(args.cross_compile+'gcc')
    version = subprocess.check_output([compiler, '--version'], text=True).strip()
    heap.require('Buildroot 2018.08.1-00003-g576b333' in version and '7.3.0' in version, 'compiler')
    tool = dict(path=str(compiler), version=version, sha256=sha(compiler),
                real_sha256=sha(str(compiler)+'.br_real'))
    args.build_root.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix='heap419-', dir=args.build_root.resolve()))
    out, module = root/'kernel-out', root/'module'
    out.mkdir()
    module.mkdir()
    print(root, flush=True)
    shutil.copyfile(config, root/'reference.config')
    shutil.copyfile(config, out/'.config')
    for name in LICENSE_PATHS:
        source = heap.regular(kernel/name)
        heap.require(sha(source) == heap.LICENSES[source.name], 'license mismatch: ' + name)
        shutil.copyfile(source, root/source.name)
    inputs = {}
    for name in heap.COMPILED_NAMES:
        dst = (module if name.startswith('legacy419/') else root)/Path(name).name
        shutil.copyfile(PROJECT/(heap.SOURCE_ROOT+name), dst)
        inputs[dst] = sources[heap.SOURCE_ROOT+name]
    common = ['make', '-C', str(kernel), 'O='+str(out), 'ARCH=arm64',
              'CROSS_COMPILE='+args.cross_compile, 'HOSTCC='+args.hostcc, '-j'+str(args.jobs)]
    commands = [common+['olddefconfig', 'modules_prepare'], common+['M='+str(module), 'modules']]
    builder = Path(__file__)
    report = dict(kind='cherry-legacy419-cached-heap-development', outcome='building',
                  source_revision=heap.KERNEL['revision'], source_archive_sha256=sha(snapshot),
                  source_url=heap.KERNEL['repository'], source_patch_sha256=PATCH,
                  preferred_source_inventory=sources, commands=commands, compiler=tool,
                  builder_sha256=sha(builder), common_builder_sha256=sha(builder.with_name('build_system_heap.py')),
                  hostcc_sha256=sha(args.hostcc), export_inspection_sha256=sha(exports),
                  reference_config_sha256=sha(config), normal_package_enabled=False,
                  automatic_loading_enabled=False, loading_allowed=False, no_kernel_image_built=True,
                  firmware_written=False, module_metadata_rewritten=False)
    with (root/'build.log').open('x') as log:
        for command in commands:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=300)
    actual = module/'pen_system_heap419.ko'
    imports = parse_imports(subprocess.check_output(['readelf', '-Ws', str(actual)], text=True))
    missing = sorted(imports - json.loads(exports.read_bytes())['exports'].keys())
    heap.require(not missing and sha(out/'.config') == heap.CONFIG_SHA, 'changed config or imports')
    report.update(run_audit(root, actual, args.baseline, exports))
    heap.require(all(sha(PROJECT/n) == digest for n, digest in sources.items()) and
                 all(sha(path) == digest for path, digest in inputs.items()) and
                 sha(builder) == report['builder_sha256'] and
                 sha(builder.with_name('build_system_heap.py')) == report['common_builder_sha256'] and
                 sha(compiler) == tool['sha256'] and sha(str(compiler)+'.br_real') == tool['real_sha256'] and
                 sha(args.hostcc) == report['hostcc_sha256'] and sha(exports) == EXPORTS and
                 sha(root/'reference.config') == heap.CONFIG_SHA and
                 sha(kernel/'include/linux/dma-buf.h') == HEADER, 'changed compile inputs')
    for name in ('.config', 'include/generated/autoconf.h', 'include/generated/utsrelease.h'):
        inputs[out/name] = sha(out/name)
    for name in ('dma-buf.h', 'module.h', 'device.h', 'dma-mapping.h', 'miscdevice.h'):
        path = kernel/'include/linux'/name
        inputs[path] = sha(path)
    record = module/'.pen_system_heap419.o.cmd'
    report.update(outcome='compiled-not-load-approved', module_sha256=sha(actual),
                  generated_config_sha256=sha(out/'.config'), missing_exports=missing,
                  source_input_sha256={str(k): v for k, v in inputs.items()},
                  command_record=record.read_text(), command_record_sha256=sha(record))
    with (root/'receipt.json').open('x') as output:
        json.dump(report, output, indent=2, sort_keys=True)
        output.write('\n')
    print('receipt_sha256='+sha(root/'receipt.json'))
    print('module_sha256='+sha(actual))


if __name__ == '__main__':
    main()
