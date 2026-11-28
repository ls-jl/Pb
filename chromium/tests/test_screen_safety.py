"""Production optical-mask, platform detection and UI bounds under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]

def main():
    with tempfile.TemporaryDirectory(prefix='pen-screen-safety-') as directory:
        binary=Path(directory)/'safety'
        subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie',
            '-I'+str(ROOT/'chromium/embedder'),str(ROOT/'chromium/tests/screen_safety_test.cc'),
            '-o',str(binary)],check=True,timeout=60)
        subprocess.run([str(binary),directory],check=True,timeout=30,
            env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
    print('Platform capability, bounded read, rotated optical mask, keyboard/popups/chrome geometry passed; not optical/device acceptance')

if __name__=='__main__':main()
