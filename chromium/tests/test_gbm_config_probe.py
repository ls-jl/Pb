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
"""Actual finite probe/resource cleanup with controlled GBM and device IO."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class GbmConfigProbe(unittest.TestCase):
    def test_actual_probe_flags_results_errno_and_owned_resources(self):
        source = Path(__file__).with_name('pen-gbm-config-probe.c')
        fixture = source.with_name('gbm_config_probe_fixture.c')
        sdk = Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
        with tempfile.TemporaryDirectory(prefix='pen-gbm-config-') as directory:
            root = Path(directory)
            flags = ['-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                     '-idirafter',str(sdk/'usr/include'),'-I'+str(sdk/'usr/include/libdrm'),
                     '-fsanitize=address,undefined','-fno-pie','-no-pie']
            subprocess.run(['cc',*flags,'-Dmain=probe_main','-c',str(source),'-o',str(root/'probe.o')],check=True)
            binary = root/'fixture'
            subprocess.run(['cc',*flags,str(fixture),str(root/'probe.o'),
                            '-Wl,--wrap=open,--wrap=fstat,--wrap=close','-o',str(binary)],check=True)
            env = dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            for mode in ('bad-argv','open-failed','wrong-device','create-failed','usage','disagree','modifiers'):
                result = subprocess.run([str(binary),mode],capture_output=True,text=True,check=True,timeout=10,env=env)
                self.assertFalse(result.stderr)
                if mode in ('usage','disagree'):
                    value = json.loads(result.stdout)
                    self.assertEqual(value['version'],1);self.assertTrue(value['offscreen'])
                    rows = value['rows'];self.assertEqual(len(rows),16)
                    nv12 = [r for r in rows if r['format']==0x3231564e]
                    self.assertEqual(len(nv12),8)
                    self.assertTrue(all(r['support_errno']==0 for r in rows))
                    if mode=='disagree':self.assertTrue(all(r['declared_support']==1 and not r['allocated'] and r['allocation_errno']==22 for r in nv12))
                    else:self.assertTrue(all(r['allocated']==bool(r['declared_support']) for r in rows))
                elif mode=='modifiers':
                    value=json.loads(result.stdout);self.assertEqual(value['version'],2)
                    rows=value['rows'];self.assertEqual(len(rows),8)
                    self.assertTrue(all(r['api']=='modifiers' and r['flags_known'] is False and r['requested_modifier']==0 for r in rows))
                    nv12=[r for r in rows if r['format']==0x3231564e]
                    self.assertEqual([r['allocated'] for r in nv12],[False,True,True,True])
                    self.assertTrue(all(r['planes']==2 and r['returned_modifier']==0 for r in nv12 if r['allocated']))
                else:self.assertFalse(result.stdout)


if __name__=='__main__':unittest.main()
