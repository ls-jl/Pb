"""Sanitize the actual protocol queue extracted from its production patch."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/chromium-build/research/chromium/chromium-150'))
SDK=Path('/srv/chromium-build/sdk/debian12-arm64')
SCANNER=Path('/srv/chromium-build/sdk/host/packages/usr/bin/wayland-scanner')

class SyncFilePeer(unittest.TestCase):
    def test_assembly_opt_in_rejects_cpu_or_non_native_profiles_before_staging(self):
        for extra in (['--variant','cpu-clean','--engine','pen_browser','--platform','cooperative'],
                ['--engine','content_shell','--platform','exclusive']):
            result=subprocess.run(['python3',str(ROOT/'chromium/assemble_runtime.py'),'--private',
                '--wayland-sync-file',*extra],capture_output=True,text=True,timeout=10)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('Sync-file experiment requires private cooperative GPU Pen Browser',result.stderr)

    def test_actual_queue_with_real_wayland_fd_marshaling(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            subprocess.run(['git','apply',
                '--include=ui/ozone/platform/wayland/host/wayland_sync_file.*',
                str(ROOT/'chromium/patches/0260-pen-wayland-sync-file.patch')],cwd=root,check=True,timeout=15)
            xml=SOURCE/'third_party/wayland-protocols/src/unstable/linux-explicit-synchronization/linux-explicit-synchronization-unstable-v1.xml'
            for mode,name in (('client-header','linux-explicit-synchronization-unstable-v1-client-protocol.h'),
                    ('server-header','linux-explicit-synchronization-unstable-v1-server-protocol.h'),('private-code','protocol.c')):
                subprocess.run([str(SCANNER),mode,str(xml),str(root/name)],check=True,timeout=10)
            program=root/'peer'
            subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
                '-idirafter',str(SDK/'usr/include'),
                str(ROOT/'chromium/tests/sync-file-peer-test.c'),
                str(root/'ui/ozone/platform/wayland/host/wayland_sync_file.c'),str(root/'protocol.c'),
                '-l:libwayland-client.so.0','-l:libwayland-server.so.0','-o',str(program)],check=True,timeout=30)
            for case in ('ordered','cancel','limit','reentrant','invalid','disconnect'):
                with self.subTest(case=case):
                    result=subprocess.run([str(program),case],capture_output=True,text=True,timeout=10,
                        env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                    self.assertNotIn('Sanitizer',result.stderr)

if __name__=='__main__':unittest.main()
