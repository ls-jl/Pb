# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Mutate real Mali/helper reference, close and acknowledgement instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_g17_retirement import OBJECT, HELPER, inspect, MALI_SPECS, HELPER_SPECS, verify_reference_pair as verify
import struct
import tempfile


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--helper',type=Path,required=True)
    p.add_argument('--control',type=Path,required=True);a=p.parse_args()
    original=a.candidate.read_bytes();other=a.helper.read_bytes();m=json.loads(original);h=json.loads(other)
    mpath=Path(m['output'])/OBJECT;hpath=Path(h['output'])/HELPER;mr=mpath.read_bytes();hr=hpath.read_bytes()
    passed=verify(a.candidate,a.helper);rejected=[]
    try: verify(a.control,a.helper)
    except ValueError as error: assert 'Explicit devfreq refs' in str(error)
    else: raise AssertionError('Parent accepted as reference proof')
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-refs-native-') as tmp:
        root=Path(tmp);m['output']=str(root/'mali');h['output']=str(root/'helper')
        mt=Path(m['output'])/OBJECT;ht=Path(h['output'])/HELPER;mt.parent.mkdir(parents=True);ht.parent.mkdir(parents=True)
        cm=root/'mali.json';ch=root/'helper.json'
        for payload,regions in (("mali",passed['mali']),("helper",passed['helper'])):
            for name,region in regions.items():
                for index in range(len(region['words'])):
                    changed=bytearray(mr if payload=='mali' else hr)
                    struct.pack_into('<I',changed,region['file_offset']+4*index,0xd503201f)
                    mt.write_bytes(changed if payload=='mali' else mr);ht.write_bytes(changed if payload=='helper' else hr)
                    m['object_sha256']=hashlib.sha256(mt.read_bytes()).hexdigest()
                    h['modules']['pen_gpu_power.ko']['sha256']=hashlib.sha256(ht.read_bytes()).hexdigest()
                    cm.write_text(json.dumps(m));ch.write_text(json.dumps(h))
                    try: verify(cm,ch)
                    except ValueError as error:
                        if 'hash' in str(error).lower() or 'does not match' in str(error): raise
                        rejected.append(payload+':'+name+':'+str(index))
                    else: raise AssertionError('Native ref/ACK mutation accepted: '+payload+':'+name)
    assert a.candidate.read_bytes()==original and a.helper.read_bytes()==other and mpath.read_bytes()==mr and hpath.read_bytes()==hr
    print(json.dumps(dict(candidate=passed,failed_controls=rejected,parent_target_refused=True,
        actual_mali_helper_code_mutated=True,hardware_accepted=False),indent=2))


if __name__=='__main__': main()
