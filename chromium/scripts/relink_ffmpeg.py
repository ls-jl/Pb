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
"""Rebuild the pinned FFmpeg objects and relink Pb without a Chromium build tree.

Run inside an authenticated private kit, not on untrusted build instructions.
Only FFmpeg sources may change. Never writes to an installed application or AMR.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

BUILD = 'source/out/dictpen-arm64'
FF = 'source/third_party/ffmpeg/'
LIBRARY = 'obj/third_party/ffmpeg/libffmpeg_internal.a'


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate(root, record, tools, modified):
    require(record['format'] == 'pb-ffmpeg-relink-v1', 'Unknown kit version')
    for name in ('clang', 'llvm-ar', 'ld.lld', 'llvm-strip'):
        require(digest(tools/name) == record['llvm'][name], 'Different LLVM tool: '+name)
    for name, expected in record['files'].items():
        path = root/name
        require(path.resolve() == path and path.is_relative_to(root) and path.is_file(),
                'Missing, non-regular or linked kit input: '+name)
        if not (modified and name.startswith(FF)):
            require(digest(path) == expected, 'Kit input changed: '+name)


def relink(root, tools, output, jobs, modified):
    require(1 <= jobs <= 6, 'Specify 1 to 6 jobs')
    record = json.loads((root/'relink.json').read_bytes())
    validate(root, record, tools, modified)
    return link_verified(root, tools, output, jobs, record, modified=modified)


def link_verified(root, tools, output, jobs, record, *, modified=False, replaced=False):
    """Link a verified staging tree. Replacing other objects never relaxes FFmpeg checks."""
    require(1 <= jobs <= 6, 'Specify 1 to 6 jobs')
    output.mkdir(mode=0o700)
    cwd = root/BUILD
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C', TMPDIR=str(output))
    with tempfile.TemporaryDirectory(dir=root, prefix='rebuild-') as tmp:
        scratch = Path(tmp)
        def compile_one(command):
            member = Path(command[-1]).name
            require(command[-2] == '-o' and member.endswith('.o') and '-MF' in command,
                    'Unexpected compilation action')
            argv = list(command)
            argv[argv.index('-MF')+1] = str(scratch/(member+'.d'))
            argv[-1] = str(scratch/member)
            subprocess.run([tools/'clang', *argv], cwd=cwd, env=env, check=True)
            if not modified:
                require(digest(scratch/member) == record['ffmpeg_objects'][member],
                        'Different FFmpeg object: '+member)
            return member
        with ThreadPoolExecutor(max_workers=jobs) as workers:
            members = list(workers.map(compile_one, record['commands']))
        require(len(members) == len(set(members)) and set(members) == set(record['ffmpeg_objects']),
                'FFmpeg archive membership mismatch')
        library = scratch/'libffmpeg_internal.a'
        subprocess.run([tools/'llvm-ar', '-S', '-r', '-c', '-D', library, *members],
                       cwd=scratch, env=env, check=True)
        text = (root/'response.txt').read_text()
        reference = BUILD+'/'+LIBRARY
        require(text.count(reference) == 1 and text.count('-o pen_browser\n') == 1,
                'Unexpected link layout')
        # lld replay roots absolute paths in the kit. Keep temporary paths relative.
        rsp = scratch/'link.rsp'
        text = text.replace(reference, str(library.relative_to(root)))
        text = text.replace('-o pen_browser\n', '-o '+scratch.name+'/pen_browser\n')
        rsp.write_text(text)
        # Trace archive extraction, not section liveness. Keep these outside
        # the authenticated kit and never change the recorded link inputs.
        with (output/'link-trace.txt').open('xb') as trace:
            subprocess.run([tools/'ld.lld', '@'+str(rsp), '--threads=1', '--trace',
                            '--why-extract='+str(output/'why-extract.tsv'),
                            '--print-archive-stats='+str(output/'archives.tsv')],
                           cwd=root, env=env, check=True, stdout=trace)
        subprocess.run([tools/'llvm-strip', '--strip-all', '-o', output/'pen_browser',
                        scratch/'pen_browser'], cwd=root, env=env, check=True)
        actual = digest(output/'pen_browser')
        match = actual == record['pen_browser_sha256']
        if not modified and not replaced:
            require(match and digest(scratch/'pen_browser') == record['unstripped_sha256'],
                    'Rebuilt executable differs from original')
        return dict(amr_sha256=record['amr_sha256'], objects=len(members),
                    modified_source_allowed=modified, matches_original=match,
                    pen_browser_sha256=actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--llvm-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New directory outside the kit')
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--modified', action='store_true', help='Permit changes under third_party/ffmpeg only')
    args = parser.parse_args()
    root, output = args.kit.resolve(strict=True), args.output.resolve()
    require(not output.is_relative_to(root), 'Keep output outside kit')
    print(json.dumps(relink(root, args.llvm_bin.resolve(strict=True), output, args.jobs, args.modified), indent=2))


if __name__ == '__main__':
    main()
