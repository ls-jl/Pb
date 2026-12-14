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
"""Read file-backed VMAs without interpreting weak Android anonymous labels."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess


def validate_snapshot(value,pid,birth):
    assert set(value)=={'version','pid','birth','complete','atomic','consistent_passes','retries','duration_ns','mappings'}
    assert type(value['version']) is int and value['version']==1
    assert type(value['pid']) is int and value['pid']==int(pid) and value['birth']==str(birth)
    assert value['complete'] is True and value['atomic'] is False
    assert type(value['consistent_passes']) is int and value['consistent_passes']==2
    assert type(value['retries']) is int and 0<=value['retries']<=2
    assert type(value['duration_ns']) is int and 0<value['duration_ns']<250000000
    rows=value['mappings'];assert isinstance(rows,list) and 0<len(rows)<=8192
    paths=[];previous=0;total=0
    for row in rows:
        assert set(row)=={'start','end','path_hex'}
        assert all(isinstance(row[k],str) and re.fullmatch('[0-9a-f]{16}',row[k]) for k in ('start','end'))
        start,end=(int(row[k],16) for k in ('start','end'))
        assert previous<=start<end;previous=end
        raw=row['path_hex']
        assert isinstance(raw,str) and 0<len(raw)<=8190 and len(raw)%2==0 and re.fullmatch('[0-9a-f]+',raw)
        data=bytes.fromhex(raw);assert b'\x00' not in data
        total+=len(data);assert total<=2*1024*1024
        paths.append(data.decode('utf-8','surrogateescape'))
    metadata={k:v for k,v in value.items() if k!='mappings'}
    metadata['mapping_count']=len(rows)
    return paths,metadata


def read_snapshot(shell,probe,pid,birth,executable):
    assert re.fullmatch(r'/userdisk/pen-[A-Za-z0-9_.-]+/proc-maps',probe)
    pid,birth=str(pid),str(birth)
    assert pid.isdecimal() and int(pid)>1 and birth.isdecimal() and int(birth)>0
    assert executable.startswith('/userdisk/') and '\x00' not in executable
    raw=shell('/bin/timeout -s KILL 3 '+' '.join(shlex.quote(v) for v in (probe,pid,birth,executable)))
    def unique(pairs):
        result={}
        for k,v in pairs:
            assert k not in result,'Duplicate mapping snapshot field'
            result[k]=v
        return result
    value=json.loads(raw,object_pairs_hook=unique)
    validate_snapshot(value,pid,birth)
    return value


def snapshot_paths(shell,probe,pid,birth,executable):
    return validate_snapshot(read_snapshot(shell,probe,pid,birth,executable),pid,birth)


def build_probe(project,output):
    source=Path(project)/'tools/diagnostics/pen_proc_map_snapshot.c'
    binary=Path(output)/'proc-maps';assert not binary.exists() and not binary.is_symlink()
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)]
    subprocess.run(command,check=True,timeout=60)
    subprocess.run(['node',str(Path(project)/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
    return binary,dict(source_sha256=sha,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),command=command,
        mutates_peer=False,stops_peer=False,atomic_snapshot=False,consistent_passes=2,external_deadline_seconds=3)
