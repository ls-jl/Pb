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
"""Execute the complete production PMU reader with individual DT/bus faults."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE=Path(__file__).parent
CASES=('normal','explicit-width','unrelated-transitions','null-gpu','machine','gpu-compatible',
       'domain-count','domain-id','domain-missing','provider-missing','provider-compatible','provider-disabled',
       'domain-cells','pmu-missing','pmu-disabled','pmu-compatible','not-syscon','big-endian','reg-width',
       'root-missing','translated-bus','address-cells','size-cells','reg-count','reg-address','reg-size',
       'reg-high-address','reg-high-size','reg-error','property-error','map-error','map-null',
       *('read-'+str(i)for i in range(8)),*('change-'+str(i)for i in range(4)),*('on-'+str(i)for i in range(4)))


def run():
    paths=[Path(__file__),HERE/'gpu_pmu_test.c',HERE.parent/'kernel-compat/pen_gpu_pmu.c',HERE.parent/'kernel-compat/pen_gpu_pmu.h']
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths}
    with tempfile.TemporaryDirectory(prefix='pen-gpu-pmu-')as tmp:
        root=Path(tmp)
        for name in ('err.h','errno.h','kernel.h','mfd/syscon.h','of.h','regmap.h','string.h'):
            p=root/'linux'/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text('#include_next <linux/errno.h>\n'if name=='errno.h'else '/* Test boundary is declared before production source. */\n')
        binary=root/'pmu'
        subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-O0','-g',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(root),str(HERE/'gpu_pmu_test.c'),'-o',str(binary)],check=True,timeout=30)
        for case in CASES:
            done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=5,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=s for p,s in inputs.items()):
        raise RuntimeError('PMU sources changed during test')
    return dict(cases=list(CASES),inputs_sha256=inputs,production_reader_tested=True,
        dt_and_regmap_services_mocked=True,hardware_accepted=False,dma_quiescence_proven=False)


class PMUTests(unittest.TestCase):
    def test_actual_pmu_snapshot(self):run()


if __name__=='__main__':
    if '--receipt' in __import__('sys').argv:print(json.dumps(run(),indent=2))
    else:unittest.main()
