# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute real initialization/enumeration methods with counted MPP boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


def run(source=None,output=None):
    source=source or ROOT/'chromium/embedder/pen_mpp_video_decoder.cc'
    original=source.read_bytes();text=original.decode()
    template=Path(__file__).with_name('mpp_decoder_initialize_fixture.cc').read_text()
    helper=method(text,'SupportedVideoDecoderConfigs CodecConfigs(') if 'SupportedVideoDecoderConfigs CodecConfigs(' in text else ''
    probe=(ROOT/'chromium/platform/media/pen-mpp-decoder-library.h').read_text()
    code=template.replace('PRODUCTION_PROBE',method(probe,'MppDecodeCapabilities ProbeMppDecoder(')
        ).replace('PRODUCTION_CODEC_CONFIGS',helper).replace('PRODUCTION_GET_CONFIGS',
        method(text,'SupportedVideoDecoderConfigs PenMppVideoDecoder::GetSupportedConfigs(')).replace('PRODUCTION_INITIALIZE',
        method(text,'void PenMppVideoDecoder::Initialize('))
    with tempfile.TemporaryDirectory(prefix='pen-decoder-initialize-') as directory:
        path=Path(directory)/'test.cc';binary=path.with_suffix('');path.write_text(code)
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/media'),str(path),'-o',str(binary)],check=True,timeout=60)
        result=subprocess.run([str(binary)],text=True,capture_output=True,timeout=15,
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    report=dict(kind='actual_decoder_initialization',source_sha256=hashlib.sha256(original).hexdigest(),
        methods_sha256=hashlib.sha256(code.encode()).hexdigest(),exit=result.returncode,stdout=result.stdout,stderr=result.stderr,
        limits='Production method bodies; Chromium config/task/clock/log/library and native MPP boundaries are explicit mocks, not whole-engine sanitizer or hardware/performance acceptance.')
    if output:
        with output.open('x') as handle:json.dump(report,handle,indent=2);handle.write('\n')
    print(json.dumps(report,indent=2));return result.returncode


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();raise SystemExit(run(args.source,args.output))
