# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Closed diagnostic profile selection, never a configurable module allowlist."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
import gpu_owner_inputs as inputs


class DiagnosticOwnerTests(unittest.TestCase):
    def test_parent_thermal_helper_is_not_current_profile(self):
        parent='35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554'
        for diagnostic in (False,True):
            self.assertNotEqual(inputs.pins(diagnostic=diagnostic)['pen_gpu_power.ko']['sha256'],parent,
                'Current owner must not admit the helper with the reproduced thermal-retention defect')

    def test_explicit_profile_has_distinct_fixed_module_source_and_policy_pins(self):
        normal=inputs.pins();diagnostic=inputs.pins(diagnostic=True)
        self.assertEqual(normal['pen_gpu_power.ko'],diagnostic['pen_gpu_power.ko'])
        self.assertEqual(normal['pen_gpu_power.ko']['sha256'],
            'fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31')
        self.assertEqual(diagnostic['pen_gpu_power.ko']['sha256'],
            'fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31')
        self.assertEqual(normal['pen_gpu_platform.ko'],diagnostic['pen_gpu_platform.ko'])
        self.assertNotEqual(normal['bifrost_kbase.ko'],diagnostic['bifrost_kbase.ko'])
        self.assertEqual(diagnostic['bifrost_kbase.ko']['sha256'],
            'e9c380d4a8ae88b5547a5a37af2aaf7690b3ca513912ef0f6619a230a3a1f4b3')
        self.assertNotEqual(diagnostic['bifrost_kbase.ko']['sha256'],
            'a1608a6c258fe545b4e72d21575b146efe7426724e2e06c6d23ece53b01dde3b',
            'Retired-off cleanup qualification must not reuse the previous diagnostic KO')
        self.assertNotEqual(inputs.source_pins(),inputs.source_pins(diagnostic=True))
        for value in ('yes',1,None):
            with self.assertRaises(AssertionError):inputs.pins(diagnostic=value)

    def test_builder_requires_matched_inputs_before_creating_any_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'unused'
            done=subprocess.run([sys.executable,str(PROJECT/'chromium/scripts/build_native_gpu_owner.py'),
                '--diagnostic-fault','--build-root',str(output)],capture_output=True,text=True,timeout=5)
            self.assertEqual(done.returncode,2,done.stderr)
            self.assertIn('requires matching',done.stderr)
            self.assertFalse(output.exists())

    def test_both_real_headers_keep_the_same_measured_board_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'profiles.cc';binary=Path(directory)/'profiles'
            source.write_text('''#include <cassert>
#include <cstring>
#define pen production_pen
#include "pen-gpu-stock-profile.h"
#undef pen
#include "pen-gpu-diagnostic-profile.h"
int main() {
  for (unsigned i=0;i<2;++i) {
    assert(!std::strcmp(pen::gpu::kTargets[i].compatible,production_pen::gpu::kTargets[i].compatible));
    assert(!std::strcmp(pen::gpu::kTargets[i].boot,production_pen::gpu::kTargets[i].boot));
    assert(pen::gpu::kTargets[i].enabled==production_pen::gpu::kTargets[i].enabled);
  }
  assert(std::strcmp(pen::gpu::kKernelPolicy,production_pen::gpu::kKernelPolicy));
}
''')
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/runtime'),
                str(source),'-o',str(binary)],check=True,capture_output=True,text=True,timeout=30)
            done=subprocess.run([str(binary)],capture_output=True,text=True,timeout=5,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(done.returncode,0,done.stderr)


if __name__=='__main__':unittest.main()
