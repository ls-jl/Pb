import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class PerfCapabilityTest(unittest.TestCase):
    def test_real_probe_never_enables_samples_or_attaches_and_closes_its_only_fd(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'probe'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(project/'tools/diagnostics'),str(Path(__file__).with_name('perf_capability_test.c')),
                '-o',str(binary)],check=True)
            done=subprocess.run([str(binary)],capture_output=True,text=True,check=True,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            rows=[json.loads(line) for line in done.stdout.splitlines()]
            self.assertEqual(len(rows),4)
            self.assertEqual([r['available'] for r in rows],[False,False,True,True])
            self.assertEqual([r['errno'] for r in rows],[38,1,0,0])
            self.assertEqual([r['closed'] for r in rows],[True,True,True,False])
            self.assertEqual(rows[-1]['close_errno'],9)
            self.assertTrue(all(r['enabled'] is False and r['sampled'] is False for r in rows))


if __name__=='__main__':unittest.main()
