# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Verify pinned GCC/JM lifecycle instructions, then mutate each checked word."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_g17_retirement import OBJECT, verify_reference_pair as verify_refs, verify_lifecycle_object as verify
import struct
import tempfile


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--helper',type=Path,required=True)
    p.add_argument('--control',type=Path,required=True);a=p.parse_args()
    receipt_bytes=a.candidate.read_bytes();receipt=json.loads(receipt_bytes)
    if receipt['inputs']['target']!='g17-devfreq-lifecycle':raise ValueError('Explicit lifecycle candidate required')
    verify_refs(a.candidate,a.helper)
    path=Path(receipt['output'])/OBJECT;raw=path.read_bytes();passed=verify(path,receipt['object_sha256'])
    control=json.loads(a.control.read_bytes());old=Path(control['output'])/OBJECT
    try:verify(old,control['object_sha256'])
    except ValueError as e:assert 'actual ref function' in str(e) or 'sequence changed' in str(e)
    else:raise AssertionError('Old aggregate accepted as serialized lifecycle')
    rejected=[]
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-lifecycle-native-') as tmp:
        target=Path(tmp)/'mutant.o'
        for name,region in passed.items():
            for index in range(len(region['words'])):
                changed=bytearray(raw);struct.pack_into('<I',changed,region['file_offset']+4*index,0xd503201f)
                target.write_bytes(changed)
                try:verify(target,hashlib.sha256(changed).hexdigest())
                except ValueError as e:
                    if 'hash' in str(e):raise
                    rejected.append(name+':'+str(index))
                else:raise AssertionError('Broken lifecycle accepted: '+name+':'+str(index))
    assert path.read_bytes()==raw and a.candidate.read_bytes()==receipt_bytes
    print(json.dumps(dict(candidate_sha256=receipt['object_sha256'],checked=passed,failed_controls=rejected,
      parent_aggregate_refused=True,actual_arm64_code_mutated=True,
      full_control_flow_requires_source_execution=True,global_reset_reference_return_pending=True,
      driver_loading_allowed=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
