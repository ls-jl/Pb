# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bind the real helper export/call body to stock ABI and exercised source."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from inspect_gpu_module import verify as verify_module
from test_g17_result_object import rewrite_call
from test_g17_ring_object import remove_instruction

PROJECT = Path(__file__).resolve().parents[2]
MODULE = Path('module/pen-gpu-supply/pen_gpu_power.ko')
API = 'pen_gpu_domain_fail_client'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(receipt_path, stock, exports, source_report):
    receipt = json.loads(receipt_path.read_text())
    if (receipt['outcome'] != 'linked-helper-candidate' or
            receipt['inputs']['target'] != 'supply-bridge' or
            not receipt['inputs'].get('thermal_helper') or
            not all(receipt.get(k) for k in
                ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged'))):
        raise ValueError('Requires a completed owned-thermal helper build')
    module = Path(receipt['output']) / MODULE
    if digest(module) != receipt['modules'][MODULE.name]['sha256']:
        raise ValueError('Helper does not match receipt')
    result = verify_module(module, stock, json.loads(exports.read_text())['exports'], 'helper')
    if API not in result['exports']:
        raise ValueError('Missing pure-client export')
    source = json.loads(source_report.read_text())
    if not source.get('actual_pm_domain_supply_and_policy'):
        raise ValueError('Missing actual-source test report')
    for name, expected in receipt['inputs']['helper_sources'].items():
        path = PROJECT / name
        if digest(path) != expected:
            raise ValueError('Current helper source differs: ' + name)
        if name.endswith(('pen_gpu_domain.c', 'pen_gpu_domain.h', 'pen_gpu_supply.c',
                'pen_gpu_supply.h', 'pen_gpu_opps.c', 'pen_gpu_opps.h', 'pen_gpu_pmu.h')):
            if source['inputs_sha256'].get(str(path)) != expected:
                raise ValueError('Exercised helper source differs: ' + name)
    with module.open('rb') as stream:
        elf = ELFFile(stream)
        symbols = elf.get_section_by_name('.symtab')
        rows = symbols.get_symbol_by_name(API) or []
        if len(rows) != 1 or rows[0]['st_info']['type'] != 'STT_FUNC' or not rows[0]['st_size']:
            raise ValueError('Missing unique client-failure body')
        row = rows[0]
        start, end = row['st_value'], row['st_value'] + row['st_size']
        function = dict(section=row['st_shndx'], start=start, size=row['st_size'], calls=[])
        calls = []
        for section in elf.iter_sections():
            if not isinstance(section, RelocationSection) or section['sh_info'] != row['st_shndx']:
                continue
            table = elf.get_section(section['sh_link'])
            for rel in section.iter_relocations():
                if not start <= rel['r_offset'] < end or rel['r_info_type'] not in (282, 283):
                    continue
                word = struct.unpack_from('<I', elf.get_section(row['st_shndx']).data(), rel['r_offset'])[0]
                if word & 0xfc000000 != (0x94000000 if rel['r_info_type'] == 283 else 0x14000000):
                    raise ValueError('Client call opcode disagrees with relocation')
                calls.append(table.get_symbol(rel['r_info_sym']).name)
                function['calls'].append(rel['r_offset'])
        if calls != ['mutex_lock', 'mutex_unlock']:
            raise ValueError('Client-failure body has unexpected provider/ownership calls')
    return dict(module_sha256=result['sha256'], stock_scaffold_sha256=result['stock_scaffold_sha256'],
        stock_exports_sha256=digest(exports), source_report_sha256=digest(source_report),
        receipt_sha256=digest(receipt_path), function=function, external_calls=calls,
        source_matches_exercised_helper=True, hardware_accepted=False, driver_loading_allowed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    parser.add_argument('--stock-module', type=Path, required=True)
    parser.add_argument('--kernel-exports', type=Path, required=True)
    parser.add_argument('--source-test-report', type=Path, required=True)
    args = parser.parse_args()
    original = args.receipt.read_bytes()
    receipt = json.loads(original)
    source = Path(receipt['output']) / MODULE
    raw = source.read_bytes()
    passed = verify(args.receipt, args.stock_module, args.kernel_exports, args.source_test_report)
    failures = {}
    try:
        verify(args.control, args.stock_module, args.kernel_exports, args.source_test_report)
    except ValueError as error:
        if 'Missing pure-client export' not in str(error):
            raise
        failures['old_helper'] = str(error)
    else:
        raise AssertionError('Old helper without the client API accepted')
    with tempfile.TemporaryDirectory(prefix='pen-client-helper-object-') as tmp:
        root = Path(tmp)
        target = root / MODULE
        target.parent.mkdir(parents=True)
        local = root / 'receipt.json'
        receipt['output'] = str(root)

        def check(name, reason):
            local.write_text(json.dumps(receipt))
            try:
                verify(local, args.stock_module, args.kernel_exports, args.source_test_report)
            except ValueError as error:
                if reason not in str(error):
                    raise
                failures[name] = str(error)
                return
            raise AssertionError('Invalid helper accepted: ' + name)

        target.write_bytes(raw)
        rewrite_call(target, API, 'mutex_unlock', 'pen_gpu_supply_mark_unknown')
        receipt['modules'][MODULE.name]['sha256'] = digest(target)
        check('poison_known_supply', 'unexpected provider/ownership calls')
        target.write_bytes(raw)
        remove_instruction(target, passed['function'], remove_relocation=True)
        receipt['modules'][MODULE.name]['sha256'] = digest(target)
        check('missing_client_lock', 'unexpected provider/ownership calls')
        target.write_bytes(raw)
        check('digest_mismatch', 'does not match receipt')
    if args.receipt.read_bytes() != original or source.read_bytes() != raw:
        raise RuntimeError('Original helper inputs changed')
    print(json.dumps(dict(candidate=passed, failed_controls=failures), indent=2))


if __name__ == '__main__':
    main()
