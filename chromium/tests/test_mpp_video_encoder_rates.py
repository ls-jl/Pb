"""Execute real VEA config/rate methods with codec and async-task boundaries."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


def method(source,signature):
    start=source.index(signature);position=source.index('{',start);depth=1;end=position+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]


class MppVideoEncoderRates(unittest.TestCase):
    def test_actual_config_update_and_async_failure_under_sanitizers(self):
        source=(ROOT/'chromium/embedder/pen_mpp_video_encoder.cc').read_text()
        template=Path(__file__).with_name('mpp_video_encoder_rates_fixture.cc').read_text()
        production={
            'PRODUCTION_RATE_MODE':method(source,'bool RateMode('),
            'PRODUCTION_NATIVE_CONFIG':method(source,'std::optional<PenEncodeConfig> PenMppVideoEncoder::NativeConfig('),
            'PRODUCTION_REQUEST':method(source,'void PenMppVideoEncoder::RequestEncodingParametersChange('),
            'PRODUCTION_RATE_CHANGED':method(source,'void PenMppVideoEncoder::RateChanged('),
            'PRODUCTION_APPLY_RATES':method(source,'void PenMppVideoEncoder::ApplyRates('),
            'PRODUCTION_INITIALIZED':method(source,'void PenMppVideoEncoder::Initialized('),
            'PRODUCTION_MAYBE_FLUSH':method(source,'void PenMppVideoEncoder::MaybeFlush('),
            'PRODUCTION_FLUSH':method(source,'void PenMppVideoEncoder::Flush('),
        }
        for name,value in production.items():template=template.replace(name,value)
        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
        with tempfile.TemporaryDirectory(prefix='mpp-vea-rates-') as temporary:
            path=Path(temporary)/'test.cc';binary=path.with_suffix('')
            path.write_text(template)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(ROOT/'chromium/encoder'),str(path),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=env)


if __name__=='__main__':unittest.main()
