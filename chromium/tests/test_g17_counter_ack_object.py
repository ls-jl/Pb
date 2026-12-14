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
"""Actual ARM64 counter ACK gates, including resolved static branch controls."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from test_g17_result_object import VERIFIER, OBJECT
from test_g17_ring_object import remove_instruction


def reject(path, reason):
    try:
        VERIFIER.verify(path, counter_ack=True)
    except ValueError as error:
        if not any(s in str(error) for s in reason):
            raise
        return str(error)
    raise AssertionError('Invalid ACK object passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    original = args.candidate.read_bytes()
    receipt = json.loads(original)
    source = Path(receipt['output'])/OBJECT
    raw = source.read_bytes()
    passed = VERIFIER.verify(args.candidate, counter_ack=True)
    failures = {'old_counter': reject(args.control, ('Missing/ambiguous actual function', 'lacks required call'))}
    with tempfile.TemporaryDirectory(prefix='pen-counter-ack-object-') as temporary:
        root = Path(temporary)
        target = root/OBJECT
        target.parent.mkdir(parents=True)
        local = root/'receipt.json'
        receipt['output'] = str(root)
        for name, key, index, relocation, reason in (
            ('missing_ready_post_io', 'wait_prfcnt_ready->pen_mali_pm_io_error', 1, True, 'both-side'),
            ('missing_post_disable_wait', 'kbasep_instr_hwc_disable_hw_prfcnt->wait_prfcnt_ready', 1, False, 'both-side'),
            ('missing_config_readback', 'kbasep_instr_hwc_disable_hw_prfcnt->kbase_reg_read', 1, True, 'both-side'),
            ('missing_final_bus_check', 'kbasep_instr_hwc_disable_hw_prfcnt->pen_mali_pm_io_error', 3, True, 'both-side'),
            ('missing_internal_stop', 'kbase_instr_hwcnt_disable_internal->kbasep_instr_hwc_disable_hw_prfcnt', 0, False, 'lacks required call'),
            ('missing_recovery_prepare', 'kbase_instr_hwcnt_disable_internal->kbase_prepare_to_reset_gpu_locked', 0, True, 'lacks required call'),
            ('missing_recovery_queue', 'kbase_instr_hwcnt_disable_internal->kbase_reset_gpu_locked', 0, True, 'lacks required call')):
            target.write_bytes(raw)
            edge = dict(passed['functions'][key])
            edge['calls'] = [edge['calls'][index]]
            remove_instruction(target, edge, remove_relocation=relocation)
            receipt['object_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt))
            failures[name] = reject(local, (reason,))
        target.write_bytes(raw)
        failures['digest_mismatch'] = reject(local, ('does not match',))
    if args.candidate.read_bytes() != original or source.read_bytes() != raw:
        raise RuntimeError('Original input changed')
    print(json.dumps(dict(candidate=passed, failed_controls=failures,
                         actual_arm64_branches_calls_and_relocations_mutated=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
