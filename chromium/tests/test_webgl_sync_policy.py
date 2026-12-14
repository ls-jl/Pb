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
"""Compile the shared production gate; compare every bounded Python launch case."""
import itertools
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
from webgl_sync_policy import verify_launch, verify_data_tag, CANDIDATE_AVAILABLE


class SyncPolicyTests(unittest.TestCase):
    def test_driver_default_is_bounded_without_an_angle_override(self):
        verify_launch(enabled=False,diagnostics=True,capture=True,touch=True,timeout=300,
            gpu_mode='auto',startup_override='',experiment='driver-default')
        source=r'''
#include "chromium/shared/pen-webgl-sync-policy.h"
#include <cassert>
int main() {
  assert(pen::WebGLSyncExperimentKnown("driver-default"));
  assert(pen::WebGLSyncFeatures(false, "driver-default").empty());
  assert(pen::WebGLSyncFeatures(true, "driver-default") == "penWebglSyncTiming");
  assert(pen::WebGLSyncFeatures(false, "baseline") == "webglDrawMemoryBarrier");
  const char* environments[] = {nullptr, "", "*", "webglDrawMemoryBarrier"};
  for (const char* enabled : environments) {
    for (const char* disabled : environments) {
      assert(pen::WebGLSyncEnvironmentAllowed("driver-default", enabled, disabled) ==
          ((!enabled || !*enabled) && (!disabled || !*disabled)));
      assert(pen::WebGLSyncEnvironmentAllowed("baseline", enabled, disabled));
    }
  }
  for (const auto& process : {"", "gpu-process"}) {
    assert(pen::WebGLSyncTimingCommandAllowed("", false, true, true, process, "driver-default"));
    assert(!pen::WebGLSyncTimingCommandAllowed("webglDrawMemoryBarrier", false, true, true, process, "driver-default"));
    assert(!pen::WebGLSyncTimingCommandAllowed("*", false, true, true, process, "driver-default"));
    assert(!pen::WebGLSyncTimingCommandAllowed("", false, false, true, process, "driver-default"));
    assert(!pen::WebGLSyncTimingCommandAllowed("", false, true, false, process, "driver-default"));
  }
  assert(!pen::WebGLSyncTimingCommandAllowed("", false, true, true, "renderer", "driver-default"));
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            cc=Path(temporary)/'gate.cc';binary=Path(temporary)/'gate';cc.write_text(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT),str(cc),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env={**os.environ,
                'ASAN_OPTIONS':'halt_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
    def test_data_tag_is_bounded_private_and_diagnostic_only(self):
        valid=dict(diagnostics=True,capture=True,touch=True,timeout=300)
        self.assertEqual(verify_data_tag('lab-poki-next-20261107',**valid),'lab-poki-next-20261107')
        self.assertEqual(verify_data_tag('',diagnostics=False,capture=False,touch=True,timeout=0),'')
        for tag in ('../chromium','/tmp/lab','lab-','lab-A','lab-a/b','lab-a\n',True,None):
            with self.subTest(tag=tag),self.assertRaises(ValueError):verify_data_tag(tag,**valid)
        for key,value in (('diagnostics',False),('capture',False),('touch',False),('timeout',0),('timeout',True)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                verify_data_tag('lab-poki-next-20261107',**dict(valid,**{key:value}))
    def test_shared_native_and_package_admission_agree(self):
        source = r'''
