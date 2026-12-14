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
"""Execute real native PM-child coordination, never host PM/RTC/module IO."""
import ctypes
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from supervisor_runtime_fixture import stage_runtime_boundary


class SupervisorPmTests(unittest.TestCase):
    def test_actual_child_join_under_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='pm-supervisor-') as directory:
            root=Path(directory);binary=root/'supervisor-pm-test'
            command=['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-I'+str(project/'chromium/embedder'),
                str(project/'chromium/tests/browser_pm_supervisor_test.cc'),
                str(project/'chromium/embedder/pen_exit.cc'),
                str(project/'chromium/embedder/pen_control.cc'),'-Wl,--wrap=read,--wrap=readdir,--wrap=posix_spawn','-lsqlite3','-pthread','-o',str(binary)]
            compiled=subprocess.run(command,capture_output=True,text=True,timeout=90)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            libexec=root/'runtime/libexec';libexec.mkdir(parents=True,mode=0o700)
            for name in ('pm-device-test','pen-gpu-owner'):shutil.copy2(binary,libexec/name);(libexec/name).chmod(0o755)
            libc=ctypes.CDLL(None,use_errno=True);old=ctypes.c_int()
            self.assertEqual(libc.prctl(37,ctypes.byref(old),0,0,0),0)
            self.assertEqual(libc.prctl(36,1,0,0,0),0)
            try:
                try:
                    done=subprocess.run([str(binary),str(root)],capture_output=True,text=True,timeout=15,
                        env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
                except subprocess.TimeoutExpired as error:
                    self.fail('Host PM fixture timeout: '+repr(error.stderr))
                self.assertEqual(done.returncode,0,done.stderr)
                self.assertRegex(done.stderr,r'phase=spawned code=-1 joined=0 wait_unproven=0')
                self.assertRegex(done.stderr,r'birth=0 phase=spawned code=-1 joined=0 wait_unproven=0')
                self.assertRegex(done.stderr,r'birth=0 phase=joined code=6 joined=1 wait_unproven=0')
                runtime=root/'runtime'
                stage_runtime_boundary(runtime, gpu=True)
                for name in ('browser-supervisor','pen_browser','weston'):
                    shutil.copy2(binary,runtime/name);(runtime/name).chmod(0o755)
                for name,value in (('runtime-capabilities','gpu-private\n'),('gpu-owner-protocol','native-v1\n'),
                        ('gpu-kernel-policy','stock-owned-development-v1\n'),('browser-pm-protocol','pm-child-v1\n')):
                    (runtime/name).write_text(value);(runtime/name).chmod(0o644)
                for case in ('cancel','running','restart'):
                    self.full_session(runtime,root,case)
            finally:
                # Only host fixture executables, never devices or unrelated processes.
                for entry in Path('/proc').iterdir():
                    if not entry.name.isdecimal():continue
                    descriptor=None
                    try:
                        owned=(libexec/'pen-gpu-owner',libexec/'pm-device-test',root/'runtime/pen_browser',root/'runtime/weston')
                        if (entry/'exe').readlink() not in owned:continue
                        descriptor=os.pidfd_open(int(entry.name))
                        if (entry/'exe').readlink() in owned:
                            signal.pidfd_send_signal(descriptor,signal.SIGKILL)
                            try:os.waitpid(int(entry.name),0)
                            except ChildProcessError:pass
                    except (FileNotFoundError,ProcessLookupError,PermissionError):pass
                    finally:
                        if descriptor is not None:os.close(descriptor)
                while True:
                    try:
                        if os.waitpid(-1,os.WNOHANG)==(0,0):break
                    except ChildProcessError:break
                libc.prctl(36,old.value,0,0,0)

    def full_session(self,runtime,root,case):
        work=root/('full-'+case);work.mkdir(mode=0o700);session='a'*32;operation='b'*32
        def store(name,value):
            temporary=work/(name+'.tmp');temporary.write_text(value);temporary.chmod(0o600);temporary.replace(work/name)
        store('browser-session',session)
        environment={key:value for key,value in os.environ.items() if not key.startswith(('CHROMIUM_','PM_STUB_'))}
        environment.update(PM_FULL_SESSION='1',CHROMIUM_VAR_DIR=str(work),CHROMIUM_SESSION_ID=session,
            CHROMIUM_GPU_MODE='required',CHROMIUM_MPP_MODE='off',CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',
            CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',
            CHROMIUM_PEN_DIAGNOSTICS='1',CHROMIUM_TEST_TIMEOUT='15',CHROMIUM_PANEL_WIDTH='960',
            CHROMIUM_PANEL_HEIGHT='266',CHROMIUM_PANEL_ROTATION='270',CHROMIUM_SCANOUT_X='107',CHROMIUM_SCANOUT_Y='0',
            ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
        log=root/('full-'+case+'.log')
        with log.open('w') as stream:
            process=subprocess.Popen([str(runtime/'browser-supervisor'),'full'],env=environment,stdout=stream,stderr=stream)
            def events():
                path=work/'events';return path.read_text().splitlines() if path.exists() else []
            def wait(predicate):
                until=time.monotonic()+6
                while not predicate():
                    self.assertIsNone(process.poll(),log.read_text())
                    self.assertLess(time.monotonic(),until,log.read_text());time.sleep(.005)
            try:
                wait(lambda:'browser-ready-1' in events())
                store('browser-pm.request','version=1\nsession='+session+'\ngeneration=1\noperation='+operation+'\nmode=devices\n')
                op=work/('pm-'+operation)
                wait(lambda:(op/'stub-ready').exists())
                if case!='cancel':
                    fd=os.open(op/'pm-device-control',os.O_WRONLY|os.O_NONBLOCK)
                    try:self.assertEqual(os.write(fd,b'go\n'),3)
                    finally:os.close(fd)
                    wait(lambda:(op/'stub-running').exists())
                if case=='restart':
                    store('stub-browser-exit','75')
                    wait(lambda:'browser-ready-2' in events())
                process.send_signal(signal.SIGTERM)
                self.assertEqual(process.wait(timeout=8),143,log.read_text())
                rows=events();pm='pm-cancelled' if case=='cancel' else 'pm-returned'
                self.assertIn(pm,rows)
                for event in ('weston-stop-1','owner-command-1:stop'):
                    self.assertLess(rows.index(pm),rows.index(event),rows)
                if case=='restart':self.assertLess(rows.index(pm),rows.index('owner-ready-2'),rows)
                else:self.assertLess(rows.index(pm),rows.index('browser-stop-1'),rows)
                text=log.read_text();self.assertNotIn('retrying CPU once',text)
                self.assertLess(text.index('phase=joined'),text.index('Pen consumer finished:'),text)
                self.assertIn('released=1',text)
            finally:
                if process.poll() is None:process.kill();process.wait(timeout=3)


if __name__=='__main__':unittest.main()
