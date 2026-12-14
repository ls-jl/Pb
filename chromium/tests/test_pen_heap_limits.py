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
"""Actual allocator arithmetic, not kernel DMA/FD lifetime acceptance."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class Limits(unittest.TestCase):
    def test_production_limits(self):
        for sanitized in (False, True):
            with self.subTest(sanitized=sanitized), tempfile.TemporaryDirectory(prefix='pen-heap-limits-') as work:
                binary=Path(work)/'limits'
                command=[os.environ.get('CC','cc'),'-std=c11','-Wall','-Wextra','-Werror','-O1',
                         '-fno-pie','-no-pie']
                if sanitized:command+=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
                command += [str(Path(__file__).with_name('pen_heap_limits_test.c')),'-o',str(binary)]
                subprocess.run(command,check=True,timeout=30)
                subprocess.run([str(binary)],check=True,timeout=10,env={**os.environ,
                    'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})


if __name__=='__main__':unittest.main()
