# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Verify and mutate the actual helper's ARM64 release/lifecycle code."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_g17_retirement import HELPER as RELATIVE, verify_devfreq_helper as verify
import struct
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    receipt_bytes = args.receipt.read_bytes()
    receipt = json.loads(receipt_bytes)
    if not receipt['inputs'].get('devfreq_helper') or not receipt.get('devfreq_helper_compiled'):
        raise ValueError('Explicit devfreq helper build required')
    path = Path(receipt['output']) / RELATIVE
    raw = path.read_bytes()
    passed = verify(path, receipt['modules']['pen_gpu_power.ko']['sha256'])
    rejected = []
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-native-') as tmp:
        local = Path(tmp) / 'helper.ko'
        for index in range(len(passed['trampoline_words'])):
            changed = bytearray(raw)
            struct.pack_into('<I', changed, passed['trampoline_file_offset'] + index * 4, 0xd503201f)
            local.write_bytes(changed)
            try:
                verify(local, hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'Exact ARM64' in str(error)
                rejected.append('instruction:' + str(index))
            else:
                raise AssertionError('Broken tail instruction accepted')
        for index, rel in enumerate(passed['relocations']):
            changed = bytearray(raw)
            struct.pack_into('<q', changed, rel['file_offset'] + 16, rel['addend'] + 4)
            local.write_bytes(changed)
            try:
                verify(local, hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'relocations' in str(error)
                rejected.append('relocation:' + str(index))
            else:
                raise AssertionError('Broken callback relocation accepted')
        for name, rows in passed['lifecycle_calls'].items():
            changed = bytearray(raw)
            struct.pack_into('<I', changed, passed['term_file_offset'] + rows[0]['offset'], 0xd503201f)
            local.write_bytes(changed)
            try:
                verify(local, hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'not a call' in str(error)
                rejected.append('join:' + name)
            else:
                raise AssertionError('Missing exit join accepted')
        for caller, hook in passed['root_hooks'].items():
            changed = bytearray(raw)
            struct.pack_into('<I', changed, hook['file_offset'], 0xd503201f)
            local.write_bytes(changed)
            try:
                verify(local, hashlib.sha256(changed).hexdigest())
            except ValueError as error:
                assert 'Root lifecycle' in str(error)
                rejected.append('root:' + caller)
            else:
                raise AssertionError('Missing root lifecycle hook accepted')
    assert path.read_bytes() == raw and args.receipt.read_bytes() == receipt_bytes
    print(json.dumps(dict(candidate=passed, failed_controls=rejected,
        helper_sha256=hashlib.sha256(raw).hexdigest(), mali_integration_pending=True,
        driver_loading_allowed=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
