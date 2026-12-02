"""Host range/inspection safety only; actual UID drop uses the native pen probe."""
from pathlib import Path
import os,subprocess,tempfile
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pb-process-identity-') as temporary:
    binary=Path(temporary)/'identity'
    subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        str(root/'chromium/tests/process_identity_host_test.cc'),'-o',str(binary)],check=True,timeout=45)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