#include "chromium/shared/pen-webgl-sync-policy.h"
#include <cassert>
#include <iostream>
int main() {
  for (const auto& s : {"penWebglSyncTiming", "PEN_WEBGL_SYNC_TIMING", "*", "pen*", "pen_webgl*", "other,penWebglSyncTiming"}) {
    assert(pen::WebGLSyncTimingRequested(s));
    assert(!pen::WebGLSyncTimingCommandAllowed(s, false, false, true, ""));
  }
  for (const auto& s : {"", "webglDrawMemoryBarrier", "anotherFeature", "penWebglSyncTimingExtra"})
    assert(!pen::WebGLSyncTimingRequested(s));
  assert(pen::WebGLSyncTimingCommandAllowed("webglDrawMemoryBarrier", false, false, true, ""));
  for (const auto& p : {"", "gpu-process"})
    assert(pen::WebGLSyncTimingCommandAllowed("penWebglSyncTiming", true, true, true, p));
  assert(!pen::WebGLSyncTimingCommandAllowed("penWebglSyncTiming", true, true, true, "renderer"));
  assert(!pen::WebGLSyncTimingCommandAllowed("penWebglSyncTiming", true, false, true, ""));
  assert(!pen::WebGLSyncTimingCommandAllowed("*", true, true, true, ""));
  int enabled, diagnostic, capture, input, timeout, cpu, override;
  while (std::cin >> enabled >> diagnostic >> capture >> input >> timeout >> cpu >> override)
    std::cout << pen::WebGLSyncTimingAllowed(enabled, diagnostic, capture, input, timeout, cpu, override) << '\n';
}
'''
        cases = list(itertools.product((False, True), repeat=4))
        rows=[];expected=[]
        for flags, timeout, gpu, override in itertools.product(cases, (0,14,15,300,900,901,3600), ('off','auto','required'), ('','off')):
            enabled, diagnostic, capture, touch = flags
            kwargs=dict(enabled=enabled,diagnostics=diagnostic,capture=capture,touch=touch,
                        timeout=timeout,gpu_mode=gpu,startup_override=override)
            try: verify_launch(**kwargs);allowed=True
            except ValueError: allowed=False
            expected.append(str(int(allowed)))
            rows.append(' '.join(map(str, [*map(int,flags),timeout,int(gpu=='off'),int(bool(override))])))
        with tempfile.TemporaryDirectory() as temporary:
            cc=Path(temporary)/'gate.cc';binary=Path(temporary)/'gate';cc.write_text(source)
            subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-Wall','-Wextra','-Werror',
                            '-I'+str(PROJECT),str(cc),'-o',str(binary)],check=True,timeout=30)
            result=subprocess.check_output([str(binary)],input='\n'.join(rows)+'\n',text=True,timeout=10)
        self.assertEqual(result.splitlines(),expected)

    def test_non_boolean_package_flag_and_unbounded_modes_rejected(self):
        valid=dict(enabled=True,diagnostics=True,capture=True,touch=True,timeout=300,
                   gpu_mode='auto',startup_override='')
        for value in (1,0,'1','false',None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify_launch(**dict(valid,enabled=value))
        for key,value in (('diagnostics',1),('capture',1),('touch',1),('timeout',True),('timeout',0),('timeout',900.0)):
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                verify_launch(**dict(valid,**{key:value}))

    def test_experiment_presets_native_parity_and_exact_command_features(self):
        self.assertFalse(CANDIDATE_AVAILABLE, 'Requalify candidate tests when one is implemented')
        source = r'''
#include "chromium/shared/pen-webgl-sync-policy.h"
#include <cassert>
#include <iostream>
int main() {
  assert(!pen::kWebGLSyncCandidateAvailable);
  for (const auto& process : {"", "gpu-process"}) {
    for (bool timing : {false, true}) {
      const auto features = pen::WebGLSyncFeatures(timing, "baseline");
      assert(features == (timing ? "webglDrawMemoryBarrier,penWebglSyncTiming" : "webglDrawMemoryBarrier"));
      assert(pen::WebGLSyncTimingCommandAllowed(features, timing, true, true, process, "baseline"));
      assert(!pen::WebGLSyncTimingCommandAllowed(features, timing, false, true, process, "baseline"));
      assert(!pen::WebGLSyncTimingCommandAllowed(features, timing, true, false, process, "baseline"));
      assert(!pen::WebGLSyncTimingCommandAllowed("*", timing, true, true, process, "baseline"));
      assert(!pen::WebGLSyncTimingCommandAllowed(features, timing, true, true, "renderer", "baseline"));
      assert(!pen::WebGLSyncTimingCommandAllowed(features, timing, true, true, process, "candidate"));
    }
  }
  int diagnostic, capture, input, timeout, cpu, override;
  std::string experiment;
  while (std::cin >> experiment >> diagnostic >> capture >> input >> timeout >> cpu >> override) {
    if (experiment == "-") experiment.clear();
    std::cout << pen::WebGLSyncExperimentAllowed(experiment, diagnostic, capture, input,
                                               timeout, cpu, override) << '\n';
  }
}
'''
        rows, expected = [], []
        for experiment, flags, timeout, gpu, override in itertools.product(
                ('', 'baseline', 'driver-default', 'candidate', 'unknown'), itertools.product((False, True), repeat=3),
                (0,14,15,300,900,901), ('off','auto','required'), ('','off')):
            diagnostic, capture, touch = flags
            try:
                verify_launch(enabled=False, experiment=experiment, diagnostics=diagnostic,
                    capture=capture, touch=touch, timeout=timeout, gpu_mode=gpu, startup_override=override)
                allowed = True
            except ValueError:
                allowed = False
            expected.append(str(int(allowed)))
            rows.append(' '.join(map(str,[experiment or '-', *map(int,flags),timeout,int(gpu=='off'),int(bool(override))])))
        with tempfile.TemporaryDirectory() as temporary:
            cc=Path(temporary)/'gate.cc';binary=Path(temporary)/'gate';cc.write_text(source)
            subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-Wall','-Wextra','-Werror',
                '-I'+str(PROJECT),str(cc),'-o',str(binary)],check=True,timeout=30)
            actual=subprocess.check_output([str(binary)],input='\n'.join(rows)+'\n',text=True,timeout=10)
        self.assertEqual(actual.splitlines(),expected)
        valid=dict(enabled=False,diagnostics=True,capture=True,touch=True,timeout=300,
                   gpu_mode='auto',startup_override='')
        for experiment in (None, True, 1, [], {}, 'BASELINE', 'candidate', '*'):
            with self.subTest(experiment=experiment), self.assertRaises(ValueError):
                verify_launch(**valid,experiment=experiment)


if __name__=='__main__':unittest.main()
