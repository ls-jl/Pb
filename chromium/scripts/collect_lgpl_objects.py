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
"""Collect a *private* native object replay overlay for a matching FFmpeg kit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess
import tempfile

from collect_engine_relink import BIN, SYSROOT, build_binding
from relink_ffmpeg import BUILD, digest, require

GROUPS = ('blink', 'speech-dispatcher', 'wayland-protocols')
PREFIXES = tuple('obj/third_party/' + name + '/' for name in GROUPS) + ('obj/v8/libm/',)
MODULE = 'obj/build/modules/system/module.pcm'
MAP = 'gen/build/modules/module.modulemap'


def dependencies(path, outputs):
    """Ninja v4 deps log: node slots, followed by last-wins dependency records.

    Read once instead of printing millions of duplicate path names via -t deps.
    Reject unknown layouts, invalid IDs and missing compile records.
    """
    names = []
    latest = {}
    with path.open('rb') as f:
        require(f.read(16) == b'# ninjadeps\n\x04\0\0\0', 'Expected Ninja deps v4')
        while header := f.read(4):
            require(len(header) == 4, 'Short deps record')
            flags, = struct.unpack('<I', header)
            size = flags & 0x7fffffff
            require(0 < size <= 1 << 20 and not size % 4, 'Bad deps record length')
            raw = f.read(size)
            require(len(raw) == size, 'Truncated deps log')
            if flags & 0x80000000:
                idx, = struct.unpack_from('<I', raw)
                require(size >= 12 and idx < len(names), 'Invalid deps target')
                if names[idx] in outputs:
                    latest[names[idx]] = raw[12:]
            else:
                check, = struct.unpack_from('<I', raw, size-4)
                require(check == len(names) ^ 0xffffffff, 'Invalid deps node')
                names.append(raw[:-4].rstrip(b'\0').decode())
    require(latest.keys() == outputs, 'Incomplete dependency graph')
    ids = set()
    for raw in latest.values():
        ids.update(struct.unpack('<%dI' % (len(raw)//4), raw))
    require(ids and max(ids) < len(names), 'Bad dependency index')
    return {names[i] for i in ids}


def actions(out, targets):
    # Retain exact flags once per GN configuration, never a shell command.
    groups, by_text, compile = [], {}, {}
    cmd = ['ninja', '-t', 'commands', '-s', *sorted(targets)]
    for line in subprocess.check_output(cmd, cwd=out, text=True).splitlines():
        before, sep, tail = line.rpartition(' -c ')
        require(sep and before.count(' -MF ') == 1, 'Unknown compile rule')
        src, dest = tail.split(' -o ')
        head, args = before.split(' -MF ')
        tool, mode = head.split()
        dep, flags = args.split(' ', 1)
        require(tool in ('../../'+BIN+'/clang', '../../'+BIN+'/clang++')
                and mode == ('-MD' if dest == MODULE else '-MMD')
                and dest in targets and dest not in compile and dep == dest+'.d'
                and src.endswith(('.c', '.cc', '.modulemap')), 'Wrong compiler or target: '+dest)
        if flags not in by_text:
            by_text[flags] = len(groups)
            groups.append(shlex.split(flags))
        compile[dest] = [Path(tool).name, by_text[flags], src]
    require(compile.keys() == targets and compile[MODULE][2] == MAP, 'Missing compile action')
    return groups, compile


def collect(src, kit, amr, root):
    out = src/'out/dictpen-arm64'
    base = json.loads((kit/'relink.json').read_bytes())
    for key, value in build_binding(amr, src, out).items():
        require(base[key] == value, 'Different engine or tools: '+key)
    obj = {k.removeprefix(BUILD+'/'): v for k, v in base['files'].items()
           if k.startswith(BUILD+'/') and k.endswith('.o') and k.removeprefix(BUILD+'/').startswith(PREFIXES)}
    require(all(any(k.startswith(prefix) for k in obj) for prefix in PREFIXES),
            'Missing native component')
    for name, expected in obj.items():
        require(digest(out/name) == expected, 'Wrong object: '+name)
    targets = set(obj) | {MODULE}
    flags, compile = actions(out, targets)
    paths = dependencies(out/'.ninja_deps', targets)
    paths.update(c[2] for c in compile.values())
    paths.update('../../'+str(p.relative_to(src)) for p in (src/'v8/third_party/glibc').rglob('*')
                 if p.is_file())
    # -MMD excludes system includes. Supply the target headers and module
    # definitions, but never a host toolchain, precompiled module or secret.
    for name in (SYSROOT+'/usr/include', 'third_party/libc++/src/include',
                 'third_party/libc++abi/src/include', 'buildtools/third_party/libc++'):
        paths.update('../../'+str(p.relative_to(src)) for p in (src/name).rglob('*')
                     if p.is_file() and '.git' not in p.parts)
    for name in ('glib-2.0', 'dbus-1.0'):
        inc = src/SYSROOT/'usr/lib/aarch64-linux-gnu'/name/'include'
        paths.update('../../'+str(p.relative_to(src)) for p in inc.rglob('*.h'))
    paths.add('../../build/modules/unified/generate_system_modulemap.py')
    hashes = {}
    for name in sorted(paths):
        path = Path(os.path.abspath(out/name))
        require(path.is_relative_to(src) and path.resolve().is_relative_to(src),
                'Dependency outside checkout: '+name)
        rel = str(path.relative_to(src))
        if rel.startswith('third_party/llvm-build/'):
            require('/lib/clang/23/include/' in rel, 'Unexpected host dependency')
            continue
        require(path.is_file() and (not path.stat().st_mode & 0o111 or
                path.suffix in ('.py', '.h', '.inc', '.in')), 'Not a source: '+rel)
        if rel.startswith('out/'):
            require(rel.startswith('out/dictpen-arm64/gen/'), 'Unexpected build input: '+rel)
        data = path.read_bytes()
        require(b'\x00' not in data and b'-----BEGIN PRIVATE KEY' not in data and
                not data.startswith(b'\x7fELF'), 'Unexpected binary input: '+rel)
        key = 'source/'+rel
        sha = hashlib.sha256(data).hexdigest()
        if key in base['files']:
            require(base['files'][key] == sha, 'Conflicting header: '+name)
            continue
        target = root/key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        hashes[key] = sha
    for module in ('relink_lgpl.py', 'relink_ffmpeg.py'):
        shutil.copyfile(Path(__file__).with_name(module), root/module)
        hashes[module] = digest(root/module)
    resource = src/Path(BIN).parent/'lib/clang/23/include'
    headers = {str(p.relative_to(resource)): digest(p) for p in resource.rglob('*') if p.is_file()}
    require('arm_acle.h' in headers, 'Missing LLVM resource headers')
    record = dict(schema='pb-native-replacement-v2', amr_sha256=base['amr_sha256'], clang_headers=headers,
                  kit_manifest_sha256=digest(kit/'relink.json'), files=hashes, flags=flags,
                  compile=compile, module=MODULE, objects=obj, full_rebuild_verified=False)
    (root/'objects.json').write_text(json.dumps(record, sort_keys=True, indent=2)+'\n')
    print(json.dumps(dict(objects=len(obj), groups=len(flags), files=len(hashes),
                          manifest_sha256=digest(root/'objects.json'))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'kit', 'amr', 'output'):
        parser.add_argument('--'+key, type=Path, required=True)
    args = parser.parse_args()
    src = args.source.resolve(strict=True)
    dest = args.output.absolute()
    require(not dest.exists() and dest == dest.resolve() and not dest.is_relative_to(src),
            'Use a fresh directory outside Chromium')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        result = Path(tmp)/'overlay'
        result.mkdir(mode=0o700)
        collect(src, args.kit, args.amr, result)
        result.rename(dest)
