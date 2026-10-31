"""Sanitize the same native audio policy used by the production service."""
import os
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as directory:
    binary=Path(directory)/'audio-policy-test'
    subprocess.run([os.environ.get('HOST_CXX','c++'),'-std=c++17','-O1','-g',
        '-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
        str(Path(__file__).with_name('audio_policy_test.cc')),'-o',str(binary)],check=True,timeout=30)
    subprocess.run([str(binary)],check=True,timeout=10,stdin=subprocess.DEVNULL,
        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production single-output audio policy ASan/UBSan passed')
