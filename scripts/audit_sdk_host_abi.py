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
"""Inspect collected firmware ELF interfaces; never equate symbols with C++ ABI proof."""
import argparse
import hashlib
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile

CANDIDATES = ('JQIterObject.cpp', 'JQPublishObject.cpp', 'JQTypes.cpp')


def inspect(path):
    with path.open('rb') as f:
        elf = ELFFile(f)
        if elf['e_machine'] != 'EM_AARCH64' or elf.elfclass != 64:
            raise ValueError('Expected AArch64 ELF: '+str(path))
        section = elf.get_section_by_name('.dynsym')
        if section is None:
            raise ValueError('No dynamic symbol table')
        defined, undefined = set(), set()
        for symbol in section.iter_symbols():
            if symbol['st_info']['bind'] not in ('STB_GLOBAL', 'STB_WEAK'):
                continue
            if symbol['st_shndx'] == 'SHN_UNDEF':
                undefined.add(symbol.name.split('@')[0])
            elif symbol['st_other']['visibility'] in ('STV_DEFAULT','STV_PROTECTED'):
                defined.add(symbol.name.split('@')[0])
    with path.open('rb') as f:
        pin = hashlib.file_digest(f, 'sha256').hexdigest()
    return pin, defined, undefined


def audit(report, firmware):
    result = dict(schema=1, rights_confirmed=False, cxx_layout_verified=False,
                  deletion_approved=False, objects=[], firmware=[])
    units = {}
    for name in CANDIDATES:
        matches = [u for p,u in report['units'].items() if p.endswith('/'+name)]
        if len(matches) != 1:
            raise ValueError('Missing or ambiguous candidate '+name)
        units[name] = matches[0]
    for path in firmware:
        pin, defined, undefined = inspect(path)
        rows = []
        for name, unit in units.items():
            exports = set(unit['dynamic_exports'])
            rows.append(dict(source=name, exported_symbols=len(exports),
                             host_provides=sorted(exports & defined),
                             host_requests=sorted(exports & undefined),
                             initializers=unit['initializers'],
                             safe_to_remove=False))
        result['firmware'].append(dict(path=str(path), sha256=pin, candidates=rows))
    if not result['firmware']:
        raise ValueError('No collected firmware')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('firmware', type=Path, nargs='+')
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.report.read_bytes()), args.firmware), indent=2))
