"""Real scalar oracle and actual offscreen resource/error statements under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
SDK=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/chromium-build/sdk'))/'debian12-arm64'
HEADERS=Path(os.environ.get('RGA_HEADERS_ROOT','/srv/chromium-build/chromium-pen/sources/librga-headers'))


class LayoutProbe(unittest.TestCase):
    def test_actual_oracle_and_resource_failure_paths(self):
        source=(PROJECT/'chromium/tests/pen-gbm-layout-probe.c').read_text()
        functions=(source[source.index('struct target {'):source.index('static EGLDisplay context_open')]+
            source[source.index('static bool test_case('):source.index('int main(')])
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);(root/'layout-functions.inc').write_text(functions)
            command=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-ffunction-sections',
                '-idirafter',str(SDK/'usr/include'),'-I'+str(SDK/'usr/include/libdrm'),
                '-I'+str(HEADERS/'include'),'-I'+str(root),'-I'+str(PROJECT/'chromium/tests'),
                str(PROJECT/'chromium/tests/gbm-layout-test.c'),'-Wl,--gc-sections',
                '-l:libEGL.so.1','-l:libGLESv2.so.2','-o',str(root/'test')]
            subprocess.run(command,check=True,timeout=30)
            result=subprocess.run([str(root/'test')],capture_output=True,text=True,timeout=30,
                env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('source rejection cleanup passed',result.stdout)


if __name__=='__main__':unittest.main()
