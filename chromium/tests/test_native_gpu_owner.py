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
"""Compile and exercise the production owner coordinator under ASan/UBSan."""
import os
import shlex
import shutil
import struct
import time
from pathlib import Path
import subprocess
import tempfile
import unittest


class NativeGpuOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(prefix='pen-native-gpu-owner-build-')
        cls.root = Path(cls.build.name)
        project = Path(__file__).resolve().parents[2]
        cls.flags = ['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
            '-I'+str(project/'chromium/embedder')]
        cls.flags += shlex.split(subprocess.check_output(['pkg-config','--cflags','glib-2.0'],text=True))
        libs = shlex.split(subprocess.check_output(['pkg-config','--libs','glib-2.0'],text=True))
        for name, source in (('owner', project/'chromium/runtime/pen-gpu-owner.cc'),
                             ('io', Path(__file__).with_name('gpu_owner_io_test.cc')),
                             ('diagnostic-io', Path(__file__).with_name('gpu_owner_io_test.cc'))):
            command = cls.flags+[str(source),str(project/'chromium/embedder/pen_exit.cc'),*libs,'-o',str(cls.root/name)]
            if name in ('io','diagnostic-io'):command.insert(1,'-Wl,--wrap=waitid,--wrap=lstat')
            if name=='diagnostic-io':command.insert(1,'-DPEN_GPU_DIAGNOSTIC_OWNER=1')
            done = subprocess.run(command,capture_output=True,text=True,timeout=60)
            if done.returncode:
                raise AssertionError(done.stderr)
        subprocess.run(['cc','-std=c11','-O2',str(Path(__file__).with_name('gpu_owner_probe_stub.c')),
            '-o',str(cls.root/'probe')],check=True,timeout=30)
        subprocess.run(['cc','-x','c','-shared','-fPIC','-o',str(cls.root/'shim.so'),'-'],
            input='void pen_gpu_test_boundary(void) {}\n',check=True,text=True,timeout=30)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def environment(self):
        environment = dict(os.environ, CHROMIUM_GPU_MODE='auto', CHROMIUM_DRM_DEVICE='/dev/dri/card2',
            ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
        environment.pop('LD_PRELOAD',None)
        return environment

    def test_real_profiles_reject_mixed_policy_and_diagnostic_foreign_borrow(self):
        for binary in ('io','diagnostic-io'):
            for mode in ('wrong-policy','foreign-node','boot-evidence'):
                with self.subTest(binary=binary,mode=mode),tempfile.TemporaryDirectory() as root:
                    done=subprocess.run([str(self.root/binary),root,mode],capture_output=True,text=True,
                        timeout=5,env=self.environment())
                    self.assertEqual(done.returncode,0,done.stderr)

    def test_real_constructor_prefers_native_heap_but_not_files_or_links(self):
        for mode in ('heap-native','heap-missing','heap-file','heap-link'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as root:
                done=subprocess.run([str(self.root/'io'),root,mode],capture_output=True,text=True,
                    timeout=5,env=self.environment())
                self.assertEqual(done.returncode,0,done.stderr)

    def test_actual_coordinator_owns_order_and_refuses_unknown_resource_return(self):
        with tempfile.TemporaryDirectory(prefix='pen-native-gpu-owner-') as temporary:
            binary = Path(temporary)/'state'
            subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                str(Path(__file__).with_name('gpu_owner_state_test.cc')), '-o', str(binary)],
                check=True, capture_output=True, text=True, timeout=30)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_production_removal_wait_is_bounded_and_never_retries_unknown_identity(self):
        with tempfile.TemporaryDirectory(prefix='pen-native-gpu-quiescence-') as temporary:
            binary=Path(temporary)/'quiescence'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                str(Path(__file__).with_name('gpu_owner_quiescence_test.cc')),'-o',str(binary)],
                check=True,capture_output=True,text=True,timeout=30)
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=5,env=self.environment())
            self.assertEqual(result.returncode,0,result.stderr)

    def test_actual_journal_and_checksum_reject_truncation_duplicate_state_and_stale_owner(self):
        with tempfile.TemporaryDirectory(prefix='pen-gpu-owner-io-') as temporary:
            result = subprocess.run([str(self.root/'io'),temporary],capture_output=True,text=True,timeout=5,env=self.environment())
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual((Path(temporary)/'gpu-owner-state').stat().st_mode&0o777,0o600)

    def fixture(self, root):
        runtime,work = root/'runtime',root/'work'
        runtime.mkdir(mode=0o700);work.mkdir(mode=0o700)
        session = 'a'*32
        (work/'browser-session').write_text(session)
        (work/'browser-session').chmod(0o600)
        return runtime,work,session

    def test_actual_native_missing_node_is_acknowledged_without_loading_any_module(self):
        if Path('/dev/mali0').exists():self.skipTest('Never probe a host Mali device')
        with tempfile.TemporaryDirectory(prefix='pen-gpu-owner-main-') as temporary:
            runtime,work,session = self.fixture(Path(temporary))
            process = subprocess.Popen([str(self.root/'owner'),str(runtime),str(work),session,'1'],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=self.environment())
            try:
                deadline = time.monotonic()+5
                while not (work/'gpu-owner-ready').exists() and time.monotonic()<deadline:
                    self.assertIsNone(process.poll());time.sleep(.02)
                self.assertEqual((work/'gpu-profile').read_text(),'cpu-unavailable')
                self.assertEqual((work/'gpu-owner-ready').read_text(),session+'\n1\n'+str(process.pid)+'\ncpu-unavailable')
                self.assertEqual((work/'gpu-owner-route').read_text(),session+'\n1\n'+str(process.pid)+'\nowned')
                state = (work/'gpu-owner-state').read_bytes()
                second = subprocess.run([str(self.root/'owner'),str(runtime),str(work),session,'2'],
                    input='stop\n',text=True,capture_output=True,timeout=5,env=self.environment())
                self.assertEqual(second.returncode,93,second.stderr)
                self.assertEqual((work/'gpu-owner-state').read_bytes(),state)
                _,errors = process.communicate('stop\n',timeout=5)
                self.assertEqual(process.returncode,0,errors)
                self.assertNotIn('Sanitizer',errors)
                self.assertEqual((work/'gpu-owner-exit').read_text(),session+'\n1\n'+str(process.pid)+'\nreleased')
                self.assertIn('phase=complete\n',(work/'gpu-owner-state').read_text())
            finally:
                if process.poll() is None:
                    process.kill();process.communicate(timeout=2)  # Host-only fixture, no kernel modules.

    def test_actual_native_refuses_unfinished_or_malformed_same_boot_journal(self):
        if Path('/dev/mali0').exists():self.skipTest('Never probe a host Mali device')
        with tempfile.TemporaryDirectory(prefix='pen-gpu-owner-prior-') as temporary:
            runtime,work,session = self.fixture(Path(temporary))
            command = [str(self.root/'owner'),str(runtime),str(work),session,'1']
            done = subprocess.run(command,input='stop\n',capture_output=True,text=True,timeout=5,env=self.environment())
            self.assertEqual(done.returncode,0,done.stderr)
            state = work/'gpu-owner-state'
            good = state.read_text()
            for bad in (good.replace('phase=complete','phase=retained'),good[:-1],good+'phase=complete\n'):
                state.write_text(bad)
                done = subprocess.run(command,input='stop\n',capture_output=True,text=True,timeout=5,env=self.environment())
                self.assertEqual(done.returncode,93,done.stderr)
                self.assertEqual(state.read_text(),bad)

    def test_actual_probe_retries_interrupted_wait_and_joins_cancelled_child(self):
        for mode in ('probe','cancel-probe','borrow-probe','borrow-failed-probe'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix='pen-gpu-owner-probe-') as temporary:
                root = Path(temporary)
                (root/'libexec').mkdir()
                (root/'gpu/mali/lib').mkdir(parents=True)
                shutil.copy2(self.root/'probe',root/'libexec/pen-gpu-probe')
                shutil.copy2(self.root/'shim.so',root/'gpu/mali/lib/libpen-mali-gbm-compat.so')
                env=self.environment()
                if mode.startswith('borrow-'):
                    (root/'gpu-system-heap-owner').write_text('native-experiment-v1\n')
                    (root/'mali-driver-profile').write_text('g29p1-gles-dev-v1\n')
                    if mode=='borrow-failed-probe':env['CHROMIUM_DRM_DEVICE']='/dev/dri/card3'
                result = subprocess.run([str(self.root/'io'),temporary,mode],capture_output=True,text=True,timeout=8,
                    env=env)
                self.assertEqual(result.returncode,0,result.stderr)
                if mode=='borrow-failed-probe':
                    self.assertIn('Pen GPU probe failed: stage=probe-gbm-device',result.stderr)

    def test_device_actor_rejects_wrong_ownership_before_accessing_any_files(self):
        script = Path(__file__).with_name('native_gpu_owner_trial.py')
        common = ['python3','-B',str(script),'--runtime','/nonexistent','--owner-build','/nonexistent',
                  '--output','/nonexistent']
        for serial, expected in (('7G12000010905426','Y07 must use existing-only'),
                                 ('MEB0400008900794','Owned trial requires explicit permission')):
            result = subprocess.run(common+['--serial',serial],capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,2)
            self.assertIn(expected,result.stderr)

    def test_native_bad_control_has_release_ack_but_never_reports_protocol_success(self):
        if Path('/dev/mali0').exists():self.skipTest('Never probe a host Mali device')
        for message in ('insmod\n','\n','sto'):
            with self.subTest(message=message), tempfile.TemporaryDirectory(prefix='pen-gpu-owner-control-') as temporary:
                runtime,work,session = self.fixture(Path(temporary))
                done = subprocess.run([str(self.root/'owner'),str(runtime),str(work),session,'1'],
                    input=message,capture_output=True,text=True,timeout=5,env=self.environment())
                self.assertEqual(done.returncode,2,done.stderr)
                self.assertIn('phase=complete\n',(work/'gpu-owner-state').read_text())

    def test_actual_supervisor_and_worker_complete_missing_node_required_path(self):
        if Path('/dev/mali0').exists():self.skipTest('Never probe a host Mali device')
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='pen-owner-supervisor-') as temporary:
            runtime,work,session=self.fixture(Path(temporary))
            (runtime/'libexec').mkdir()
            shutil.copy2(self.root/'owner',runtime/'libexec/pen-gpu-owner')
            (runtime/'libexec/pen-gpu-owner').chmod(0o755)
            (runtime/'gpu-owner-protocol').write_text('native-v1\n')
            (runtime/'gpu-owner-protocol').chmod(0o644)
            (runtime/'modules').mkdir()
            for module in ('pen-shell.so','pen-backend.so','gl-renderer.so'):
                (runtime/'modules'/module).touch()
            # This test exits before loading a library, but the supervisor
            # still requires page-compatible ELF program headers to probe.
            mali=runtime/'gpu/mali/lib'
            mali.mkdir(parents=True)
            elf=struct.pack('<16sHHIQQQIHHHHHH',b'\x7fELF\x02\x01\x01',3,183,1,0,64,0,0,64,56,1,0,0,0)
            elf+=struct.pack('<IIQQQQQQ',1,4,0,0,0,120,120,65536)
            for name in ('libmali.so.1','libpen-mali-gbm-compat.so','libEGL.so.1','libGLESv2.so.2','libgbm.so.1'):
                (mali/name).write_bytes(elf)
            command=self.flags+['-DPEN_SUPERVISOR_HOST_TEST','-I'+str(project/'chromium/runtime'),
                str(project/'chromium/runtime/pen-supervisor.cc'),
                str(project/'chromium/tests/capture_discovery_syscalls.cc'),
                '-Wl,--wrap=open,--wrap=close,--wrap=opendir,--wrap=ioctl',
                str(project/'chromium/embedder/pen_exit.cc'),'-pthread','-lsqlite3','-o',str(runtime/'browser-supervisor')]
            subprocess.run(command,check=True,capture_output=True,text=True,timeout=60)
            # HaasUI dataDir may contain repeated separators. The owner keeps
            # strict canonical admission; its caller must normalize the boundary.
            env=dict(self.environment(),CHROMIUM_VAR_DIR=str(work.parent)+'//'+work.name,CHROMIUM_SESSION_ID=session,
                CHROMIUM_GPU_MODE='required',CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',
                CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',CHROMIUM_PANEL_WIDTH='960',CHROMIUM_PANEL_HEIGHT='266',
                CHROMIUM_PANEL_ROTATION='270',CHROMIUM_SCANOUT_X='107',CHROMIUM_SCANOUT_Y='0',CHROMIUM_TEST_TIMEOUT='15')
            done=subprocess.run([str(runtime/'browser-supervisor'),'about:blank'],env=env,
                text=True,capture_output=True,timeout=10)
            self.assertEqual(done.returncode,91,done.stderr)
            self.assertNotIn('Sanitizer',done.stderr)
            self.assertIn('released=1',done.stderr)
            ready=(work/'gpu-owner-ready').read_text().splitlines()
            self.assertEqual(ready[:2],[session,'1']);self.assertEqual(ready[3],'cpu-unavailable')
            self.assertEqual((work/'gpu-owner-exit').read_text(),session+'\n1\n'+ready[2]+'\nreleased')
            self.assertFalse(Path('/proc/'+ready[2]).exists())
            self.assertIn('phase=complete\n',(work/'gpu-owner-state').read_text())
            self.assertFalse(list(runtime.glob('ipc-*')))


if __name__ == '__main__':
    unittest.main()
