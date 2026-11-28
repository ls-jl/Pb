"""Execute production profile enumeration; native/Chromium boundaries mocked."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


class DecoderCapabilities(unittest.TestCase):
    def test_actual_profiles_require_successful_native_contexts(self):
        source=(ROOT/'chromium/embedder/pen_mpp_video_decoder.cc').read_text()
        actual=method(source,'SupportedVideoDecoderConfigs CodecConfigs(')+'\n'+method(source,'SupportedVideoDecoderConfigs PenMppVideoDecoder::GetSupportedConfigs(')
        template=Path(__file__).with_name('mpp_decoder_capabilities_fixture.cc').read_text()
        probe=(ROOT/'chromium/platform/media/pen-mpp-decoder-library.h').read_text()
        code=template.replace('PRODUCTION_CONFIGS',actual).replace('PRODUCTION_PROBE',
            method(probe,'MppDecodeCapabilities ProbeMppDecoder('))
        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
        with tempfile.TemporaryDirectory(prefix='mpp-decoder-capabilities-') as temporary:
            path=Path(temporary)/'test.cc';binary=path.with_suffix('');path.write_text(code)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/media'),
                str(path),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=env)


if __name__=='__main__':unittest.main()
