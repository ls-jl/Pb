# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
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
