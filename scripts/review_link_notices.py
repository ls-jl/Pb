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
"""Generate a review candidate from an authenticated object map, never during packaging."""
import argparse
import json
from pathlib import Path
import re
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT/'chromium'))
from linked_notices import REVIEW, graph_ids, identity, notice_texts, sha


def generate(base, src):
    raw = (base/'objects.json').read_bytes()
    if sha(raw) != 'ce80fef4693b580b47e69eb547c7ff1547880fea6249dcf7d3f92e7b8c954b74':
        raise ValueError('Review the new link map first')
    record = json.loads(raw)
    original = base.parent/'portable/original-notices'
    pins = {p.relative_to(original).as_posix(): sha(p.read_bytes())
            for p in original.rglob('*') if p.is_file()}
    if record['unresolved'] or set(pins) != {p for c in record['components'] for p in c['files']}:
        raise ValueError('Incomplete original notice catalog')
    review = dict(chromium=record['chromium'], reviewed_objects=sha(raw),
                  groups=graph_ids(record['rows']), gn_components=identity(record['components']),
                  gn_files=identity(pins), inputs=[], notices={})
    upstream = 'https://chromium.googlesource.com/chromium/src/+/'+record['chromium']+'/'
    def add(group, name, path, *, header=False, license='Upstream notices', url=None):
        key = dict(name=name, license=license, url=url or upstream)
        if review['notices'].setdefault(group, key) != key:
            raise ValueError('Inconsistent group: '+group)
        data = ((REVIEW.parent if path.startswith('external/') else src)/path).read_bytes()
        if record['original_notices'].get(path, sha(data)) != sha(data):
            raise ValueError('Review source changed: '+path)
        item = dict(path=path, group=group, sha256=sha(data))
        if header:
            block = re.match(rb'(?:\s*(?://[^\n]*\n|/\*.*?\*/))+', data, re.S)
            if not block or b'copyright' not in block[0].lower():
                raise ValueError('Review comment boundary: '+path)
            item['header_bytes'] = block.end()
        review['inputs'].append(item)

    for path in sorted(record['original_notices']):
        leaf = Path(path).name
        if leaf == 'Cargo.toml' or leaf.startswith('README'):
            continue
        header = path.endswith(('.cc','.cpp','.c','.h'))
        if path.startswith('third_party/rust-toolchain/'):
            group, title = 'rust-std', 'Rust standard library · dependencies'
        elif path.startswith('third_party/rust/'):
            group, title = 'rust-crates', 'Rust crates · Chromium'
        elif path.startswith('third_party/libdrm/'):
            group, title = 'libdrm', 'libdrm · xf86drm'
        elif path.startswith('third_party/blink/'):
            group, title = 'blink', 'Blink · Mozilla & WebKit file notices'
        elif path.startswith(('net/', 'url/', 'base/')):
            group, title = 'mozilla', 'Mozilla · NSPR, URL, HTTP, cookies, certificates'
        elif path.startswith('v8/third_party/glibc/'):
            group, title = 'v8-libm', 'V8 · glibc libm'
        elif path.startswith('v8/'):
            group, title = 'v8', 'V8 · Strongtalk, fdlibm, SipHash'
        else:
            group = path.split('/')[1]
            title = {'skia':'Skia', 'libc++':'LLVM libc++', 'libc++abi':'LLVM libc++abi',
                     'webrtc':'WebRTC · Ooura, FFT, G.711, G.722, SPL',
                     'webrtc_overrides':'WebRTC overrides', 'angle':'ANGLE · Volk, xxHash',
                     'boringssl':'BoringSSL · Fiat', 'libaom':'libaom · fastfeat, vector',
                     'tflite':'TensorFlow Lite · XLA', 'protobuf':'Protobuf · utf8_range'}[group]
        add(group,title,path,header=header)
    for name in ('branred.c','s_sin.c','sincostab.c'):
        add('v8-libm', 'V8 · glibc libm', 'v8/third_party/glibc/src/sysdeps/ieee754/dbl-64/'+name,header=True)
    for file in ('COPYRIGHT','LICENSE-APACHE','LICENSE-MIT'):
        add('rust','Rust 1.96.0', 'external/rust-'+file.removeprefix('LICENSE-').lower()+'.txt',
            url='https://github.com/rust-lang/rust/tree/4c4205163abcbd08948b3efab796c543ba1ea687')
    for name in ('gcc-10','glibc','libffi'):
        add('debian-'+name,'Debian · '+name,'external/'+name+'.txt',url='https://sources.debian.org/src/'+name+'/')
    add('gcc-exception','GCC Runtime Library Exception','external/GCC-COPYING.RUNTIME')
    add('lgpl-2','GNU Library General Public License 2.0','external/COPYING.LIB-2.0')
    add('ffmpeg','FFmpeg · LGPL 2.1','third_party/ffmpeg/COPYING.LGPLv2.1')
    add('dav1d','dav1d · AOMedia Patent License','third_party/dav1d/libdav1d/doc/PATENTS')
    add('opus','Opus · IETF patent disclosures','third_party/opus/src/LICENSE_PLEASE_READ.txt')
    add('libunwind','LLVM libunwind · Rust','third_party/rust-toolchain/lib/rustlib/src/rust/src/llvm-project/libunwind/LICENSE.TXT')
    for group, data in notice_texts(src,review).items():
        review['notices'][group]['sha256'] = sha(data)
    return review


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(json.dumps(generate(args.inventory,args.source.resolve()), indent=2,ensure_ascii=False,sort_keys=True))
