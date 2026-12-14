# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Inspect/mutate the actual pinned ARM64 reset PM return and module-put path."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_g17_retirement import OBJECT, verify_reference_pair as verify_refs, verify_reset_object as verify
import struct
import tempfile


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--helper',type=Path,required=True)
    p.add_argument('--control',type=Path,required=True);a=p.parse_args()
    receipt_bytes=a.candidate.read_bytes();d=json.loads(receipt_bytes)
    if d['inputs']['target']!='g17-reset-refs':raise ValueError('Explicit reset reference target required')
    verify_refs(a.candidate,a.helper)
    path=Path(d['output'])/OBJECT;raw=path.read_bytes();passed,relocs=verify(path,d['object_sha256'])
    c=json.loads(a.control.read_bytes());old=Path(c['output'])/OBJECT
    try:verify(old,c['object_sha256'])
    except ValueError as e:assert 'actual ref function' in str(e) or 'sequence changed' in str(e)
    else:raise AssertionError('Parent aggregate accepted as reset-owner return')
    rejected=[]
    with tempfile.TemporaryDirectory(prefix='pen-reset-refs-native-') as tmp:
        target=Path(tmp)/'mutant.o'
        for name,region in passed.items():
            for i in range(len(region['words'])):
                changed=bytearray(raw);struct.pack_into('<I',changed,region['file_offset']+4*i,0xd503201f);target.write_bytes(changed)
                try:verify(target,hashlib.sha256(changed).hexdigest())
                except ValueError as e:
                    if 'hash' in str(e):raise
                    rejected.append(name+':'+str(i))
                else:raise AssertionError('Broken reset ownership accepted: '+name+':'+str(i))
        for i,r in enumerate(relocs):
            changed=bytearray(raw);struct.pack_into('<Q',changed,r['file_offset'],r['foreign_info']);target.write_bytes(changed)
            try:verify(target,hashlib.sha256(changed).hexdigest())
            except ValueError as e:assert 'module argument relocation' in str(e);rejected.append('wrong-module-argument:'+str(i))
            else:raise AssertionError('Foreign module argument accepted')
    assert path.read_bytes()==raw and a.candidate.read_bytes()==receipt_bytes
    print(json.dumps(dict(candidate_sha256=d['object_sha256'],checked=passed,failed_controls=rejected,
      parent_refused=True,actual_arm64_code_and_module_argument_mutated=True,
      kernel_exit_join_and_hardware_require_separate_acceptance=True,
      driver_loading_allowed=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
