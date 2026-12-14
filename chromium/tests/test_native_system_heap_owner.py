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
"""Exercise actual native allocator owner with no real module/DRM operations."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


class SystemHeapOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=tempfile.TemporaryDirectory(prefix='pen-system-heap-owner-')
        cls.binary=Path(cls.build.name)/'owner'
        project=Path(__file__).resolve().parents[2]
        command=['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(project/'chromium/embedder')]
        command+=shlex.split(subprocess.check_output(['pkg-config','--cflags','glib-2.0'],text=True))
        command+=[str(Path(__file__).with_name('system_heap_owner_test.cc')),
            str(project/'chromium/embedder/pen_exit.cc'),
            '-Wl,--wrap=open,--wrap=openat,--wrap=lstat,--wrap=fstat,--wrap=close,--wrap=rmdir,--wrap=syscall',
            *shlex.split(subprocess.check_output(['pkg-config','--libs','glib-2.0'],text=True)),
            '-o',str(cls.binary)]
        done=subprocess.run(command,capture_output=True,text=True,timeout=90)
        if done.returncode:raise AssertionError(done.stderr)

    @classmethod
    def tearDownClass(cls):cls.build.cleanup()

    def test_actual_resource_ownership_and_fault_paths(self):
        modes=('normal','busy','wait','node','boot','denied','features-denied','tainted','foreign','hash','reject','unknown','journal','probe','cancel',
                'mdev','devtmpfs','unsafe-mode','node-group',
                'entry-policy','entry-protocol','entry-marker','entry-diagnostics','entry-timeout','entry-mode')
        for mode in modes + tuple('legacy-'+name for name in modes):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory(prefix='pen-heap-fake-') as root:
                done=subprocess.run([str(self.binary),root,mode],capture_output=True,text=True,timeout=5,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(done.returncode,0,done.stderr)
                self.assertIn(mode+' passed',done.stdout)


if __name__=='__main__':unittest.main()
