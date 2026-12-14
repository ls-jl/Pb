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
"""Reproduce a trusted Pb ARM64 link and collect a PRIVATE FFmpeg replacement kit.

Run against a trusted build tree, with no other build running. Never executes the
target or changes the original package. Requires Ninja, Chromium LLVM and Git.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

from relink_ffmpeg import BUILD, FF, LIBRARY, digest, require

RUNTIME = 'assets/browser-runtime/'
BIN = 'third_party/llvm-build/Release+Asserts/bin'
FF_NINJA = 'obj/third_party/ffmpeg/ffmpeg_internal.ninja'
SYSROOT = 'build/linux/debian_bullseye_arm64-sysroot'


def run(cwd, *cmd):
    return subprocess.check_output(cmd, cwd=cwd, text=True).strip()


def inputs(ninja, target, rule):
    prefix = 'build '+target+': '+rule+' '
    rows = [s for s in ninja.splitlines() if s.startswith(prefix)]
    require(len(rows) == 1, 'Missing or ambiguous target: '+target)
    paths = rows[0].removeprefix(prefix).split(' |', 1)[0].split()
    require(paths and all(re.fullmatch(r'obj/[\w./+=-]+\.(?:o|a)', p)
                          and '..' not in p.split('/') for p in paths), 'Unsupported Ninja input')
    return paths


def build_binding(amr, src, out):
    with zipfile.ZipFile(amr) as archive:
        require(len(set(archive.namelist())) == len(archive.infolist()), 'Duplicate AMR members')
        contract = json.loads(archive.read('assets/browser-launch-contract.json'))
        raw = archive.read(RUNTIME+'runtime-manifest.json')
        require(hashlib.sha256(raw).hexdigest() == contract['runtime_manifest_sha256'], 'Runtime mismatch')
        rt = json.loads(raw)
        require(rt['engine'] == 'pen_browser' and rt['engine_build']['primary_relinked'],
                'Missing production link record')
        with archive.open(RUNTIME+'pen_browser') as stream:
            expected = hashlib.file_digest(stream, 'sha256').hexdigest()
    require(digest(out/'pen_browser') == rt['unstripped_content_sha256'] ==
            rt['engine_build']['outputs']['pen_browser'], 'Wrong link output')
    require(digest(out/'build.ninja') == rt['engine_build']['inputs']['build_ninja'], 'Wrong build graph')
    for name, tool in [('clang', 'clang'), ('lld', 'ld.lld')]:
        require(digest(src/BIN/tool) == rt['engine_toolchain'][name+'_sha256'], 'Wrong tool: '+tool)
    require(run(src, 'git', 'rev-parse', 'HEAD') == rt['source']['revision'], 'Wrong Chromium revision')
    binding = dict(format='pb-ffmpeg-relink-v1', amr_sha256=digest(amr), pen_browser_sha256=expected,
                unstripped_sha256=rt['unstripped_content_sha256'], chromium=rt['source']['revision'],
                llvm={tool: digest(src/BIN/tool) for tool in ('clang', 'llvm-ar', 'ld.lld', 'llvm-strip')},
                llvm_package=(src/BIN).parent.joinpath('cr_build_revision').read_text().strip())
    ffmpeg = rt['source'].get('patched_dependencies', {}).get('third_party/ffmpeg')
    if ffmpeg:
        binding['ffmpeg_patch_input'] = ffmpeg
    return binding


def reproduce(src, out, work, record):
    # Ninja's -t commands does not run or modify the target. The response
    # file is not retained by Ninja, so reconstruct only the explicit inputs.
    graph = (out/'obj/pen_browser/pen_browser.ninja').read_text()
    members = inputs(graph, './pen_browser', 'link')
    require(members.count(LIBRARY) == 1, 'Not a single static FFmpeg link')
    ff_objects = inputs((out/FF_NINJA).read_text(), LIBRARY, 'alink')
    commands = run(out, 'ninja', '-t', 'commands', '-s', 'pen_browser', *ff_objects).splitlines()
    link = [cmd for cmd in commands if '@"./pen_browser.rsp"' in cmd]
    require(len(link) == 1, 'Unexpected Chromium link command')
    args = shlex.split(link[0])
    args = args[args.index('--')+1:]
    require((out/args[0]).resolve() == (src/BIN/'clang++').resolve() and
            args[args.index('-o')+1] == './pen_browser', 'Unexpected link driver or output')
    compile_commands = {}
    for line in commands:
        if line == link[0]:
            continue
        cmd = shlex.split(line)
        require((out/cmd[0]).resolve() == (src/BIN/'clang').resolve() and cmd[-2] == '-o' and
                cmd[-1] not in compile_commands and cmd[cmd.index('-c')+1].startswith('../../third_party/ffmpeg/'),
                'Unexpected FFmpeg compile action')
        compile_commands[cmd[-1]] = cmd[1:]
    require(set(compile_commands) == set(ff_objects), 'Incomplete FFmpeg commands')
    record['commands'] = [compile_commands[k] for k in ff_objects]
    record['ffmpeg_objects'] = {Path(k).name: digest(out/k) for k in ff_objects}
    require(len(record['ffmpeg_objects']) == len(ff_objects), 'Duplicate object name')
    rsp = work/'browser.rsp'
    rsp.write_text(' '.join(members))
    args[args.index('@./pen_browser.rsp')] = '@'+str(rsp)
    args[args.index('-o')+1] = str(work/'pen_browser')
    subprocess.run([*args, '-Wl,--reproduce='+str(work/'relink.tar'), '-Wl,--threads=1'],
                   cwd=out, check=True)
    require(digest(work/'pen_browser') == record['unstripped_sha256'], 'Original link did not reproduce')
    subprocess.run([src/BIN/'llvm-strip', '--strip-all', '-o', work/'stripped', work/'pen_browser'], check=True)
    require(digest(work/'stripped') == record['pen_browser_sha256'], 'Link differs from packaged ELF')


def relocate(text, src):
    prefix = str(src).lstrip('/')+'/'
    lines = []
    for line in text.splitlines():
        if line.startswith('-L ') and not line.startswith('-L '+prefix):
            # GN also emits non-existent search paths for unused configurations.
            name = Path(line[3:])
            require(not (src/'out/dictpen-arm64'/name).exists(), 'Untracked library search directory')
            continue
        lines.append(line.replace(prefix, 'source/'))
    relocated = '\n'.join(lines)+'\n'
    require(str(src.parent) not in relocated and '../' not in relocated and
            relocated.count(BUILD+'/'+LIBRARY) == 1, 'Link input not relocatable')
    return relocated


def extract_objects(path, kit, src):
    prefix = 'relink/'+str(src).lstrip('/')+'/'
    with tarfile.open(path, 'r|') as archive:
        for item in archive:
            require(item.isfile() and '..' not in item.name.split('/'), 'Unexpected object file')
            with archive.extractfile(item) as data:
                if item.name in ('relink/version.txt', 'relink/response.txt'):
                    text = data.read().decode()
                    if item.name.endswith('response.txt'):
                        text = relocate(text, src)
                    (kit/Path(item.name).name).write_text(text)
                    continue
                require(item.name.startswith(prefix), 'Unexpected source root')
                name = item.name[len(prefix):]
                require(name.startswith(('out/dictpen-arm64/', SYSROOT+'/', 'third_party/llvm-build/')),
                        'Unexpected linker input: '+name)
                if name == 'out/dictpen-arm64/'+LIBRARY or name.startswith(
                        'out/dictpen-arm64/obj/third_party/ffmpeg/ffmpeg_internal/'):
                    continue
                dest = kit/'source'/name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('xb') as output:
                    shutil.copyfileobj(data, output)


def reviewed_files(ff, patch_input):
    """Export the recorded tree, not arbitrary unstaged changes or a pristine substitute."""
    command = ['git', 'ls-files', '--stage', '-z']
    if patch_input is None:
        return run(ff, *command)
    directory = Path(__file__).resolve().parents[1]/'dependency-patches/ffmpeg'
    names = (directory/'series').read_text().splitlines()
    require(names and all(Path(n).name == n and n.endswith('.patch') for n in names),
            'Invalid FFmpeg patch series')
    expected = dict(revision=run(ff, 'git', 'rev-parse', 'HEAD'),
                    patches=[dict(file=n, sha256=digest(directory/n)) for n in names])
    require(expected == patch_input, 'Wrong FFmpeg patch inputs')
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp)/'index'))
        subprocess.run(['git', 'read-tree', 'HEAD'], cwd=ff, env=env, check=True)
        for name in names:
            subprocess.run(['git', 'apply', '--cached', directory/name], cwd=ff, env=env, check=True)
        return subprocess.check_output(command, cwd=ff, text=True, env=env)


def collect_ffmpeg(src, out, kit, record):
    ff = src/'third_party/ffmpeg'
    revision = run(ff, 'git', 'rev-parse', 'HEAD')
    require("'ffmpeg_revision': '"+revision+"'" in (src/'DEPS').read_text(), 'FFmpeg not pinned by DEPS')
    record['ffmpeg'] = revision
    # Copy all tracked files, not just the subset that was compiled. Do not
    # rely on git-archive export-ignore, or on a checkout being unsparsified.
    files = reviewed_files(ff, record.get('ffmpeg_patch_input')).rstrip('\0').split('\0')
    for item in files:
        head, name = item.split('\t', 1)
        mode, git_hash, stage = head.split()
        require(stage == '0' and mode in ('100644', '100755') and not (ff/name).is_symlink(),
                'Non-file FFmpeg checkout entry')
        data = (ff/name).read_bytes()
        require(hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest() == git_hash,
                'FFmpeg source differs from reviewed tree: '+name)
        target = kit/FF/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(int(mode, 8) & 0o755)
    require(not run(ff, 'git', 'diff-index', '--cached', '--name-only', 'HEAD'), 'Staged FFmpeg edits')
    record['ffmpeg_source_files'] = len(files)
    config = (ff/'chromium/config/Chrome/linux/arm64/config.h').read_text()
    record['config'] = {k: int(re.search(r'^#define CONFIG_'+k+r' ([01])$', config, re.M)[1])
                        for k in ('GPL', 'NONFREE', 'VERSION3')}
    require(not any(record['config'].values()), 'Unexpected FFmpeg configuration')
    # Clang probes crtbegin.o to recognize GCC 10 and enable AArch64 outline
    # atomics. PIE links only crtbeginS.o, so LLD's repro does not include it.
    for name in (SYSROOT+'/usr/lib/gcc/aarch64-linux-gnu/10/crtbegin.o',
                 'build/config/warning_suppression.txt', 'build/config/unsafe_buffers_paths.txt',
                 'third_party/opus/src/COPYING', 'third_party/opus/README.chromium'):
        dest = kit/'source'/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src/name, dest)
    # Re-evaluate the exact compile commands with system headers included.
    def headers(cmd):
        dep = [src/BIN/'clang', '-M', '-MT', 'target', '-Qunused-arguments',
               *(arg for arg in cmd[3:-2] if arg != '-c')]
        require(cmd[:2] == ['-MMD', '-MF'] and cmd[2].endswith('.d'), 'Unexpected depfile flags')
        listing = run(out, *dep).replace('\\\n', ' ')
        return shlex.split(listing.split(':', 1)[1])
    with ThreadPoolExecutor(max_workers=4) as pool:
        deps = {Path(os.path.abspath(out/name)) for row in pool.map(headers, record['commands']) for name in row}
    for dep in sorted(deps):
        relative = dep.relative_to(src)
        if dep.is_relative_to(ff):
            require((kit/'source'/relative).is_file(), 'Untracked FFmpeg build input: '+str(relative))
        elif not dep.is_relative_to((src/BIN).parent/'lib/clang'):
            require(dep.resolve().is_relative_to(src) and str(relative).startswith(
                ('third_party/opus/src/include/', SYSROOT+'/usr/include/')), 'Unexpected include: '+str(relative))
            dest = kit/'source'/relative
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(dep, dest)
    for name in (FF_NINJA, 'args.gn'):
        shutil.copyfile(out/name, kit/Path(name).name)
    shutil.copyfile(Path(__file__).with_name('relink_ffmpeg.py'), kit/'relink_ffmpeg.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--amr', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    src, dest = args.source.resolve(strict=True), args.output.resolve()
    out = src/'out/dictpen-arm64'
    require(not dest.exists() and not dest.is_relative_to(src), 'Use a new directory outside Chromium')
    require(shutil.disk_usage(dest.parent).free > 4*1024**3, 'Provide 4 GiB of scratch space')
    record = build_binding(args.amr, src, out)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.relink-') as tmp:
        work = Path(tmp)
        kit = work/'kit'
        kit.mkdir(mode=0o700)
        reproduce(src, out, work, record)
        extract_objects(work/'relink.tar', kit, src)
        collect_ffmpeg(src, out, kit, record)
        record['files'] = {str(p.relative_to(kit)): digest(p) for p in sorted(kit.rglob('*')) if p.is_file()}
        (kit/'relink.json').write_text(json.dumps(record, sort_keys=True, indent=2)+'\n')
        require(digest(args.amr) == record['amr_sha256'], 'AMR changed')
        kit.rename(dest)
    print(json.dumps(dict(files=len(record['files']), ffmpeg=record['ffmpeg'],
                          browser=record['pen_browser_sha256'], amr=record['amr_sha256'])))


if __name__ == '__main__':
    main()
