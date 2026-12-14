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
"""Execute the real shim through the dynamic loader; vendor calls are fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
FIXTURE=Path(__file__).with_name('gbm_native_api_fixture.c')
FD_FIXTURE=Path(__file__).with_name('gbm_fd_ownership_fixture.c')


class NativeGBMTests(unittest.TestCase):
    def test_device_fd_ownership_capacity_parallel_misses_and_failures(self):
        cases=('overflow','concurrent_fallback','concurrent_create','concurrent_destroy',
            'concurrent_missing_destroy',
            'allocation_failure','vendor_failure','missing_create','missing_get','missing_destroy')
        for sanitized in (False,True):
            with self.subTest(sanitized=sanitized),tempfile.TemporaryDirectory(prefix='pen-gbm-fd-') as directory:
                binary=Path(directory)/'test'
                common=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror']
                if sanitized:common+=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
                subprocess.run([*common,'-fno-pie','-no-pie',str(FD_FIXTURE),
                    str(PROJECT/'chromium/gpu/mali-gbm-compat.c'),
                    '-Wl,--wrap=dlsym','-Wl,--wrap=malloc','-Wl,--wrap=free','-Wl,--wrap=close',
                    '-ldl','-lpthread','-o',str(binary)],check=True,timeout=30)
                environment={key:value for key,value in os.environ.items() if key not in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT')}
                environment.update(ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
                for case in cases:
                    with self.subTest(case=case):
                        result=subprocess.run([str(binary),case],env=environment,
                            capture_output=True,text=True,timeout=10)
                        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_native_preference_legacy_fallback_failures_and_parallel_resolution(self):
        for sanitized in (False,True):
            with self.subTest(sanitized=sanitized),tempfile.TemporaryDirectory(prefix='pen-gbm-native-') as directory:
                root=Path(directory)
                common=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror']
                if sanitized:common+=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
                subprocess.run([*common,'-shared','-fPIC',str(PROJECT/'chromium/gpu/mali-gbm-compat.c'),
                    '-ldl','-lpthread','-o',str(root/'libshim.so')],check=True,timeout=30)
                subprocess.run([*common,'-shared','-fPIC','-DFAKE_GBM_FOREIGN',str(FIXTURE),
                    '-o',str(root/'libforeign.so')],check=True,timeout=30)
                for variant in range(9):
                    subprocess.run([*common,'-shared','-fPIC',f'-DFAKE_GBM_VENDOR={variant}',str(FIXTURE),
                        '-Wl,-soname,libmali.so.1','-o',str(root/'libmali.so.1')],check=True,timeout=30)
                    subprocess.run([*common,'-fno-pie','-no-pie',str(FIXTURE),'-L'+str(root),
                        '-Wl,-rpath,$ORIGIN','-Wl,--no-as-needed','-lshim','-lforeign',
                        '-l:libmali.so.1','-lpthread','-o',str(root/'test')],check=True,timeout=30)
                    environment={key:value for key,value in os.environ.items() if key not in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT')}
                    environment.update(ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
                    result=subprocess.run([str(root/'test'),str(variant)],env=environment,
                        capture_output=True,text=True,timeout=10)
                    self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
