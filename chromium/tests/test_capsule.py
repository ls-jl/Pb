"""Exercise the production capsule state and geometry under ASan/UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile


def run():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='pen-capsule-') as directory:
        binary = Path(directory) / 'capsule'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(root/'embedder'),
            str(root/'tests/capsule_test.cc'), '-o', str(binary)], check=True, timeout=30)
        subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
            ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    print('Production capsule: reversible gestures, exact snap, inertia, easing and six viewport geometries pass')


if __name__ == '__main__':
    run()
