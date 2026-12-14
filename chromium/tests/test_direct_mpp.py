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
"""Sanitize the actual direct adapter against the pinned public Rockchip ABI."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from media_source import verify_checkout


def pinned_source():
    source = Path(os.environ.get('CHROMIUM_PEN_ROOT', '/srv/Pb-build/Pb')) / 'sources/mpp'
    verify_checkout('mpp', source)
    return source


class DirectMppTests(unittest.TestCase):
    def test_production_context_free_factory_policy_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'vpu-factory-policy-test'
            subprocess.run([os.environ.get('HOST_CXX','c++'),'-std=c++17','-O1','-g',
                '-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(PROJECT/'tests/vpu_factory_policy_test.cc'),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,stdin=subprocess.DEVNULL,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_shared_memory_policy_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'shared-memory-policy-test'
            subprocess.run([os.environ.get('HOST_CXX','c++'),'-std=c++17','-O1','-g',
                '-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(PROJECT/'tests/shared_memory_policy_test.cc'),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,stdin=subprocess.DEVNULL,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_cpu_copy_and_access_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'mpp-cpu-copy-test'
            subprocess.run([os.environ.get('HOST_CXX','c++'),'-std=c++20','-O1','-g',
                '-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(PROJECT/'media'),str(PROJECT/'tests/mpp_cpu_copy_test.cc'),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,stdin=subprocess.DEVNULL,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_wait_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'mpp-work-test'
            subprocess.run([os.environ.get('HOST_CXX', 'c++'), '-std=c++20', '-O1', '-g',
                '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                str(PROJECT/'tests/mpp_work_test.cc'), '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, stdin=subprocess.DEVNULL,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_frame_lifetimes_and_faults(self):
        source = pinned_source()
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'direct-mpp-test'
            allocator = Path(directory) / 'allocator.o'
            subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-I'+str(source/'inc'),
                '-c',str(PROJECT/'media/pen_mpp_allocator.c'),'-o',str(allocator)],check=True,timeout=30)
            subprocess.run([os.environ.get('HOST_CXX', 'c++'), '-std=c++20', '-O1', '-g',
                '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(source / 'inc'), str(PROJECT / 'media/pen_mpp.cc'),
                str(PROJECT / 'tests/direct_mpp_test.cc'), str(allocator), '-pthread', '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10, stdin=subprocess.DEVNULL,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))

    def test_public_header_is_c_compatible(self):
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsyntax-only',
                        '-x', 'c', str(PROJECT / 'media/pen_mpp.h')], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
