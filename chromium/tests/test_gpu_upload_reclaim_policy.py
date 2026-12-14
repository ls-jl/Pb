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
"""Actual admission, marker and native argument-builder regressions; no ADB."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
from gpu_upload_reclaim_policy import FIELD, MARKER, PATCH, VERSION
from gpu_upload_reclaim_policy import verify_manifest, verify_runtime, verify_launch, verify_archive_marker


def manifest():
    return {FIELD: VERSION, 'engine': 'pen_browser', 'distribution_variant': 'gpu-private',
            'platform': {'available': 'cooperative'}, 'launcher_inputs': {FIELD: VERSION},
            'memory_policy': {'accepted': False, 'compiler_profile': '4-2'},
            'source': {'patches': [{'file': PATCH, 'sha256': hashlib.sha256(
                (PROJECT / 'chromium/patches' / PATCH).read_bytes()).hexdigest()}]}}


class Policy(unittest.TestCase):
    def test_fixed_source_and_baseline_only(self):
        self.assertEqual(verify_manifest(manifest()), VERSION)
        self.assertIsNone(verify_manifest({}))
        for key, value in ((FIELD, True), (FIELD, 'future'), ('launcher_inputs', {FIELD: None}),
                ('engine', 'content_shell'), ('distribution_variant', 'cpu-clean'),
                ('platform', 'cooperative'), ('source', {}),
                ('memory_policy', {'accepted': True, 'compiler_profile': '2-1'})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_manifest(dict(manifest(), **{key: value}))
        for key in ('mali_driver_experiment', 'diagnostic_gpu_owner', 'tile_raster_trial',
                'generated_code_cache_trial', 'browser_pm_diagnostic', 'wayland_sync_file',
                'wayland_frame_clock', 'rga_output', 'visibility_transfer', 'visibility_reader',
                'visibility_gpu', 'gbm_allocation_trace', 'repaint_window_trial_ms'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_manifest(dict(manifest(), **{key: 'active'}))
        wrong = manifest()
        wrong['source']['patches'][0]['sha256'] = '0' * 64
        with self.assertRaises(ValueError): verify_manifest(wrong)
        duplicate = manifest()
        duplicate['source']['patches'] *= 2
        with self.assertRaises(ValueError): verify_manifest(duplicate)

    def test_ordinary_unknown_or_mixed_launch_rejected_in_optimized_python(self):
        args = dict(diagnostics=True, capture=True, touch=True, timeout=120,
                    data_tag='lab-upload-a', gpu_mode='auto')
        self.assertEqual(verify_launch(manifest(), **args), VERSION)
        for key, value in (('diagnostics', False), ('capture', False), ('touch', False),
                ('timeout', 0), ('timeout', True), ('timeout', 901), ('data_tag', ''),
                ('data_tag', 'lab-../escape'), ('gpu_mode', 'off'), ('gpu_mode', 'required'),
                ('startup_override', 'auto'), ('timing', True), ('experiment', 'driver-default')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_launch(manifest(), **dict(args, **{key: value}))
        code = 'from gpu_upload_reclaim_policy import verify_launch;import json;verify_launch(json.loads(' + \
            repr(json.dumps(manifest())) + '),diagnostics=False,capture=False,touch=True,timeout=0,data_tag="",gpu_mode="auto")'
        result = subprocess.run([sys.executable, '-O', '-c', code], cwd=PROJECT / 'chromium', capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('bounded diagnostics required', result.stderr)

    def test_runtime_and_zip_marker_cannot_lie_or_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / MARKER
            self.assertIsNone(verify_runtime(root, {}))
            with self.assertRaises(ValueError): verify_runtime(root, manifest())
            path.write_text(VERSION + '\n'); path.chmod(0o644)
            self.assertEqual(verify_runtime(root, manifest()), VERSION)
            with self.assertRaises(ValueError): verify_runtime(root, {})
            path.chmod(0o666)
            with self.assertRaises(ValueError): verify_runtime(root, manifest())
            path.unlink(); path.symlink_to('/dev/null')
            with self.assertRaises(ValueError): verify_runtime(root, manifest())
            archive = root / 'marker.zip'
            for mode, payload in ((0o100644, VERSION + '\n'), (0o100666, VERSION + '\n'),
                                  (0o120777, VERSION + '\n'), (0o100644, 'wrong\n')):
                with zipfile.ZipFile(archive, 'w') as zipped:
                    info = zipfile.ZipInfo('assets/browser-runtime/' + MARKER)
                    info.external_attr = mode << 16
                    zipped.writestr(info, payload)
                with zipfile.ZipFile(archive) as zipped:
                    if mode == 0o100644 and payload == VERSION + '\n':
                        self.assertEqual(verify_archive_marker(zipped, manifest()), VERSION)
                    else:
                        with self.assertRaises(ValueError): verify_archive_marker(zipped, manifest())
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                with zipfile.ZipFile(archive, 'w') as zipped:
                    for _ in range(2):
                        info = zipfile.ZipInfo('assets/browser-runtime/' + MARKER)
                        info.external_attr = 0o100644 << 16
                        zipped.writestr(info, VERSION + '\n')
            with zipfile.ZipFile(archive) as zipped:
                with self.assertRaises(ValueError): verify_archive_marker(zipped, manifest())

    def test_native_admission_and_actual_features_body(self):
        source = (PROJECT / 'chromium/runtime/pen-supervisor.cc').read_text()
        start = source.index('      const auto refresh = readPrivate(ipc, "display-rate-millihz")')
        end = source.index('      if ((restoreLaunch || resume)', start)
        body = source[start:end]
        harness = r'''
#include <cassert>
#include <string>
#include <vector>
#include "chromium/shared/pen-gpu-upload-reclaim-policy.h"
std::vector<std::string> features(bool accelerated, bool gpuUploadReclaimTrial,
                                  int width=936, int height=280, std::string rate="59820") {
  int ipc=0;
  auto readPrivate=[&](int,const std::string& name) {
    assert(name=="display-rate-millihz");
    return rate;
  };
  std::vector<std::string> args;
  BODY
  return args;
}
int main() {
  using namespace pen;
  const char* work="/userdisk/app/data/browser/chromium-lab-upload-a";
  assert(std::string(kGpuUploadReclaimMarker)==VERSION_LINE);
  assert(GpuUploadReclaimLaunchAllowed(true,true,true,true,120,work,false,true));
  assert(GpuUploadReclaimLaunchAllowed(false,false,false,false,0,"",true,false));
  assert(!GpuUploadReclaimLaunchAllowed(true,false,true,true,120,work,false,true));
  assert(!GpuUploadReclaimLaunchAllowed(true,true,false,true,120,work,false,true));
  assert(!GpuUploadReclaimLaunchAllowed(true,true,true,false,120,work,false,true));
  for (int timeout : {0,14,901}) assert(!GpuUploadReclaimLaunchAllowed(true,true,true,true,timeout,work,false,true));
  assert(!GpuUploadReclaimLaunchAllowed(true,true,true,true,120,"/userdisk/normal",false,true));
  assert(!GpuUploadReclaimLaunchAllowed(true,true,true,true,120,work,true,true));
  assert(!GpuUploadReclaimLaunchAllowed(true,true,true,true,120,work,false,false));
  assert(features(false,false)==std::vector<std::string>{"--enable-features=WebRTCColorAccuracy"});
  assert(features(false,true)==features(false,false));
  assert(features(true,false)==std::vector<std::string>{"--enable-features=AcceleratedVideoDecoder,WebRTCColorAccuracy"});
  assert(features(true,true)==std::vector<std::string>{"--enable-features=AcceleratedVideoDecoder,WebRTCColorAccuracy,PenUnusedUploadMemory"});
  const auto base=features(true,false);
  const auto predicted=std::vector<std::string>{base.front()+",WaitForLateScrollEvents:mode/UseScrollPredictorForEmptyQueue"
                                                             ",ResamplingScrollEvents:pen_sparse_scroll/true"};
  assert(features(true,false,568,1210)==predicted);
  assert(features(true,false,1210,568)==predicted);
  assert(features(false,false,568,1210)==features(false,false));
  assert(features(true,false,800,254)==base);
  for(const char* rate:{"58000","60000","62000"})
    assert(features(true,false,480,800,rate)==predicted);
  for(const char* rate:{"","5999","5999x","59990\n","30000","57999","62001","90000"})
    assert(features(true,false,568,1210,rate)==base);
}
'''.replace('BODY', body).replace('VERSION_LINE', json.dumps(VERSION + '\n'))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); cpp = root / 'policy.cc'; binary = root / 'policy'
            cpp.write_text(harness)
            subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(PROJECT),
                str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, env=dict(os.environ,
                ASAN_OPTIONS='detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__': unittest.main()
