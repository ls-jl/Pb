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
"""Check trusted pen_browser FFmpeg inputs after GN, under the engine build lock.

Runs only Ninja inspection and Clang dependency preprocessing. This is not
evidence about existing objects, the resulting binary or distribution rights.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess

from collect_engine_relink import BIN, FF_NINJA, LIBRARY, SYSROOT, inputs, run
from relink_ffmpeg import digest, require

REVIEW = Path(__file__).resolve().parents[1]/'licenses/ffmpeg-inputs.json'
REVIEW_SHA256 = '6029c08ef3cf38729013f5dfa47b0f435c4ced96fb35c417beb94ac9ca2ed82a'
CRC = 'libavutil/aarch64/crc.S'
CONFIG = 'chromium/config/Chrome/linux/arm64/config.h'
OBJECT_DIR = 'obj/third_party/ffmpeg/ffmpeg_internal/'
PREFIX = '../../third_party/ffmpeg/'


def load_review():
    raw = REVIEW.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == REVIEW_SHA256, 'Changed FFmpeg review')
    review = json.loads(raw)
    objects = review['objects']
    files = review['dependencies']
    require(len(files) == 655 and len(objects) == len(set(objects.values())) == 283
            and objects.get('crc.o') == CRC and set(objects.values()) <= files.keys()
            and CONFIG in files, 'Incomplete FFmpeg review')
    return review


def check_files(ff, files):
    for name, expected in files.items():
        path = ff/name
        require(path.is_file() and path.resolve() == path and digest(path) == expected,
                'Missing, linked or changed FFmpeg input: '+name)
    config = (ff/CONFIG).read_text()
    values = {}
    for key in ('GPL', 'NONFREE', 'VERSION3'):
        matches = re.findall(r'^#define CONFIG_'+key+r' (.*)$', config, re.M)
        require(matches == ['0'], 'Expected CONFIG_'+key+'=0')
        values[key] = 0
    return values


def selected_commands(out, review):
    link = inputs((out/'obj/pen_browser/pen_browser.ninja').read_text(), './pen_browser', 'link')
    require([p for p in link if p.startswith('obj/third_party/ffmpeg/')] == [LIBRARY],
            'Expected one FFmpeg archive in pen_browser')
    members = inputs((out/FF_NINJA).read_text(), LIBRARY, 'alink')
    expected = {OBJECT_DIR+k: v for k, v in review['objects'].items()}
    require(len(members) == len(expected) and set(members) == expected.keys(),
            'Changed FFmpeg archive members')
    lines = run(out, 'ninja', '-t', 'commands', '-s', *members).splitlines()
    commands = {}
    for line in lines:
        cmd = shlex.split(line)
        require(cmd and cmd[-1] in expected and cmd[-1] not in commands,
                'Unexpected or duplicate FFmpeg command: '+line[-120:])
        obj = cmd[-1]
        source = expected[obj]
        flags = review['flags']['asm' if source.endswith('.S') else 'cc']
        require(cmd == ['../../'+BIN+'/clang', '-MMD', '-MF', obj+'.d', *flags,
                        '-c', PREFIX+source, '-o', obj], 'Changed FFmpeg command: '+obj)
        commands[obj] = cmd
    require(commands.keys() == expected.keys(), 'Missing FFmpeg command')
    return commands


def dependencies(out, cmd):
    # Same -M recipe as collect_engine_relink.collect_ffmpeg.headers. Only
    # accept the validated action above; drop depfile, -c and object output.
    listing = run(out, cmd[0], '-M', '-MT', 'target', '-Qunused-arguments',
                  *cmd[4:-4], cmd[-3]).replace('\\\n', ' ')
    require(listing.startswith('target: ') and '\n' not in listing,
            'Malformed Clang dependencies for '+cmd[-3])
    names = shlex.split(listing[len('target: '):])
    require(names and names[0] == cmd[-3], 'Missing primary dependency: '+cmd[-3])
    return names


def selected_files(src, out, commands):
    ff = src/'third_party/ffmpeg'
    external = [src/SYSROOT/'usr/include', src/'third_party/opus/src/include',
                (src/BIN).parent/'lib/clang']
    selected = set()
    checked = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(lambda cmd: dependencies(out, cmd), commands.values()):
            # Check before collapsing ".." through any intermediate symlinks.
            for name in row:
                if name in checked:
                    continue
                checked.add(name)
                raw = out/name
                path = Path(os.path.abspath(raw))
                resolved = raw.resolve(strict=True)
                require(resolved.is_file(), 'Not a regular dependency: '+name)
                if path.is_relative_to(ff):
                    require(path == resolved, 'Linked FFmpeg dependency: '+name)
                    selected.add(str(path.relative_to(ff)))
                else:
                    require(any(path.is_relative_to(root) and resolved.is_relative_to(root)
                                for root in external), 'Unexpected include: '+name)
    return selected


def audit(src):
    review = load_review()
    out = src/'out/dictpen-arm64'
    ff = src/'third_party/ffmpeg'
    require(out.resolve(strict=True) == out, 'Unexpected build directory')
    require(run(ff, 'git', 'rev-parse', 'HEAD') == review['ffmpeg'], 'Wrong FFmpeg revision')
    files = review['dependencies']
    config = check_files(ff, files)
    commands = selected_commands(out, review)
    actual = selected_files(src, out, commands)
    require(actual == files.keys(), 'FFmpeg dependency mismatch: missing '
            +str(sorted(files.keys()-actual))+' unexpected '+str(sorted(actual-files.keys())))
    return dict(format='pb-ffmpeg-input-audit-v1', review_sha256=REVIEW_SHA256,
                ffmpeg=review['ffmpeg'], upstream_correction=review['upstream_correction'],
                config=config, compile_members=len(commands), crc_sha256=files[CRC],
                dependencies=files, objects=review['objects'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    src = args.source.resolve(strict=True)
    require(not os.path.lexists(args.output), 'Use a new report path')
    report = audit(src)
    with args.output.open('x') as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(f"Verified {report['compile_members']} FFmpeg commands, "
          f"{len(report['dependencies'])} reviewed FFmpeg inputs")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'FFmpeg input audit failed: {error}') from error
