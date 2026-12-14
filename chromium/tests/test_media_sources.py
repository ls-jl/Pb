#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile production splitter code with an API mock to catch boundary regressions."""
import os
import resource
import signal
import subprocess
import tempfile
from pathlib import Path

source = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
text = (source / 'media/gpu/v4l2/v4l2_vda_helpers.cc').read_text()
start = text.index('bool H264InputBufferFragmentSplitter::AdvanceFrameFragment(')
end = text.index('\nvoid H264InputBufferFragmentSplitter::Reset()', start)
function = text[start:end]
prefix = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <span>
namespace base { template<class T> using span = std::span<T>; using std::to_address; }
#define DCHECK(x) assert(x)
#define NOTREACHED() abort()
struct H264NALU {
  enum {kNonIDRSlice, kIDRSlice, kSEIMessage, kSPS, kPPS, kAUD, kEOSeq,
    kEOStream, kFiller, kSPSExt, kPrefix, kSubsetSPS, kDPS, kReserved17, kReserved18};
  int nal_unit_type = kIDRSlice;
  base::span<const uint8_t> data;
};
struct H264Parser {
  enum Result {kInvalidStream, kUnsupportedStream, kEOStream, kOk};
  base::span<const uint8_t> bytes;
  bool used = false;
  void SetStream(const uint8_t *p, size_t n) { bytes = {p, n}; used = false; }
  Result AdvanceToNextNALU(H264NALU *nalu) {
    if (used || bytes.empty()) return kEOStream;
    used = true; nalu->data = bytes; return kOk;
  }
};
struct H264InputBufferFragmentSplitter {
  std::unique_ptr<H264Parser> h264_parser_ = std::make_unique<H264Parser>();
  bool partial_frame_pending_ = false;
  bool AdvanceFrameFragment(base::span<const uint8_t>, size_t *);
};
'''
suffix = r'''
int main() {
  { H264InputBufferFragmentSplitter s; size_t end = 99;
    const uint8_t one[] = {0x65};
    assert(!s.AdvanceFrameFragment(one, &end)); }
  { H264InputBufferFragmentSplitter s; size_t end = 99;
    const uint8_t two[] = {0x65, 0x80};
    assert(s.AdvanceFrameFragment(two, &end)); assert(end == 2); }
  { H264InputBufferFragmentSplitter s; size_t end = 99;
    assert(s.AdvanceFrameFragment({}, &end)); assert(end == 0); }
  puts("production H264 splitter: truncated/valid/empty boundaries pass");
}
'''
with tempfile.TemporaryDirectory(dir='/srv/Pb-build/Pb/build', prefix='splitter-test-') as temp:
    path = Path(temp)
    (path / 'test.cc').write_text(prefix + function + suffix)
    subprocess.run([os.environ.get('HOST_CXX', 'g++'), '-std=c++23', '-O1', '-g',
        '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
        '-fno-pie', '-no-pie',
        str(path / 'test.cc'), '-o', str(path / 'test')], check=True)
    env = dict(os.environ)
    env.setdefault('ASAN_OPTIONS', 'abort_on_error=1:handle_segv=0')
    with (path / 'test.log').open('wb') as log:
        child = subprocess.Popen([str(path / 'test')], env=env, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True,
            preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536)))
        try:
            code = child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            raise RuntimeError('Sanitizer test exceeded 10s')
    print((path / 'test.log').read_text(errors='replace')[:4000])
    assert code == 0, f'Sanitizer test failed: {code}'
print('API-mock regression only; not a replacement for parser/MPP/pixel tests')
