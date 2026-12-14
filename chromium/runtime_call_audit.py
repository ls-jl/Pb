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
"""Report ELF imports, not substring matches or claims of runtime execution."""
import argparse
import hashlib
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile

APIS=frozenset('system popen pclose fork vfork execv execve execvp execl execlp '
    'posix_spawn posix_spawnp chroot setuid seteuid setreuid setresuid setgid setegid '
    'setregid setresgid mount umount umount2 init_module finit_module delete_module ptrace reboot'.split())

def inspect(path):
    path=Path(path)
    with path.open('rb') as stream:
        if stream.read(4)!=b'\x7fELF':return None
        stream.seek(0);elf=ELFFile(stream)
        relocatable=elf['e_type']=='ET_REL'
        symbols=elf.get_section_by_name('.symtab' if relocatable else '.dynsym')
        undefined=set();defined=set()
        if symbols:
            for symbol in symbols.iter_symbols():
                if symbol.name in APIS or (relocatable and symbol.name=='cleanup_module'):
                    (undefined if symbol['st_shndx']=='SHN_UNDEF' else defined).add(symbol.name)
        dynamic=elf.get_section_by_name('.dynamic')
        needed=sorted(t.needed for t in dynamic.iter_tags('DT_NEEDED')) if dynamic else []
        row=dict(machine=elf['e_machine'],elf_type=elf['e_type'],
            imported_apis=sorted(undefined),needed=needed,
            module_entrypoints=sorted(defined & {'init_module','cleanup_module'}) if relocatable else [])
    with path.open('rb') as stream:row['sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
    return row

def audit(root):
    root=Path(root)
    rows=[]
    paths=[root] if root.is_file() else sorted(p for p in root.rglob('*') if p.is_file() and not p.is_symlink())
    for path in paths:
        row=inspect(path)
        if row is not None:
            row['path']=path.name if root.is_file() else path.relative_to(root).as_posix()
            rows.append(row)
    references={}
    for row in rows:
        for library in row['needed']:references.setdefault(library,[]).append(row['path'])
    for row in rows:row['needed_by_name']=references.get(Path(row['path']).name,[])
    return dict(kind='runtime-elf-call-audit-v1',objects=rows,
        limits=['Imports show linked capabilities, not proof a call executed.',
            'Raw strings, debug type names and instruction-disassembled syscall use are not inferred.',
            'A relocatable module init_module definition is a module entry, not a loader syscall.',
            'DT_NEEDED references are by name; actual CPU/GPU loader scopes remain separate.'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--all',action='store_true',help='Include objects without matching imports or module entrypoints')
    args=parser.parse_args()
    report=audit(args.root)
    if not args.all:report['objects']=[r for r in report['objects'] if r['imported_apis'] or r['module_entrypoints']]
    print(json.dumps(report,indent=2))
