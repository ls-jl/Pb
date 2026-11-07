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
