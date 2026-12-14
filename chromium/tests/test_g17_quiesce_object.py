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
"""Real ARM64 call corruption controls for the fatal-stop verifier."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from elftools.elf.elffile import ELFFile
from test_g17_result_object import VERIFIER,OBJECT,rewrite_call


def reject(receipt, reason):
    try:VERIFIER.verify(receipt,fatal_quiesce=True)
    except ValueError as error:
        if reason not in str(error):raise
        return str(error)
    raise AssertionError('Invalid fatal-stop object passed')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    source=Path(receipt['output'])/OBJECT;raw=source.read_bytes()
    passed=VERIFIER.verify(args.candidate,fatal_quiesce=True)
    failures={'old_object':reject(args.control,'Missing/ambiguous actual function')}
    with tempfile.TemporaryDirectory(prefix='pen-quiesce-object-')as temporary:
        root=Path(temporary);target=root/OBJECT;target.parent.mkdir(parents=True)
        local=root/'receipt.json';receipt['output']=str(root)
        for name,caller,old,new in (
            ('missing_physical_confirmation','pen_mali_pm_quiesce','pen_gpu_domain_confirm_off','pen_gpu_domain_get_status'),
            ('missing_resume_gate','rk_pm_callback_runtime_on','pen_mali_pm_error','pen_mali_pm_io_error')):
            target.write_bytes(raw);rewrite_call(target,caller,old,new)
            receipt['object_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt));failures[name]=reject(local,'lacks required call')
        target.write_bytes(raw)
        edge=passed['functions']['kbasep_reset_timeout_worker->kbasep_reset_quiesce']
        with target.open('rb')as handle:section_offset=ELFFile(handle).get_section(edge['section'])['sh_offset']
        changed=bytearray(raw)
        for offset in edge['calls']:struct.pack_into('<I',changed,section_offset+offset,0xd503201f)
        target.write_bytes(changed);receipt['object_sha256']=hashlib.sha256(changed).hexdigest()
        local.write_text(json.dumps(receipt));failures['missing_actual_worker_edge']=reject(local,'lacks required call')
        target.write_bytes(raw);failures['digest_mismatch']=reject(local,'does not match')
    if args.candidate.read_bytes()!=original or source.read_bytes()!=raw:raise RuntimeError('Candidate changed')
    print(json.dumps(dict(candidate=passed,failed_controls=failures,
        actual_call_relocations_and_static_branches_mutated=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
