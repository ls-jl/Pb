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
"""Opt-in, exact-file libc attribution; never substitute an SDK libc."""
from pathlib import Path
import shlex

from native_thread_stacks import digest, image_bounds, text_segment

DEVICE_LIBC='/usr/lib/libc.so.6'


def verify_libc(path):
    path=Path(path)
    assert path.is_file() and not path.is_symlink(),'Explicit regular stock libc required'
    segment=text_segment(path)
    assert 0<segment[1]-segment[0]<=64*1024*1024
    return dict(sha256=digest(path),code_segment=list(segment),device_path=DEVICE_LIBC)


def mapped_libc(shell,pid,snapshot,image):
    bias,begin,end=image_bounds(snapshot,DEVICE_LIBC,image['code_segment'])
    row=next(row for row in snapshot['mappings'] if
        bytes.fromhex(row['path_hex']).decode('utf-8','surrogateescape')==DEVICE_LIBC and
        int(row['start'],16)<=begin<end<=int(row['end'],16))
    mapping='/proc/'+str(int(pid))+'/map_files/'+format(int(row['start'],16),'x')+'-'+format(int(row['end'],16),'x')
    path_sha=shell('sha256sum '+shlex.quote(DEVICE_LIBC)).split()[0]
    mapped_sha=shell('sha256sum '+shlex.quote(mapping)).split()[0]
    assert path_sha==mapped_sha==image['sha256'],'Stock path or mapped inode differs from explicit local libc'
    return dict(load_bias=bias,code_begin=begin,code_end=end,mapped_file=mapping,
        path_sha256=path_sha,mapped_file_sha256=mapped_sha)


def exported_functions(path):
    # Lazy dependency: ordinary engine-only diagnostics need no ELF package.
    from elftools.elf.elffile import ELFFile
    segment=text_segment(path);rows=set()
    with Path(path).open('rb') as stream:
        elf=ELFFile(stream);symbols=elf.get_section_by_name('.dynsym')
        assert symbols is not None,'No dynamic symbol table; do not guess functions'
        for symbol in symbols.iter_symbols():
            index=symbol['st_shndx'];size=symbol['st_size'];begin=symbol['st_value']
            if symbol['st_info']['type']!='STT_FUNC' or not isinstance(index,int) or not size:continue
            section=elf.get_section(index)
            if not section['sh_flags']&4:continue
            assert size>0 and segment[0]<=begin<begin+size<=segment[1]
            assert section['sh_addr']<=begin<begin+size<=section['sh_addr']+section['sh_size']
            assert symbol.name and len(symbol.name)<=1024
            rows.add((begin,begin+size,symbol.name))
    return sorted(rows)


def bounded_names(addresses,rows):
    assert all(type(a) is int and type(b) is int and 0<=a<b and isinstance(name,str) and name for a,b,name in rows)
    output={}
    for pc in sorted(set(addresses)):
        names=sorted({name for begin,end,name in rows if begin<=pc<end})
        output[pc]='libc:'+' / '.join(names) if names else '[unresolved libc text]'
    return output
