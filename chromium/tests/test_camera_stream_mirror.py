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
"""Scoped production policy/converter tests; no physical optical acceptance."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PINNED = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
DECLARATION = '''#pragma once
#include <cstdint>
namespace libyuv { int NV12Mirror(const uint8_t*,int,const uint8_t*,int,
uint8_t*,int,uint8_t*,int,int,int); }
'''


class CameraStreamMirrorTests(unittest.TestCase):
    def test_actual_child_switch_router_does_not_enable_other_processes(self):
        source = (ROOT/'embedder/pen_browser_client.cc').read_text()
        start = source.index('void BrowserClient::AppendExtraCommandLineSwitches(')
        opening = source.index('{', start)
        depth = 0
        for index in range(opening, len(source)):
            depth += (source[index] == '{') - (source[index] == '}')
            if depth == 0:
                method = source[start:index + 1]
                break
        fixture = r'''
#include <cassert>
#include <map>
#include <string>
namespace base {
struct CommandLine {
  std::map<std::string,std::string> values;
  static CommandLine* ForCurrentProcess() {static CommandLine value; return &value;}
  std::string GetSwitchValueASCII(const char* name) const {
    auto at=values.find(name);return at==values.end()?"":at->second;
  }
  template<size_t N> void CopySwitchesFrom(const CommandLine& from,const char* const (&names)[N]) {
    for (auto* name:names) if (from.values.count(name)) values[name]=from.values.at(name);
  }
  void AppendSwitchASCII(const char* name,const std::string& value) {values[name]=value;}
  bool HasSwitch(const char* name) const {return values.count(name);}
  void AppendSwitch(const char* name) {values[name]="";}
};
}
namespace extensions_content { void AppendExtraCommandLineSwitches(base::CommandLine*,int) {} }
namespace pen {
std::string selected;
unsigned checks=0;
std::string CameraStreamMirrorSource() {++checks;return selected;}
struct BrowserClient {void AppendExtraCommandLineSwitches(base::CommandLine*,int);};
'''
        cases = r'''
}
int main() {
  using namespace pen;
  BrowserClient client;
  auto& parent=base::CommandLine::ForCurrentProcess()->values;
  parent["pen-camera-current-format"]="/dev/video30";
  parent["pen-camera-stream-mirror-x"]="/dev/foreign";
  selected="/dev/video30";
  for (auto type:{"renderer","gpu-process","zygote","utility"}) {
    base::CommandLine child;child.values["type"]=type;
    if (std::string(type)=="utility") child.values["utility-sub-type"]="network.mojom.NetworkService";
    client.AppendExtraCommandLineSwitches(&child,1);
    assert(!child.values.count("pen-camera-stream-mirror-x"));
    assert(!child.values.count("pen-camera-current-format"));
  }
  assert(checks==0);
  base::CommandLine capture;capture.values["type"]="utility";
  capture.values["utility-sub-type"]="video_capture.mojom.VideoCaptureService";
  client.AppendExtraCommandLineSwitches(&capture,1);
  assert(checks==1 && capture.values.at("pen-camera-stream-mirror-x")=="/dev/video30");
  assert(capture.values.at("pen-camera-current-format")=="/dev/video30");
  selected.clear();capture.values.erase("pen-camera-stream-mirror-x");
  client.AppendExtraCommandLineSwitches(&capture,1);
  assert(checks==2 && !capture.values.count("pen-camera-stream-mirror-x"));
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path/'router.cc').write_text(fixture + method + cases)
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            str(path/'router.cc'), '-o', str(path/'router')], check=True, timeout=30)
            subprocess.run([str(path/'router')], check=True, timeout=10)

    def compile_run(self, real):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            header = 'media/capture/video/linux/v4l2_camera_stream_orientation.h'
            subprocess.run(['git', 'apply', '--include=' + header,
                            str(ROOT/'patches/0640-scoped-camera-stream-orientation.patch')],
                           cwd=path, check=True)
            compiler_header = path/'base/compiler_specific.h'
            compiler_header.parent.mkdir()
            compiler_header.write_text('#pragma once\n#define UNSAFE_BUFFERS(...) __VA_ARGS__\n')
            command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                       '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                       '-I' + str(path), '-I' + str(ROOT/'embedder'),
                       str(ROOT/'tests/camera_stream_mirror_test.cc')]
            if real:
                libyuv = PINNED/'third_party/libyuv'
                command += ['-DPEN_REAL_LIBYUV', '-DLIBYUV_DISABLE_X86',
                            '-DLIBYUV_DISABLE_NEON', '-DLIBYUV_DISABLE_LSX', '-DLIBYUV_DISABLE_RVV',
                            '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                            '-I' + str(PINNED), '-I' + str(libyuv/'include'),
                            str(libyuv/'source/planar_functions.cc'), str(libyuv/'source/row_common.cc')]
            else:
                include = path/'third_party/libyuv/include/libyuv/planar_functions.h'
                include.parent.mkdir(parents=True);include.write_text(DECLARATION)
            binary = path/'test'
            subprocess.run([*command, '-o', str(binary)], check=True, timeout=120)
            subprocess.run([str(binary)], check=True, timeout=15,
                           env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                                    UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_policy_and_conversion_with_explicit_dependency_boundary(self):
        self.compile_run(False)

    @unittest.skipUnless((PINNED/'third_party/libyuv/source/planar_functions.cc').is_file(),
                         'Pinned upstream checkout unavailable for actual libyuv pixel test')
    def test_actual_pinned_libyuv_pixels_and_original_frame_ownership(self):
        self.compile_run(True)


if __name__ == '__main__':
    unittest.main()
