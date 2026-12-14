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
"""Real native lease branch: bounded, no allocation, closes its fd on failures."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk_config import SDKConfig


class Lease(unittest.TestCase):
    def test_actual_lease_control_and_invalid_deadlines(self):
        with tempfile.TemporaryDirectory(prefix='pen-heap-lease-') as work:
            root=Path(work);binary=root/'lease';headers=root/'headers';headers.mkdir()
            include=SDKConfig().sysroot/'usr/include'
            for name in ('xf86drm.h','xf86drmMode.h'):shutil.copyfile(include/name,headers/name)
            shutil.copytree(include/'libdrm',headers/'libdrm')
            subprocess.run(['cc','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(headers),'-I'+str(headers/'libdrm'),str(Path(__file__).with_name('heap_lease_test.c')),
                '-l:libdrm.so.2','-o',str(binary)],check=True,timeout=30)
            def run(seconds,mode='stop'):
                done=subprocess.run([str(binary),'lease',seconds],capture_output=True,text=True,timeout=5,
                    env={**os.environ,'PEN_LEASE_CASE':mode,'ASAN_OPTIONS':'halt_on_error=1:detect_leaks=1',
                         'UBSAN_OPTIONS':'halt_on_error=1'})
                self.assertNotIn('Sanitizer',done.stderr)
                return done,[json.loads(v) for v in done.stdout.splitlines()]
            for seconds in ('15','300','900'):
                done,rows=run(seconds)
                self.assertEqual(done.returncode,0,done.stderr)
                self.assertEqual(rows[0]['heap_lease'],'ready')
                self.assertEqual(rows[-2],{'heap_lease':'released'})
                self.assertEqual(rows[-1],dict(opened=1,closed=1,ioctls=0,polls=1,reads=1,deadline=int(seconds)))
            for seconds in ('0','14','901','-1','junk','900x',''):
                done,rows=run(seconds)
                self.assertEqual(done.returncode,1)
                self.assertEqual(rows[-1],dict(opened=0,closed=0,ioctls=0,polls=0,reads=0,deadline=0))
            for mode in ('bad','eof','hup','error'):
                done,rows=run('300',mode)
                self.assertEqual(done.returncode,2,done.stderr)
                self.assertEqual(rows[-1]['closed'],1)
                self.assertEqual(rows[-1]['ioctls'],0)


if __name__=='__main__':unittest.main()
