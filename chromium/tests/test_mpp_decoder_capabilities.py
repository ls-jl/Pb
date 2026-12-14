# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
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
