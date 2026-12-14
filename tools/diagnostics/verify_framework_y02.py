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
"""Read-only proof for the pinned Y02/Orange ABI; never execute vendor code."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from elftools.elf.elffile import ELFFile

ORANGE_SHA='2baaeac4c3cd6d6b990a5694431a367d8946d6ce7631a6929e92de5d64f0f4f4'
Y02_SHA='91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58'
CHANGES={
    '_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE':(0x248,),
    '_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE':(0xf4,0x1d4,0x240,0x2b8),
    '_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE':(0xd8,0x168,0x260,0x2a0,0x344,0x374,0x388,0x3f4,0x448),
    '_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE':(0x98,0x10c,0x1b4,0x228,0x260,0x2d0,0x35c,0x370,0x398,0x464,0x498),
}


def code_hash(raw):
    value=0xcbf29ce484222325
    for byte in raw:value=((value^byte)*0x100000001b3)&((1<<64)-1)
    return value


class Image:
    def __init__(self,path,expected):
        assert path.is_file() and not path.is_symlink(),'Explicit regular firmware ELF required'
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==expected,'Unpinned firmware; do not infer an ABI'
        elf=ELFFile(io.BytesIO(raw))
        assert elf.elfclass==64 and elf.little_endian and elf['e_machine']=='EM_AARCH64' and elf['e_type']=='ET_DYN'
        self.symbols={s.name:s for s in elf.get_section_by_name('.dynsym').iter_symbols()}
        self.sections=[(s['sh_addr'],s['sh_flags'],s.data()) for s in elf.iter_sections() if s['sh_type']!='SHT_NOBITS']

    def read(self,address,size,readonly=False):
        for base,flags,raw in self.sections:
            if base<=address and address+size<=base+len(raw):
                if readonly:assert flags&2 and not flags&5,'Constant must be allocated, non-writable and non-executable'
                return raw[address-base:address-base+size]
        raise AssertionError('Address outside ELF sections')


def verify_changes(old,new,address,read_old,read_new,expected):
    assert len(old)==len(new) and len(old)%4==0
    offsets=tuple(i for i in range(0,len(old),4) if old[i:i+4]!=new[i:i+4])
    assert offsets==expected,'Changes outside the audited string-address sites'
    result=[]
    for offset in offsets:
        a,b=(int.from_bytes(raw[offset:offset+4],'little') for raw in (old,new))
        # Only ADD Xn,Xn,#imm12 changes; no branch, shift, register or opcode
        # differences are allowed. Runtime still checks whole function hashes.
        assert a&0xffc00000==0x91000000 and a&0xffc003ff==b&0xffc003ff
        register=a&31
        assert (a>>5)&31==register
        immediate=((a>>10)&4095,(b>>10)&4095)
        assert immediate[1]-immediate[0]==16
        bases=[]
        for back in (4,8,12):
            position=offset-back
            if position<0:continue
            word=int.from_bytes(old[position:position+4],'little')
            if word&0x9f00001f==0x90000000|register:
                delta=(((word>>5)&0x7ffff)<<2)|((word>>29)&3)
                if delta&(1<<20):delta-=1<<21
                bases.append(((address+position)&~4095)+(delta<<12))
        assert bases==[0x889000],'Unexpected ADRP base'
        strings=[read(bases[0]+imm,512,True).split(b'\0',1)[0]
            for read,imm in zip((read_old,read_new),immediate)]
        assert strings[0] and len(strings[0])<511 and strings[0]==strings[1],'Changed string content'
        result.append(dict(relative=offset,constant_sha256=hashlib.sha256(strings[0]).hexdigest(),bytes=len(strings[0])))
    return result


def metadata(path,count):
    pattern=r'\{"([^"]+)",(0x[0-9a-f]+),(0x[0-9a-f]+),(0x[0-9a-f]+|0),(?:UINT64_C\((0x[0-9a-f]+)\)|0)\}'
    entries=re.findall(pattern,path.read_text())
    rows={name:tuple(int(n,16) if n else 0 for n in values) for name,*values in entries}
    assert len(entries)==len(rows)==count,'Unexpected or duplicate firmware metadata inventory'
    return rows


def verify(orange,y02):
    root=Path(__file__).resolve().parents[2]
    header=root/'jsapi/src/jsapi_browser/BrowserFrameworkMeb.h'
    candidate_header=root/'jsapi/src/jsapi_browser/BrowserFrameworkY02.h'
    original=metadata(header,38);overrides=metadata(candidate_header,4)
    assert overrides.keys()==CHANGES.keys()
    images=Image(orange,ORANGE_SHA),Image(y02,Y02_SHA)
    functions=[]
    for name,row in original.items():
        other=overrides.get(name,row)
        assert row[:3]==other[:3]
        bodies=[]
        for image,entry in zip(images,(row,other)):
            symbol=image.symbols[name]
            assert symbol['st_value']==entry[1]
            if entry[2]:
                assert symbol['st_info']['type']=='STT_FUNC' and symbol['st_size']==entry[2]
                raw=image.read(entry[1],entry[2]);assert code_hash(raw)==entry[3]
                bodies.append(raw)
            else:assert symbol['st_info']['type']=='STT_OBJECT'
        if not bodies:continue
        if name in overrides:
            changes=verify_changes(*bodies,row[1],images[0].read,images[1].read,CHANGES[name])
            functions.append(dict(symbol=name,offset=row[1],size=row[2],changes=changes))
        else:assert bodies[0]==bodies[1],'Unaudited function changed'
    assert sum(len(row['changes']) for row in functions)==25
    return dict(kind='pinned-y02-framework-proof',orange_sha256=ORANGE_SHA,y02_sha256=Y02_SHA,
        headers={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (header,candidate_header)},
        verified_symbols=38,changed_functions=functions,executes_vendor_code=False,bundles_vendor_code=False,
        hardware_scene_accepted=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--orange',required=True,type=Path)
    parser.add_argument('--y02',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(verify(args.orange,args.y02),indent=2))


if __name__=='__main__':main()
