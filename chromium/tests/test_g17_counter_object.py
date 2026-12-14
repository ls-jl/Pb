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
"""Mutate actual ARM64 counter worker/abort/join call sites as negative controls."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from test_g17_result_object import VERIFIER, OBJECT
from test_g17_ring_object import remove_instruction


def reject(path, reason):
    try:
        VERIFIER.verify(path, counter_drain=True)
    except ValueError as error:
        if reason not in str(error):
            raise
        return str(error)
    raise AssertionError('Invalid counter object passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    original = args.candidate.read_bytes()
    receipt = json.loads(original)
    source = Path(receipt['output'])/OBJECT
    raw = source.read_bytes()
    passed = VERIFIER.verify(args.candidate, counter_drain=True)
    failures = {'old_sync_counter': reject(args.control, 'Missing/ambiguous actual function')}
    with tempfile.TemporaryDirectory(prefix='pen-counter-object-') as temporary:
        root = Path(temporary)
        target = root/OBJECT
        target.parent.mkdir(parents=True)
        local = root/'receipt.json'
        receipt['output'] = str(root)
        for name, key in (
            ('missing_start', 'kbasep_reset_timeout_worker->pen_mali_counter_start'),
            ('missing_bounded_wait', 'pen_mali_counter_wait->wait_for_completion_timeout'),
            ('missing_signaller_join', 'pen_mali_counter_wait->flush_work'),
            ('missing_abort', 'kbasep_reset_quiesce->kbase_instr_hwcnt_on_quiesced_error'),
            ('missing_final_wait', 'kbasep_reset_quiesce->pen_mali_counter_wait'),
            ('missing_real_disable', 'pen_mali_counter_work->kbase_hwcnt_context_disable'),
            ('missing_complete', 'pen_mali_counter_work->complete'),
            ('missing_terminal_wake', 'kbase_instr_hwcnt_on_quiesced_error->__wake_up'),
            ('missing_init', 'kbase_reset_gpu_init->pen_mali_counter_init'),
            ('missing_term', 'kbase_reset_gpu_term->pen_mali_counter_term')):
            target.write_bytes(raw)
            remove_instruction(target, passed['functions'][key], remove_relocation=True)
            receipt['object_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt))
            failures[name] = reject(local, 'lacks required call')
        target.write_bytes(raw)
        failures['digest_mismatch'] = reject(local, 'does not match')
    if args.candidate.read_bytes() != original or source.read_bytes() != raw:
        raise RuntimeError('Original input changed')
    print(json.dumps(dict(candidate=passed, failed_controls=failures,
                         actual_arm64_call_bytes_and_relocations_mutated=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
