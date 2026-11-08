"""Actual GPU reduction resource owner, mocked GL boundaries, no GPU claims."""
from pathlib import Path
import os
import subprocess
import tempfile

project = Path(__file__).resolve().parents[2]
sdk = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/chromium-build/sdk')) / 'debian12-arm64'
if not (sdk / 'usr/include/GLES3/gl31.h').is_file():
    print('SKIP GPU owner API-boundary test: local ARM64 SDK headers unavailable')
else:
    with tempfile.TemporaryDirectory(prefix='pen-alpha-gpu-test-') as directory:
        for name in ('alpha_gpu_test','alpha_context_test'):
            binary = Path(directory) / name
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-idirafter', str(sdk/'usr/include'),
                '-I'+str(sdk/'usr/include/libdrm'), str(project/'chromium/tests'/ (name+'.c')), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=20,
                env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1', 'UBSAN_OPTIONS': 'halt_on_error=1'})
