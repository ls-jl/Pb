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
"""Real auxiliary script and native state writer, with device/probe IO fixtures."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]


class GPUSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=tempfile.TemporaryDirectory(prefix='pen-gpu-session-')
        cls.base=Path(cls.build.name)
        subprocess.run(['c++','-std=c++20','-O1','-g','-fsanitize=address,undefined',
            '-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),
            str(ROOT/'embedder/pen_exit.cc'),str(ROOT/'embedder/pen_state_main.cc'),
            '-o',str(cls.base/'pen_state')],check=True,timeout=60)
        subprocess.run(['cc','-x','c','-shared','-fPIC','-o',str(cls.base/'shim.so'),'-'],
            input='void pen_gpu_test_shim(void) {}\n',text=True,check=True,timeout=30)

    @classmethod
    def tearDownClass(cls):cls.build.cleanup()

    def fixture(self,root,node='absent',probe=0,mode='auto',redirect=True):
        runtime=root/'runtime with spaces';var=root/'var'
        for path in (runtime/'runtime',runtime/'libexec',runtime/'gpu/mali/lib',runtime/'bin',var):
            path.mkdir(parents=True,mode=0o700,exist_ok=True)
        source=(ROOT/'runtime/gpu-session.sh').read_text()
        predicate='[ -c /dev/mali0 ]'
        self.assertEqual(source.count(predicate),1)
        # Redirect only the character-device IO predicate in the test copy.
        # No production environment override or simulated decision model exists.
        if redirect:source=source.replace(predicate,'[ -c "$PEN_GPU_TEST_NODE" ]')
        (runtime/'owner.sh').write_text(source)
        shutil.copy2(self.base/'pen_state',runtime/'pen_state')
        shutil.copy2(self.base/'shim.so',runtime/'gpu/mali/lib/libpen-mali-gbm-compat.so')
        target=root/'node'
        if node=='present':target.symlink_to('/dev/null')
        elif node=='regular':target.write_text('not a GPU')
        # A legacy loader must never be sourced, even if accidentally present.
        (runtime/'runtime/gpu-runtime.sh').write_text('printf sourced > "$FORBIDDEN_TRACE"\nexit 97\n')
        for name in ('insmod','rmmod','modprobe'):
            path=runtime/'bin'/name
            path.write_text('#!/bin/sh\nprintf invoked > "$FORBIDDEN_TRACE"\nexit 98\n');path.chmod(0o755)
        path=runtime/'libexec/pen-gpu-probe'
        path.write_text('''#!/bin/sh
set -eu
printf '%s\n%s\n%s\n' "$LD_LIBRARY_PATH" "$LD_PRELOAD" "$*" > "$PROBE_TRACE"
if [ "${REMOVE_NODE:-0}" = 1 ]; then rm -f "$PEN_GPU_TEST_NODE"; fi
exit "$PROBE_RESULT"
''');path.chmod(0o755)
        environment=dict(os.environ,PATH=str(runtime/'bin')+':'+os.environ['PATH'],
            CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_GPU_MODE=mode,PEN_GPU_TEST_NODE=str(target),PROBE_RESULT=str(probe),
            PROBE_TRACE=str(root/'probe'),FORBIDDEN_TRACE=str(root/'forbidden'),
            ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
        environment.pop('LD_PRELOAD',None);environment.pop('LD_LIBRARY_PATH',None)
        return runtime,var,environment

    def run_owner(self,node='absent',probe=0,mode='auto',command='stop\n',remove=False,redirect=True):
        with tempfile.TemporaryDirectory(dir=self.base) as temporary:
            root=Path(temporary);runtime,var,environment=self.fixture(root,node,probe,mode,redirect)
            if remove:environment['REMOVE_NODE']='1'
            result=subprocess.run(['sh',str(runtime/'owner.sh'),str(runtime),str(var)],
                env=environment,input=command,text=True,capture_output=True,timeout=8)
            self.assertFalse((root/'forbidden').exists(),'Kernel loader or module operation executed')
            self.assertNotIn('Sanitizer',result.stderr)
            profile=var/'gpu-profile';value=profile.read_text().strip() if profile.exists() else None
            if profile.exists():self.assertEqual(profile.stat().st_mode&0o777,0o600)
            if (root/'probe').exists():
                self.assertEqual((root/'probe').read_text().splitlines(),[
                    str(runtime/'gpu/mali/lib')+':'+str(runtime/'lib'),
                    str(runtime/'gpu/mali/lib/libpen-mali-gbm-compat.so'),'/dev/dri/card2'])
            return result,value,(root/'probe').exists()

    def test_missing_or_regular_node_never_attempts_module_loading(self):
        for node in ('absent','regular'):
            for mode in ('auto','required'):
                with self.subTest(node=node,mode=mode):
                    result,profile,probed=self.run_owner(node=node,mode=mode)
                    self.assertEqual((result.returncode,profile,probed),(0,'cpu-unavailable',False))
                    self.assertIn('module_autoload_unvalidated',result.stdout)

    def test_unmodified_script_on_a_host_without_mali(self):
        if Path('/dev/mali0').exists():self.skipTest('Host has a real Mali node; never probe it')
        result,profile,probed=self.run_owner(redirect=False)
        self.assertEqual((result.returncode,profile,probed),(0,'cpu-unavailable',False))

    def test_existing_gpu_only_probes_and_preserves_system_ownership(self):
        for command in ('stop\n','retain\n'):
            with self.subTest(command=command):
                result,profile,probed=self.run_owner(node='present',command=command)
                self.assertEqual((result.returncode,profile,probed),(0,'gpu',True))

    def test_probe_failure_or_node_loss_does_not_enter_the_legacy_loader(self):
        for remove in (False,True):
            with self.subTest(remove=remove):
                result,profile,probed=self.run_owner(node='present',probe=3,remove=remove)
                self.assertEqual((result.returncode,profile,probed),(0,'cpu-fallback',True))

    def test_bad_mode_and_broken_control_are_not_reported_as_success(self):
        for mode in ('off','invalid',''):
            result,profile,probed=self.run_owner(node='present',mode=mode)
            self.assertEqual((result.returncode,profile,probed),(2,None,False))
        for command,expected in (('',93),('insmod\n',2)):
            result,profile,probed=self.run_owner(node='present',command=command)
            self.assertEqual((result.returncode,profile,probed),(expected,'gpu',True))

    def test_signal_closes_only_the_auxiliary_owner(self):
        with tempfile.TemporaryDirectory(dir=self.base) as temporary:
            root=Path(temporary);runtime,var,environment=self.fixture(root,node='present')
            child=subprocess.Popen(['sh',str(runtime/'owner.sh'),str(runtime),str(var)],
                env=environment,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                deadline=time.monotonic()+5
                while not (var/'gpu-profile').exists() and time.monotonic()<deadline:
                    self.assertIsNone(child.poll());time.sleep(.02)
                self.assertEqual((var/'gpu-profile').read_text().strip(),'gpu')
                child.terminate();child.wait(timeout=5)
                _,errors=child.communicate(timeout=2)
                self.assertEqual(child.returncode,143);self.assertNotIn('Sanitizer',errors)
                self.assertFalse((root/'forbidden').exists())
            finally:
                if child.poll() is None:child.kill();child.communicate(timeout=2)


if __name__=='__main__':unittest.main()
