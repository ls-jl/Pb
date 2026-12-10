"""Run the actual policy and queue predicates under ASan and UBSan."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

class PerformancePolicyTest(unittest.TestCase):
    def test_native_policy(self):
        source=Path(__file__).with_name('performance_policy_test.cc')
        with tempfile.TemporaryDirectory(prefix='pb-performance-') as directory:
            binary=Path(directory)/'policy-test'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',str(source),
                '-ldl','-pthread','-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=30,
                env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                    UBSAN_OPTIONS='halt_on_error=1'))

if __name__=='__main__':unittest.main()
