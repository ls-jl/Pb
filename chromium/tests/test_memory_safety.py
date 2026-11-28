"""Production memory reader, emergency state and real child OOM ownership."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class MemorySafety(unittest.TestCase):
    def test_production(self):
        for sanitized in (False, True):
            with self.subTest(sanitized=sanitized), tempfile.TemporaryDirectory() as work:
                binary=Path(work)/'memory-safety'
                command=['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fno-pie','-no-pie']
                if sanitized:command+=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
                subprocess.run(command+[str(Path(__file__).with_name('memory_safety_test.cc')),'-o',str(binary)],check=True,timeout=30)
                subprocess.run([str(binary)],check=True,timeout=10,env={**os.environ,
                    'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})


if __name__=='__main__':unittest.main()
