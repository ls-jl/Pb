# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Replay the sparse-scroll patch and exercise Chromium's actual resampler.

Only scalar positions, the clock and default feature state are stubbed. The
renderer, compositor and device timing are covered separately on the pen.
"""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
REV = 'd3091a1912a6669eb7bf4afac17352c9c314b04d'
PATCH = ROOT / 'chromium/patches/1040-bounded-sparse-touch-scroll-history.patch'
LINEAR = 'ui/base/prediction/linear_resampling'
SCROLL = 'third_party/blink/renderer/platform/widget/input/scroll_predictor.cc'


def between(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


with tempfile.TemporaryDirectory(prefix='pb-scroll-') as path:
    work = Path(path)
    assert PATCH.name in PATCH.with_name('series').read_text().splitlines()
    for name in (LINEAR + '.h', LINEAR + '.cc', SCROLL):
        file = work / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(subprocess.check_output(['git', 'show', REV + ':' + name], cwd=SOURCE))
    subprocess.run(['git', 'apply', '--whitespace=error-all', PATCH], cwd=work, check=True)
    header = (work / (LINEAR + '.h')).read_text()
    impl = (work / (LINEAR + '.cc')).read_text()
    scroll = (work / SCROLL).read_text()
    assert 'kScrollPredictorTypeLinearResampling &&' in scroll
    assert 'kResamplingScrollEvents, "pen_sparse_scroll", false' in scroll
    test = r"""
#include <algorithm>
#include <cassert>
#include <deque>
#include <memory>
#define DCHECK assert
namespace base {
using TimeDelta = double;
using TimeTicks = double;
constexpr TimeDelta Milliseconds(double x) { return x; }
struct FeatureList { static bool IsEnabled(int) { return false; } };
}
namespace features { constexpr int kResamplingScrollEventsExperimentalPrediction = 0; }
namespace gfx {
using PointF = float;
float ScaleVector2d(float x, float scale) { return x * scale; }
}
struct InputPredictor {
  struct InputData { float pos; double time_stamp; };
  static constexpr auto kMaxTimeDelta = base::Milliseconds(20);
};
struct LinearResampling : InputPredictor {
  DECLARATION
  ~LinearResampling();
  void Reset();
  void Update(const InputData&);
  bool HasPrediction() const;
  std::unique_ptr<InputData> GeneratePrediction(double, double);
  double ResampleLatency(double) const { return -5; }
  MEMBERS
};
TIMING
CONSTRUCTOR
METHODS
int main() {
  LinearResampling normal, sparse(34), bounded(1000);
  for (auto* predictor : {&normal, &sparse, &bounded}) {
    for (int dt : {1, 2, 8, 20, 21, 26, 33, 34, 35, 50, 110}) {
      predictor->Reset();
      predictor->Update({0, 100});
      assert(!predictor->HasPrediction());
      predictor->Update({float(dt), 100.0 + dt});
      const bool valid = dt >= 2 && dt <= (predictor == &normal ? 20 : 34);
      assert(predictor->HasPrediction() == valid);
      auto predicted = predictor->GeneratePrediction(300, 16.9);
      assert(bool(predicted) == valid);
      if (valid) {
        assert(predicted->time_stamp == 100 + dt + std::min(8.0, dt / 2.0));
        assert(predicted->pos <= dt + 8);
      }
      predictor->Reset();
      assert(!predictor->GeneratePrediction(300, 16.9));
    }
  }
}
"""
    test = test.replace('DECLARATION', between(header, 'explicit LinearResampling(', ';') + ';')
    test = test.replace('MEMBERS', between(header, 'static constexpr size_t kNumEvents', '  mutable LatencyCalculator'))
    test = test.replace('TIMING', between(impl, 'constexpr auto kResampleMinDelta', '// This value is related'))
    test = test.replace('CONSTRUCTOR', between(impl, 'LinearResampling::LinearResampling(', 'const char* LinearResampling::GetName'))
    test = test.replace('METHODS', between(impl, 'void LinearResampling::Reset()', 'base::TimeDelta LinearResampling::TimeInterval'))
    binary = work / 'test'
    subprocess.run(['c++', '-x', 'c++', '-std=c++20', '-O1', '-Wall', '-Werror',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-fno-pie', '-no-pie', '-', '-o', binary], input=test, text=True, check=True)
    subprocess.run([binary], check=True, timeout=5)
print('Chromium sparse scroll: default/reset/cadence/forward bound passed (ASan/UBSan)')
