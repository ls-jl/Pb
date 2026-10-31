"""Strict synthetic init-failure evidence; never whole-browser recovery."""
import re
from pm_device_evidence import kernel_faults


def verify_result(value):
    assert type(value) is dict
    for key in ('initial','injected','retired','kernel_close_requested'):
        assert value.get(key) is True, 'Incomplete init-failure boundary: '+key
    for key,expected in (('arm',2),('status',3),('write_errno',5),('contexts_created',1),('programs_created',1)):
        assert type(value.get(key)) is int and value[key]==expected, 'Unexpected init-failure value: '+key
    return dict(synthetic_init_failure_verified=True,retirement_observed=True,
                client_close_requires_actual_exit=True,browser_accepted=False,physical_fault_recovery_accepted=False)


def remaining_kernel_faults(lines,trial):
    assert re.fullmatch('[0-9a-f]{16}',trial)
    expected='pen-mali-'+trial+' ff320000.gpu: GPU reset failed=-5; submitted work retained'
    matching=[line for line in lines if re.fullmatch(r'\[\s*[0-9]+\.[0-9]+\] '+re.escape(expected),line)]
    assert len(matching)==1, 'Expected exactly one owned synthetic-init failure log'
    return kernel_faults([line for line in lines if line!=matching[0]])
