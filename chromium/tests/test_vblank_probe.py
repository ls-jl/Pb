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
"""Exercise diagnostic argument handling without opening a real DRM device."""
from pathlib import Path
import os
import json
import errno
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


class VblankProbeTests(unittest.TestCase):
    def test_real_probe_query_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            program=Path(temporary)/'probe-test'
            subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-idirafter','/srv/Pb-build/sdk/debian12-arm64/usr/include',
                '-I/srv/Pb-build/sdk/debian12-arm64/usr/include/libdrm',
                str(ROOT/'chromium/tests/pen-vblank-probe-test.c'),'-o',str(program)],check=True,timeout=30)
            environment=dict(os.environ,LC_ALL='C',ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            for scenario in ('good','wrap','later','unsupported','future','mismatch','backwards','zero','query-failed','denied'):
                with self.subTest(scenario=scenario):
                    result=subprocess.run([str(program),scenario],env=environment,stdin=subprocess.DEVNULL,
                        capture_output=True,text=True,timeout=3)
                    accepted=scenario in ('good','wrap','later','unsupported')
                    self.assertEqual(result.returncode,0 if accepted else 1,result.stderr)
                    if not accepted:
                        self.assertFalse(result.stdout)
                        expected='Permission denied' if scenario=='denied' else 'Operation not supported' if scenario=='query-failed' else 'Protocol error'
                        self.assertIn(expected,result.stderr)
                        continue
                    value=json.loads(result.stdout)
                    query=value['sequence_query']
                    self.assertEqual(query['supported'],scenario!='unsupported')
                    self.assertEqual(query['samples'],0 if scenario=='unsupported' else 5)
                    self.assertEqual(query['errno'],0 if scenario!='unsupported' else errno.EOPNOTSUPP)
                    self.assertTrue(value['monotonic_timestamps'])
                    self.assertGreater(value['driver_hz'],58)
                    self.assertLess(value['driver_hz'],59)
                    if scenario=='later':self.assertGreater(query['mean_ms'],17)
                    elif scenario!='unsupported':self.assertLess(query['max_ms'],.01)

    def test_arguments_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            program=Path(temporary)/'probe'
            subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-idirafter','/srv/Pb-build/sdk/debian12-arm64/usr/include',
                '-I/srv/Pb-build/sdk/debian12-arm64/usr/include/libdrm',
                str(ROOT/'tools/diagnostics/pen_vblank_probe.c'),'-l:libdrm.so.2','-o',str(program)],check=True,timeout=30)
            environment=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            for arguments in ([],['/dev/dri/card0'],['/tmp/not-drm','120'],['/dev/dri/card','120'],
                ['/dev/dri/card0/../../file','120'],['/dev/dri/card0','0'],['/dev/dri/card0','241'],
                ['/dev/dri/card0','999999999999999999999999999999999999999999'],['/dev/dri/card0','bad']):
                with self.subTest(arguments=arguments):
                    result=subprocess.run([str(program),*arguments],env=environment,stdin=subprocess.DEVNULL,
                        capture_output=True,text=True,timeout=3)
                    self.assertEqual(result.returncode,2,result.stderr)


if __name__=='__main__':unittest.main()
