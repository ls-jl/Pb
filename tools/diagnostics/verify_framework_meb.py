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
"""Verify pinned ELF symbol facts without copying or executing vendor code."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from elftools.elf.elffile import ELFFile


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('firmware',type=Path)
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[2]
    header=project/'jsapi/src/jsapi_browser/BrowserFrameworkMeb.h'
    digest=hashlib.sha256(args.firmware.read_bytes()).hexdigest()
    assert digest=='2baaeac4c3cd6d6b990a5694431a367d8946d6ce7631a6929e92de5d64f0f4f4','Unknown firmware; do not generate guessed offsets'
    pattern=r'\{"([^"]+)",(0x[0-9a-f]+),(0x[0-9a-f]+),(0x[0-9a-f]+|0),(?:UINT64_C\((0x[0-9a-f]+)\)|0)\}'
    rows=re.findall(pattern,header.read_text());assert len(rows)==38
    with args.firmware.open('rb') as stream:
        elf=ELFFile(stream)
        assert elf['e_machine']=='EM_AARCH64' and elf.elfclass==64 and elf.little_endian
        symbols={symbol.name:symbol for symbol in elf.get_section_by_name('.dynsym').iter_symbols()}
        for name,original,offset,size,expected in rows:
            symbol=symbols[name]
            assert symbol['st_value']==int(offset,16),name
            size=int(size,16)
            if size:
                assert symbol['st_info']['type']=='STT_FUNC' and symbol['st_size']==size,name
                section=elf.get_section(symbol['st_shndx'])
                begin=symbol['st_value']-section['sh_addr']
                data=section.data()[begin:begin+size];assert len(data)==size
                value=0xcbf29ce484222325
                for byte in data:value=((value^byte)*0x100000001b3)&((1<<64)-1)
                assert value==int(expected,16),name
            else:assert symbol['st_info']['type']=='STT_OBJECT',name
    print(json.dumps({'kind':'pinned-meb-framework-symbols','firmware_sha256':digest,
        'header_sha256':hashlib.sha256(header.read_bytes()).hexdigest(),'verified_symbols':len(rows),
        'executes_vendor_code':False,'bundles_vendor_code':False,'hardware_scene_accepted':False},indent=2))


if __name__=='__main__':main()
