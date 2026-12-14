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
"""Full native startup routing on an x86 host; no module or display mutation."""
import os
import ctypes
from pathlib import Path
import platform
import runpy
import shlex
import signal
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from supervisor_runtime_fixture import stage_runtime_boundary

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))


@unittest.skipUnless(platform.machine()=='x86_64' and not Path('/dev/mali0').exists(),
    'Host fixture relies on the production architecture gate rejecting GPU loading')
class SupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=tempfile.TemporaryDirectory(prefix='pen-heap-startup-')
        cls.addClassCleanup(cls.build.cleanup)
        cls.root=Path(cls.build.name)
        flags=['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(PROJECT/'chromium/embedder')]
        flags+=shlex.split(subprocess.check_output(['pkg-config','--cflags','glib-2.0'],text=True))
        libs=shlex.split(subprocess.check_output(['pkg-config','--libs','glib-2.0'],text=True))
        common=[str(PROJECT/'chromium/embedder/pen_exit.cc'),*libs,'-pthread']
        for name,command in (
            ('owner',[*flags,str(PROJECT/'chromium/runtime/pen-gpu-owner.cc'),*common]),
            ('supervisor',[*flags,'-DPEN_SUPERVISOR_HOST_TEST',str(PROJECT/'chromium/runtime/pen-supervisor.cc'),
                str(PROJECT/'chromium/tests/capture_discovery_syscalls.cc'),
                str(PROJECT/'chromium/tests/system_heap_supervisor_syscalls.cc'),
                '-Wl,--wrap=open,--wrap=close,--wrap=opendir,--wrap=ioctl,--wrap=lstat',*common,'-lsqlite3'])):
            result=subprocess.run([*command,'-o',str(cls.root/name)],capture_output=True,text=True,timeout=90)
            if result.returncode:raise AssertionError(result.stderr)

    def run_case(self,*,native=True,changed=None,environment=None,parent_guard=False):
        temporary=tempfile.TemporaryDirectory(prefix='pen-heap-supervisor-')
        self.addCleanup(temporary.cleanup)
        root=Path(temporary.name);runtime=root/'runtime';work=root/'chromium-lab-heap'
        runtime.mkdir(mode=0o700);work.mkdir(mode=0o700);(runtime/'libexec').mkdir()
        (runtime/'lib').mkdir()
        stage_runtime_boundary(runtime, gpu=True)
        session='a'*32
        (work/'browser-session').write_text(session);(work/'browser-session').chmod(0o600)
        shutil.copyfile(self.root/'owner',runtime/'libexec/pen-gpu-owner');(runtime/'libexec/pen-gpu-owner').chmod(0o755)
        shutil.copyfile(self.root/'supervisor',runtime/'browser-supervisor');(runtime/'browser-supervisor').chmod(0o755)
        markers={'gpu-owner-protocol':'native-v1\n','gpu-kernel-policy':'stock-owned-development-v1\n',
            'mali-driver-experiment':'g29p1-gles-browser-experiment-v1\n'}
        if native:markers['gpu-system-heap-owner']='native-experiment-v1\n'
        markers.update(changed or {})
        for name,value in markers.items():
            if value is None:continue
            path=runtime/name;path.write_text(value);path.chmod(0o644)
        env=dict(os.environ,CHROMIUM_VAR_DIR=str(work),CHROMIUM_SESSION_ID=session,CHROMIUM_GPU_MODE='auto',
            CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',
            CHROMIUM_PANEL_WIDTH='960',CHROMIUM_PANEL_HEIGHT='266',CHROMIUM_PANEL_ROTATION='270',
            CHROMIUM_SCANOUT_X='0',CHROMIUM_SCANOUT_Y='0',CHROMIUM_TEST_TIMEOUT='15',CHROMIUM_PEN_DIAGNOSTICS='1',
            CHROMIUM_INPUT_BRINGUP='1',CHROMIUM_CAPTURE_SOCKET='fixture',CHROMIUM_PEN_WEBGL_SYNC_EXPERIMENT='baseline',
            ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
        for key in ('LD_PRELOAD','ANGLE_FEATURE_OVERRIDES_ENABLED','ANGLE_FEATURE_OVERRIDES_DISABLED'):
            env.pop(key,None)
        env.update(environment or {})
        def guard():
            if ctypes.CDLL(None).prctl(1,signal.SIGTERM,0,0,0):os._exit(125)
        done=subprocess.run([str(runtime/'browser-supervisor'),'about:blank'],env=env,capture_output=True,text=True,
            timeout=10,preexec_fn=guard if parent_guard else None)
        self.assertNotIn('Sanitizer',done.stderr)
        self.assertFalse(list(runtime.glob('ipc-*')))
        return done,work

    def test_native_path_starts_the_actual_owner_without_an_external_heap(self):
        done,work=self.run_case()
        self.assertEqual(done.returncode,91,done.stderr)
        self.assertIn('CPU fallback is not a driver A/B result',done.stderr)
        self.assertIn('released=1',done.stderr)
        self.assertEqual((work/'gpu-profile').read_text(),'cpu-unavailable')
        self.assertIn('phase=complete\n',(work/'gpu-owner-state').read_text())
        self.assertFalse((work/'gpu-heap-state').exists())
        ready=(work/'gpu-owner-ready').read_text().splitlines()
        self.assertEqual((work/'gpu-owner-exit').read_text(),'a'*32+'\n1\n'+ready[2]+'\nreleased')
        self.assertFalse(Path('/proc/'+ready[2]).exists())

    def test_legacy_experiment_still_requires_its_separate_real_heap(self):
        done,work=self.run_case(native=False)
        self.assertEqual(done.returncode,2,done.stderr)
        self.assertIn('separately qualified real system heap',done.stderr)
        self.assertFalse((work/'gpu-owner-state').exists())

    def test_default_g29_runs_the_owner_untimed_without_diagnostics(self):
        done,work=self.run_case(changed={'mali-driver-experiment':None,'mali-driver-profile':'g29p1-gles-dev-v1\n'},
            environment=dict(CHROMIUM_PEN_DIAGNOSTICS='0',CHROMIUM_TEST_TIMEOUT='0',
                CHROMIUM_CAPTURE_SOCKET='',CHROMIUM_PEN_WEBGL_SYNC_EXPERIMENT=''),parent_guard=True)
        # The x86 host cannot load ARM modules or start Weston. Admission and
        # normal CPU fallback must nevertheless start and release the real owner.
        self.assertNotEqual(done.returncode,0)
        self.assertNotIn('requires the source-bound',done.stderr)
        self.assertNotIn('parent-death guard',done.stderr)
        self.assertNotIn('CPU fallback is not a driver A/B result',done.stderr)
        self.assertEqual((work/'gpu-profile').read_text(),'cpu-unavailable')
        self.assertIn('phase=complete\n',(work/'gpu-owner-state').read_text())
        ready=(work/'gpu-owner-ready').read_text().splitlines()
        self.assertEqual((work/'gpu-owner-exit').read_text(),'a'*32+'\n1\n'+ready[2]+'\nreleased')
        self.assertFalse(Path('/proc/'+ready[2]).exists())

    def test_development_profile_does_not_allow_mixed_or_unknown_driver_markers(self):
        for marker in ('g13p0\n','unknown\n','g29p1-gles-dev-v1\n'):
            with self.subTest(marker=marker):
                done,work=self.run_case(changed={'mali-driver-profile':marker})
                self.assertEqual(done.returncode,2,done.stderr)
                self.assertFalse((work/'gpu-owner-state').exists())

    def test_invalid_native_markers_and_missing_bounded_context_never_start_the_owner(self):
        for markers,env in (
            ({'gpu-kernel-policy':'stock-owned-diagnostic-fault-v1\n'},{}),
            ({'gpu-owner-protocol':None},{}),({'gpu-system-heap-owner':'other\n'},{}),
            ({'mali-driver-experiment':None},{}),({},dict(CHROMIUM_PEN_DIAGNOSTICS='0')),
            ({},dict(CHROMIUM_TEST_TIMEOUT='901')),({},dict(CHROMIUM_CAPTURE_SOCKET=''))):
            with self.subTest(markers=markers,env=env):
                done,work=self.run_case(changed=markers,environment=env)
                self.assertEqual(done.returncode,2,done.stderr)
                self.assertFalse((work/'gpu-owner-state').exists())

    def test_actual_assembly_entry_rejects_ordinary_heap_before_build_or_copy(self):
        import system_heap_inputs
        args=['assemble_runtime.py','--private','--engine','pen_browser','--platform','cooperative',
            '--native-system-heap',str(self.root)]
        with patch.object(sys,'argv',args),patch('subprocess.run') as external,patch('shutil.copytree') as copy, \
                patch.object(system_heap_inputs,'candidate') as candidate:
            with self.assertRaisesRegex(ValueError,'requires cooperative g29 development'):
                runpy.run_path(str(PROJECT/'chromium/assemble_runtime.py'),run_name='__main__')
            external.assert_not_called();copy.assert_not_called();candidate.assert_not_called()


if __name__=='__main__':unittest.main()
