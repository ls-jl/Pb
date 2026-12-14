# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Check actual ARM64 status instructions/binding; reject mutations and parent."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from verify_g17_retirement import OBJECT, verify_reset_status_object


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    original = args.candidate.read_bytes()
    actors = [Path(__file__), Path(sys.modules[verify_reset_status_object.__module__].__file__)]
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    receipt = json.loads(original)
    if receipt['inputs']['target'] != 'g17-reset-status' or receipt['outcome'] != 'compiled-relocatable-only':
        raise ValueError('Requires the explicit compiled status target')
    path = Path(receipt['output'])/OBJECT
    raw = path.read_bytes()
    regions, relocs = verify_reset_status_object(path, receipt['object_sha256'])
    parent = json.loads(args.control.read_bytes())
    try:
        verify_reset_status_object(Path(parent['output'])/OBJECT, parent['object_sha256'])
    except ValueError as error:
        assert 'Missing actual ref function' in str(error)
    else:
        raise AssertionError('Parent aggregate accepted without status getter')
    rejected = []
    with tempfile.TemporaryDirectory(prefix='pen-reset-status-native-') as directory:
        mutant = Path(directory)/'mutant.o'
        for name in ('status-acquire-and-classify', 'status-open-no-setter'):
            region = regions[name]
            for i in range(len(region['words'])):
                changed = bytearray(raw)
                struct.pack_into('<I', changed, region['file_offset'] + 4*i, 0xd503201f)
                mutant.write_bytes(changed)
                try:
                    verify_reset_status_object(mutant, hashlib.sha256(changed).hexdigest())
                except ValueError as error:
                    if 'hash' in str(error):
                        raise
                    rejected.append(name+':'+str(i))
                else:
                    raise AssertionError('Broken status code accepted: '+name+':'+str(i))
        for i, relocation in enumerate(relocs):
            changed = bytearray(raw)
            struct.pack_into('<q', changed, relocation['file_offset'], relocation['addend'] + 4)
            mutant.write_bytes(changed)
            try:
                verify_reset_status_object(mutant, hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'real read-only getter' in str(error)
                rejected.append('wrong-getter:'+str(i))
            else:
                raise AssertionError('Wrong status getter binding accepted')
    assert path.read_bytes() == raw and args.candidate.read_bytes() == original
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest for p, digest in inputs.items())
    print(json.dumps(dict(candidate_sha256=receipt['object_sha256'], checked=regions,
        inputs_sha256=inputs, failed_controls=rejected, parent_refused=True, hardware_accepted=False,
        driver_loading_allowed=False), indent=2))


if __name__ == '__main__':
    main()
