"""Classify the actual ARM64 reset abort edge without weakening provider errors."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from test_g17_result_object import VERIFIER, OBJECT, rewrite_call
from test_g17_ring_object import remove_instruction


def reject(path, reason):
    try:
        VERIFIER.verify(path, client_failure=True)
    except ValueError as error:
        if reason not in str(error):
            raise
        return str(error)
    raise AssertionError('Invalid client-failure aggregate accepted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    original = args.candidate.read_bytes()
    receipt = json.loads(original)
    source = Path(receipt['output']) / OBJECT
    raw = source.read_bytes()
    passed = VERIFIER.verify(args.candidate, client_failure=True)
    failures = {'old_target': reject(args.control, 'explicit candidate target')}
    with tempfile.TemporaryDirectory(prefix='pen-client-error-object-') as tmp:
        root = Path(tmp)
        target = root / OBJECT
        target.parent.mkdir(parents=True)
        local = root / 'receipt.json'
        receipt['output'] = str(root)

        def check(name, reason):
            receipt['object_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
            local.write_text(json.dumps(receipt))
            failures[name] = reject(local, reason)

        target.write_bytes(raw)
        remove_instruction(target, passed['functions']['pen_mali_pm_abort->pen_gpu_domain_fail_client'],
            remove_relocation=True)
        check('missing_client_classification', 'lacks required call')
        target.write_bytes(raw)
        rewrite_call(target, 'pen_mali_pm_abort', 'pen_gpu_domain_fail_client', 'pen_gpu_domain_abort')
        check('false_provider_quarantine', 'wait crossed')
        target.write_bytes(raw)
        rewrite_call(target, 'pen_mali_pm_quiesce', 'pen_gpu_domain_abort', 'pen_gpu_domain_fail_client')
        check('forgiven_quiesce_provider_error', 'lacks required call')
        # The pure-client API must not replace real runtime-PM error handling.
        for caller in ('pen_mali_pm_power_on_locked', 'pen_mali_pm_power_off_locked'):
            target.write_bytes(raw)
            remove_instruction(target, passed['functions'][caller+'->pen_gpu_domain_abort'],
                remove_relocation=True)
            check('forgiven_external_error_' + caller, 'external PM error classification changed')
        target.write_bytes(raw)
        failures['digest_mismatch'] = reject(local, 'does not match')
    if args.candidate.read_bytes() != original or source.read_bytes() != raw:
        raise RuntimeError('Original compiled inputs changed')
    print(json.dumps(dict(candidate=passed, failed_controls=failures,
        actual_arm64_call_relocations_mutated=True, hardware_accepted=False,
        global_reset_pm_and_module_leases_returned=False), indent=2))


if __name__ == '__main__':
    main()
