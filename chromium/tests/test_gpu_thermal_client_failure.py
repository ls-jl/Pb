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
"""Fault provenance controls against the real thermal/OPP/domain/supply sources."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest

import test_gpu_thermal as fixture

PROJECT=Path(__file__).resolve().parents[2]
CASES=('gpu-client-failed','client-constraints-race','client-sensor-race','client-qos-race',
    'client-metadata-race','client-provider-first','client-provider-after','client-voltage-race')


class ClientProvenanceTests(unittest.TestCase):
    def test_real_sources_and_rejected_error_classifications(self):
        paths=[*sorted((PROJECT/'chromium/kernel-compat').glob('*.[ch]')),
            *sorted((PROJECT/'chromium/tests/fixtures').glob('*.h')),
            PROJECT/'chromium/tests/gpu_thermal_test.c',PROJECT/'chromium/tests/gpu_opps_test.c',
            Path(__file__),Path(fixture.__file__)]
        hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        original_here,original_cases=fixture.HERE,fixture.CASES
        results={}
        try:
            with tempfile.TemporaryDirectory(prefix='pen-thermal-provenance-') as temporary:
                stage=Path(temporary)
                for variant in ('candidate','parent-abort','errno-only','posthoc-status',
                        'poison-cancelled-policy','forgive-unknown-domain'):
                    for path in paths:
                        target=stage/path.relative_to(PROJECT)
                        target.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(path,target)
                    thermal=stage/'chromium/kernel-compat/pen_gpu_thermal.c'
                    opps=stage/'chromium/kernel-compat/pen_gpu_opps.c'
                    domain=stage/'chromium/kernel-compat/pen_gpu_domain.c'
                    expected=None
                    if variant=='parent-abort':
                        self.replace(thermal,'if (result == PEN_GPU_POLICY_CLIENT_STOPPED)', 'if (false)')
                        cases=('gpu-client-failed',);expected='status.error==-EIO && status.state=='
                    elif variant=='errno-only':
                        self.replace(thermal,'if (result == PEN_GPU_POLICY_CLIENT_STOPPED)', 'if (error == -EIO)')
                        cases=('client-sensor-race',);expected='status.error==-EIO && status.state=='
                    elif variant=='posthoc-status':
                        self.replace(thermal,'if (result == PEN_GPU_POLICY_CLIENT_STOPPED)',
                            'struct pen_gpu_domain_status observed;\n'
                            '\t\tpen_gpu_domain_get_status(thermal->domain, &observed);\n'
                            '\t\tif (observed.state != PEN_GPU_DOMAIN_UNKNOWN && observed.error == error)')
                        cases=('client-sensor-race',);expected='status.error==-EIO && status.state=='
                    elif variant=='poison-cancelled-policy':
                        self.replace(opps,'if (error && *result == PEN_GPU_POLICY_CLIENT_STOPPED)', 'if (false)')
                        cases=('client-constraints-race',);expected='!pen_gpu_opps_snapshot(policy,&snapshot)'
                    elif variant=='forgive-unknown-domain':
                        self.replace(domain,'if (domain->client_failed && domain->state != PEN_GPU_DOMAIN_UNKNOWN)',
                            'if (domain->client_failed)',count=2)
                        cases=('client-provider-after',);expected='result==(real_error?PEN_GPU_POLICY_REGULAR:'
                    else:cases=CASES
                    fixture.HERE=stage/'chromium/tests';fixture.CASES=cases
                    if expected:
                        with self.assertRaises(AssertionError) as failed:
                            fixture.ThermalTests().test_actual_thermal_owner_with_calibrated_power_stack()
                        self.assertIn(expected,str(failed.exception))
                    else:fixture.ThermalTests().test_actual_thermal_owner_with_calibrated_power_stack()
                    results[variant]=list(cases)
        finally:fixture.HERE,fixture.CASES=original_here,original_cases
        self.assertEqual(hashes,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        self.assertEqual(len(results),6)

    @staticmethod
    def replace(path,old,new,count=1):
        source=path.read_text()
        if source.count(old)!=count:raise AssertionError('Mutation boundary changed: '+str(path))
        path.write_text(source.replace(old,new))


if __name__=='__main__':unittest.main()
