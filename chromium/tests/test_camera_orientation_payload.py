# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the actual patched packing method with asymmetric pixel bytes.

Only Chromium span/storage boundaries are mocked. This does not establish sensor
optics, website CSS, GPU texture presentation or a physical camera fix.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

SUPPORT = r'''
#include "media/capture/video/linux/v4l2_capture_payload.h"
#include <algorithm>
#include <cassert>
#include <cstring>
#include <span>
#include <vector>
#define UNSAFE_BUFFERS(...) __VA_ARGS__
namespace base {
template<class T> class span {
 public:
  span(T* data, size_t size) : value_(data, size) {}
  template<class Alloc> span(std::vector<T, Alloc>& data) : value_(data) {}
  span subspan(size_t offset, size_t count) const {
    assert(offset <= value_.size() && count <= value_.size() - offset);
    return {value_.data() + offset, count};
  }
  T* data() const { return value_.data(); }
  template<class U> void copy_from(span<U> source) {
    assert(value_.size() == source.value_.size());
    std::memcpy(value_.data(), source.data(), value_.size());
  }
  template<class U> void copy_from_mirrored(span<U> source) {
    assert(value_.size() == source.value_.size());
    std::reverse_copy(source.value_.begin(), source.value_.end(), value_.begin());
  }
 private:
  template<class U> friend class span;
  std::span<T> value_;
};
}
namespace media {
class V4L2CaptureDelegate {
 public:
  struct BufferTracker {
    struct Map { uint8_t* start = nullptr; size_t length = 0; };
    bool Prepare(const v4l2_buffer&, const std::array<v4l2_plane, VIDEO_MAX_PLANES>&,
                 const v4l2_format&);
    unsigned count_ = 0;
    std::array<Map, VIDEO_MAX_PLANES> maps_{};
    const uint8_t* frame_start_ = nullptr;
    size_t payload_size_ = 0;
    std::vector<uint8_t> packed_;
  };
};
'''

CASES = r'''
}
int main() {
  using namespace media;
  constexpr unsigned width = 6, height = 4;
  // Distinct columns, rows and UV pairs expose either reflection and U/V swaps.
  std::vector<uint8_t> expected;
  for (unsigned y = 0; y < height; ++y)
    for (unsigned x = 0; x < width; ++x) expected.push_back(20 + 19*y + 7*x);
  for (unsigned y = 0; y < height/2; ++y)
    for (unsigned x = 0; x < width; ++x) expected.push_back(101 + 23*y + 11*x);
  for (bool multi : {false, true}) for (bool separate : {false, true})
      for (bool padded : {false, true}) for (unsigned offset : {0u, 3u}) {
    if (!multi && (separate || offset)) continue;
    unsigned stride = width + (padded ? 4 : 0);
    unsigned count = separate ? 2 : 1;
    std::array<std::vector<uint8_t>, VIDEO_MAX_PLANES> storage;
    std::array<v4l2_plane, VIDEO_MAX_PLANES> planes{};
    v4l2_format format{};
    format.type = multi ? V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE : V4L2_BUF_TYPE_VIDEO_CAPTURE;
    auto fourcc = separate ? V4L2_PIX_FMT_NV12M : V4L2_PIX_FMT_NV12;
    if (multi) {
      auto& image = format.fmt.pix_mp;
      image.width=width; image.height=height; image.field=V4L2_FIELD_NONE;
      image.pixelformat=fourcc; image.num_planes=count;
    } else {
      auto& image = format.fmt.pix;
      image.width=width; image.height=height; image.field=V4L2_FIELD_NONE;
      image.pixelformat=fourcc; image.bytesperline=stride;
    }
    V4L2CaptureDelegate::BufferTracker tracker;
    tracker.count_=count;
    for (unsigned i=0;i<count;++i) {
      unsigned rows=separate ? (i ? height/2 : height) : height*3/2;
      storage[i].assign(offset+rows*stride, 0xee);
      tracker.maps_[i]={storage[i].data(), storage[i].size()};
      planes[i].data_offset=offset; planes[i].bytesused=storage[i].size();
      if (multi) {
        format.fmt.pix_mp.plane_fmt[i].bytesperline=stride;
        format.fmt.pix_mp.plane_fmt[i].sizeimage=storage[i].size();
      } else format.fmt.pix.sizeimage=storage[i].size();
      for (unsigned y=0;y<rows;++y) for (unsigned x=0;x<width;++x)
        storage[i][offset+y*stride+x]=expected[(i ? width*height : 0)+y*width+x];
    }
    v4l2_buffer buffer{};buffer.bytesused=storage[0].size();
    assert(tracker.Prepare(buffer,planes,format));
    assert(tracker.payload_size_==expected.size());
    assert(std::equal(expected.begin(),expected.end(),tracker.frame_start_));
    bool direct=!separate && !padded;
    assert((tracker.frame_start_==storage[0].data()+offset)==direct);
    if (!direct) assert(tracker.packed_.size()==expected.size());
    for (unsigned i=0;i<count;++i)
      for (unsigned row=0;row<(separate ? (i ? height/2 : height) : height*3/2);++row)
        for (unsigned x=width;x<stride;++x) assert(storage[i][offset+row*stride+x]==0xee);
  }
}
'''


def packing_method():
    patch = (ROOT / 'patches/0290-native-v4l2-multiplanar-streaming.patch').read_text()
    section = patch.split('diff --git a/media/capture/video/linux/v4l2_capture_delegate.cc ', 1)[1]
    section = section.split('\ndiff --git ', 1)[0]
    postimage = '\n'.join(line[1:] for line in section.splitlines()
                          if line.startswith((' ', '+')) and not line.startswith('+++'))
    start = postimage.index('bool V4L2CaptureDelegate::BufferTracker::Prepare(')
    opening = postimage.index('{', start)
    depth = 0
    for index in range(opening, len(postimage)):
        depth += (postimage[index] == '{') - (postimage[index] == '}')
        if depth == 0:
            return postimage[start:index + 1]
    raise AssertionError('Unterminated production method')


class CameraOrientationPayloadTests(unittest.TestCase):
    def test_actual_packer_preserves_handedness_and_rejects_mirror_mutation(self):
        method = packing_method()
        self.assertEqual(method.count('.copy_from('), 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for patch, header in (
                ('0280-native-v4l2-camera-discovery.patch', 'v4l2_capture_capabilities.h'),
                ('0290-native-v4l2-multiplanar-streaming.patch', 'v4l2_capture_payload.h')):
                subprocess.run(['git', 'apply', '--include=media/capture/video/linux/' + header,
                                str(ROOT / 'patches' / patch)], cwd=path, check=True)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                       UBSAN_OPTIONS='halt_on_error=1')
            for name, body, succeeds in (
                ('production', method, True),
                ('horizontal-negative', method.replace('.copy_from(', '.copy_from_mirrored('), False),
                ('vertical-negative', method.replace('row.offset + line * row.stride',
                    'row.offset + (row.rows - 1 - line) * row.stride'), False)):
                source = path / (name + '.cc')
                source.write_text(SUPPORT + body + CASES)
                binary = path / name
                subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                                '-I' + str(path), str(source), '-o', str(binary)], check=True, timeout=30)
                result = subprocess.run([str(binary)], env=env, capture_output=True, timeout=10)
                if succeeds:
                    self.assertEqual(result.returncode, 0, result.stderr.decode())
                else:
                    self.assertNotEqual(result.returncode, 0, 'Asymmetric fixture missed a reflection')
                    self.assertIn(b'std::equal', result.stderr, 'Negative control failed for another reason')


if __name__ == '__main__':
    unittest.main()
