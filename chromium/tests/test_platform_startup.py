#!/usr/bin/env python3
"""Test platform startup policy and keep firmware admission out of Views."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

tests = Path(__file__).resolve().parent
embedder = tests.parent / 'embedder'
firmware = re.compile(r'pen-(gpu-(owner|stock-profile)|boot-readback)\.h|/dev/(mali[0-9]|dma_heap/)|stock-boot-mismatch|/sys/module/(bifrost|pen_gpu)')
for path in sorted(embedder.glob('pen_window*')):
    assert not firmware.search(path.read_text()), f'Firmware decision in Views: {path.name}'
with tempfile.TemporaryDirectory(prefix='pen-platform-startup-') as temp:
    binary = Path(temp) / 'startup'
    subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I', str(embedder),
                    str(tests / 'pen_platform_startup_test.cc'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10,
                   env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Platform startup policy ASan/UBSan and Views boundary passed')

with tempfile.TemporaryDirectory(prefix='pen-host-platform-') as temp:
    binary = Path(temp) / 'touch'
    subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    str(tests / 'host_touch_platform_test.cc'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10,
                   env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Host touch publication ASan/UBSan passed')
