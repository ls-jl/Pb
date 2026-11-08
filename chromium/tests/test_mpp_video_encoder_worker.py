"""Execute the exact production Worker with native ABI faults under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


class EncoderWorker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='mpp-vea-worker-')
        cls.addClassCleanup(cls.temporary.cleanup)
        source=(ROOT/'chromium/embedder/pen_mpp_video_encoder.cc').read_text()
        worker=method(source,'class PenMppVideoEncoder::Worker ')
        code=Path(__file__).with_name('mpp_video_encoder_worker_fixture.cc').read_text().replace('PRODUCTION_WORKER',worker+';')
        path=Path(cls.temporary.name)/'test.cc';cls.binary=path.with_suffix('');path.write_text(code)
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/encoder'),
            str(path),'-o',str(cls.binary)],check=True,timeout=60)

    def run_case(self,name):
        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
        subprocess.run([str(self.binary),name],check=True,timeout=15,env=env)

    def test_capacity_is_bounded_before_allocation(self):self.run_case('capacity')
    def test_output_is_bounded_before_copy(self):self.run_case('output')
    def test_rates_apply_level_and_commit_worker_config_only_on_success(self):self.run_case('rates')
    def test_valid_outputs_input_lifetime_cancellation_and_load_failures(self):self.run_case('valid')


if __name__=='__main__':unittest.main()
