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
"""Relink one diagnostic seed from a matching read-only Pb ARM64 GN tree.

Use a private build namespace under the normal project build lock. This is
not an engine builder and does not emit a package or a replacement manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def build(out, dest, slots, engine_hash):
    repo = Path(__file__).resolve().parents[2]
    src = out.parents[1]
    if dest.is_relative_to(src) or dest.is_relative_to(repo):
        raise ValueError('separate scratch output required')
    if shutil.disk_usage(out).free < 20 * 1024**3:
        raise ValueError('build disk below 20 GiB reserve')
    if sha(out/'pen_browser') != engine_hash:
        raise ValueError('base executable mismatch')
    if sha(src/'pen_browser/pen_main.cc') != sha(repo/'chromium/embedder/pen_main.cc'):
        raise ValueError('mismatched embedder')
    path = out/'obj/pen_browser/pen_browser.ninja'
    spec = path.read_text()
    def field(key):
        rows = re.findall(r'^ *'+key+r' = (.*)$', spec, re.M)
        if key == 'solibs' and not rows:
            return []
        [line] = rows
        return shlex.split(line.replace('$:', ':'))

    [line] = re.findall(r'^build ./pen_browser: link (.*?) \|', spec, re.M)
    objs = line.split()
    old = 'obj/pen_browser/pen_browser/pen_main.o'
    if objs.count(old) != 1 or any(not (out/p).is_file() for p in objs):
        raise ValueError('incomplete link graph')
    tools = src/'third_party/llvm-build/Release+Asserts/bin'
    flags = sum((field(k) for k in ('defines','include_dirs','cflags','cflags_cc','module_deps')), [])
    flags.append('-fmodule-name='+field('cc_module_name')[0]+'_Private')
    entry = repo/'chromium/tests/renderer_uid_bridge.cc'
    sources = [entry,repo/'chromium/platform/isolation/role-launch.h',
               repo/'chromium/shared/pen-process-identity.h',path,tools/'clang++']
    hashes = {str(p):sha(p) for p in sources}
    dest.mkdir(mode=0o700)
    seed = dest/'pen_seed'
    subprocess.run([tools/'clang++',*flags,f'-DPB_TRIAL_SLOTS={slots}','-DPB_PREWARM_SEED',
                    '-c',entry,'-o',dest/'seed.o'],cwd=out,check=True,timeout=180)
    objs[objs.index(old)] = str(dest/'seed.o')
    args = [*field('ldflags'),'-o',str(seed),'-Wl,--start-group',*objs,
            '-Wl,--end-group',*field('solibs'),*field('libs'),'-Wl,--start-group',
            *field('rlibs'),'-Wl,--end-group']
    rsp = dest/'link.rsp'
    rsp.write_text('\n'.join(shlex.quote(x) for x in args))
    subprocess.run([tools/'clang++','@'+str(rsp)],cwd=out,check=True,timeout=300)
    subprocess.run([tools/'llvm-strip','--strip-unneeded',seed],check=True,timeout=120)
    if hashes != {str(p):sha(p) for p in sources} or sha(out/'pen_browser') != engine_hash:
        raise ValueError('inputs changed')
    (dest/'seed.json').write_text(json.dumps(dict(base=engine_hash,sources=hashes,
        link=sha(rsp),seed=sha(seed),objects=len(objs),slots=slots,diagnostic_only=True),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gn_out',type=Path)
    parser.add_argument('scratch',type=Path)
    parser.add_argument('--slots',type=int,choices=range(2,9),default=2)
    parser.add_argument('--engine-sha256',required=True)
    args=parser.parse_args()
    build(args.gn_out.resolve(),args.scratch.resolve(),args.slots,args.engine_sha256)
