# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual ARM64 diagnostic instructions, with parent/unsafe/mutation controls."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import verify_g17_fault as checker
from verify_g17_retirement import OBJECT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    parser.add_argument('--unsafe-control',type=Path,required=True)
    args=parser.parse_args();original=args.candidate.read_bytes();receipt=json.loads(original)
    if receipt['inputs']['target']!='g17-reset-fault' or receipt['outcome']!='compiled-relocatable-only':
        raise ValueError('Requires explicit compiled diagnostic target')
    actors=[Path(__file__),Path(checker.__file__),Path(sys.modules['verify_g17_retirement'].__file__)]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    path=Path(receipt['output'])/OBJECT;raw=path.read_bytes()
    regions=checker.verify(path,receipt['object_sha256'])
    _,module_relocations=checker.mutex_and_module_regions(path,regions['fault-worker-this-module-last'])
    rejected=[]
    for label,control in (('parent',args.control),('unsafe-arm',args.unsafe_control)):
        data=json.loads(control.read_bytes())
        try:checker.verify(Path(data['output'])/OBJECT,data['object_sha256'])
        except ValueError as error:
            if label=='parent':assert 'Missing actual ref function' in str(error)
            else:assert 'fault-failed-cancel' in str(error) or 'fault-idle-cancel' in str(error)
            rejected.append(label)
        else:raise AssertionError('Unsafe/old diagnostic accepted: '+label)
    with tempfile.TemporaryDirectory(prefix='pen-fault-native-') as directory:
        mutant=Path(directory)/'mutant.o'
        for name,region in regions.items():
            if not name.startswith('fault-'):continue
            for index in range(len(region['words'])):
                changed=bytearray(raw)
                struct.pack_into('<I',changed,region['file_offset']+4*index,0xd503201f)
                mutant.write_bytes(changed)
                try:checker.verify(mutant,hashlib.sha256(changed).hexdigest())
                except ValueError as error:
                    if 'hash' in str(error):raise
                    rejected.append(name+':'+str(index))
                else:raise AssertionError('Broken diagnostic code accepted: '+name+':'+str(index))
        for index,relocation in enumerate(module_relocations):
            changed=bytearray(raw)
            struct.pack_into('<Q',changed,relocation['file_offset'],relocation['foreign_info'])
            mutant.write_bytes(changed)
            try:checker.verify(mutant,hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'module argument relocation' in str(error)
                rejected.append('foreign-module:'+str(index))
            else:raise AssertionError('Foreign reset module reference accepted')
    assert path.read_bytes()==raw and args.candidate.read_bytes()==original
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in inputs.items())
    print(json.dumps(dict(aggregate_sha256=receipt['object_sha256'],inputs_sha256=inputs,
        checked=regions,rejected=rejected,hardware_accepted=False,driver_loading_allowed=False,
        scope='Pinned diagnostic paths plus unchanged PM/wait boundaries; full control flow uses source tests.'),indent=2))


if __name__=='__main__':main()
