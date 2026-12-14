# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual thermal/policy/domain/supply implementations; kernel services are spies."""
import os
import hashlib
import json
import sys
from pathlib import Path
import resource
import subprocess
import tempfile
import unittest

HERE=Path(__file__).parent
CASES=('normal','cold','hot','duplicate','coalesced','reentrant','stop-during-sample',
    'no-monitor','disabled-monitor','two-monitors','no-zone','empty-zone','long-zone','no-sensor',
    'initial-read-fails','second-read-fails','initial-invalid','allocation-fails','module-going',
    'register-fails','qos-add-fails','qos-partial-add','qos-initial-update-fails',
    'worker-read-fails','worker-invalid','worker-qos-fails','qos-remove-fails','abort','abort-zero',
    'catalogue-mismatch','active-domain','refresh','refresh-read-fails','resume-cold','concurrent-stop',
    'gpu-client-failed','client-constraints-race','client-sensor-race','client-qos-race',
    'client-metadata-race','client-provider-first','client-provider-after','client-voltage-race')


class ThermalTests(unittest.TestCase):
    def test_actual_thermal_owner_with_calibrated_power_stack(self):
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        actors=[Path(__file__),HERE/'gpu_thermal_test.c',HERE/'gpu_opps_test.c',
            *[HERE/'fixtures'/name for name in ('gpu_thermal_boundary.h','gpu_opps_boundary.h',
                'gpu_domain_boundary.h','gpu_supply_test_boundary.h')],
            *[HERE.parent/'kernel-compat'/name for name in ('pen_gpu_supply.c','pen_gpu_supply.h',
                'pen_gpu_domain.c','pen_gpu_domain.h','pen_gpu_opps.c','pen_gpu_opps.h',
                'pen_gpu_thermal.c','pen_gpu_thermal.h')]]
        hashes={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
        with tempfile.TemporaryDirectory(prefix='pen-gpu-thermal-')as temporary:
            root=Path(temporary)
            for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h',
                         'module.h','mutex.h','of.h','slab.h','string.h','regulator/consumer.h',
                         'nvmem-consumer.h','pm_opp.h','thermal.h','notifier.h','pm_qos.h','workqueue.h'):
                path=root/'linux'/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text('#include "gpu_opps_boundary.h"\n')
            path=root/'soc/rockchip/rockchip_system_monitor.h';path.parent.mkdir(parents=True)
            path.write_text('#include "gpu_thermal_boundary.h"\n')
            binary=root/'thermal'
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-I'+str(root),'-I'+str(HERE/'fixtures'),'-I'+str(HERE.parent/'kernel-compat'),
                str(HERE/'gpu_thermal_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in CASES:
                with self.subTest(case=case):
                    done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode,0,done.stderr)
                    self.assertEqual(done.stderr,'')
        if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in hashes.items()):
            raise RuntimeError('Thermal fixture or production inputs changed during execution')
        return dict(cases=list(CASES),inputs_sha256=hashes,actual_thermal_policy_domain_supply=True,
            provider_scheduler_and_notifier_services_mocked=True,kernel_abi_accepted=False,hardware_accepted=False)


if __name__=='__main__':
    if sys.argv[1:]==['--receipt']:
        print(json.dumps(ThermalTests().test_actual_thermal_owner_with_calibrated_power_stack(),indent=2))
    else:unittest.main()
