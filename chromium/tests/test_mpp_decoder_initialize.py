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
