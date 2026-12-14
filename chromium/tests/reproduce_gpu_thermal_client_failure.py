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
"""Real thermal/policy/domain/supply failure control, not hardware acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import test_gpu_thermal as fixture


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect-retained',action='store_true',help='Record the known failing parent, never mark fixed')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    paths=[Path(__file__),Path(fixture.__file__),Path(__file__).with_name('gpu_thermal_test.c'),
        *[p for name in ('kernel-compat','tests/fixtures') for p in (root/'chromium'/name).glob('*') if p.suffix in ('.h','.c')]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    fixture.CASES=('gpu-client-failed',)
    reproduced=False
    try:result=fixture.ThermalTests().test_actual_thermal_owner_with_calibrated_power_stack()
    except AssertionError as error:
        known=('status.state==PEN_GPU_DOMAIN_ACTIVE && status.error==-EIO',
            'status.error==-EIO && status.state==(real_error?PEN_GPU_DOMAIN_UNKNOWN:PEN_GPU_DOMAIN_ACTIVE)')
        if not args.expect_retained or not any(message in str(error) for message in known):raise
        reproduced=True;result=None
    if args.expect_retained and not reproduced:raise RuntimeError('Known retained-owner control no longer reproduces')
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):
        raise RuntimeError('Failure control inputs changed')
    print(json.dumps(dict(known_failure_reproduced=reproduced,fix_accepted=not reproduced,
        actual_thermal_policy_domain_supply=True,kernel_services_mocked=True,
        inputs_sha256=inputs,candidate_result=result,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
