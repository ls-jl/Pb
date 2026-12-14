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
"""Sanitize the production hardware encoder with public-ABI fault injection."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_direct_mpp import pinned_source

PROJECT=Path(__file__).resolve().parents[1]


class MppEncoderTests(unittest.TestCase):
    def test_actual_adapter_ownership_and_faults(self):
        source=pinned_source()
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'encoder-test'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(source/'inc'),
                str(PROJECT/'encoder/pen_mpp_encoder.cc'),str(PROJECT/'tests/mpp_encoder_test.cc'),
                '-pthread','-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=15,stdin=subprocess.DEVNULL,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_c_header(self):
        subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fsyntax-only',
            '-x','c',str(PROJECT/'encoder/pen_mpp_encoder.h')],check=True,timeout=10)


if __name__=='__main__':unittest.main()
