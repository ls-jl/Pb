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
"""Rebuild selected native Chromium objects from trusted private kits and relink.

Authenticate both archives BEFORE execution. Use an empty work area with 4 GiB
free. This does not run the target, install a package or modify either kit.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import relink_ffmpeg as ff

PREFIXES = ('third_party/blink/', 'third_party/wayland-protocols/', 'third_party/speech-dispatcher/')
EDITABLE = tuple(root+p for root in ('source/', ff.BUILD+'/gen/') for p in PREFIXES) + (
    ff.BUILD+'/gen/library_loaders/libspeechd.',)
MODULE = 'obj/build/modules/system/module.pcm'


def member(root, name):
    path = root/name
    ff.require(not Path(name).is_absolute() and Path(name).as_posix() == name and
               '..' not in Path(name).parts and path.resolve() == path and path.is_file(),
               'Expected regular kit member: '+name)
    return path


def stage(root, package, overlay, modified, tools):
    extra = json.loads(member(overlay, 'objects.json').read_bytes())
    v2 = extra['schema'] == 'pb-native-replacement-v2'
    prefixes = PREFIXES + ('v8/libm/',) if v2 else PREFIXES
    editable = EDITABLE + ('source/v8/third_party/glibc/src/',) if v2 else EDITABLE
    ff.require((v2 or extra['schema'] == 'pb-native-replacement-v1') and extra['module'] == MODULE and
               extra['kit_manifest_sha256'] == ff.digest(member(package, 'relink.json')),
               'Different FFmpeg kit')
    base = json.loads((package/'relink.json').read_bytes())
    ff.require(base['amr_sha256'] == extra['amr_sha256'] and base['format'] == 'pb-ffmpeg-relink-v1',
               'Wrong AMR')
    expected = {name.removeprefix(ff.BUILD+'/'): sha for name, sha in base['files'].items()
                if name.startswith(ff.BUILD+'/obj/') and name.endswith('.o')
                and name.removeprefix(ff.BUILD+'/obj/').startswith(prefixes)}
    if v2:
        ff.require(any(k.startswith('obj/v8/libm/') for k in expected), 'Missing V8 libm')
    ff.require(expected and expected == extra['objects'] and
               extra['compile'].keys() == set(expected) | {MODULE}, 'Wrong native object inventory')
    changed = []
    for origin, entries in ((package, base['files']), (overlay, extra['files'])):
        for name, sha in entries.items():
            src = member(origin, name)
            if origin == overlay and not name.startswith('source/'):
                ff.require(ff.digest(src) == sha, 'Changed replay tool')
                continue
            target = root/name
            ff.require(not target.exists(), 'Duplicate input: '+name)
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, target)
            if ff.digest(target) != sha:
                ff.require(modified and origin == overlay and name.startswith(editable),
                           'Input changed: '+name)
                changed.append(name)
    ff.validate(root, base, tools, False)
    return base, extra, changed


def run(args):
    overlay = args.overlay.resolve(strict=True)
    package = args.kit.resolve(strict=True)
    output = args.output.absolute()
    ff.require(1 <= args.jobs <= 6 and not output.exists() and output.resolve() == output and
               not any(output.is_relative_to(p) for p in (package, overlay)), 'Bad output or job count')
    ff.require(shutil.disk_usage(output.parent).free >= 4*1024**3, 'Need 4 GiB of scratch space')
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        root = Path(temporary)
        tools = args.llvm_bin.resolve(strict=True)
        base, extra, changed = stage(root, package, overlay, args.modified, tools)
        ff.require(ff.digest(tools/'clang++') == base['llvm']['clang'], 'Wrong C++ compiler')
        # GN's module map references Clang headers by checkout-relative paths.
        # Preserve the identity of these files with Clang's builtin includes.
        resource = tools.parent/'lib/clang/23/include'
        headers = {str(p.relative_to(resource)): ff.digest(p) for p in resource.rglob('*') if p.is_file()}
        ff.require(headers == extra['clang_headers'] and 'arm_acle.h' in headers, 'Different Clang headers')
        mount = root/'source/third_party/llvm-build/Release+Asserts/lib/clang/23/include'
        mount.parent.mkdir(parents=True, exist_ok=True)
        mount.symlink_to(resource, target_is_directory=True)
        targets = sorted(extra['objects']) if args.all else args.object
        ff.require(targets and len(set(targets)) == len(targets) and
                   set(targets) <= extra['objects'].keys(), 'Specify distinct kit object paths')
        cwd = root/ff.BUILD
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C', TMPDIR=temporary)

        def compile_one(name):
            cc, group, src = extra['compile'][name]
            ff.require(cc in ('clang', 'clang++') and (cwd/src).resolve().is_relative_to(root/'source')
                       and (cwd/src).is_file(), 'Missing translation unit: '+src)
            path = cwd/name
            path.parent.mkdir(parents=True, exist_ok=True)
            # Clang is invoked directly, not through a shell. Discard original
            # objects only inside the new scratch tree before compiling.
            if name != MODULE:
                path.unlink()
            subprocess.run([tools/cc, *extra['flags'][group], '-c', src, '-o', name],
                           cwd=cwd, env=env, check=True)
            if name != MODULE:
                match = ff.digest(path) == extra['objects'][name]
                ff.require(match or changed, 'Native object did not reproduce: '+name)
                return match

        if any(extra['compile'][k][0] == 'clang++' for k in targets):
            compile_one(MODULE)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            matched = list(pool.map(compile_one, targets))
        # The original thin archives reference the refreshed member paths.
        report = ff.link_verified(root, tools, output, args.jobs, base, replaced=not all(matched))
        report.update(native_objects=len(targets), native_matched=sum(matched),
                      selected=targets if not args.all else 'all', changed_sources=changed)
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', type=Path, required=True, help='Extracted ffmpeg-kit')
    parser.add_argument('--overlay', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--llvm-bin', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--output', type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--object', action='append', help='Exact object key from objects.json (repeatable)')
    group.add_argument('--all', action='store_true', help='Slow; rebuild every listed C and C++ object')
    parser.add_argument('--modified', action='store_true', help='Allow edits to the component source files only')
    print(json.dumps(run(parser.parse_args()), indent=2))
